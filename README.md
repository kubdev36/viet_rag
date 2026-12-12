<p align="center">
  <img src="docs/assets/logo.png" alt="RAG Studio" width="420" />
</p>

# RAG Studio

A fully local Retrieval-Augmented Generation (RAG) system tuned for Vietnamese documents. Upload files, ask questions and get answers that cite the exact source passages.

The design is inspired by [RAGFlow](https://github.com/infiniflow/ragflow). All of the code here is written from scratch.

> Status: **phase 1**. Roadmap: [docs/ROADMAP.md](docs/ROADMAP.md) · Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Features

- **Datasets.** Group documents into datasets that you can create, rename and delete.
- **Ingestion pipeline.** Upload PDF, DOCX, TXT or MD files. A separate worker parses them (keeping page numbers and table column names), chunks and embeds them, and reports progress live.
- **Durable job queue in PostgreSQL.** Workers claim jobs with `SELECT … FOR UPDATE SKIP LOCKED`, keep a heartbeat lease, retry transient failures with backoff, and hand jobs back on shutdown. If a worker crashes mid-job, the job is reclaimed and finished. You can run several workers in parallel.
- **Chunk viewer.** See the original file side by side with the chunks produced from it.
- **Retrieval testing.** Tune the similarity threshold and top-k, then see which chunks a query retrieves, with scores and highlighted terms.
- **Cited chat.** Ask across all datasets at once, or narrow it down to one. Answers are grounded in the retrieved chunks, and each `[n]` citation shows its source passage and dataset on hover. Identical chunks from files uploaded to several datasets are deduplicated.
- **Evaluation.** A script measures `hit@k` and `MRR` on a question set, so retrieval changes are judged by numbers.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 · uv · ruff · pytest |
| Database | PostgreSQL 17 + pgvector (HNSW index, cosine distance) |
| File storage | S3-compatible object storage (SeaweedFS in Docker; also works with MinIO, AWS S3, R2) via boto3, or local disk |
| AI (local) | Ollama · `bge-m3` (1024-dim embeddings) · `qwen2.5:7b` (answers) |
| Frontend | React 19 · TypeScript · Vite · TanStack Query · React Router · Tailwind CSS v4 · lucide-react |
| Infrastructure | Docker Compose (db, seaweedfs, backend, worker, frontend/nginx) · GitHub Actions CI with a PostgreSQL service |

## Run with Docker

**Requirements:** Docker Desktop, [Ollama](https://ollama.com), and a GPU with about 6 GB of VRAM. It also runs on CPU, just slowly.

```bash
ollama pull bge-m3
ollama pull qwen2.5:7b

docker compose up -d --build
```

| URL | |
|---|---|
| http://localhost:3000 | Web UI |
| http://localhost:8000/docs | API docs (Swagger) |

To use a different model, set an environment variable, for example `LLM_MODEL=gemma3:4b docker compose up -d`.

To run more ingestion workers: `docker compose up -d --scale worker=2`. Embedding runs on Ollama, so extra workers help most when Ollama has spare capacity.

Original files are stored in SeaweedFS (bucket `vietrag`, S3 port `8333`). To store them on local disk (`./data/uploads`) instead, run `STORAGE_BACKEND=local docker compose up -d`. Existing files are not migrated when you switch.

> The infrastructure identifiers (Postgres user/database, S3 bucket and access key) are still named `vietrag`, from before the project was renamed. They are left as is so existing Docker volumes keep working.

## Development

Run the database and backend in Docker, and the frontend with Vite for hot reload:

```bash
docker compose up -d db seaweedfs backend worker
cd frontend
npm install
npm run dev          # http://localhost:5173, proxies /api to the backend
```

Checks (the same ones CI runs):

```bash
# Backend. The queue tests need a separate, disposable PostgreSQL database (all data in it is wiped):
docker compose exec db createdb -U vietrag vietrag_test
docker compose run --rm -v ./backend:/app \n  -e TEST_DATABASE_URL=postgresql+psycopg://vietrag:vietrag@db:5432/vietrag_test \n  backend sh -c "ruff check . && ruff format --check . && pytest -q"

# Frontend
cd frontend && npm run lint && npm run build
```

To create a migration after changing the data models:

```bash
docker compose run --rm -v ./backend:/app backend alembic revision --autogenerate -m "describe the change"
```

## Retrieval evaluation

```bash
cp eval/questions.example.jsonl eval/questions.jsonl   # then write real questions
docker compose exec backend python /eval/run_eval.py --kb <kb_id> --label vector-only
```

The script prints `hit@k` and `MRR` and saves the results to `eval/results/`, so you can compare configurations.

## Project structure

```
backend/
  app/
    api/          HTTP routes + dependencies (deps.py)
    core/         settings, logging
    db/           engine, session
    models/       ORM models (SQLAlchemy)
    schemas/      API request/response contracts (Pydantic)
    services/     use cases: job queue, ingestion, retrieval, chat
    rag/          pure logic: parsing, chunking, prompts
    llm/          LLM interface + Ollama implementation
    storage/      file storage interface + local disk and S3 implementations
    worker.py     ingestion worker entry point (python -m app.worker)
  alembic/        database migrations
  tests/
frontend/
  public/         logo, favicon
  src/
    api/          HTTP client, types, TanStack Query hooks
    components/   layout (sidebars) and shared UI primitives
    lib/          theme, sidebar state, conversation storage, helpers
    pages/        datasets, files, chunks, retrieval testing, chat
deploy/           config for bundled services (SeaweedFS)
eval/             evaluation scripts
docs/             roadmap, architecture, assets
```

## License

Personal portfolio project. Not affiliated with RAGFlow or InfiniFlow.
