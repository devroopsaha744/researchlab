"""Persistence for papers, their authors, source provenance and embeddings."""

from uuid import UUID

from sqlalchemy import and_, or_, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.paper import Author, Paper, PaperAuthor, PaperEmbedding, PaperSource
from app.schemas.paper import AuthorOut, AuthorRecord, NormalizedPaper, PaperOut, SourceOut, SourceRecord
from app.services.academic_sources.base import normalize_title

log = get_logger(__name__)

FILLABLE = [
    "abstract", "publication_year", "publication_date", "venue", "publication_type", "is_preprint", "url",
    "pdf_url", "open_access", "tldr", "reference_count", "influential_citation_count",
]
IDENTIFIERS = ["doi", "arxiv_id", "s2_id", "openalex_id"]


def to_out(p: Paper) -> PaperOut:
    return PaperOut(
        id=p.id, title=p.title, abstract=p.abstract,
        authors=[AuthorOut(name=pa.author.name, affiliation=pa.affiliation) for pa in p.authors],
        publication_year=p.publication_year, publication_date=p.publication_date, venue=p.venue,
        publication_type=p.publication_type, is_preprint=p.is_preprint, doi=p.doi, arxiv_id=p.arxiv_id,
        s2_id=p.s2_id, openalex_id=p.openalex_id, citation_count=p.citation_count,
        reference_count=p.reference_count, influential_citation_count=p.influential_citation_count, url=p.url,
        pdf_url=p.pdf_url, open_access=p.open_access, fields_of_study=list(p.fields_of_study or []),
        concepts=list(p.concepts or []), tldr=p.tldr,
        sources=[SourceOut(source=s.source, external_id=s.external_id, url=s.url) for s in p.sources],
        created_at=p.created_at,
    )


def to_normalized(p: Paper) -> NormalizedPaper:
    return NormalizedPaper(
        title=p.title, abstract=p.abstract,
        authors=[AuthorRecord(name=pa.author.name, affiliation=pa.affiliation) for pa in p.authors],
        publication_year=p.publication_year, publication_date=p.publication_date, venue=p.venue,
        publication_type=p.publication_type, is_preprint=p.is_preprint, doi=p.doi, arxiv_id=p.arxiv_id,
        s2_id=p.s2_id, openalex_id=p.openalex_id, citation_count=p.citation_count,
        reference_count=p.reference_count, influential_citation_count=p.influential_citation_count, url=p.url,
        pdf_url=p.pdf_url, open_access=p.open_access, fields_of_study=list(p.fields_of_study or []),
        concepts=list(p.concepts or []), tldr=p.tldr,
        sources=[SourceRecord(source=s.source, external_id=s.external_id, url=s.url) for s in p.sources],
        db_id=p.id,
    )


class PaperRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, paper_id: UUID) -> Paper | None:
        return await self.session.get(Paper, paper_id)

    async def get_many(self, ids: list[UUID]) -> dict[UUID, Paper]:
        if not ids:
            return {}
        rows = (await self.session.execute(select(Paper).where(Paper.id.in_(ids)))).scalars().all()
        return {p.id: p for p in rows}

    async def upsert_many(self, papers: list[NormalizedPaper]) -> None:
        """Persist papers (setting `db_id` on each). Retries once if a concurrent search inserted the same work."""
        for attempt in range(2):
            try:
                await self._upsert_many(papers)
                await self.session.commit()
                return
            except IntegrityError as exc:
                await self.session.rollback()
                for p in papers:
                    p.db_id = None
                log.warning("paper upsert conflict, retrying", extra={"attempt": attempt, "error": str(exc)[:200]})
        raise RuntimeError("could not persist papers after retry")

    async def _find_existing(self, papers: list[NormalizedPaper]) -> list[Paper]:
        conds = []
        for attr in IDENTIFIERS:
            vals = {getattr(p, attr) for p in papers if getattr(p, attr)}
            if vals:
                conds.append(getattr(Paper, attr).in_(vals))
        titles = {normalize_title(p.title) for p in papers}
        if titles:
            conds.append(Paper.normalized_title.in_(titles))
        if not conds:
            return []
        return list((await self.session.execute(select(Paper).where(or_(*conds)))).scalars().all())

    async def _upsert_many(self, papers: list[NormalizedPaper]) -> None:
        existing = await self._find_existing(papers)
        by_key: dict[tuple[str, str], Paper] = {}
        for e in existing:
            for attr in IDENTIFIERS:
                if getattr(e, attr):
                    by_key[(attr, getattr(e, attr))] = e
            by_key.setdefault(("title", e.normalized_title), e)
        taken = {(attr, getattr(e, attr)) for e in existing for attr in IDENTIFIERS if getattr(e, attr)}

        new_rows: list[tuple[Paper, NormalizedPaper]] = []
        for p in papers:
            nt = normalize_title(p.title)
            match = None
            for attr in IDENTIFIERS:
                v = getattr(p, attr)
                if v and (attr, v) in by_key:
                    match = by_key[(attr, v)]
                    break
            if match is None and len(nt.split()) >= 4:
                cand = by_key.get(("title", nt))
                if cand and (cand.publication_year is None or p.publication_year is None
                             or abs(cand.publication_year - p.publication_year) <= 1):
                    match = cand
            if match is not None:
                self._merge_into(match, p, taken)
                p.db_id = match.id
                continue
            row = Paper(
                title=p.title, normalized_title=nt, citation_count=p.citation_count,
                fields_of_study=p.fields_of_study, concepts=p.concepts,
                **{f: getattr(p, f) for f in FILLABLE},
            )
            for attr in IDENTIFIERS:
                v = getattr(p, attr)
                if v and (attr, v) not in taken:
                    setattr(row, attr, v)
                    taken.add((attr, v))
            self.session.add(row)
            new_rows.append((row, p))
            # Later duplicates in the same batch should merge into this row.
            for attr in IDENTIFIERS:
                if getattr(row, attr):
                    by_key[(attr, getattr(row, attr))] = row
            by_key.setdefault(("title", nt), row)
        await self.session.flush()
        for row, p in new_rows:
            p.db_id = row.id
        await self._attach_authors(new_rows)
        source_rows = [
            {"paper_id": p.db_id, "source": s.source, "external_id": s.external_id, "url": s.url}
            for p in papers for s in p.sources
        ]
        if source_rows:
            stmt = pg_insert(PaperSource).values(source_rows).on_conflict_do_nothing(
                index_elements=["source", "external_id"]
            )
            await self.session.execute(stmt)

    @staticmethod
    def _merge_into(row: Paper, p: NormalizedPaper, taken: set) -> None:
        for f in FILLABLE:
            if getattr(row, f) in (None, "") and getattr(p, f) not in (None, ""):
                setattr(row, f, getattr(p, f))
        if p.is_preprint is False and row.is_preprint:
            row.is_preprint = False  # a published version was found
        if p.abstract and (not row.abstract or len(p.abstract) > len(row.abstract)):
            row.abstract = p.abstract
        if p.citation_count is not None:
            row.citation_count = max(row.citation_count or 0, p.citation_count)
        for attr in IDENTIFIERS:
            v = getattr(p, attr)
            if v and not getattr(row, attr) and (attr, v) not in taken:
                setattr(row, attr, v)
                taken.add((attr, v))
        row.fields_of_study = list(dict.fromkeys([*(row.fields_of_study or []), *p.fields_of_study]))
        row.concepts = list(dict.fromkeys([*(row.concepts or []), *p.concepts]))

    async def _attach_authors(self, new_rows: list[tuple[Paper, NormalizedPaper]]) -> None:
        if not new_rows:
            return
        s2_ids = {a.s2_author_id for _, p in new_rows for a in p.authors if a.s2_author_id}
        oa_ids = {a.openalex_author_id for _, p in new_rows for a in p.authors if a.openalex_author_id}
        known: dict[tuple[str, str], Author] = {}
        if s2_ids or oa_ids:
            rows = (await self.session.execute(
                select(Author).where(or_(Author.s2_author_id.in_(s2_ids), Author.openalex_author_id.in_(oa_ids)))
            )).scalars().all()
            for a in rows:
                if a.s2_author_id:
                    known[("s2", a.s2_author_id)] = a
                if a.openalex_author_id:
                    known[("oa", a.openalex_author_id)] = a
        links = []
        for row, p in new_rows:
            seen_authors: set = set()
            for pos, a in enumerate(p.authors[:50]):
                author = (known.get(("s2", a.s2_author_id)) if a.s2_author_id else None) or (
                    known.get(("oa", a.openalex_author_id)) if a.openalex_author_id else None
                )
                if author is None:
                    author = Author(
                        name=a.name, normalized_name=normalize_title(a.name), s2_author_id=a.s2_author_id,
                        openalex_author_id=a.openalex_author_id, orcid=a.orcid,
                    )
                    self.session.add(author)
                    if a.s2_author_id:
                        known[("s2", a.s2_author_id)] = author
                    if a.openalex_author_id:
                        known[("oa", a.openalex_author_id)] = author
                if id(author) in seen_authors:
                    continue
                seen_authors.add(id(author))
                links.append((row, author, pos, a.affiliation))
        await self.session.flush()
        for row, author, pos, aff in links:
            self.session.add(PaperAuthor(paper_id=row.id, author_id=author.id, position=pos, affiliation=aff))
        await self.session.flush()

    # ------------------------------------------------------------------ embeddings

    async def missing_embeddings(self, paper_ids: list[UUID], model: str) -> list[UUID]:
        if not paper_ids:
            return []
        have = (await self.session.execute(
            select(PaperEmbedding.paper_id).where(
                and_(PaperEmbedding.model == model, PaperEmbedding.paper_id.in_(paper_ids))
            )
        )).scalars().all()
        have_set = set(have)
        return [pid for pid in paper_ids if pid not in have_set]

    async def store_embeddings(self, rows: list[tuple[UUID, list[float]]], model: str) -> None:
        if not rows:
            return
        stmt = pg_insert(PaperEmbedding).values(
            [{"paper_id": pid, "model": model, "dim": len(vec), "embedding": vec} for pid, vec in rows]
        ).on_conflict_do_nothing(index_elements=["paper_id", "model"])
        await self.session.execute(stmt)
        await self.session.commit()

    async def count(self) -> int:
        return int((await self.session.execute(text("SELECT count(*) FROM papers"))).scalar_one())
