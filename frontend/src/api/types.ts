// Khớp với schema Pydantic ở backend/app/schemas.

export type DocumentStatus = "queued" | "parsing" | "embedding" | "done" | "error";

export interface KnowledgeBase {
  id: string;
  name: string;
  created_at: string;
  n_documents: number;
}

export interface DocumentItem {
  id: string;
  kb_id: string;
  filename: string;
  status: DocumentStatus;
  error: string | null;
  n_chunks: number;
  created_at: string;
  /** Số lần worker đã nhận xử lý tài liệu này. */
  attempts: number;
  progress_done: number;
  progress_total: number;
}

export interface Chunk {
  id: string;
  ord: number;
  page: number | null;
  content: string;
  /** Vị trí trong văn bản pháp luật, vd. "Điều 120, Khoản 1–3"; null với tài liệu thường. */
  location?: string | null;
  /** Đường dẫn cấu trúc: luật › chương › mục › điều. */
  heading?: string | null;
  /** Chunk bị tắt không xuất hiện trong tìm kiếm và hỏi đáp. */
  enabled: boolean;
  /** Thời điểm người dùng sửa hoặc tự thêm chunk; null nếu do hệ thống tạo. */
  edited_at: string | null;
}

export interface SearchHit {
  chunk_id: string;
  document_id: string;
  kb_id: string;
  kb_name: string;
  filename: string;
  page: number | null;
  content: string;
  /** Vị trí trong văn bản pháp luật, vd. "Điều 120, Khoản 1–3"; null với tài liệu thường. */
  location?: string | null;
  /** Đường dẫn cấu trúc: luật › chương › mục › điều. */
  heading?: string | null;
  /** Độ tương đồng cosine (0–1), có ở mọi chế độ tìm. */
  score: number;
  /** Điểm BM25; null khi đoạn không chứa từ khóa nào của câu hỏi. */
  keyword_score: number | null;
  /** Điểm cross-encoder (0–1); null khi không rerank. Có thì kết quả xếp theo điểm này. */
  rerank_score?: number | null;
}

export type SearchMode = "hybrid" | "vector" | "keyword";

export interface ChatSource extends SearchHit {
  n: number;
  cited: boolean;
}

export interface ChatResponse {
  answer: string;
  sources: ChatSource[];
}
