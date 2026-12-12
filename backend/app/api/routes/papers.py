from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session
from app.models.project import Collection, CollectionPaper, ResearchNote
from app.models.user import User
from app.repositories.collection_repository import CollectionRepository
from app.repositories.paper_repository import PaperRepository, to_out
from app.schemas.library import ExportRequest, NoteOut
from app.schemas.paper import PaperOut
from app.services.export.citations import to_bibtex, to_csv

router = APIRouter(prefix="/papers", tags=["papers"])


@router.get("/{paper_id}")
async def get_paper(
    paper_id: UUID, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)
) -> dict:
    paper = await PaperRepository(session).get(paper_id)
    if not paper:
        raise HTTPException(404, "Paper not found")
    memberships = (await session.execute(
        select(CollectionPaper, Collection.name)
        .join(Collection, Collection.id == CollectionPaper.collection_id)
        .where(Collection.user_id == user.id, CollectionPaper.paper_id == paper_id)
    )).all()
    notes = (await session.execute(
        select(ResearchNote).where(ResearchNote.user_id == user.id, ResearchNote.paper_id == paper_id)
        .order_by(ResearchNote.created_at.desc())
    )).scalars().all()
    return {
        "paper": to_out(paper).model_dump(mode="json"),
        "collections": [
            {"collection_id": str(cp.collection_id), "name": name, "status": cp.status, "tags": cp.tags or []}
            for cp, name in memberships
        ],
        "notes": [NoteOut.model_validate(n, from_attributes=True).model_dump(mode="json") for n in notes],
    }


async def _papers_for_export(req: ExportRequest, session: AsyncSession, user: User) -> list[PaperOut]:
    ids: list[UUID] = list(req.paper_ids or [])
    if req.collection_id:
        col = await CollectionRepository(session, user.id).get(req.collection_id)
        if not col:
            raise HTTPException(404, "Collection not found")
        ids += (await session.execute(
            select(CollectionPaper.paper_id).where(CollectionPaper.collection_id == col.id)
        )).scalars().all()
    if not ids:
        raise HTTPException(400, "Nothing to export: pass paper_ids or collection_id")
    papers = await PaperRepository(session).get_many(list(dict.fromkeys(ids)))
    return [to_out(papers[i]) for i in dict.fromkeys(ids) if i in papers]


@router.post("/export/bibtex", response_class=PlainTextResponse)
async def export_bibtex(
    req: ExportRequest, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)
) -> PlainTextResponse:
    papers = await _papers_for_export(req, session, user)
    return PlainTextResponse(to_bibtex(papers), media_type="application/x-bibtex",
                             headers={"Content-Disposition": 'attachment; filename="researchlab.bib"'})


@router.post("/export/csv", response_class=PlainTextResponse)
async def export_csv(
    req: ExportRequest, session: AsyncSession = Depends(get_session), user: User = Depends(current_user)
) -> PlainTextResponse:
    papers = await _papers_for_export(req, session, user)
    return PlainTextResponse(to_csv(papers, req.fields), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="researchlab.csv"'})
