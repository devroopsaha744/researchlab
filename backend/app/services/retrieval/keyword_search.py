"""Stage: keyword retrieval.

* BM25 (Okapi) over the candidate pool gathered from the sources this search.
* PostgreSQL full-text search (`tsvector` + GIN) over the local corpus of papers seen in earlier searches.
"""

from rank_bm25 import BM25Okapi
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.paper import NormalizedPaper

from .text import tokenize


def paper_document(p: NormalizedPaper) -> list[str]:
    # Title tokens are counted twice: title matches are stronger evidence than abstract matches.
    title = tokenize(p.title)
    return title + title + tokenize(p.abstract)


def bm25_rank(query_terms: list[str], papers: list[NormalizedPaper]) -> list[tuple[int, float]]:
    """Return (index, score) sorted by descending BM25 score; papers with score 0 are dropped."""
    if not papers:
        return []
    q = tokenize(" ".join(query_terms))
    if not q:
        return []
    corpus = [paper_document(p) or ["_empty_"] for p in papers]
    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(q)
    ranked = sorted(((i, float(s)) for i, s in enumerate(scores) if s > 0), key=lambda x: -x[1])
    return ranked


async def fulltext_corpus_search(
    session: AsyncSession, phrases: list[str], limit: int = 25, exclude_ids: list | None = None
) -> list[tuple[str, float]]:
    """OR of phrase queries against the stored corpus. Returns (paper_id, ts_rank_cd)."""
    phrases = [p for p in phrases if p.strip()][:8]
    if not phrases:
        return []
    params: dict = {"limit": limit}
    parts = []
    for i, ph in enumerate(phrases):
        params[f"p{i}"] = ph
        parts.append(f"phraseto_tsquery('english', :p{i})")
    tsq = " || ".join(parts)
    exclude_sql = ""
    if exclude_ids:
        params["exclude"] = list(exclude_ids)
        exclude_sql = "AND NOT (id = ANY(:exclude))"
    sql = text(
        f"""
        WITH q AS (SELECT ({tsq}) AS query)
        SELECT id::text, ts_rank_cd(search_vector, q.query, 32) AS score
        FROM papers, q
        WHERE search_vector @@ q.query {exclude_sql}
        ORDER BY score DESC
        LIMIT :limit
        """
    )
    rows = (await session.execute(sql, params)).all()
    return [(r[0], float(r[1])) for r in rows]
