from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.paper import Paper
from app.models.project import Collection, CollectionPaper, ResearchNote
from app.repositories.paper_repository import to_out
from app.schemas.library import CollectionDetail, CollectionItemOut, CollectionOut


class CollectionRepository:
    def __init__(self, session: AsyncSession, user_id: UUID):
        self.session = session
        self.user_id = user_id

    async def get(self, collection_id: UUID) -> Collection | None:
        return (await self.session.execute(
            select(Collection).where(Collection.id == collection_id, Collection.user_id == self.user_id)
        )).scalar_one_or_none()

    async def _status_counts(self, ids: list[UUID]) -> dict[UUID, dict[str, int]]:
        if not ids:
            return {}
        rows = (await self.session.execute(
            select(CollectionPaper.collection_id, CollectionPaper.status, func.count())
            .where(CollectionPaper.collection_id.in_(ids))
            .group_by(CollectionPaper.collection_id, CollectionPaper.status)
        )).all()
        out: dict[UUID, dict[str, int]] = {}
        for cid, status, n in rows:
            out.setdefault(cid, {})[status] = n
        return out

    def _out(self, c: Collection, counts: dict[str, int]) -> CollectionOut:
        return CollectionOut(
            id=c.id, name=c.name, description=c.description, project_id=c.project_id, created_at=c.created_at,
            paper_count=sum(counts.values()), status_counts=counts,
        )

    async def list(self, project_id: UUID | None = None) -> list[CollectionOut]:
        q = select(Collection).where(Collection.user_id == self.user_id)
        if project_id:
            q = q.where(Collection.project_id == project_id)
        cols = (await self.session.execute(q.order_by(Collection.created_at.desc()))).scalars().all()
        counts = await self._status_counts([c.id for c in cols])
        return [self._out(c, counts.get(c.id, {})) for c in cols]

    async def detail(self, c: Collection) -> CollectionDetail:
        rows = (await self.session.execute(
            select(CollectionPaper, Paper)
            .join(Paper, Paper.id == CollectionPaper.paper_id)
            .where(CollectionPaper.collection_id == c.id)
            .order_by(CollectionPaper.added_at.desc())
        )).all()
        paper_ids = [p.id for _, p in rows]
        note_counts = dict((await self.session.execute(
            select(ResearchNote.paper_id, func.count())
            .where(ResearchNote.user_id == self.user_id, ResearchNote.paper_id.in_(paper_ids))
            .group_by(ResearchNote.paper_id)
        )).all()) if paper_ids else {}
        items = [
            CollectionItemOut(paper=to_out(p), status=cp.status, tags=list(cp.tags or []), added_at=cp.added_at,
                              note_count=note_counts.get(p.id, 0))
            for cp, p in rows
        ]
        counts: dict[str, int] = {}
        for it in items:
            counts[it.status] = counts.get(it.status, 0) + 1
        base = self._out(c, counts)
        return CollectionDetail(**base.model_dump(), items=items)

    async def get_item(self, collection_id: UUID, paper_id: UUID) -> CollectionPaper | None:
        return await self.session.get(CollectionPaper, (collection_id, paper_id))
