# ResearchLab

**Research discovery and literature intelligence for people who read papers for a living.**

Describe a topic or research question in plain language. ResearchLab:

1. reads the question (Claude, with structured output; a deterministic parser if no key is set),
2. searches **Semantic Scholar, arXiv, OpenAlex and Crossref** in parallel,
3. merges duplicates across sources by DOI, arXiv id and normalised title + year, keeping every source id,
4. ranks candidates with a hybrid pipeline: **BM25 + Postgres full-text → pgvector semantic search → Reciprocal
   Rank Fusion → cross-encoder reranking**,
5. labels each paper (*highly relevant, foundational, recent, relevant, related*) **from measured evidence** and
   explains why it matched.

Then you save papers into collections and projects, track reading status, tag papers, write notes, and export
BibTeX or CSV.

> Built for research integrity: no invented papers or metadata, missing fields are shown as *not reported*,
> preprints are marked, citation counts are labelled as influence rather than quality, and every result links
> to its source records.

![stack](https://img.shields.io/badge/Next.js-16-black) ![stack](https://img.shields.io/badge/FastAPI-Python_3.12-009688) ![stack](https://img.shields.io/badge/Postgres-pgvector-336791) ![stack](https://img.shields.io/badge/LLM-Claude-d97757)

## Status

| Module | State |
|---|---|
| **A. Research Discovery**: 4 connectors, dedup, query understanding, BM25/FTS, semantic, RRF, cross-encoder, explanations | ✅ working |
| **Library**: collections, projects, notes, tags, reading status, BibTeX/CSV export, per-user isolation | ✅ working |
| **Evaluation**: hand-labelled benchmark, P@K / R@K / MRR / nDCG / duplicate rate, fused-vs-reranked comparison | ✅ working (baseline below) |
| **B. Literature Intelligence**: PDF ingestion, structured analysis, comparison, cited Q&A | next |
| **C. Research Gap Explorer / Autonomous Research Assistant** | planned |

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the design and the reasoning behind it.

## Run locally

Prerequisites: Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 20+, and PostgreSQL 15+ with
[pgvector](https://github.com/pgvector/pgvector) (`brew install postgresql@17 pgvector`, or use the Docker
command below).

```bash
# Database (pick one)
createdb researchlab && psql -d researchlab -c "CREATE EXTENSION IF NOT EXISTS vector"
# or: docker run -d --name researchlab-db -e POSTGRES_PASSWORD=postgres -p 5432:5432 pgvector/pgvector:pg17

# Backend
cd backend
cp .env.example .env          # set DATABASE_URL; add ANTHROPIC_API_KEY / SEMANTIC_SCHOLAR_API_KEY if you have them
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
npm run dev                   # http://localhost:3000; /api/* is proxied to BACKEND_URL (default localhost:8000)
```

The first search downloads the two small ONNX models used for embeddings and reranking (about 150 MB in total),
so it takes longer than later searches.

### Tests and evaluation

```bash
cd backend
createdb researchlab_test      # used by the API isolation test
uv run pytest                  # connectors, dedup, fusion, ranking, export, metrics, user isolation
uv run python -m eval.run_eval --limit 50   # live benchmark against the running API
```

**Baseline** (2026-12-12, no Semantic Scholar key, so S2 was rate-limited; heuristic query parser):
MRR 0.22, Recall@20 0.08, duplicate rate 0.0. Canonical papers such as LoRA, ViT and MPNN are often retrieved
but ranked below narrower, lexically closer papers. Raising recall on canonical work is the next retrieval
milestone. Full results: `backend/eval/results/baseline-2026-12-12.json`.

## Configuration

All secrets come from environment variables. See [`backend/.env.example`](backend/.env.example).

| Variable | Needed? | What it does |
|---|---|---|
| `DATABASE_URL` | yes | Postgres with pgvector |
| `ANTHROPIC_API_KEY` | recommended | Claude query understanding and expansion ([console.anthropic.com](https://console.anthropic.com)) |
| `SEMANTIC_SCHOLAR_API_KEY` | recommended | Without it the shared pool often returns HTTP 429 ([request a key](https://www.semanticscholar.org/product/api#api-key-form)) |
| `OPENALEX_MAILTO`, `CROSSREF_MAILTO` | optional | Polite-pool access |
| `EMBEDDING_PROVIDER`, `RERANKER_PROVIDER` | optional | `fastembed` (local, default), `voyage`, or `none` |

## Deploying to Vercel

The repo deploys as **two Vercel projects** from the same GitHub repository:

1. **Database**: create a Postgres database with pgvector (e.g. Neon from the Vercel Marketplace), then run
   `DATABASE_URL=<url> uv run alembic upgrade head` from `backend/`.
2. **API project**: root directory `backend`, framework *FastAPI* (entrypoint `index.py`). Environment:
   `ENVIRONMENT=production`, `DATABASE_URL`, `MODEL_CACHE_DIR=/tmp/models`, and optional keys.
3. **Web project**: root directory `frontend`, framework *Next.js*. Environment: `BACKEND_URL=<API project URL>`.

## Project layout

```
backend/
  app/
    api/routes/          discovery, papers, collections, projects, notes, dashboard
    core/                database, logging, request identity
    models/              SQLAlchemy models (papers, authors, sources, embeddings, projects, …)
    schemas/             Pydantic contracts shared with the frontend
    services/
      academic_sources/  semantic_scholar, arxiv, openalex, crossref (+ retry, rate limits)
      retrieval/         dedup, BM25/FTS, semantic, RRF, reranking, ranking, pipeline
      embeddings/        fastembed / Voyage
      llm/               Claude query understanding
      export/            BibTeX, CSV
    repositories/        paper, project, collection persistence
  alembic/               migrations
  eval/                  benchmark.json, metrics, run_eval
  tests/
frontend/
  src/app/               dashboard, discover, library, papers/[id], projects, settings
  src/components/        app shell, paper cards, insight panels, dialogs
docs/ARCHITECTURE.md
```
