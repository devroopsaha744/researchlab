from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session
from app.config import get_settings
from app.models.paper import Paper
from app.models.project import Collection, CollectionPaper, QueryResult, ResearchNote, ResearchQuery
from app.models.user import User
from app.repositories.collection_repository import CollectionRepository
from app.repositories.paper_repository import to_out
from app.repositories.project_repository import ProjectRepository
from app.schemas.library import DashboardOut, QueryHistoryOut
from app.services.embeddings.embedding_service import get_embedding_service
from app.services.retrieval.reranking import get_reranker

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardOut)
async def dashboard(session: AsyncSession = Depends(get_session), user: User = Depends(current_user)) -> DashboardOut:
    projects = (await ProjectRepository(session, user.id).list())[:6]
    collections = (await CollectionRepository(session, user.id).list())[:8]
    queries = (await session.execute(
        select(ResearchQuery).where(ResearchQuery.user_id == user.id).order_by(ResearchQuery.created_at.desc()).limit(8)
    )).scalars().all()
    # "Recently discovered": top results of this user's latest searches.
    recent_ids = (await session.execute(
        select(QueryResult.paper_id)
        .join(ResearchQuery, ResearchQuery.id == QueryResult.query_id)
        .where(ResearchQuery.user_id == user.id, QueryResult.rank < 3)
        .order_by(ResearchQuery.created_at.desc(), QueryResult.rank)
        .limit(12)
    )).scalars().all()
    recent_ids = list(dict.fromkeys(recent_ids))[:6]
    papers = {p.id: p for p in (await session.execute(select(Paper).where(Paper.id.in_(recent_ids)))).scalars()} if recent_ids else {}
    progress = dict((await session.execute(
        select(CollectionPaper.status, func.count(func.distinct(CollectionPaper.paper_id)))
        .join(Collection, Collection.id == CollectionPaper.collection_id)
        .where(Collection.user_id == user.id)
        .group_by(CollectionPaper.status)
    )).all())
    saved = (await session.execute(
        select(func.count(func.distinct(CollectionPaper.paper_id)))
        .join(Collection, Collection.id == CollectionPaper.collection_id).where(Collection.user_id == user.id)
    )).scalar_one()
    notes = (await session.execute(select(func.count()).select_from(ResearchNote).where(ResearchNote.user_id == user.id))).scalar_one()
    corpus = (await session.execute(select(func.count()).select_from(Paper))).scalar_one()
    searches = (await session.execute(select(func.count()).select_from(ResearchQuery).where(ResearchQuery.user_id == user.id))).scalar_one()
    return DashboardOut(
        projects=projects,
        collections=collections,
        recent_queries=[
            QueryHistoryOut(id=q.id, query_text=q.query_text, result_count=q.result_count, created_at=q.created_at,
                            main_topic=(q.understanding or {}).get("main_topic"))
            for q in queries
        ],
        recent_papers=[to_out(papers[i]) for i in recent_ids if i in papers],
        reading_progress={k: progress.get(k, 0) for k in ("unread", "reading", "completed")},
        totals={"saved_papers": saved, "notes": notes, "corpus_papers": corpus, "searches": searches,
                "projects": len(projects), "collections": len(collections)},
    )


@router.get("/system/status")
async def system_status() -> dict:
    s = get_settings()
    emb, rr = get_embedding_service(), get_reranker()
    return {
        "auth": {"enabled": bool(s.auth_jwks_url), "provider": "neon-auth" if s.auth_jwks_url else "development-header"},
        "llm": {"enabled": s.llm_enabled, "provider": "anthropic", "model": s.anthropic_model if s.llm_enabled else None},
        "embeddings": {"enabled": emb.enabled, "model": emb.model_id if emb.enabled else None},
        "reranker": {"enabled": rr.enabled, "model": rr.model_id if rr.enabled else None},
        "sources": {
            "semantic_scholar": {"api_key": bool(s.semantic_scholar_api_key)},
            "arxiv": {"api_key": None},
            "openalex": {"polite_pool": bool(s.openalex_mailto)},
            "crossref": {"polite_pool": bool(s.crossref_mailto)},
        },
    }
