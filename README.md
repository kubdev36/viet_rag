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

Two question sets over three public Vietnamese laws: Consumer Protection Law 19/2023, Enterprise Law 2020 and Land Law 2024 (consolidated text).

- `eval/legal-v1.jsonl`: 57 single-fact questions.
- `eval/legal-v1-hard.jsonl`: 28 harder questions in four groups:
  - everyday wording (`paraphrase`);
  - lookup by article number (`article`);
  - facts that look like other facts (`confuser`);
  - questions the documents cannot answer (`negative`).

Each answerable question names the file and an exact phrase from the passage that answers it. A result counts as a hit when it comes from that file and contains that phrase.

```bash
# Upload the three PDFs, wait until they are processed, then:
docker compose exec backend python /eval/run_eval.py --questions /eval/legal-v1.jsonl --label vector-only
docker compose exec backend python /eval/run_eval.py --questions /eval/legal-v1-hard.jsonl --label vector-only
# add --kb <dataset_id> to search a single dataset
```

The script prints `hit@1`, `hit@3`, `hit@k` and `MRR`, overall and per group. For unanswerable questions it reports the top similarity score instead. Per-question ranks are saved to `eval/results/`.

**Baseline: vector search only** (bge-m3, cosine similarity, top 5, searching all datasets)

| Question set | n | hit@1 | hit@3 | hit@5 | MRR |
|---|---|---|---|---|---|
| legal-v1 | 57 | 64.9% | 91.2% | 98.2% | 0.787 |
| legal-v1-hard, all answerable | 23 | 26.1% | 52.2% | 56.5% | 0.393 |
| └ everyday wording | 12 | 8.3% | 50.0% | 58.3% | 0.308 |
| └ article number | 6 | 0.0% | 16.7% | 16.7% | 0.056 |
| └ look-alike facts | 5 | 100% | 100% | 100% | 1.000 |

What the numbers show:
- **Everyday wording.** Vector search usually finds the right law, but often not the passage that answers. In "đổi ý thì có hủy được không" ("I changed my mind, can I cancel?"), the word "hủy" (cancel) pulls in the article about deleting personal data.
- **Article numbers.** Vector search cannot match a query like "Điều 120" (Article 120) to that article. Exact-term search (BM25) should fix this.
- **Unanswerable questions.** They still get top scores of 0.43–0.60. Answerable questions get 0.55–0.77. The ranges overlap, so no single `min_score` threshold separates the two groups.
- **Look-alike facts.** This group turned out easy: the questions share many words with the source, so it does not yet test what it was meant to.

**Caveats.**
- The questions were written by the person building the system, after reading the passages. They lean towards facts that are easy to find, so `legal-v1` in particular is optimistic.
- With 23–57 questions, a 95% confidence interval spans about ±12 percentage points.
- Compare configurations question by question. The saved ranks make this possible.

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
