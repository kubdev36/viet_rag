# Kiến trúc RAG Studio

## Tổng quan

```
┌──────────────┐  /api   ┌─────────────────────────── backend (FastAPI) ───────────────────────────┐
│   frontend   │ ──────► │ api/routes ──► services ──► rag (parse, chunk, prompt)                   │
│ React + nginx│         │                   │   └────► llm (giao diện) ──► Ollama (máy chủ)        │
└──────────────┘         │                   └────────► models (SQLAlchemy) ──► PostgreSQL+pgvector │
                         └──────────────────────────────────────────────────────────────────────────┘
```

| Dịch vụ | Cổng | Vai trò |
|---|---|---|
| `frontend` | 3000 | nginx phục vụ bản build React và chuyển `/api/*` sang backend |
| `backend` | 8000 | API, xử lý tài liệu chạy nền, tự chạy migration khi khởi động |
| `db` | 5433 | PostgreSQL 17 + pgvector |
| `seaweedfs` | 8333 | Kho file tương thích S3, chứa file gốc của tài liệu |
| Ollama | 11434 | Chạy trực tiếp trên Windows để dùng GPU; backend gọi qua `host.docker.internal` |

## Các lớp trong backend

Phụ thuộc chỉ đi một chiều: `api → services → rag / llm / models`.

| Lớp | Được làm | Không được làm |
|---|---|---|
| `api/` | Nhận request, kiểm tra đầu vào, gọi service, trả schema | Chứa logic nghiệp vụ |
| `schemas/` | Định nghĩa dữ liệu vào/ra của API | Phụ thuộc vào cách lưu trữ |
| `services/` | Điều phối nghiệp vụ, quản lý transaction | Biết về HTTP |
| `rag/` | Xử lý thuần (đầu vào → đầu ra), không đụng DB hay mạng | — dễ test nhất, nên test kỹ nhất |
| `llm/` | Gọi model qua giao diện `LLMProvider` | Để phần khác phụ thuộc vào Ollama |
| `storage/` | Lưu/đọc/xoá file gốc qua giao diện `Storage` | Để phần khác biết file nằm ở ổ đĩa hay S3 |
| `models/` | Bảng dữ liệu (ORM) | Chứa logic nghiệp vụ |

## Luồng nạp tài liệu

1. `POST /api/knowledge-bases/{id}/documents` lưu file với khoá `{kb_id}/{document_id}.{ext}` (vào S3 hoặc ổ đĩa), tạo bản ghi `queued` rồi trả về ngay (202).
2. Tác vụ nền chạy `services/ingestion.process_document`: `parsing` → `embedding` → `done` (hoặc `error`, kèm thông báo lỗi).
3. Frontend tự làm mới danh sách mỗi 2 giây khi còn tài liệu đang xử lý.

## Luồng hỏi đáp

1. Tạo vector cho câu hỏi, rồi tìm top-k chunk gần nhất theo cosine (chỉ mục HNSW).
2. Ghép các chunk thành ngữ cảnh đánh số `[1]…[k]` và gửi cho LLM, với prompt hệ thống bắt buộc trích dẫn.
3. Tách các số `[n]` trong câu trả lời để đánh dấu nguồn nào đã được trích dẫn.

## Quyết định kỹ thuật

| Quyết định | Lý do | Đánh đổi |
|---|---|---|
| PostgreSQL + pgvector thay vì vector DB riêng | Một hệ thống cho cả dữ liệu quan hệ, vector và (sau này) full-text | Ở quy mô hàng chục triệu vector, DB chuyên dụng sẽ nhanh hơn |
| Model embedding chạy CPU (`EMBED_ON_CPU`) | GPU 6 GB không chứa nổi cả hai model; độ trễ giảm từ ~32 giây xuống ~4 giây | Nạp tài liệu dài chậm hơn |
| `num_ctx` = 8192 đặt rõ | Ngữ cảnh mặc định của Ollama có thể ngắn, làm mất đoạn tài liệu mà không báo lỗi | Tốn thêm VRAM |
| BackgroundTasks cho xử lý nền | Đơn giản, đủ cho giai đoạn 1 | Mất việc nếu server tắt giữa chừng → tuần 2 thay bằng hàng đợi trong PostgreSQL |
| Chia chunk theo ký tự | Đơn giản, không phụ thuộc tokenizer | Không khớp chính xác với giới hạn token của model |
| Lưu file qua giao diện `Storage`, mặc định trong Docker là S3 (SeaweedFS) | Cùng mã chạy được trên ổ đĩa, kho tự host hay cloud; chọn bằng `STORAGE_BACKEND` | Thêm một dịch vụ chạy nền (~vài trăm MB RAM) |
| SeaweedFS thay vì MinIO | MinIO không còn phát hành image Docker miễn phí; SeaweedFS ổn định, giấy phép Apache 2.0 | Giao diện quản trị đơn giản hơn MinIO |
| boto3 tắt checksum tự động (`when_required`) | Các bản boto3 mới gắn checksum vào mọi request, nhiều kho tương thích S3 chưa hỗ trợ | — |
| nginx tra lại địa chỉ backend qua DNS của Docker (`resolver 127.0.0.11`) | Nếu không, sau khi tạo lại container backend, nginx vẫn gửi tới IP cũ và trả 502 | — |
| Số chiều vector cố định trong migration | Chỉ mục HNSW cần số chiều cố định | Đổi model embedding khác số chiều thì phải viết migration mới và nạp lại dữ liệu |
