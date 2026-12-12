import type { ChatResponse, Chunk, DocumentItem, KnowledgeBase, SearchHit, SearchMode } from "./types";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, init);
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = typeof data?.detail === "string" ? data.detail : `Lỗi máy chủ (${res.status})`;
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

const postJson = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  listKnowledgeBases: () => request<KnowledgeBase[]>("/knowledge-bases"),
  getKnowledgeBase: (id: string) => request<KnowledgeBase>(`/knowledge-bases/${id}`),
  createKnowledgeBase: (name: string) => request<KnowledgeBase>("/knowledge-bases", postJson({ name })),
  renameKnowledgeBase: (id: string, name: string) =>
    request<KnowledgeBase>(`/knowledge-bases/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }),
  deleteKnowledgeBase: (id: string) => request<void>(`/knowledge-bases/${id}`, { method: "DELETE" }),

  listDocuments: (kbId: string) => request<DocumentItem[]>(`/knowledge-bases/${kbId}/documents`),
  uploadDocuments: (kbId: string, files: File[]) => {
    const form = new FormData();
    for (const file of files) form.append("files", file);
    return request<DocumentItem[]>(`/knowledge-bases/${kbId}/documents`, { method: "POST", body: form });
  },
  /** force: xử lý lại cả khi có chunk đã sửa tay (không có force thì máy chủ trả 409). */
  reprocessDocument: (docId: string, force = false) =>
    request<DocumentItem>(`/documents/${docId}/reprocess${force ? "?force=true" : ""}`, { method: "POST" }),
  deleteDocument: (docId: string) => request<void>(`/documents/${docId}`, { method: "DELETE" }),
  documentFileUrl: (docId: string) => `/api/documents/${docId}/file`,
  listChunks: (docId: string) => request<Chunk[]>(`/documents/${docId}/chunks`),
  createChunk: (docId: string, content: string) =>
    request<Chunk>(`/documents/${docId}/chunks`, postJson({ content })),
  updateChunk: (chunkId: string, patch: { content?: string; enabled?: boolean }) =>
    request<Chunk>(`/chunks/${chunkId}`, { ...postJson(patch), method: "PATCH" }),
  deleteChunk: (chunkId: string) => request<void>(`/chunks/${chunkId}`, { method: "DELETE" }),

  search: (kbId: string, query: string, topK: number, minScore = 0, mode?: SearchMode, rerank?: boolean) =>
    request<SearchHit[]>(
      `/knowledge-bases/${kbId}/search`,
      postJson({ query, top_k: topK, min_score: minScore, mode, rerank }),
    ),
  /** kbIds = null: hỏi trên mọi bộ tài liệu. */
  chat: (kbIds: string[] | null, query: string, topK: number) =>
    request<ChatResponse>("/chat", postJson({ query, top_k: topK, kb_ids: kbIds })),
};
