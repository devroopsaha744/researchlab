from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session
from app.models.project import ResearchNote
from app.models.user import User
from app.repositories.paper_repository import PaperRepository
from app.repositories.project_repository import ProjectRepository
from app.schemas.library import NoteCreate, NoteOut, NoteUpdate

router = APIRouter(prefix="/notes", tags=["notes"])


async def _owned(note_id: UUID, session: AsyncSession, user: User) -> ResearchNote:
    n = (await session.execute(
        select(ResearchNote).where(ResearchNote.id == note_id, ResearchNote.user_id == user.id)
    )).scalar_one_or_none()
    if not n:
        raise HTTPException(404, "Note not found")
    return n


@router.post("", response_model=NoteOut, status_code=201)
async def create_note(data: NoteCreate, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    if not data.paper_id and not data.project_id:
        raise HTTPException(400, "A note must belong to a paper or a project")
    if data.paper_id and not await PaperRepository(session).get(data.paper_id):
        raise HTTPException(404, "Paper not found")
    if data.project_id and not await ProjectRepository(session, user.id).get(data.project_id):
        raise HTTPException(404, "Project not found")
    n = ResearchNote(user_id=user.id, **data.model_dump())
    session.add(n)
    await session.commit()
    await session.refresh(n)
    return NoteOut.model_validate(n, from_attributes=True)


@router.patch("/{note_id}", response_model=NoteOut)
async def update_note(note_id: UUID, data: NoteUpdate, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    n = await _owned(note_id, session, user)
    n.content = data.content
    await session.commit()
    await session.refresh(n)
    return NoteOut.model_validate(n, from_attributes=True)


@router.delete("/{note_id}", status_code=204)
async def delete_note(note_id: UUID, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    n = await _owned(note_id, session, user)
    await session.delete(n)
    await session.commit()
    return Response(status_code=204)
