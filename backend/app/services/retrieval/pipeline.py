"""Research discovery pipeline: understand → retrieve → dedupe → keyword + semantic → fuse → rerank → rank."""

import asyncio
import time
from dataclasses import dataclass, field
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.logging import get_logger
from app.models.project import Collection, CollectionPaper, QueryResult, ResearchQuery
from app.models.user import User
from app.repositories.paper_repository import PaperRepository, to_normalized, to_out
from app.schemas.paper import NormalizedPaper, RankedPaper, RankingSignals
from app.schemas.query import (
    PipelineStats, QueryUnderstanding, SearchFilters, SearchRequest, SearchResponse, SourceStatus,
)
from app.services.academic_sources import (
    AcademicSource, ArxivSource, CrossrefSource, OpenAlexSource, SemanticScholarSource, SourceQuery,
)
from app.services.embeddings.embedding_service import get_embedding_service, paper_text
from app.services.llm.query_understanding import understand_query

from .deduplication import deduplicate
from .fusion import reciprocal_rank_fusion
from .keyword_search import bm25_rank, fulltext_corpus_search
from .ranking import RELEVANT, categorize
from .reranking import get_reranker
from .semantic_search import nearest_in_corpus, similarity_for_ids
from .text import phrase_in_text

log = get_logger(__name__)

RERANK_TOP_N = 200  # MiniLM-L6 scores ~200 abstracts in 1-3 s on CPU
CORPUS_EXTRA = 20


@dataclass
class _SourceRun:
    ok: int = 0
    failed: int = 0
    count: int = 0
    ms: int = 0
    errors: list[str] = field(default_factory=list)


def passes_filters(p: NormalizedPaper, f: SearchFilters) -> bool:
    if f.year_from and (p.publication_year is None or p.publication_year < f.year_from):
        return False
    if f.year_to and (p.publication_year is None or p.publication_year > f.year_to):
        return False
    if f.open_access_only and not (p.open_access or p.pdf_url):
        return False
    if f.author:
        needle = f.author.lower()
        if not any(needle in a.name.lower() for a in p.authors):
            return False
    if f.venue and f.venue.lower() not in (p.venue or "").lower():
        return False
    if f.field:
        needle = f.field.lower()
        hay = " ".join([*p.fields_of_study, *p.concepts]).lower()
        if needle not in hay:
            return False
    if f.sources and not any(s.source in f.sources for s in p.sources):
        return False
    return True


def keyword_query_string(u: QueryUnderstanding, keywords: list[str], original: str) -> str:
    terms = keywords[:4] if keywords else [u.main_topic]
    q = " ".join(terms).strip()
    return q or original


class DiscoveryService:
    def __init__(self, session: AsyncSession, user: User):
        self.session = session
        self.user = user
        self.repo = PaperRepository(session)
        self.settings = get_settings()

    def _sources(self, client: httpx.AsyncClient) -> dict[str, AcademicSource]:
        s = self.settings
        t = s.source_timeout_seconds
        return {
            "semantic_scholar": SemanticScholarSource(client, t, api_key=s.semantic_scholar_api_key),
            "arxiv": ArxivSource(client, t),
            "openalex": OpenAlexSource(client, t, mailto=s.openalex_mailto),
            "crossref": CrossrefSource(client, t, mailto=s.crossref_mailto),
        }

    async def search(self, req: SearchRequest) -> SearchResponse:
        t_start = time.perf_counter()
        stage_ms: dict[str, int] = {}
        notices: list[str] = []
        runs: dict[str, _SourceRun] = {}
        raw: list[NormalizedPaper] = []
        queries_issued: list[str] = []
        enabled = set(req.filters.sources or ["semantic_scholar", "arxiv", "openalex", "crossref"])
        limit = self.settings.per_source_limit

        async def run_source(src: AcademicSource, sq: SourceQuery) -> None:
            run = runs.setdefault(src.name, _SourceRun())
            t0 = time.perf_counter()
            try:
                results = await asyncio.wait_for(src.search(sq), timeout=self.settings.source_timeout_seconds + 15)
                raw.extend(results)
                run.ok += 1
                run.count += len(results)
            except Exception as exc:  # one failing source must not fail the search
                run.failed += 1
                msg = "timed out" if isinstance(exc, asyncio.TimeoutError) else (str(exc) or type(exc).__name__)
                run.errors.append(msg[:200])
                log.warning("source search failed", extra={"source": src.name, "error": msg[:200]})
            finally:
                run.ms += int((time.perf_counter() - t0) * 1000)

        async with httpx.AsyncClient(follow_redirects=True) as client:
            sources = self._sources(client)

            # Phase A: understanding runs concurrently with a search on the raw question.
            t0 = time.perf_counter()
            phase_a = []
            if "openalex" in enabled:
                queries_issued.append(req.query)
                phase_a.append(run_source(sources["openalex"], SourceQuery(req.query, [], req.filters, limit)))
            understanding_task = asyncio.create_task(understand_query(req.query))
            await asyncio.gather(*phase_a)
            understanding, understanding_method = await understanding_task
            stage_ms["understanding"] = int((time.perf_counter() - t0) * 1000)
            if understanding_method == "heuristic":
                notices.append(
                    "Claude query understanding is not configured (ANTHROPIC_API_KEY); keywords were extracted "
                    "with a deterministic parser."
                )

            keywords = [k for k in (req.keywords or understanding.keywords) if k.strip()]
            if req.keywords:
                understanding = understanding.model_copy(update={"keywords": keywords})
            kw_query = keyword_query_string(understanding, keywords, req.query)

            # Phase B: keyword-driven queries to every enabled source.
            t0 = time.perf_counter()
            tasks = []
            if "semantic_scholar" in enabled:
                tasks.append(run_source(sources["semantic_scholar"], SourceQuery(kw_query, keywords, req.filters, limit)))
            if "arxiv" in enabled:
                tasks.append(run_source(sources["arxiv"], SourceQuery(req.query, keywords, req.filters, limit)))
            if "crossref" in enabled:
                tasks.append(run_source(sources["crossref"], SourceQuery(kw_query, keywords, req.filters, 25)))
            if "openalex" in enabled:
                alt = understanding.expanded_queries[0] if understanding.expanded_queries else kw_query
                if alt.strip().lower() != req.query.strip().lower():
                    tasks.append(run_source(sources["openalex"], SourceQuery(alt, keywords, req.filters, limit)))
                    queries_issued.append(alt)
                # Most-cited works matching the keywords: surfaces foundational papers that relevance-sorted
                # search engines tend to bury under recent work. They still have to pass the reranker.
                tasks.append(run_source(
                    sources["openalex"], SourceQuery(kw_query, keywords, req.filters, 25, sort="citations")
                ))
            queries_issued.append(kw_query)
            await asyncio.gather(*tasks)
            stage_ms["retrieval"] = int((time.perf_counter() - t0) * 1000)

        source_status = [
            SourceStatus(
                source=name, ok=run.ok > 0, count=run.count, duration_ms=run.ms,
                error="; ".join(dict.fromkeys(run.errors)) or None,
            )
            for name, run in sorted(runs.items())
        ]
        for st in source_status:
            if not st.ok:
                notices.append(f"{st.source.replace('_', ' ').title()} was unavailable: {st.error}")

        # Dedup + filters
        t0 = time.perf_counter()
        pool, merged_away = deduplicate(raw)
        candidates_after_dedup = len(pool)
        pool = [p for p in pool if passes_filters(p, req.filters)]
        stage_ms["dedup"] = int((time.perf_counter() - t0) * 1000)

        # Persist so every result has a stable id and the local corpus grows.
        t0 = time.perf_counter()
        await self.repo.upsert_many(pool)
        stage_ms["persist"] = int((time.perf_counter() - t0) * 1000)

        # Re-dedupe on db id: two pool entries can resolve to the same stored paper.
        by_id: dict[UUID, NormalizedPaper] = {}
        for p in pool:
            if p.db_id in by_id:
                by_id[p.db_id].sources.extend(s for s in p.sources if s not in by_id[p.db_id].sources)
            else:
                by_id[p.db_id] = p
        pool = list(by_id.values())

        embedder = get_embedding_service()
        query_vec: list[float] | None = None
        semantic_method = "disabled"
        t0 = time.perf_counter()
        if embedder.enabled:
            try:
                query_vec = await embedder.embed_query(req.query)
                semantic_method = f"pgvector cosine ({embedder.model_id})"
            except Exception as exc:
                log.warning("query embedding failed", extra={"error": str(exc)})
                notices.append("Semantic search was skipped: the embedding model could not be loaded.")

        # Local corpus augmentation: papers found in earlier searches that match this one.
        pool_ids = [p.db_id for p in pool]
        corpus_ids: list[str] = []
        try:
            fts = await fulltext_corpus_search(self.session, [req.query, *keywords], CORPUS_EXTRA, pool_ids)
            corpus_ids.extend(pid for pid, _ in fts)
            if query_vec is not None:
                near = await nearest_in_corpus(
                    self.session, query_vec, embedder.model_id, CORPUS_EXTRA, pool_ids, min_similarity=0.55
                )
                corpus_ids.extend(pid for pid, _ in near)
        except Exception as exc:
            log.warning("corpus search failed", extra={"error": str(exc)})
        if corpus_ids:
            loaded = await self.repo.get_many(list({UUID(x) for x in corpus_ids}))
            extra = [to_normalized(p) for p in loaded.values()]
            extra = [p for p in extra if passes_filters(p, req.filters)]
            pool.extend(extra)
        stage_ms["corpus"] = int((time.perf_counter() - t0) * 1000)

        # Embeddings for the pool, then semantic similarity in pgvector.
        t0 = time.perf_counter()
        sims: dict[str, float] = {}
        if query_vec is not None:
            try:
                missing = await self.repo.missing_embeddings([p.db_id for p in pool], embedder.model_id)
                if missing:
                    texts_by_id = {p.db_id: paper_text(p.title, p.abstract) for p in pool}
                    vecs = await embedder.embed_documents([texts_by_id[m] for m in missing])
                    await self.repo.store_embeddings(list(zip(missing, vecs)), embedder.model_id)
                sims = await similarity_for_ids(self.session, query_vec, embedder.model_id, [p.db_id for p in pool])
            except Exception as exc:
                log.warning("semantic stage failed", extra={"error": str(exc)})
                notices.append("Semantic search failed for this query; ranking used keyword and source signals.")
                semantic_method = "failed"
        stage_ms["semantic"] = int((time.perf_counter() - t0) * 1000)

        # Keyword (BM25) ranking over the pool.
        t0 = time.perf_counter()
        bm25 = bm25_rank([req.query, *keywords], pool)
        stage_ms["keyword"] = int((time.perf_counter() - t0) * 1000)

        # Fusion
        ids = [str(p.db_id) for p in pool]
        rankings: dict[str, list[str]] = {"bm25": [ids[i] for i, _ in bm25]}
        if sims:
            rankings["semantic"] = sorted(sims, key=lambda k: -sims[k])
        per_source: dict[str, list[tuple[int, str]]] = {}
        for p in pool:
            for s in p.sources:
                if s.rank is not None:
                    per_source.setdefault(s.source, []).append((s.rank, str(p.db_id)))
        for name, lst in per_source.items():
            rankings[f"source:{name}"] = [pid for _, pid in sorted(set(lst))]
        fused = reciprocal_rank_fusion(rankings)
        fused_rank = {pid: i for i, (pid, _) in enumerate(fused)}
        fused_score = dict(fused)
        bm25_rank_of = {ids[i]: r for r, (i, _) in enumerate(bm25)}
        bm25_score_of = {ids[i]: s for i, s in bm25}
        sem_rank_of = {pid: r for r, pid in enumerate(rankings.get("semantic", []))}

        # Rerank the head of the fused list with the cross-encoder.
        t0 = time.perf_counter()
        reranker = get_reranker()
        rerank_scores: dict[str, float] = {}
        rerank_method = "none (fused order)"
        by_pid = {str(p.db_id): p for p in pool}
        head = [pid for pid, _ in fused[:RERANK_TOP_N]]
        if reranker.enabled and head:
            try:
                docs = [paper_text(by_pid[pid].title, by_pid[pid].abstract or by_pid[pid].tldr) for pid in head]
                scores = await reranker.score(req.query, docs)
                rerank_scores = dict(zip(head, scores))
                rerank_method = f"cross-encoder ({reranker.model_id}) on top {len(head)}"
            except Exception as exc:
                log.warning("reranking failed", extra={"error": str(exc)})
                notices.append("Cross-encoder reranking failed; results use the fused ranking.")
        stage_ms["rerank"] = int((time.perf_counter() - t0) * 1000)

        # Final relevance: reranker probability where available, otherwise fused score scaled to [0, 1].
        max_fused = max(fused_score.values(), default=1.0) or 1.0
        def relevance(pid: str) -> float:
            if pid in rerank_scores:
                return rerank_scores[pid]
            if rerank_scores:  # outside the reranked head: below every reranked paper's evidence
                return 0.0
            return fused_score.get(pid, 0.0) / max_fused

        order = sorted(ids, key=lambda pid: (-relevance(pid), fused_rank.get(pid, 10**6)))
        # Citation percentiles are computed among *relevant* papers only, so off-topic highly cited works pulled
        # in by the citation-sorted query cannot raise the bar for what counts as foundational.

        pool_citations = [
            by_pid[pid].citation_count for pid in ids
            if by_pid[pid].citation_count is not None and relevance(pid) >= RELEVANT
        ]
        concepts = understanding.concepts or keywords

        ranked: list[tuple[str, float, str, list[str], RankingSignals]] = []
        for pid in order:
            p = by_pid[pid]
            haystack = f"{p.title} {p.abstract or ''} {p.tldr or ''}"
            matched_concepts = [c for c in concepts if phrase_in_text(c, haystack)]
            matched_terms = [k for k in keywords if phrase_in_text(k, haystack)]
            signals = RankingSignals(
                rerank_score=rerank_scores.get(pid),
                rerank_model=reranker.model_id if pid in rerank_scores else None,
                semantic_similarity=sims.get(pid),
                bm25_score=bm25_score_of.get(pid),
                keyword_rank=bm25_rank_of.get(pid),
                semantic_rank=sem_rank_of.get(pid),
                fused_rank=fused_rank.get(pid),
                rrf_score=fused_score.get(pid),
                source_ranks={s.source: s.rank for s in p.sources if s.rank is not None},
                matched_terms=matched_terms,
                matched_concepts=matched_concepts,
            )
            rel = relevance(pid)
            category, why = categorize(p, rel, signals, pool_citations, len(concepts))
            ranked.append((pid, rel, category, why, signals))

        if req.sort == "year":
            ranked.sort(key=lambda r: -(by_pid[r[0]].publication_year or 0))
        elif req.sort == "citations":
            ranked.sort(key=lambda r: -(by_pid[r[0]].citation_count or -1))
        true_rank = {r[0]: i for i, r in enumerate(ranked)}
        head_ranked = ranked[: req.limit]
        # Foundational works can sit just below the cut-off because cross-encoders favour lexical overlap with
        # the query. Keep up to 5 of them so the "Foundational" view is complete; they keep their true rank.
        extra_foundational = [r for r in ranked[req.limit :] if r[2] == "foundational"][:5]
        ranked = head_ranked + extra_foundational

        # Persist the query and its ranked results (provenance for later analysis).
        rq = ResearchQuery(
            user_id=self.user.id, project_id=req.project_id, query_text=req.query,
            understanding=understanding.model_dump(), filters=req.filters.model_dump(),
            source_status=[s.model_dump() for s in source_status], result_count=len(ranked),
        )
        self.session.add(rq)
        await self.session.flush()
        for pid, rel, cat, _, sig in ranked:
            self.session.add(QueryResult(query_id=rq.id, paper_id=UUID(pid), rank=true_rank[pid], category=cat,
                                         relevance_score=rel, signals=sig.model_dump()))

        papers = await self.repo.get_many([UUID(pid) for pid, *_ in ranked])
        saved = await self._saved_map([UUID(pid) for pid, *_ in ranked])
        results = [
            RankedPaper(
                paper=to_out(papers[UUID(pid)]), rank=true_rank[pid] + 1, relevance_score=round(rel, 4), category=cat,
                explanation=why, signals=sig, saved_collection_ids=saved.get(UUID(pid), []),
            )
            for pid, rel, cat, why, sig in ranked
            if UUID(pid) in papers
        ]

        stats = PipelineStats(
            queries_issued=list(dict.fromkeys(queries_issued)),
            candidates_raw=len(raw),
            candidates_after_dedup=candidates_after_dedup,
            duplicates_merged=merged_away,
            after_filters=len(pool),
            keyword_method="BM25 over candidates + PostgreSQL full-text over local corpus",
            semantic_method=semantic_method,
            rerank_method=rerank_method,
            understanding_method=understanding_method,
            stage_ms=stage_ms,
        )
        duration = int((time.perf_counter() - t_start) * 1000)
        rq.pipeline_stats = stats.model_dump()
        rq.duration_ms = duration
        await self.session.commit()
        log.info(
            "discovery search complete",
            extra={"query_id": str(rq.id), "results": len(results), "raw": len(raw), "dedup": candidates_after_dedup,
                   "duration_ms": duration, "stage_ms": stage_ms},
        )
        return SearchResponse(
            query_id=rq.id, query=req.query, understanding=understanding, sources=source_status, stats=stats,
            results=results, notices=notices,
        )

    async def _saved_map(self, paper_ids: list[UUID]) -> dict[UUID, list[UUID]]:
        if not paper_ids:
            return {}
        rows = (await self.session.execute(
            select(CollectionPaper.paper_id, CollectionPaper.collection_id)
            .join(Collection, Collection.id == CollectionPaper.collection_id)
            .where(Collection.user_id == self.user.id, CollectionPaper.paper_id.in_(paper_ids))
        )).all()
        out: dict[UUID, list[UUID]] = {}
        for pid, cid in rows:
            out.setdefault(pid, []).append(cid)
        return out
