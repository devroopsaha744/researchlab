export type RelevanceCategory = "highly_relevant" | "relevant" | "foundational" | "recent" | "related"
export type ReadingStatus = "unread" | "reading" | "completed"

export interface Author { name: string; affiliation: string | null }
export interface Source { source: string; external_id: string; url: string | null }

export interface Paper {
  id: string
  title: string
  abstract: string | null
  authors: Author[]
  publication_year: number | null
  publication_date: string | null
  venue: string | null
  publication_type: string | null
  is_preprint: boolean | null
  doi: string | null
  arxiv_id: string | null
  s2_id: string | null
  openalex_id: string | null
  citation_count: number | null
  reference_count: number | null
  influential_citation_count: number | null
  url: string | null
  pdf_url: string | null
  open_access: boolean | null
  fields_of_study: string[]
  concepts: string[]
  tldr: string | null
  sources: Source[]
  created_at: string
}

export interface RankingSignals {
  rerank_score: number | null
  rerank_model: string | null
  semantic_similarity: number | null
  bm25_score: number | null
  keyword_rank: number | null
  semantic_rank: number | null
  fused_rank: number | null
  rrf_score: number | null
  source_ranks: Record<string, number>
  matched_terms: string[]
  matched_concepts: string[]
}

export interface RankedPaper {
  paper: Paper
  rank: number
  relevance_score: number
  category: RelevanceCategory
  explanation: string[]
  signals: RankingSignals
  saved_collection_ids: string[]
}

export interface QueryUnderstanding {
  main_topic: string
  research_questions: string[]
  concepts: string[]
  keywords: string[]
  related_fields: string[]
  scope: string
  expanded_queries: string[]
}

export interface SearchFilters {
  year_from?: number | null
  year_to?: number | null
  field?: string | null
  author?: string | null
  venue?: string | null
  open_access_only?: boolean
  sources?: string[] | null
}

export interface SourceStatus { source: string; ok: boolean; count: number; duration_ms: number; error: string | null }

export interface PipelineStats {
  queries_issued: string[]
  candidates_raw: number
  candidates_after_dedup: number
  duplicates_merged: number
  after_filters: number
  keyword_method: string
  semantic_method: string
  rerank_method: string
  understanding_method: string
  stage_ms: Record<string, number>
}

export interface SearchResponse {
  query_id: string
  query: string
  understanding: QueryUnderstanding
  sources: SourceStatus[]
  stats: PipelineStats
  results: RankedPaper[]
  notices: string[]
}

export interface Project {
  id: string
  title: string
  research_question: string | null
  scope: string | null
  description: string | null
  created_at: string
  updated_at: string
  collection_count: number
  paper_count: number
}

export interface Collection {
  id: string
  name: string
  description: string | null
  project_id: string | null
  created_at: string
  paper_count: number
  status_counts: Partial<Record<ReadingStatus, number>>
}

export interface CollectionItem { paper: Paper; status: ReadingStatus; tags: string[]; added_at: string; note_count: number }
export interface CollectionDetail extends Collection { items: CollectionItem[] }

export interface Note { id: string; content: string; paper_id: string | null; project_id: string | null; created_at: string; updated_at: string }

export interface QueryHistory { id: string; query_text: string; result_count: number; created_at: string; main_topic: string | null }

export interface Dashboard {
  projects: Project[]
  collections: Collection[]
  recent_queries: QueryHistory[]
  recent_papers: Paper[]
  reading_progress: Record<ReadingStatus, number>
  totals: Record<string, number>
}

export interface PaperDetail {
  paper: Paper
  collections: { collection_id: string; name: string; status: ReadingStatus; tags: string[] }[]
  notes: Note[]
}

export interface ProjectDetail { project: Project; collections: Collection[]; notes: Note[]; queries: QueryHistory[] }

export interface SystemStatus {
  llm: { enabled: boolean; provider: string; model: string | null }
  embeddings: { enabled: boolean; model: string | null }
  reranker: { enabled: boolean; model: string | null }
  sources: Record<string, Record<string, boolean | null>>
}
