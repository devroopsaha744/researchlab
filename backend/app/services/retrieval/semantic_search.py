"""Stage: semantic retrieval with pgvector cosine distance."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


def _vec_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


async def similarity_for_ids(
    session: AsyncSession, query_vec: list[float], model: str, paper_ids: list[UUID]
) -> dict[str, float]:
    if not paper_ids:
        return {}
    sql = text(
        """
        SELECT paper_id::text, 1 - (embedding <=> CAST(:q AS vector)) AS sim
        FROM paper_embeddings
        WHERE model = :model AND paper_id = ANY(:ids)
        """
    )
    rows = (await session.execute(sql, {"q": _vec_literal(query_vec), "model": model, "ids": paper_ids})).all()
    return {r[0]: float(r[1]) for r in rows}


async def nearest_in_corpus(
    session: AsyncSession, query_vec: list[float], model: str, limit: int = 25, exclude_ids: list[UUID] | None = None,
    min_similarity: float = 0.0,
) -> list[tuple[str, float]]:
    params: dict = {"q": _vec_literal(query_vec), "model": model, "limit": limit, "min_sim": min_similarity}
    exclude_sql = ""
    if exclude_ids:
        params["exclude"] = list(exclude_ids)
        exclude_sql = "AND NOT (paper_id = ANY(:exclude))"
    sql = text(
        f"""
        SELECT paper_id::text, 1 - (embedding <=> CAST(:q AS vector)) AS sim
        FROM paper_embeddings
        WHERE model = :model {exclude_sql}
          AND 1 - (embedding <=> CAST(:q AS vector)) >= :min_sim
        ORDER BY embedding <=> CAST(:q AS vector)
        LIMIT :limit
        """
    )
    rows = (await session.execute(sql, params)).all()
    return [(r[0], float(r[1])) for r in rows]
