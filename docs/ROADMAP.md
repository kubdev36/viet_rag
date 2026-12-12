# Lộ trình RAG Studio

Làm bán thời gian, khoảng 22 tuần. Mỗi tuần kết thúc bằng một thứ **chạy được**. Từ tuần 3 trở đi, mọi thay đổi về tìm kiếm đều được **đo bằng bộ đánh giá** trước và sau.

Thứ tự đã thống nhất: phần cốt lõi → bộ đánh giá → Agentic RAG → PDF phức tạp → đăng nhập/API → knowledge graph. Bộ đánh giá được đưa lên sớm (tuần 3) để có số liệu gốc trước khi cải thiện tìm kiếm.

## Giai đoạn 1 — Lõi RAG (tuần 1–9) · Mốc CV #1

| Tuần | Việc | Xong khi |
|---|---|---|
| 1 | Chạy khung có sẵn, cài Ollama, thử với 3–5 tài liệu thật. Đọc hiểu luồng `main → ingest → retrieval → chat` | Hỏi được và nhận câu trả lời có trích dẫn |
| 2 | ✅ **Xong 12/12/2026.** Hàng đợi xử lý trong PostgreSQL (`SELECT … FOR UPDATE SKIP LOCKED`) thay cho BackgroundTasks; xoá/nạp lại tài liệu; hiển thị tiến độ | Tắt server giữa chừng, bật lại thì tài liệu vẫn được xử lý tiếp. ✅ Đã thử: kill worker giữa chừng, bật lại thì xử lý tiếp; 12 kiểm thử hàng đợi trên PostgreSQL thật |
| 3 | **Bộ đánh giá v1:** 50 câu hỏi từ tài liệu thật, đo số liệu gốc với tìm kiếm chỉ dùng vector | Có số hit@5 và MRR gốc |
| 4 | **BM25 + tách từ tiếng Việt** (underthesea hoặc pyvi), kết hợp với vector bằng Reciprocal Rank Fusion | hit@5 tăng so với số gốc |
| 5 | **Rerank** bằng `bge-reranker-v2-m3`; thử nghiệm các giá trị top-k | Bảng so sánh: vector / lai / lai + rerank |
| 6 | Chunk theo cấu trúc: **Hỏi–Đáp** và **văn bản pháp luật** (Chương/Mục/Điều/Khoản, lưu vào metadata) | Trích dẫn hiển thị "Điều 25, Khoản 2" |
| 7 | Xem/sửa chunk (sửa xong thì tạo lại embedding); trang kiểm thử tìm kiếm | Sửa được chunk sai qua giao diện |
| 8 | ~~Frontend React + TypeScript~~ (đã làm sớm, 12/12/2026). Còn lại: hiển thị câu trả lời theo luồng (streaming), giữ lịch sử chat khi chuyển tab | Câu trả lời hiện dần từng chữ |
| 9 | **Bộ đánh giá v2:** 100 câu; đo độ trung thực câu trả lời (dùng LLM chấm điểm); so sánh Ollama với Claude; CI trên GitHub Actions | README có bảng số liệu → **đưa vào CV** |

## Giai đoạn 2 — Mở rộng (tuần 10–22) · Mốc CV #2

| Tuần | Việc |
|---|---|
| 10–12 | **Agentic RAG bằng code:** LLM tự quyết định tìm thêm, đọc các chunk lân cận, chia nhỏ câu hỏi; giới hạn số vòng lặp; đo trên câu hỏi nhiều bước |
| 13–15 | **PDF phức tạp:** Docling cho bố cục và bảng, PaddleOCR cho bản scan, chuyển bảng thành Markdown; đo chất lượng trước và sau |
| 16–17 | **Đăng nhập** (JWT), dữ liệu riêng theo người dùng, API key, hoàn thiện tài liệu API |
| 18–20 | **Knowledge graph đơn giản:** trích xuất thực thể–quan hệ, lưu trong PostgreSQL, hiển thị đồ thị, dùng đồ thị để mở rộng kết quả tìm kiếm |
| 21–22 | Thư mục theo dõi + nạp từ URL/sitemap; video demo, README hoàn chỉnh, bài blog kỹ thuật |

## Không làm (đã thống nhất)

Canvas agent kéo-thả · knowledge compilation · bot đa kênh · nhiều loại kho tìm kiếm · bản desktop · hạ tầng phân tán (NATS, Kvrocks, MinIO).

## Ghi chép số liệu cho CV

| Ngày | Cấu hình | hit@5 | MRR | Ghi chú |
|---|---|---|---|---|
| | vector-only (số gốc) | | | |
