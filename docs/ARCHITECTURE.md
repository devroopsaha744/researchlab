# ResearchLab — Architecture & Implementation Plan

ResearchLab is a research discovery and literature-intelligence workspace. This document records the
architecture, the decisions behind it, and the milestone plan.

## 1. System overview

```
┌──────────────────────────┐        ┌────────────────────────────────────────────────────────┐
│ Next.js (App Router, TS) │  HTTP  │ FastAPI backend                                        │
│ Tailwind + shadcn/ui     │ ─────▶ │  api/routes  →  services  →  repositories  →  Postgres  │
│ Dashboard · Discover ·   │  JSON  │                                                        │
│ Library · Projects · …   │        │  services/academic_sources  (S2, arXiv, OpenAlex, CR)  │
└──────────────────────────┘        │  services/retrieval         (7-stage pipeline)          │
                                    │  services/embeddings        (fastembed / Voyage)        │
                                    │  services/llm               (Claude, structured output) │
                                    └────────────────────────────────────────────────────────┘
                                                         │
                                          PostgreSQL 16+ with pgvector
```

## 2. Retrieval pipeline (Module A)

| Stage | Implementation | Notes |
|---|---|---|
| 1. Query understanding + expansion | `services/llm/query_understanding.py` | Claude (`claude-opus-5-5`) with Pydantic structured output. Deterministic keyword fallback when no API key. Original query is always kept and searched; users can edit keywords. |
| 2. Multi-source retrieval | `services/academic_sources/*` | Independent async connectors, per-source timeout + retry/backoff + rate limiting. A failing source degrades gracefully and is reported in `source_status`. |
| 3. Normalisation + dedup | `services/retrieval/deduplication.py` | DOI → arXiv ID → normalised title+year. Merges fields, keeps every source identifier. Never invents metadata. |
| 4. Keyword retrieval | `services/retrieval/keyword_search.py` | BM25 (Okapi) over the candidate pool, plus PostgreSQL full-text search over papers already in the local corpus. |
| 5. Semantic retrieval | `services/retrieval/semantic_search.py` | Query + paper embeddings; cosine similarity in pgvector (`<=>`) over pool and corpus. |
| 6. Fusion | `services/retrieval/fusion.py` | Reciprocal Rank Fusion (k=60) over keyword, semantic and per-source native rankings. |
| 7. Reranking | `services/retrieval/reranking.py` | Cross-encoder (`ms-marco-MiniLM-L-6-v2` via fastembed, or Voyage `rerank-2.5`). Falls back to fused ranking if unavailable, and says so. |
| 8. Categorisation + explanation | `services/retrieval/ranking.py` | Evidence-based labels from measured signals (rerank score, year, citations, matched concepts). Relevance is kept separate from citation influence and recency. |

### Why these choices
* **Claude for reasoning, not ranking.** The LLM only structures the query. Ranking uses lexical, dense and
  cross-encoder signals that can be inspected and evaluated, so a fluent model cannot quietly reorder results.
* **Local embeddings by default.** `BAAI/bge-small-en-v1.5` (384-d) through fastembed/ONNX needs no key and
  runs on CPU. Voyage can be switched on with `EMBEDDING_PROVIDER=voyage`. Embeddings are stored per model
  in `paper_embeddings`, so changing models never mixes vector spaces.
* **No LangChain.** The pipeline is about 600 lines of plain async Python.
* **Every result carries provenance:** the source records, identifiers, URLs and the ranking signals.

## 3. Data model

`users`, `papers`, `authors`, `paper_authors`, `paper_sources`, `paper_embeddings`, `citations`,
`research_projects`, `collections`, `collection_papers`, `research_notes`, `research_queries`,
`query_results`, `paper_analyses`, `experiments`, `experiment_results`, `research_reports`.

* `papers` has a generated `tsvector` column with a GIN index for full-text search.
* `paper_embeddings(paper_id, model)` stores a `vector` per model.
* Every user-owned row (`research_projects`, `collections`, `research_notes`, `research_queries`) carries
  `user_id`, and repositories always filter by it. This is how projects are kept isolated.
* JSONB is used only for flexible LLM output (`paper_analyses.analysis`, `research_queries.understanding`).
* Migrations are handled by Alembic.

## 4. Research integrity rules enforced in code

1. A paper cannot be persisted without at least one `paper_sources` row.
2. Missing fields stay `NULL` and the UI shows them as "not reported".
3. `is_preprint` is derived from source/venue metadata only (arXiv with no journal ref, OpenAlex `type=preprint`).
4. `publication_date` (from the source) is separate from `created_at` (when we indexed it).
5. Relevance categories are computed from measured scores and are explained per paper.
6. Citation count is shown as "influence", never as quality.

## 5. Milestones

| Phase | Scope | Status |
|---|---|---|
| 1 Foundation | Repo, FastAPI, Next.js, Postgres + pgvector, Alembic, dashboard | ✅ |
| 2 Discovery | 4 connectors, normalisation, dedup, query understanding, BM25 + FTS, semantic, RRF, cross-encoder, UI | ✅ |
| 3 Library | Paper detail, collections, notes, tags, reading status, BibTeX/CSV export, projects | ✅ |
| 4 Literature intelligence | PDF ingestion (PyMuPDF), structured analysis, comparison, cited Q&A | next |
| 5 Gap explorer | Knowledge graph, methodology extraction, candidate gaps with evidence | planned |
| 6 Research assistant | Orchestrator, hypotheses, experiment design, sandboxed execution, reports | planned |

## 6. Evaluation

`backend/eval/` holds a small hand-labelled benchmark (`benchmark.json`) and `run_eval.py`, which computes
Precision@K, Recall@K, MRR, nDCG@K, duplicate rate and source coverage against the live pipeline. It can
compare the fused ranking with the reranked one.
