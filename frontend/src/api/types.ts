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
}

export interface SearchHit {
  chunk_id: string;
  document_id: string;
  kb_id: string;
  kb_name: string;
  filename: string;
  page: number | null;
  content: string;
  score: number;
}

export interface ChatSource extends SearchHit {
  n: number;
  cited: boolean;
}

export interface ChatResponse {
  answer: string;
  sources: ChatSource[];
}
