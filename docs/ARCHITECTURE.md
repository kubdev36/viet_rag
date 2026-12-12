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
| `backend` | 8000 | API, tự chạy migration khi khởi động |
| `worker` | — | Xử lý tài liệu (parse, chunk, embedding), lấy việc từ hàng đợi trong PostgreSQL; chạy được nhiều bản |
| `db` | 5433 | PostgreSQL 17 + pgvector |
| `seaweedfs` | 8333 | Kho file tương thích S3, chứa file gốc của tài liệu |
| Ollama | 11434 | Chạy trực tiếp trên Windows để dùng GPU; backend gọi qua `host.docker.internal` |
| `reranker` | 8081 | llama.cpp server chạy `bge-reranker-v2-m3` (GGUF Q8_0) trên GPU, API `/v1/rerank` |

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

1. `POST /api/knowledge-bases/{id}/documents` lưu file với khoá `{kb_id}/{document_id}.{ext}` (vào S3 hoặc ổ đĩa), tạo bản ghi `queued` rồi trả về ngay (202). API không tự xử lý tài liệu.
2. Worker (`app/worker.py`) lấy việc bằng `services/queue.claim_next` rồi chạy `services/ingestion.process_document`: `parsing` → `embedding` (báo tiến độ `progress_done/progress_total` sau mỗi lô) → `done`.
3. Frontend tự làm mới danh sách mỗi 2 giây khi còn tài liệu đang xử lý.

### Chia chunk theo cấu trúc văn bản pháp luật

Tài liệu có từ 5 dòng "Điều N." trở lên được coi là văn bản pháp luật và chia bằng `rag/legal.py`; các tài liệu khác vẫn chia theo ký tự (`rag/chunking.py`).

- **Bỏ nhiễu trước khi chia:** chữ cỡ nhỏ hơn thân văn bản (chú thích, số trang), dòng "CÔNG BÁO", dòng chữ ký, số mũ chú thích. Khối chữ của PyMuPDF được tách khi cỡ chữ đổi, vì tiêu đề điều có thể dính chung khối với chú thích.
- **Nhận diện cấu trúc:** Chương / Mục / Điều / Khoản / Điểm. Số điều phải tăng dần, nên "Điều 5" được trích dẫn giữa câu không bị nhầm thành điều mới.
- **Ghép chunk:** không bao giờ để hai điều chung một chunk. Điều dài thì cắt theo khoản, rồi theo điểm, rồi theo câu.
- **Tiêu đề ngữ cảnh:** "Luật … › Chương … › Mục … › Điều …" được ghép vào trước nội dung khi tạo embedding và chỉ mục từ khóa, nhưng không lưu vào `content` (LLM và người dùng thấy văn bản gốc).
- **Metadata** (cột JSONB `meta`): luật, chương, mục, điều, tên điều, các khoản, vị trí hiển thị ("Điều 120, Khoản 1–3"). Chỉ mục `(kb_id, meta->>'article')`.

### Hàng đợi trong PostgreSQL

Bảng `documents` chính là hàng đợi: mỗi dòng `status = queued` và `run_after <= now()` là một việc.

```
queued ──claim (SKIP LOCKED)──► parsing ──► embedding ──► done
  ▲                                │            │
  │  lỗi tạm thời, còn lượt thử    └─────┬──────┘
  ├──────────────────────────────────────┤ lỗi đọc tệp, hoặc hết lượt thử ──► error
  │  worker tắt êm (SIGTERM): trả việc, không tính lượt
  └─ worker chết: hết hạn thuê (lease) → requeue_stale thu hồi
```

| Cơ chế | Cách làm |
|---|---|
| Không lấy trùng việc | `UPDATE … WHERE id = (SELECT … FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING id`: nhiều worker chạy song song không chờ nhau, không lấy trùng |
| Phát hiện worker chết | Luồng heartbeat riêng cập nhật `locked_at` mỗi `lease/4` giây; quá `WORKER_LEASE_SECONDS` (mặc định 60) không có heartbeat thì việc được thu hồi |
| Chặn worker "sống lại" | Mọi lần ghi của worker kèm `WHERE locked_by = :worker_id` (fencing). Việc đã giao cho worker khác thì worker cũ không ghi được gì, kết quả của nó bị bỏ |
| Thử lại | Lỗi ở bước embedding/lưu (Ollama tắt, mất kết nối) được hẹn thử lại sau 15 s, 30 s…; tối đa `WORKER_MAX_ATTEMPTS` (3) lần. Lỗi đọc tệp không thử lại |
| Tắt êm | Nhận SIGTERM thì làm xong lô embedding đang chạy, trả việc về hàng đợi và không tính lượt thử |
| Xoá khi đang xử lý | Worker phát hiện tài liệu không còn, bỏ việc mà không báo lỗi |

Các trường hợp trên đều có kiểm thử chạy trên PostgreSQL thật (`backend/tests/test_queue.py`), và đã được thử trực tiếp: `docker compose kill worker` giữa lúc đang embedding, bật lại thì tài liệu được thu hồi và xử lý xong.

## Sửa chunk bằng tay

`app/services/chunks.py`, API `PATCH /api/chunks/{id}`, `POST /api/documents/{id}/chunks`, `DELETE /api/chunks/{id}`.

- **Sửa nội dung:** tính embedding và chỉ mục từ khóa của riêng chunk đó (nội dung kèm tiêu đề ngữ cảnh, như lúc nạp). Embedding được tính **trước** khi ghi: Ollama lỗi thì trả 503 và chunk giữ nguyên, không bao giờ có nội dung mới đi với vector cũ. Nội dung không đổi thì không gọi model.
- **Bật/tắt:** chunk tắt bị loại khỏi cả ba nhánh tìm kiếm (vector, BM25, theo số điều) và khỏi thống kê BM25 (N, độ dài trung bình, df), như thể không tồn tại.
- **Thêm/xoá:** chunk thêm tay nằm cuối tài liệu, không có trang hay vị trí; `n_chunks` của tài liệu được cập nhật cùng transaction.
- **Đánh dấu:** `edited_at` ghi lần sửa tay. Chỉ sửa được khi tài liệu ở trạng thái `done` (409 nếu đang xử lý, vì chunk sắp bị thay toàn bộ).
- **Nạp lại:** chia chunk từ đầu nên mất mọi thay đổi tay. Nếu tài liệu có chunk đã sửa, tự thêm hoặc đã tắt, `POST /reprocess` trả 409; giao diện hỏi lại rồi gửi `?force=true`.

## Luồng hỏi đáp

1. Tìm kiếm lai (`app/services/retrieval.py`):
   - **Vector:** tạo embedding cho câu hỏi, lấy khoảng 20 chunk gần nhất theo cosine (chỉ mục HNSW).
   - **Từ khóa:** tách từ câu hỏi bằng pyvi và bỏ từ để hỏi ("gì", "bao nhiêu"…), rồi chấm BM25 trong một câu SQL. Chỉ mục GIN tìm ra các chunk chứa ít nhất một từ của câu hỏi. Số lần xuất hiện của mỗi từ lấy từ vị trí lưu trong `tsvector`. N, df và độ dài trung bình tính trên đúng các bộ tài liệu đang tìm.
   - **Theo số điều:** nếu câu hỏi có "Điều N", thêm danh sách thứ ba gồm các chunk có `meta.article = N`, xếp theo cosine. Nhờ vậy "Điều 177" tìm đúng điều 177 thay vì những đoạn chỉ nhắc tới nó.
   - **Gộp** các danh sách bằng Reciprocal Rank Fusion (k = 20).
   - **Rerank:** bỏ chunk trùng nội dung, lấy 20 ứng viên đầu, gửi cặp (câu hỏi, tiêu đề ngữ cảnh + nội dung) cho cross-encoder (`app/llm/rerank.py`), xếp lại theo điểm 0–1 (logit qua sigmoid) rồi cắt còn top-k. Dịch vụ rerank lỗi thì giữ thứ tự sau khi gộp và ghi cảnh báo, không làm hỏng câu trả lời.

   Điểm hiển thị luôn là độ tương đồng cosine, kể cả chunk chỉ đến từ nhánh từ khóa, nên ngưỡng `min_score` có cùng nghĩa ở mọi chế độ. Phạm vi tìm: một bộ tài liệu (`/knowledge-bases/{id}/chat`) hoặc nhiều/tất cả (`POST /api/chat` với `kb_ids`, bỏ trống = tất cả). Chunk trùng nội dung (cùng tệp tải vào nhiều bộ) chỉ giữ bản điểm cao nhất.
2. Nếu không đoạn nào có điểm rerank ≥ `RERANK_MIN_SCORE` (mặc định 0,05), trả lời "không tìm thấy" mà không gọi LLM.
3. Ghép các chunk thành ngữ cảnh đánh số `[1]…[k]` và gửi cho LLM, với prompt hệ thống bắt buộc trích dẫn.
4. Tách các số `[n]` trong câu trả lời để đánh dấu nguồn nào đã được trích dẫn.

## Quyết định kỹ thuật

| Quyết định | Lý do | Đánh đổi |
|---|---|---|
| PostgreSQL + pgvector thay vì vector DB riêng | Một hệ thống cho cả dữ liệu quan hệ, vector và (sau này) full-text | Ở quy mô hàng chục triệu vector, DB chuyên dụng sẽ nhanh hơn |
| Model embedding chạy CPU (`EMBED_ON_CPU`) | GPU 6 GB không chứa nổi cả hai model; độ trễ giảm từ ~32 giây xuống ~4 giây | Nạp tài liệu dài chậm hơn |
| `num_ctx` = 8192 đặt rõ | Ngữ cảnh mặc định của Ollama có thể ngắn, làm mất đoạn tài liệu mà không báo lỗi | Tốn thêm VRAM |
| Hàng đợi trong PostgreSQL (`SKIP LOCKED`) thay vì Celery + Redis | Không thêm dịch vụ; trạng thái việc và trạng thái tài liệu nằm cùng một transaction nên không bao giờ lệch nhau | Worker phải hỏi DB định kỳ (mỗi 1 giây); ở hàng nghìn việc mỗi giây thì broker chuyên dụng hợp hơn |
| Heartbeat ở luồng riêng thay vì báo sau mỗi lô | Một lô embedding chạy CPU có thể mất ~60 giây; tách heartbeat ra thì lease ngắn vẫn an toàn | Thêm một connection DB cho mỗi việc đang chạy |
| BM25 tự viết trong PostgreSQL thay vì Elasticsearch/OpenSearch hay extension | Không thêm dịch vụ; chỉ mục từ khóa nằm cùng transaction với chunk; `ts_rank` có sẵn không phải BM25 | Tính df trên tập ứng viên mỗi lần hỏi: ổn ở hàng chục nghìn chunk, lớn hơn thì cần bảng thống kê riêng |
| Tách từ bằng pyvi, lưu `tsvector` tự dựng (từ ghép nối bằng `_`) | Bộ phân tích của PostgreSQL không biết từ ghép tiếng Việt và sẽ cắt "doanh_nghiệp" ở dấu `_`. Khi đo, tách theo từ ghép tốt hơn theo âm tiết | Image backend nặng thêm ~300 MB (scikit-learn); đổi cách tách thì chạy `python -m app.reindex_keywords` |
| Viết lại câu hỏi bằng LLM: có code, **mặc định tắt** | Thử nghiệm để xử lý cách nói đời thường. Prompt dùng chung cho mọi lĩnh vực (lĩnh vực suy ra từ tên các tài liệu đang tìm), bỏ qua câu có "Điều N". Đo trên bộ khó: hit@5 95,7% → 78,3%, câu đời thường 91,7% → 58,3%, chậm gần 3 lần; qwen2.5 7B hay thêm ý không có trong câu hỏi | Tắt thì bỏ lỡ lợi ích duy nhất của nó: câu có đáp án không còn bị ngưỡng "không tìm thấy" chặn nhầm. Đáng thử lại với model mạnh hơn |
| Rerank bằng cross-encoder sau tìm kiếm lai | Embedding đo "cùng chủ đề", cross-encoder đọc cả câu hỏi lẫn đoạn văn nên đo "có trả lời không". Bộ khó: hit@1 60,9% → 78,3%, câu đời thường hit@5 50% → 91,7%; điểm rerank tách được câu không có đáp án | Thêm ~1 s mỗi câu hỏi và một dịch vụ; chỉ xếp lại được những gì tìm kiếm đã lấy ra |
| llama.cpp server (GGUF) cho reranker, chạy GPU | Ollama chưa có API rerank. Bản Q8_0 chỉ ~0,5 GB VRAM, chạy cạnh qwen2.5:7b trên GPU 6 GB. API `/v1/rerank` cùng dạng với Jina/Cohere | Trên CPU của máy thử: ~35 s cho 20 đoạn, không dùng được; cần GPU NVIDIA mà Docker truy cập được |
| Nạp lại tài liệu ghi đè chỉnh sửa tay (có xác nhận) thay vì giữ lại | Sau khi chia lại, chunk cũ không còn tương ứng một–một với chunk mới, nên không có cách giữ chỉnh sửa đáng tin cậy. Máy chủ chặn (409) để giao diện nào cũng phải hỏi người dùng | Muốn giữ chỉnh sửa thì không được nạp lại; về sau có thể lưu chỉnh sửa thành "chunk Hỏi–Đáp" tách khỏi tài liệu gốc |
| Ngưỡng "không tìm thấy" theo điểm rerank thay vì cosine | Câu không có đáp án vẫn có cosine 0,41–0,51, trùng với câu có đáp án; điểm rerank của chúng ≤ 0,04 | Ngưỡng 0,05 chọn trên 5 câu; chặn nhầm 3/80 câu có đáp án diễn đạt đời thường |
| RRF thay vì cộng điểm có trọng số | Điểm cosine và BM25 khác thang đo; RRF chỉ dùng thứ hạng nên không cần chuẩn hoá | Bỏ qua khoảng cách điểm: hạng 1 suýt soát và hạng 1 vượt trội được tính như nhau |
| Chia chunk theo ký tự (tài liệu thường) | Đơn giản, không phụ thuộc tokenizer | Không khớp chính xác với giới hạn token của model |
| Chia văn bản pháp luật theo Điều/Khoản, tiêu đề ngữ cảnh chỉ dùng để embed | Mỗi chunk nằm trọn trong một điều nên trích dẫn được "Điều X, Khoản Y"; tiêu đề giúp embedding biết đoạn thuộc luật nào, điều nào. Đo trên bộ khó: hit@1 30,4% → 60,9% | Nhận diện dựa trên quy tắc và cỡ chữ của PDF; văn bản trình bày lạ có thể cần thêm quy tắc. Đổi cách chia phải nạp lại tài liệu |
| Thêm danh sách "theo số điều" vào RRF thay vì lọc cứng | Câu hỏi có "Điều N" vẫn có thể cần đoạn khác; lọc cứng sẽ mất chúng. Khi cùng số điều có ở nhiều luật, cosine với câu hỏi chọn luật đúng | Chỉ nhận dạng "Điều N" viết bằng số |
| Lưu file qua giao diện `Storage`, mặc định trong Docker là S3 (SeaweedFS) | Cùng mã chạy được trên ổ đĩa, kho tự host hay cloud; chọn bằng `STORAGE_BACKEND` | Thêm một dịch vụ chạy nền (~vài trăm MB RAM) |
| SeaweedFS thay vì MinIO | MinIO không còn phát hành image Docker miễn phí; SeaweedFS ổn định, giấy phép Apache 2.0 | Giao diện quản trị đơn giản hơn MinIO |
| boto3 tắt checksum tự động (`when_required`) | Các bản boto3 mới gắn checksum vào mọi request, nhiều kho tương thích S3 chưa hỗ trợ | — |
| nginx tra lại địa chỉ backend qua DNS của Docker (`resolver 127.0.0.11`) | Nếu không, sau khi tạo lại container backend, nginx vẫn gửi tới IP cũ và trả 502 | — |
| Số chiều vector cố định trong migration | Chỉ mục HNSW cần số chiều cố định | Đổi model embedding khác số chiều thì phải viết migration mới và nạp lại dữ liệu |
