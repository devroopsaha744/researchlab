from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session
from app.models.project import Collection, CollectionPaper
from app.models.user import User
from app.repositories.collection_repository import CollectionRepository
from app.repositories.paper_repository import PaperRepository
from app.repositories.project_repository import ProjectRepository
from app.schemas.library import (
    AddPaperRequest, CollectionCreate, CollectionDetail, CollectionItemUpdate, CollectionOut, CollectionUpdate,
)

router = APIRouter(prefix="/collections", tags=["collections"])


async def _owned(collection_id: UUID, session: AsyncSession, user: User) -> Collection:
    c = await CollectionRepository(session, user.id).get(collection_id)
    if not c:
        raise HTTPException(404, "Collection not found")
    return c


@router.get("", response_model=list[CollectionOut])
async def list_collections(
    project_id: UUID | None = None, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)
):
    return await CollectionRepository(session, user.id).list(project_id)


@router.post("", response_model=CollectionOut, status_code=201)
async def create_collection(
    data: CollectionCreate, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)
):
    if data.project_id and not await ProjectRepository(session, user.id).get(data.project_id):
        raise HTTPException(404, "Project not found")
    c = Collection(user_id=user.id, **data.model_dump())
    session.add(c)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "You already have a collection with that name")
    await session.refresh(c)
    return CollectionOut(id=c.id, name=c.name, description=c.description, project_id=c.project_id,
                         created_at=c.created_at)


@router.get("/{collection_id}", response_model=CollectionDetail)
async def get_collection(collection_id: UUID, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    c = await _owned(collection_id, session, user)
    return await CollectionRepository(session, user.id).detail(c)


@router.patch("/{collection_id}", response_model=CollectionOut)
async def update_collection(
    collection_id: UUID, data: CollectionUpdate, session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    c = await _owned(collection_id, session, user)
    upd = data.model_dump(exclude_unset=True)
    if upd.get("project_id") and not await ProjectRepository(session, user.id).get(upd["project_id"]):
        raise HTTPException(404, "Project not found")
    for k, v in upd.items():
        setattr(c, k, v)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "You already have a collection with that name")
    return next(x for x in await CollectionRepository(session, user.id).list(None) if x.id == c.id)


@router.delete("/{collection_id}", status_code=204)
async def delete_collection(collection_id: UUID, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)):
    c = await _owned(collection_id, session, user)
    await session.delete(c)
    await session.commit()
    return Response(status_code=204)


@router.post("/{collection_id}/papers", status_code=201)
async def add_paper(
    collection_id: UUID, data: AddPaperRequest, session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    c = await _owned(collection_id, session, user)
    if not await PaperRepository(session).get(data.paper_id):
        raise HTTPException(404, "Paper not found")
    repo = CollectionRepository(session, user.id)
    if await repo.get_item(c.id, data.paper_id):
        return {"status": "already_saved"}
    session.add(CollectionPaper(collection_id=c.id, paper_id=data.paper_id, status=data.status, tags=data.tags))
    await session.commit()
    return {"status": "saved"}


@router.patch("/{collection_id}/papers/{paper_id}")
async def update_item(
    collection_id: UUID, paper_id: UUID, data: CollectionItemUpdate, session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
):
    c = await _owned(collection_id, session, user)
    item = await CollectionRepository(session, user.id).get_item(c.id, paper_id)
    if not item:
        raise HTTPException(404, "Paper is not in this collection")
    if data.status is not None:
        item.status = data.status
    if data.tags is not None:
        item.tags = list(dict.fromkeys(t.strip() for t in data.tags if t.strip()))
    await session.commit()
    return {"status": item.status, "tags": item.tags}


@router.delete("/{collection_id}/papers/{paper_id}", status_code=204)
async def remove_paper(
    collection_id: UUID, paper_id: UUID, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)
):
    c = await _owned(collection_id, session, user)
    item = await CollectionRepository(session, user.id).get_item(c.id, paper_id)
    if item:
        await session.delete(item)
        await session.commit()
    return Response(status_code=204)
