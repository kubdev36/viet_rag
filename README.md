# VietRAG

Hệ thống RAG (Retrieval-Augmented Generation) chạy hoàn toàn trên máy, tối ưu cho tài liệu tiếng Việt: tải tài liệu lên, đặt câu hỏi, nhận câu trả lời kèm trích dẫn tới đúng đoạn nguồn.

Thiết kế lấy cảm hứng từ [RAGFlow](https://github.com/infiniflow/ragflow); toàn bộ mã nguồn được viết mới.

> Trạng thái: **giai đoạn 1**. Lộ trình: [docs/ROADMAP.md](docs/ROADMAP.md) · Kiến trúc: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Tech stack

| Phần | Công nghệ |
|---|---|
| Backend | Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 · uv · ruff · pytest |
| Dữ liệu | PostgreSQL 17 + pgvector (chỉ mục HNSW, cosine) |
| Lưu file | Kho tương thích S3 (SeaweedFS trong Docker; chạy được với MinIO, AWS S3, R2) · boto3 · hoặc ổ đĩa |
| AI (local) | Ollama · `bge-m3` (embedding 1024 chiều) · `qwen2.5:7b` (trả lời) |
| Frontend | React 19 · TypeScript · Vite · TanStack Query · React Router · Tailwind CSS |
| Hạ tầng | Docker Compose (db, backend, frontend/nginx) · GitHub Actions |

## Chạy bằng Docker

**Cần có:** Docker Desktop, [Ollama](https://ollama.com), GPU khoảng 6 GB VRAM (chạy CPU được nhưng chậm).

```bash
ollama pull bge-m3
ollama pull qwen2.5:7b

docker compose up -d --build
```

| Địa chỉ | |
|---|---|
| http://localhost:3000 | Giao diện |
| http://localhost:8000/docs | Tài liệu API (Swagger) |

Đổi model bằng biến môi trường, ví dụ `LLM_MODEL=gemma3:4b docker compose up -d`.

File gốc được lưu trong SeaweedFS (bucket `vietrag`, cổng S3 `8333`). Muốn lưu thẳng ra ổ đĩa (`./data/uploads`) thì chạy `STORAGE_BACKEND=local docker compose up -d`. Dữ liệu cũ không tự chuyển sang khi đổi chế độ.

## Phát triển

Chạy database và backend bằng Docker, frontend bằng Vite để có hot reload:

```bash
docker compose up -d db backend
cd frontend
npm install
npm run dev          # http://localhost:5173, tự chuyển /api sang backend
```

Kiểm tra mã (giống CI):

```bash
# Backend
docker compose run --rm --no-deps -v ./backend:/app backend sh -c "ruff check . && ruff format --check . && pytest -q"

# Frontend
cd frontend && npm run lint && npm run build
```

Tạo migration khi đổi model dữ liệu:

```bash
docker compose run --rm -v ./backend:/app backend alembic revision --autogenerate -m "mo ta thay doi"
```

## Đánh giá chất lượng tìm kiếm

```bash
cp eval/questions.example.jsonl eval/questions.jsonl   # rồi viết câu hỏi thật
docker compose exec backend python /eval/run_eval.py --kb <kb_id> --label vector-only
```

In ra `hit@k` và `MRR`, đồng thời lưu kết quả vào `eval/results/` để so sánh giữa các cấu hình.

## Cấu trúc thư mục

```
backend/
  app/
    api/          route HTTP + dependency (deps.py)
    core/         cấu hình, logging
    db/           engine, session
    models/       model ORM (SQLAlchemy)
    schemas/      hợp đồng vào/ra của API (Pydantic)
    services/     nghiệp vụ: nạp tài liệu, tìm kiếm, hỏi đáp
    rag/          xử lý thuần: đọc tài liệu, chia chunk, prompt
    llm/          giao diện LLM + bản cài đặt Ollama
    storage/      giao diện lưu file + bản cài đặt ổ đĩa và S3
  alembic/        migration cơ sở dữ liệu
  tests/
frontend/
  src/
    api/          client HTTP, kiểu dữ liệu, hook TanStack Query
    components/   thành phần dùng chung, bố cục
    features/     documents · chat · search
    pages/        trang theo route
deploy/           cấu hình dịch vụ đi kèm (SeaweedFS)
eval/             bộ đánh giá
docs/             lộ trình, kiến trúc
```
