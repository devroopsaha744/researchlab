"""Cross-source deduplication.

Two records are the same work when they share a DOI, an arXiv id, a Semantic Scholar id or an OpenAlex id,
or when their normalised titles match and their years agree (±1 year, which covers a preprint and its later
published version). Matching is transitive (union-find), and merging keeps every source identifier.
"""

from app.schemas.paper import NormalizedPaper, SourceRecord
from app.services.academic_sources.base import normalize_title

# Which source we trust first for descriptive metadata.
SOURCE_PRIORITY = {"semantic_scholar": 0, "openalex": 1, "crossref": 2, "arxiv": 3}
MIN_TITLE_TOKENS_FOR_TITLE_MATCH = 4


class _UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _years_compatible(a: int | None, b: int | None) -> bool:
    return a is None or b is None or abs(a - b) <= 1


def _priority(p: NormalizedPaper) -> int:
    return min((SOURCE_PRIORITY.get(s.source, 9) for s in p.sources), default=9)


def merge_records(records: list[NormalizedPaper]) -> NormalizedPaper:
    """Merge duplicates of one work. Values are taken from real records only, never synthesised."""
    ordered = sorted(records, key=_priority)

    def first(attr: str):
        for r in ordered:
            v = getattr(r, attr)
            if v not in (None, "", []):
                return v
        return None

    # Prefer the version of record (not a preprint) for venue/date when one exists.
    published = [r for r in ordered if r.is_preprint is False]
    vor = published[0] if published else None
    abstracts = [r.abstract for r in ordered if r.abstract]
    author_lists = [r.authors for r in ordered if r.authors]
    sources: dict[tuple[str, str], SourceRecord] = {}
    for r in ordered:
        for s in r.sources:
            key = (s.source, s.external_id)
            if key not in sources or (s.rank is not None and (sources[key].rank is None or s.rank < sources[key].rank)):
                sources[key] = s
    preprint_flags = [r.is_preprint for r in ordered if r.is_preprint is not None]
    oa_flags = [r.open_access for r in ordered if r.open_access is not None]
    # Citation counts differ by index; use the highest-priority source that reports one, don't mix.
    cite_src = next((r for r in ordered if r.citation_count is not None), None)
    pdf = next((r.pdf_url for r in ordered if r.pdf_url and "arxiv.org" in r.pdf_url), None) or first("pdf_url")

    return NormalizedPaper(
        title=first("title"),
        abstract=max(abstracts, key=len) if abstracts else None,
        authors=max(author_lists, key=len) if author_lists else [],
        publication_year=(vor.publication_year if vor and vor.publication_year else first("publication_year")),
        publication_date=(vor.publication_date if vor and vor.publication_date else first("publication_date")),
        venue=(vor.venue if vor and vor.venue else None)
        or next((r.venue for r in ordered if r.venue and r.venue.lower() != "arxiv"), None)
        or first("venue"),
        publication_type=(vor.publication_type if vor else None) or first("publication_type"),
        is_preprint=(False if False in preprint_flags else (True if preprint_flags else None)),
        doi=first("doi"),
        arxiv_id=first("arxiv_id"),
        s2_id=first("s2_id"),
        openalex_id=first("openalex_id"),
        citation_count=cite_src.citation_count if cite_src else None,
        reference_count=first("reference_count"),
        influential_citation_count=first("influential_citation_count"),
        url=first("url"),
        pdf_url=pdf,
        open_access=(True if True in oa_flags else (False if oa_flags else None)),
        fields_of_study=list(dict.fromkeys(f for r in ordered for f in r.fields_of_study)),
        concepts=list(dict.fromkeys(c for r in ordered for c in r.concepts)),
        tldr=first("tldr"),
        sources=list(sources.values()),
        db_id=first("db_id"),
    )


def deduplicate(papers: list[NormalizedPaper]) -> tuple[list[NormalizedPaper], int]:
    """Returns (unique papers in first-seen order, number of records merged away)."""
    n = len(papers)
    uf = _UnionFind(n)
    index: dict[tuple[str, str], int] = {}
    title_index: dict[str, list[int]] = {}

    for i, p in enumerate(papers):
        for key in (("doi", p.doi), ("arxiv", p.arxiv_id), ("s2", p.s2_id), ("openalex", p.openalex_id)):
            if key[1]:
                if key in index:
                    uf.union(i, index[key])
                else:
                    index[key] = i
        nt = normalize_title(p.title)
        if len(nt.split()) >= MIN_TITLE_TOKENS_FOR_TITLE_MATCH:
            for j in title_index.get(nt, []):
                if _years_compatible(p.publication_year, papers[j].publication_year):
                    uf.union(i, j)
            title_index.setdefault(nt, []).append(i)

    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(uf.find(i), []).append(i)
    merged = [merge_records([papers[i] for i in members]) for _, members in sorted(groups.items())]
    return merged, n - len(merged)
