from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session
from app.models.project import ResearchQuery
from app.models.user import User
from app.repositories.project_repository import ProjectRepository
from app.schemas.library import QueryHistoryOut
from app.schemas.query import QueryUnderstanding, SearchRequest, SearchResponse
from app.services.llm.query_understanding import understand_query
from app.services.retrieval.pipeline import DiscoveryService

router = APIRouter(prefix="/discovery", tags=["discovery"])


@router.post("/understand", response_model=QueryUnderstanding)
async def understand(req: SearchRequest, _user: User = Depends(current_user)) -> QueryUnderstanding:
    """Preview the structured reading of a query (lets users edit keywords before searching).

    Requires a signed-in user: it spends LLM tokens."""
    u, _ = await understand_query(req.query)
    return u


@router.post("/search", response_model=SearchResponse)
async def search(
    req: SearchRequest, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)
) -> SearchResponse:
    if req.project_id and not await ProjectRepository(session, user.id).get(req.project_id):
        raise HTTPException(404, "Project not found")
    return await DiscoveryService(session, user).search(req)


@router.get("/history", response_model=list[QueryHistoryOut])
async def history(
    limit: int = 20, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)
) -> list[QueryHistoryOut]:
    rows = (await session.execute(
        select(ResearchQuery).where(ResearchQuery.user_id == user.id)
        .order_by(ResearchQuery.created_at.desc()).limit(min(limit, 100))
    )).scalars().all()
    return [
        QueryHistoryOut(id=r.id, query_text=r.query_text, result_count=r.result_count, created_at=r.created_at,
                        main_topic=(r.understanding or {}).get("main_topic"))
        for r in rows
    ]
