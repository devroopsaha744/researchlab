from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.paper import PaperOut

ReadingStatus = Literal["unread", "reading", "completed"]


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    research_question: str | None = None
    scope: str | None = None
    description: str | None = None


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    research_question: str | None = None
    scope: str | None = None
    description: str | None = None


class ProjectOut(BaseModel):
    id: UUID
    title: str
    research_question: str | None
    scope: str | None
    description: str | None
    created_at: datetime
    updated_at: datetime
    collection_count: int = 0
    paper_count: int = 0


class CollectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    project_id: UUID | None = None


class CollectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    project_id: UUID | None = None


class CollectionOut(BaseModel):
    id: UUID
    name: str
    description: str | None
    project_id: UUID | None
    created_at: datetime
    paper_count: int = 0
    status_counts: dict[str, int] = {}


class AddPaperRequest(BaseModel):
    paper_id: UUID
    tags: list[str] = []
    status: ReadingStatus = "unread"


class CollectionItemUpdate(BaseModel):
    status: ReadingStatus | None = None
    tags: list[str] | None = None


class CollectionItemOut(BaseModel):
    paper: PaperOut
    status: ReadingStatus
    tags: list[str]
    added_at: datetime
    note_count: int = 0


class CollectionDetail(CollectionOut):
    items: list[CollectionItemOut]


class NoteCreate(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
    paper_id: UUID | None = None
    project_id: UUID | None = None


class NoteUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=20000)


class NoteOut(BaseModel):
    id: UUID
    content: str
    paper_id: UUID | None
    project_id: UUID | None
    created_at: datetime
    updated_at: datetime


class ExportRequest(BaseModel):
    paper_ids: list[UUID] | None = None
    collection_id: UUID | None = None
    fields: list[str] | None = None


class QueryHistoryOut(BaseModel):
    id: UUID
    query_text: str
    result_count: int
    created_at: datetime
    main_topic: str | None = None


class DashboardOut(BaseModel):
    projects: list[ProjectOut]
    collections: list[CollectionOut]
    recent_queries: list[QueryHistoryOut]
    recent_papers: list[PaperOut]
    reading_progress: dict[str, int]
    totals: dict[str, int]
