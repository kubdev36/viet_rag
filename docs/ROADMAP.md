# Lộ trình RAG Studio

Làm bán thời gian, khoảng 22 tuần. Mỗi tuần kết thúc bằng một thứ **chạy được**. Từ tuần 3 trở đi, mọi thay đổi về tìm kiếm đều được **đo bằng bộ đánh giá** trước và sau.

Thứ tự đã thống nhất: phần cốt lõi → bộ đánh giá → Agentic RAG → PDF phức tạp → đăng nhập/API → knowledge graph. Bộ đánh giá được đưa lên sớm (tuần 3) để có số liệu gốc trước khi cải thiện tìm kiếm.

## Giai đoạn 1 — Lõi RAG (tuần 1–9) · Mốc CV #1

| Tuần | Việc | Xong khi |
|---|---|---|
| 1 | Chạy khung có sẵn, cài Ollama, thử với 3–5 tài liệu thật. Đọc hiểu luồng `main → ingest → retrieval → chat` | Hỏi được và nhận câu trả lời có trích dẫn |
| 2 | ✅ **Xong 12/12/2026.** Hàng đợi xử lý trong PostgreSQL (`SELECT … FOR UPDATE SKIP LOCKED`) thay cho BackgroundTasks; xoá/nạp lại tài liệu; hiển thị tiến độ | Tắt server giữa chừng, bật lại thì tài liệu vẫn được xử lý tiếp. ✅ Đã thử: kill worker giữa chừng, bật lại thì xử lý tiếp; 12 kiểm thử hàng đợi trên PostgreSQL thật |
| 3 | ✅ **Xong 12/12/2026.** **Bộ đánh giá v1:** 57 câu cơ bản (`eval/legal-v1.jsonl`) và 28 câu khó (`eval/legal-v1-hard.jsonl`: diễn đạt đời thường, hỏi theo số điều, dữ kiện dễ nhầm, câu không có đáp án) trên 3 văn bản luật; đo số liệu gốc với tìm kiếm chỉ dùng vector | Có số hit@5 và MRR gốc. ✅ Xem bảng cuối trang |
| 4 | ✅ **Xong 12/12/2026.** **BM25 + tách từ tiếng Việt** (pyvi), tính BM25 ngay trong PostgreSQL, gộp với vector bằng RRF; chọn chế độ tìm trên trang kiểm thử | hit@5 tăng so với số gốc. ⚠️ hit@5 không tăng (bộ cơ bản −1 câu); hit@1 tăng nhưng chưa có ý nghĩa thống kê (lợi ròng 4 câu và 1 câu). Lợi ích rõ: hit@20 bộ khó 69,6% → 82,6%, làm nền cho rerank |
| 5 | ✅ **Xong 12/12/2026.** Chunk theo cấu trúc **văn bản pháp luật** (Chương/Mục/Điều/Khoản/Điểm, lưu vào metadata JSONB), bỏ chú thích/số trang/dòng Công báo, tiêu đề ngữ cảnh khi embed, ưu tiên đúng điều khi câu hỏi có "Điều N". Hỏi–Đáp để sau | Trích dẫn hiển thị "Điều 25, Khoản 2". ✅ Bộ khó: hit@1 30,4% → 60,9%, hit@5 56,5% → 73,9% (8 câu lên hạng, 1 câu xuống, p ≈ 0,04) |
| 6 | ✅ **Xong 12/12/2026.** **Rerank** 20 ứng viên từ tìm kiếm lai bằng `bge-reranker-v2-m3` (GGUF, llama.cpp server trên GPU); thử 10/20/40 ứng viên; ngưỡng "không tìm thấy" theo điểm rerank (0,05) | Bảng so sánh: vector / lai / lai + chunk theo Điều / + rerank; ngưỡng "không tìm thấy" theo điểm rerank. ✅ Bộ khó: hit@1 60,9% → 78,3%, hit@5 73,9% → 95,7%; bộ cơ bản hit@1 73,7% → 93,0% (13 câu lên hạng, 1 xuống, p ≈ 0,002). Câu không có đáp án: điểm rerank ≤ 0,04 |
| 7 | ✅ **Xong 12/12/2026.** Sửa, thêm, xoá, bật/tắt chunk trên trang chunk; chỉ nhúng lại chunk đã sửa (~1 s); nạp lại tài liệu có chỉnh sửa tay phải xác nhận (409 + `force`). Trang kiểm thử tìm kiếm đã làm sớm cùng frontend | Sửa được chunk sai qua giao diện. ✅ Thử thật: câu "bố mẹ cho đất, bao lâu phải sang tên?" bị ngưỡng rerank chặn (điểm cao nhất 0,012); thêm một chunk Hỏi–Đáp dẫn Điều 133 thì được 0,995 và trả lời có trích dẫn. 16 kiểm thử mới |
| 8 | ~~Frontend React + TypeScript~~ (đã làm sớm, 12/12/2026). Còn lại: hiển thị câu trả lời theo luồng (streaming), giữ lịch sử chat khi chuyển tab | Câu trả lời hiện dần từng chữ |
| 9 | **Bộ đánh giá v2:** 100 câu; đo độ trung thực câu trả lời (dùng LLM chấm điểm); so sánh Ollama với Claude; CI trên GitHub Actions | README có bảng số liệu → **đưa vào CV** |

## Giai đoạn 2 — Mở rộng (tuần 10–22) · Mốc CV #2

| Tuần  | Việc |
|---|---|
| 10–12 | **Agentic RAG bằng code:** LLM tự quyết định tìm thêm, đọc các chunk lân cận, chia nhỏ câu hỏi; giới hạn số vòng lặp; đo trên câu hỏi nhiều bước. Bài học từ thử nghiệm viết lại câu hỏi: qwen2.5 7B hay thêm ý không có trong câu hỏi, nên mọi bước do LLM quyết định phải được đo so với cách làm không có nó, và cần so sánh với model mạnh hơn |
| 13–15 | **PDF phức tạp:** Docling cho bố cục và bảng, PaddleOCR cho bản scan, chuyển bảng thành Markdown; đo chất lượng trước và sau |
| 16–17 | **Đăng nhập** (JWT), dữ liệu riêng theo người dùng, API key, hoàn thiện tài liệu API |
| 18–20 | **Knowledge graph đơn giản:** trích xuất thực thể–quan hệ, lưu trong PostgreSQL, hiển thị đồ thị, dùng đồ thị để mở rộng kết quả tìm kiếm |
| 21–22 | Thư mục theo dõi + nạp từ URL/sitemap; video demo, README hoàn chỉnh, bài blog kỹ thuật |

## Không làm (đã thống nhất)

Canvas agent kéo-thả · knowledge compilation · bot đa kênh · nhiều loại kho tìm kiếm · bản desktop · hạ tầng phân tán (NATS, Kvrocks, MinIO).

## Ghi chép số liệu cho CV

| Ngày | Cấu hình | hit@5 | MRR | Ghi chú |
|---|---|---|---|---|
| 12/12/2026 | vector-only (số gốc), bge-m3 · `legal-v1` (57 câu) | 98,2% | 0,787 | hit@1 = 64,9%. Bộ câu dễ, gần chạm trần |
| 12/12/2026 | vector-only (số gốc), bge-m3 · `legal-v1-hard` (23 câu có đáp án) | 56,5% | 0,393 | hit@1 = 26,1%. Hỏi theo số điều: hit@5 = 16,7%; diễn đạt đời thường: 58,3%. 5 câu không có đáp án vẫn có điểm 0,43–0,60, trùng khoảng với câu có đáp án (0,55–0,77) |
| 12/12/2026 | keyword (BM25, pyvi) · `legal-v1` | 82,5% | 0,694 | hit@1 = 59,6% |
| 12/12/2026 | keyword (BM25, pyvi) · `legal-v1-hard` | 56,5% | 0,457 | hit@1 = 39,1%. Hỏi theo số điều: hit@5 = 66,7%; câu đời thường: 33,3% |
| 12/12/2026 | **hybrid (RRF k = 20)** · `legal-v1` | 96,5% | **0,818** | hit@1 = **71,9%** (+7,0). Tham số chọn trên bộ này |
| 12/12/2026 | **hybrid (RRF k = 20)** · `legal-v1-hard` | 56,5% | 0,406 | hit@1 = 30,4% (+4,3). Hỏi theo số điều: 16,7% → 50%; câu đời thường: 58,3% → 41,7% |
| 12/12/2026 | vector → hybrid · hit@20 bộ khó | 69,6% → 82,6% | | Đo ở top 20 (số ứng viên cho rerank): hỏi theo số điều 33,3% → 66,7%; câu đời thường 75,0% → 83,3% |
| 12/12/2026 | **Tuần 5:** chunk theo Điều · vector · `legal-v1` | 98,2% | 0,904 | hit@1 = 84,2% (+19,3; 17 câu lên hạng, 4 câu xuống) |
| 12/12/2026 | **Tuần 5:** chunk theo Điều · vector · `legal-v1-hard` | 60,9% | 0,433 | hit@1 = 30,4%. Hỏi theo số điều: 16,7% |
| 12/12/2026 | **Tuần 5:** chunk theo Điều · keyword · `legal-v1` / `legal-v1-hard` | 84,2% / 65,2% | 0,699 / 0,523 | hit@1 = 61,4% / 43,5% |
| 12/12/2026 | **Tuần 5:** chunk theo Điều · **hybrid** · `legal-v1` | **100%** | 0,837 | hit@1 = 73,7%. Thấp hơn vector ở hit@1: BM25 vẫn kéo tụt vài câu |
| 12/12/2026 | **Tuần 5:** chunk theo Điều · **hybrid** · `legal-v1-hard` | 73,9% | 0,667 | hit@1 = 60,9%. Hỏi theo số điều: 100% (hit@1 83%); câu đời thường: 50,0%. hit@20 = 91,3% |
| 12/12/2026 | **Tuần 6:** hybrid + **rerank** (20 ứng viên) · `legal-v1` | **100%** | **0,954** | hit@1 = **93,0%** (+19,3; 13 câu lên hạng, 1 xuống, p ≈ 0,002) |
| 12/12/2026 | **Tuần 6:** hybrid + **rerank** (20 ứng viên) · `legal-v1-hard` | **95,7%** | **0,849** | hit@1 = **78,3%**. Hỏi theo số điều: 100%; câu đời thường: 50% → 91,7%. Câu không có đáp án: điểm rerank cao nhất ≤ 0,038 (cosine 0,41–0,51) |
| 12/12/2026 | **Tuần 6:** vector + rerank · `legal-v1` / `legal-v1-hard` | 100% / 78,3% | 0,954 / 0,670 | Hỏi theo số điều chỉ 33%: rerank không cứu được nếu ứng viên không có đúng điều |
| 12/12/2026 | **Tuần 6:** số ứng viên rerank 10 / 20 / 40 · `legal-v1-hard` | 78,3% / 95,7% / 95,7% | 0,728 / 0,849 / 0,838 | ~1,1 / 1,6 / 2,0 s mỗi câu → chọn 20 |
| 12/12/2026 | **Thử nghiệm:** hybrid + rerank + viết lại câu hỏi (qwen2.5 7B) · `legal-v1-hard`, prompt 1 / prompt 2 | 91,3% / 78,3% | 0,806 / 0,761 | ❌ Kém hơn chỉ rerank (95,7%). Câu đời thường 91,7% / 58,3%; 4,5–6,3 s mỗi câu. Lợi ích duy nhất: câu có đáp án không bị ngưỡng chặn nhầm (điểm thấp nhất 0,008 → 0,45). Để mặc định tắt |


