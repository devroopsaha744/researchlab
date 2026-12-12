from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.paper import RankedPaper


class QueryUnderstanding(BaseModel):
    """Structured reading of a research question. Produced by Claude, or by a deterministic fallback."""

    main_topic: str = Field(description="The central research topic, as a short noun phrase")
    research_questions: list[str] = Field(description="Explicit or implied research questions (1-3)")
    concepts: list[str] = Field(description="Key concepts in the query (3-8)")
    keywords: list[str] = Field(description="Search phrases researchers would use in papers (4-10)")
    related_fields: list[str] = Field(description="Academic fields this belongs to (1-4)")
    scope: str = Field(description="Broad discipline, e.g. 'Computer Science and AI'")
    expanded_queries: list[str] = Field(
        description="2-4 alternative search queries with different terminology for the same intent"
    )


class SearchFilters(BaseModel):
    year_from: int | None = None
    year_to: int | None = None
    field: str | None = None
    author: str | None = None
    venue: str | None = None
    open_access_only: bool = False
    sources: list[str] | None = None


class SearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    keywords: list[str] | None = Field(
        default=None, description="User-edited keywords. Replaces LLM keywords when provided."
    )
    filters: SearchFilters = SearchFilters()
    sort: str = Field(default="relevance", pattern="^(relevance|year|citations)$")
    limit: int = Field(default=30, ge=5, le=100)
    project_id: UUID | None = None


class SourceStatus(BaseModel):
    source: str
    ok: bool
    count: int
    duration_ms: int
    error: str | None = None


class PipelineStats(BaseModel):
    queries_issued: list[str]
    candidates_raw: int
    candidates_after_dedup: int
    duplicates_merged: int
    after_filters: int
    keyword_method: str
    semantic_method: str
    rerank_method: str
    understanding_method: str
    stage_ms: dict[str, int]


class SearchResponse(BaseModel):
    query_id: UUID
    query: str
    understanding: QueryUnderstanding
    sources: list[SourceStatus]
    stats: PipelineStats
    results: list[RankedPaper]
    notices: list[str] = []
