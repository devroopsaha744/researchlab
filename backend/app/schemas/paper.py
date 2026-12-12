from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

SourceName = Literal["semantic_scholar", "arxiv", "openalex", "crossref"]


class AuthorRecord(BaseModel):
    name: str
    s2_author_id: str | None = None
    openalex_author_id: str | None = None
    orcid: str | None = None
    affiliation: str | None = None


class SourceRecord(BaseModel):
    source: SourceName
    external_id: str
    url: str | None = None
    rank: int | None = Field(default=None, description="Position in that source's own result list (0-based)")


class NormalizedPaper(BaseModel):
    """Common shape every connector produces. Missing data stays None, never guessed."""

    title: str
    abstract: str | None = None
    authors: list[AuthorRecord] = []
    publication_year: int | None = None
    publication_date: date | None = None
    venue: str | None = None
    publication_type: str | None = None
    is_preprint: bool | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    s2_id: str | None = None
    openalex_id: str | None = None
    citation_count: int | None = None
    reference_count: int | None = None
    influential_citation_count: int | None = None
    url: str | None = None
    pdf_url: str | None = None
    open_access: bool | None = None
    fields_of_study: list[str] = []
    concepts: list[str] = []
    tldr: str | None = None
    sources: list[SourceRecord] = []

    # Filled in during the pipeline (not persisted on Paper)
    db_id: UUID | None = None


class AuthorOut(BaseModel):
    name: str
    affiliation: str | None = None


class SourceOut(BaseModel):
    source: str
    external_id: str
    url: str | None = None


class PaperOut(BaseModel):
    id: UUID
    title: str
    abstract: str | None
    authors: list[AuthorOut]
    publication_year: int | None
    publication_date: date | None
    venue: str | None
    publication_type: str | None
    is_preprint: bool | None
    doi: str | None
    arxiv_id: str | None
    s2_id: str | None
    openalex_id: str | None
    citation_count: int | None
    reference_count: int | None
    influential_citation_count: int | None
    url: str | None
    pdf_url: str | None
    open_access: bool | None
    fields_of_study: list[str]
    concepts: list[str]
    tldr: str | None
    sources: list[SourceOut]
    created_at: datetime


class RankingSignals(BaseModel):
    rerank_score: float | None = None
    rerank_model: str | None = None
    semantic_similarity: float | None = None
    bm25_score: float | None = None
    keyword_rank: int | None = None
    semantic_rank: int | None = None
    fused_rank: int | None = None
    rrf_score: float | None = None
    source_ranks: dict[str, int] = {}
    matched_terms: list[str] = []
    matched_concepts: list[str] = []


RelevanceCategory = Literal["highly_relevant", "relevant", "foundational", "recent", "related"]


class RankedPaper(BaseModel):
    paper: PaperOut
    rank: int
    relevance_score: float
    category: RelevanceCategory
    explanation: list[str]
    signals: RankingSignals
    saved_collection_ids: list[UUID] = []
