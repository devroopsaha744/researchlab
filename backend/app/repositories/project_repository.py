from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import Collection, CollectionPaper, ResearchProject
from app.schemas.library import ProjectCreate, ProjectOut, ProjectUpdate


class ProjectRepository:
    """All access is scoped to one user: a project id from another user behaves as not found."""

    def __init__(self, session: AsyncSession, user_id: UUID):
        self.session = session
        self.user_id = user_id

    async def get(self, project_id: UUID) -> ResearchProject | None:
        return (await self.session.execute(
            select(ResearchProject).where(ResearchProject.id == project_id, ResearchProject.user_id == self.user_id)
        )).scalar_one_or_none()

    async def list(self) -> list[ProjectOut]:
        projects = (await self.session.execute(
            select(ResearchProject).where(ResearchProject.user_id == self.user_id)
            .order_by(ResearchProject.updated_at.desc())
        )).scalars().all()
        counts = dict((await self.session.execute(
            select(Collection.project_id, func.count(Collection.id))
            .where(Collection.user_id == self.user_id, Collection.project_id.is_not(None))
            .group_by(Collection.project_id)
        )).all())
        paper_counts = dict((await self.session.execute(
            select(Collection.project_id, func.count(func.distinct(CollectionPaper.paper_id)))
            .join(CollectionPaper, CollectionPaper.collection_id == Collection.id)
            .where(Collection.user_id == self.user_id, Collection.project_id.is_not(None))
            .group_by(Collection.project_id)
        )).all())
        return [self.to_out(p, counts.get(p.id, 0), paper_counts.get(p.id, 0)) for p in projects]

    @staticmethod
    def to_out(p: ResearchProject, collection_count: int = 0, paper_count: int = 0) -> ProjectOut:
        return ProjectOut(
            id=p.id, title=p.title, research_question=p.research_question, scope=p.scope,
            description=p.description, created_at=p.created_at, updated_at=p.updated_at,
            collection_count=collection_count, paper_count=paper_count,
        )

    async def create(self, data: ProjectCreate) -> ResearchProject:
        p = ResearchProject(user_id=self.user_id, **data.model_dump())
        self.session.add(p)
        await self.session.flush()
        # Every project starts with a default reading list.
        self.session.add(Collection(user_id=self.user_id, project_id=p.id, name=f"{p.title[:150]} — reading list"))
        await self.session.commit()
        await self.session.refresh(p)
        return p

    async def update(self, p: ResearchProject, data: ProjectUpdate) -> ResearchProject:
        for k, v in data.model_dump(exclude_unset=True).items():
            setattr(p, k, v)
        await self.session.commit()
        await self.session.refresh(p)
        return p

    async def delete(self, p: ResearchProject) -> None:
        await self.session.delete(p)
        await self.session.commit()
