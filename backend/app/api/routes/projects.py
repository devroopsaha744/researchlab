from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session
from app.models.project import ResearchNote, ResearchQuery
from app.models.user import User
from app.repositories.collection_repository import CollectionRepository
from app.repositories.project_repository import ProjectRepository
from app.schemas.library import NoteOut, ProjectCreate, ProjectOut, ProjectUpdate, QueryHistoryOut

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
async def list_projects(session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    return await ProjectRepository(session, user.id).list()


@router.post("", response_model=ProjectOut, status_code=201)
async def create_project(data: ProjectCreate, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    p = await ProjectRepository(session, user.id).create(data)
    return ProjectRepository.to_out(p, collection_count=1)


@router.get("/{project_id}")
async def get_project(project_id: UUID, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    repo = ProjectRepository(session, user.id)
    p = await repo.get(project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    collections = await CollectionRepository(session, user.id).list(project_id)
    notes = (await session.execute(
        select(ResearchNote).where(ResearchNote.user_id == user.id, ResearchNote.project_id == project_id)
        .order_by(ResearchNote.created_at.desc())
    )).scalars().all()
    queries = (await session.execute(
        select(ResearchQuery).where(ResearchQuery.user_id == user.id, ResearchQuery.project_id == project_id)
        .order_by(ResearchQuery.created_at.desc()).limit(20)
    )).scalars().all()
    return {
        "project": ProjectRepository.to_out(p, len(collections), sum(c.paper_count for c in collections)).model_dump(mode="json"),
        "collections": [c.model_dump(mode="json") for c in collections],
        "notes": [NoteOut.model_validate(n, from_attributes=True).model_dump(mode="json") for n in notes],
        "queries": [
            QueryHistoryOut(id=q.id, query_text=q.query_text, result_count=q.result_count, created_at=q.created_at,
                            main_topic=(q.understanding or {}).get("main_topic")).model_dump(mode="json")
            for q in queries
        ],
    }


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: UUID, data: ProjectUpdate, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)
):
    repo = ProjectRepository(session, user.id)
    p = await repo.get(project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    return ProjectRepository.to_out(await repo.update(p, data))


@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: UUID, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    repo = ProjectRepository(session, user.id)
    p = await repo.get(project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    await repo.delete(p)
    return Response(status_code=204)
