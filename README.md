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
- **Structure-aware chunking for Vietnamese legal documents.** Laws are split by Chương / Mục / Điều / Khoản / Điểm, never mixing two articles in one chunk. Footnotes, page numbers and gazette headers are removed. Each chunk is embedded with a heading such as "Luật Doanh nghiệp › Chương V › Điều 120", and citations show "Điều 120, Khoản 1–3".
- **Durable job queue in PostgreSQL.** Workers claim jobs with `SELECT … FOR UPDATE SKIP LOCKED`, keep a heartbeat lease, retry transient failures with backoff, and hand jobs back on shutdown. If a worker crashes mid-job, the job is reclaimed and finished. You can run several workers in parallel.
- **Chunk viewer and editor.** See the original file side by side with its chunks. Edit a chunk, add one (for example a question-and-answer note in everyday words), delete it, or switch it off so that search ignores it. Only the changed chunk is re-embedded and re-indexed, in about a second. Reprocessing a document with manual changes asks for confirmation first, because it rebuilds every chunk.
- **Hybrid search.** BM25 on Vietnamese text (pyvi word segmentation), scored in a single SQL query over a PostgreSQL GIN index. It is fused with vector search by Reciprocal Rank Fusion. Keyword search catches exact terms that embeddings miss, such as article numbers.
- **Reranking.** The top 20 candidates are re-scored by a cross-encoder (`bge-reranker-v2-m3`) that reads the question and passage together. Its score also decides when to answer "not found" without calling the LLM, since plain similarity cannot tell unanswerable questions apart.
- **Retrieval testing.** Switch between hybrid, vector and keyword search, turn reranking on or off, tune the similarity threshold and top-k, then see which chunks a query retrieves, with rerank, vector and BM25 scores and highlighted terms.
- **Cited chat.** Ask across all datasets at once, or narrow it down to one. Answers are grounded in the retrieved chunks, and each `[n]` citation shows its source passage and dataset on hover. Identical chunks from files uploaded to several datasets are deduplicated.
- **Evaluation.** A script measures `hit@k` and `MRR` on a question set, so retrieval changes are judged by numbers.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 · uv · ruff · pytest |
| Database | PostgreSQL 17 + pgvector (HNSW index, cosine distance) + full-text GIN index for BM25 |
| File storage | S3-compatible object storage (SeaweedFS in Docker; also works with MinIO, AWS S3, R2) via boto3, or local disk |
| AI (local) | Ollama · `bge-m3` (1024-dim embeddings) · `qwen2.5:7b` (answers) · `bge-reranker-v2-m3` (GGUF, llama.cpp server) · pyvi (Vietnamese word segmentation) |
| Frontend | React 19 · TypeScript · Vite · TanStack Query · React Router · Tailwind CSS v4 · lucide-react |
| Infrastructure | Docker Compose (db, seaweedfs, backend, worker, reranker, frontend/nginx) · GitHub Actions CI with a PostgreSQL service |

## Run with Docker

**Requirements:** Docker Desktop, [Ollama](https://ollama.com), and an NVIDIA GPU with about 6 GB of VRAM that Docker can use. It also runs on CPU, just slowly.

```bash
ollama pull bge-m3
ollama pull qwen2.5:7b

docker compose up -d --build
```

| URL | |
|---|---|
| http://localhost:3000 | Web UI |
| http://localhost:8000/docs | API docs (Swagger) |

The `reranker` container downloads its model (~600 MB) on first start. It uses the GPU (about 0.3 s and 0.5 GB of VRAM for 20 passages). On CPU, reranking took about 35 s per question on the test machine. Without an NVIDIA GPU, either disable reranking with `RERANK_URL= docker compose up -d`, or set `RERANK_IMAGE=ghcr.io/ggml-org/llama.cpp:server` and remove the `deploy` block of the `reranker` service.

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
docker compose run --rm -v ./backend:/app \
  -e TEST_DATABASE_URL=postgresql+psycopg://vietrag:vietrag@db:5432/vietrag_test \
  backend sh -c "ruff check . && ruff format --check . && pytest -q"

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
docker compose exec backend python /eval/run_eval.py --questions /eval/legal-v1.jsonl --mode hybrid --label hybrid
docker compose exec backend python /eval/run_eval.py --questions /eval/legal-v1-hard.jsonl --mode hybrid --label hybrid
# --mode vector | keyword | hybrid; --rerank on | off; add --kb <dataset_id> to search a single dataset
```

The script prints `hit@1`, `hit@3`, `hit@k` and `MRR`, overall and per group. For unanswerable questions it reports the top score instead (the rerank score when reranking is on). Per-question ranks are saved to `eval/results/`.

### Results (top 5, searching all datasets)

**Progress, one change per week:**

| Stage | legal-v1 hit@1 | hit@5 | MRR | hard hit@1 | hit@5 | MRR | hard: article hit@5 | hard: everyday hit@5 |
|---|---|---|---|---|---|---|---|---|
| Week 3: vector search, fixed-size chunks | 64.9% | 98.2% | 0.787 | 26.1% | 56.5% | 0.393 | 16.7% | 58.3% |
| Week 4: + BM25, hybrid fusion | 71.9% | 96.5% | 0.818 | 30.4% | 56.5% | 0.406 | 50.0% | 41.7% |
| Week 5: + structure-aware chunks | 73.7% | **100%** | 0.837 | 60.9% | 73.9% | 0.667 | **100%** | 50.0% |
| **Week 6: + reranking**, default | **93.0%** | **100%** | **0.954** | **78.3%** | **95.7%** | **0.849** | **100%** | **91.7%** |
| Week 6, vector search + reranking | **93.0%** | **100%** | **0.954** | 60.9% | 78.3% | 0.670 | 33.3% | **91.7%** |

**Reranking (week 6).** The 20 best candidates from hybrid search are re-scored by `bge-reranker-v2-m3`, a cross-encoder that reads the question and the passage together.
- **Question by question vs week 5 (hybrid):** on `legal-v1`, 13 questions moved up and 1 moved down (sign test p ≈ 0.002); 11 reached first place and none lost it. On `legal-v1-hard`, 7 up and 1 down (p ≈ 0.07). On both sets, the one question that moved down stayed in the top 5.
- **Everyday wording gains most:** hit@5 rises from 50% to 91.7%. Embedding similarity mostly measures "same topic"; the cross-encoder judges whether the passage answers the question.
- **Hybrid still matters.** With vector candidates instead of hybrid ones, reranking cannot recover article lookups (33% vs 100%): the right article is often not among the 20 candidates. A reranker can only reorder what retrieval found.
- **Unanswerable questions can now be detected.** Their top rerank score is 0.001–0.038, against an average of 0.67 for answerable questions. Without reranking the two ranges overlap (top cosine 0.41–0.51 vs at least 0.48). Chat answers "not found" without calling the LLM when no passage scores at least `RERANK_MIN_SCORE` (default 0.05).
  - On these sets, 0.05 rejects all 5 unanswerable questions, but also 3 of the 80 answerable ones (all everyday wording, answer at rank 2–3, score 0.008–0.023; the next lowest is 0.154).
  - The threshold was chosen on the same 5 questions it is measured on. Treat it as a starting point until the larger question set (week 9) has more unanswerable questions.
- **Number of candidates.** The hard set was measured with 10, 20 and 40 candidates: hit@5 = 78.3%, 95.7% and 95.7%, at about 1.1, 1.6 and 2.0 s per question. `legal-v1` gives the same result for all three. The default is 20 (`RERANK_CANDIDATES`).
- **Cost:** about 1 s more per question (0.4 s → 1.4–1.8 s in the eval, including embedding), and about 0.5 GB of VRAM.
- **Labelling error found by the reranker.** One "unanswerable" question ("how many days of annual leave?") is in fact answered by the sample employee handbook in another dataset, which the evaluation also searches. The reranker gave it 0.90. It was replaced with a question that no document answers. This affects only the unanswerable-question statistics.

**Query rewriting (experiment, off by default).** Everyday wording such as "sang tên" (transfer the title) does not appear in the law, which says "đăng ký biến động" (register a change). The idea: before searching, `qwen2.5:7b` rewrites the question in the documents' own vocabulary. Results from the rewritten question are added to the original ones, and the rerank score is the higher of the two. Measured on `legal-v1-hard` against reranking alone:

| | Rerank only | + rewrite, first prompt | + rewrite, second prompt |
|---|---|---|---|
| hit@5 | **95.7%** | 91.3% | 78.3% |
| article number, hit@5 | **100%** | 83.3% | **100%** |
| everyday wording, hit@5 | **91.7%** | **91.7%** | 58.3% |
| unanswerable above the 0.05 threshold | **0 / 5** | 2 / 5 | 1 / 5 |
| lowest top score of an answerable question | 0.008 | 0.027 | **0.452** |
| seconds per question | **1.6** | 6.3 | 4.5 |

- **First prompt:** written for legal text. The model invented content: it guessed what "Điều 13" says (wrongly), and added "because I was cheated" to a question about cancelling a door-to-door purchase.
- **Second prompt:** domain-neutral. It names the documents being searched so that the model infers the field, forbids guessing what the documents say, and skips questions that cite an article number. Article lookups recovered, but the rewritten questions pulled in passages that look very relevant without answering. Their average top rerank score rose to 0.93, which pushed correct answers out of the top 5.
- **Kept, off by default** (`QUERY_REWRITE=false`; `rewrite` in the search API). Its one benefit is real: answerable questions get much higher top scores. With the first prompt, two questions that the threshold blocked ("sang tên", a boundary dispute) rose to 0.57 and 0.64. With the second, no answerable question falls under the threshold at all. That does not outweigh the ranking loss and the extra time with a 7B model. Worth re-testing with a stronger model, or using the rewrite only for the "not found" decision.
- The prompt examples are deliberately from fields with no documents in the evaluation set (medicine, laptops, labour law), so the model is not shown any test answer.

**With structure-aware chunking (week 5):**

| Configuration | legal-v1 hit@1 | hit@5 | MRR | hard hit@1 | hit@5 | MRR | hard: article hit@5 | hard: everyday hit@5 |
|---|---|---|---|---|---|---|---|---|
| Vector only (bge-m3) | **84.2%** | 98.2% | **0.904** | 30.4% | 60.9% | 0.433 | 16.7% | **66.7%** |
| Keyword only (BM25) | 61.4% | 84.2% | 0.699 | 43.5% | 65.2% | 0.523 | **100%** | 33.3% |
| **Hybrid + article match**, default | 73.7% | **100%** | 0.837 | **60.9%** | **73.9%** | **0.667** | **100%** | 50.0% |

**Before, with fixed-size chunks (week 4):**

| Configuration | legal-v1 hit@1 | hit@5 | MRR | hard hit@1 | hit@5 | MRR | hard: article hit@5 | hard: everyday hit@5 |
|---|---|---|---|---|---|---|---|---|
| Vector only (bge-m3) | 64.9% | **98.2%** | 0.787 | 26.1% | 56.5% | 0.393 | 16.7% | **58.3%** |
| Keyword only (BM25, pyvi words) | 59.6% | 82.5% | 0.694 | **39.1%** | 56.5% | **0.457** | **66.7%** | 33.3% |
| **Hybrid (RRF, k = 20)** | **71.9%** | 96.5% | **0.818** | 30.4% | 56.5% | 0.406 | 50.0% | 41.7% |

**Candidate recall (hit@20).** The reranker re-scores 20 candidates, so this is the ceiling it can reach. These hit@20 runs ask for 20 results, so each list fetches 80 candidates before fusion, while reranking with top 5 fetches 20 per list. The fused order differs a little, which is why week 6 reaches 95.7% hit@5 on the hard set, above the 91.3% shown here.

| hit@20 | Vector, week 4 | Hybrid, week 4 | Vector, week 5 | Hybrid, week 5 |
|---|---|---|---|---|
| legal-v1 | 100% | 100% | 100% | 100% |
| legal-v1-hard, all answerable | 69.6% | 82.6% | 82.6% | **91.3%** |
| └ article number | 33.3% | 66.7% | 33.3% | **100%** |
| └ everyday wording | 75.0% | 83.3% | **100%** | 83.3% |

**Question by question, week 5 vs week 4 (same search mode):**
- Hybrid on `legal-v1-hard`: 8 questions moved up, 1 moved down; 4 entered the top 5 and none left (sign test p ≈ 0.04).
- Hybrid on `legal-v1`: 14 up, 8 down (p ≈ 0.29, not significant).
- Vector on `legal-v1`: 17 up, 4 down (p ≈ 0.007). The heading added to each chunk tells the embedding which law and article a passage belongs to.

**Question by question, hybrid vs vector (top 5, week 4):**
- On `legal-v1`, 7 questions moved up and 7 moved down. 6 reached first place and 2 lost it.
- On `legal-v1-hard`, 4 moved up and 4 moved down. 2 reached first place and 1 lost it.

How the hybrid configuration was chosen:
- **Tokenizer.** Single syllables, pyvi words, or both were compared. pyvi words won on both sets.
- **Fusion weights.** Down-weighting BM25 hurt.
- **Question stop words.** Words like "gì" (what) are dropped from the query. They are rare in legal text, so BM25 would otherwise give them a large weight.
- **No tuning on the hard set.** Parameters were picked on `legal-v1` only. `legal-v1-hard` was kept out of the tuning so that it gives an unbiased check.

What the numbers show (week 4, fixed-size chunks):
- **Top-5 gains are small and not yet significant.** Hybrid reshuffles rankings more than it improves them across the board.
  - On `legal-v1`, the +7.0 point gain in hit@1 is a net of 4 questions (sign test p ≈ 0.29), on the set the parameters were tuned on.
  - On the untuned hard set the net gain is 1 question.
- **The clear gain is candidate recall.** On the hard set, hit@20 rises from 69.6% to 82.6%, and article lookups double. That is why hybrid stays the default: it feeds a reranker better candidates.
- **Each method fails on different questions.** Vector search does not match article numbers ("Điều 177"). BM25 misses everyday wording, and questions whose key words appear in hundreds of passages ("cổ đông", shareholder). Fusion keeps most of each method's wins, but when one list ranks junk highly it can push a correct answer out of the top 5. This happened to 2 questions in `legal-v1` and to several everyday-wording questions. Reranking (next step) targets this.
- **Article lookups were imperfect.** The phrase "Điều 120" also appears wherever other articles cite Article 120. Week 5 fixed this (see below).
- **Unanswerable questions cannot be filtered by similarity.** They still get top scores of 0.43–0.60, while answerable questions get 0.55–0.77, so no single `min_score` threshold separates them.
- **The look-alike group is too easy.** It does not yet test what it was meant to.

What the numbers show (week 5, structure-aware chunks):
- **Article lookups are solved on this set.** Chunks now carry the article number, and a query containing "Điều N" adds a ranking of that article's chunks to the fusion. All 6 article questions are in the top 5 and 5 are first, including "Điều 177", which exists in two different laws.
- **The hard set gains clearly.** Hybrid hit@1 doubles from 30.4% to 60.9%, with 8 questions improving and 1 getting worse.
- **On `legal-v1`, vector now beats hybrid at hit@1** (84.2% vs 73.7%). BM25 still pulls a few correctly-ranked answers down. Hybrid stays the default because it wins on the hard set and has the best hit@20 (91.3%), which is what a reranker needs.
- **Everyday wording was still the weak spot** (50% hit@5 with hybrid), and unanswerable questions could not be filtered. Week 6 reranking addresses both (see above).
- **Only 6 article questions.** Read the 100% with that in mind.

**Caveats.**
- The questions were written by the person building the system, after reading the passages. They lean towards facts that are easy to find, so `legal-v1` in particular is optimistic.
- With 23–57 questions, a 95% confidence interval spans about ±12 percentage points. Several differences above amount to one or two questions.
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
