import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "./client";
import type { DocumentStatus, SearchMode } from "./types";

export const queryKeys = {
  knowledgeBases: ["knowledge-bases"] as const,
  knowledgeBase: (id: string) => ["knowledge-bases", id] as const,
  documents: (kbId: string) => ["knowledge-bases", kbId, "documents"] as const,
  chunks: (docId: string) => ["documents", docId, "chunks"] as const,
};

const PROCESSING: DocumentStatus[] = ["queued", "parsing", "embedding"];

export function useKnowledgeBases() {
  return useQuery({ queryKey: queryKeys.knowledgeBases, queryFn: api.listKnowledgeBases });
}

export function useKnowledgeBase(id: string) {
  return useQuery({ queryKey: queryKeys.knowledgeBase(id), queryFn: () => api.getKnowledgeBase(id) });
}

export function useCreateKnowledgeBase() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.createKnowledgeBase,
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.knowledgeBases }),
  });
}

export function useRenameKnowledgeBase() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { id: string; name: string }) => api.renameKnowledgeBase(v.id, v.name),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.knowledgeBases }),
  });
}

export function useDeleteKnowledgeBase() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.deleteKnowledgeBase,
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.knowledgeBases }),
  });
}

export function useDocuments(kbId: string) {
  return useQuery({
    queryKey: queryKeys.documents(kbId),
    queryFn: () => api.listDocuments(kbId),
    // Tự làm mới khi còn tài liệu đang xử lý.
    refetchInterval: (query) =>
      query.state.data?.some((d) => PROCESSING.includes(d.status)) ? 2000 : false,
  });
}

/** Làm mới danh sách bộ tài liệu và mọi thứ bên dưới (số tài liệu, danh sách tài liệu). */
function useInvalidateKnowledgeBases() {
  const qc = useQueryClient();
  // queryKeys.knowledgeBases là tiền tố của documents(kbId), nên làm mới cả hai.
  return () => qc.invalidateQueries({ queryKey: queryKeys.knowledgeBases });
}

export function useUploadDocuments(kbId: string) {
  const invalidate = useInvalidateKnowledgeBases();
  return useMutation({ mutationFn: (files: File[]) => api.uploadDocuments(kbId, files), onSuccess: invalidate });
}

export function useReprocessDocument() {
  const invalidate = useInvalidateKnowledgeBases();
  return useMutation({
    mutationFn: (v: { id: string; force?: boolean }) => api.reprocessDocument(v.id, v.force),
    onSuccess: invalidate,
  });
}

export function useDeleteDocument() {
  const invalidate = useInvalidateKnowledgeBases();
  return useMutation({ mutationFn: api.deleteDocument, onSuccess: invalidate });
}

export function useChunks(docId: string) {
  return useQuery({ queryKey: queryKeys.chunks(docId), queryFn: () => api.listChunks(docId) });
}

/** Làm mới danh sách chunk và số chunk của tài liệu sau khi sửa. */
function useInvalidateChunks(docId: string) {
  const qc = useQueryClient();
  return () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: queryKeys.chunks(docId) }),
      qc.invalidateQueries({ queryKey: queryKeys.knowledgeBases }),
    ]);
}

export function useUpdateChunk(docId: string) {
  const invalidate = useInvalidateChunks(docId);
  return useMutation({
    mutationFn: (v: { id: string; content?: string; enabled?: boolean }) =>
      api.updateChunk(v.id, { content: v.content, enabled: v.enabled }),
    onSuccess: invalidate,
  });
}

export function useCreateChunk(docId: string) {
  const invalidate = useInvalidateChunks(docId);
  return useMutation({ mutationFn: (content: string) => api.createChunk(docId, content), onSuccess: invalidate });
}

export function useDeleteChunk(docId: string) {
  const invalidate = useInvalidateChunks(docId);
  return useMutation({ mutationFn: api.deleteChunk, onSuccess: invalidate });
}

export function useSearch(kbId: string) {
  return useMutation({
    mutationFn: (v: { query: string; topK: number; minScore: number; mode: SearchMode; rerank: boolean }) =>
      api.search(kbId, v.query, v.topK, v.minScore, v.mode, v.rerank),
  });
}

/** kbId = null: hỏi trên mọi bộ tài liệu. */
export function useChat(kbId: string | null) {
  return useMutation({
    mutationFn: (v: { query: string; topK: number }) => api.chat(kbId ? [kbId] : null, v.query, v.topK),
  });
}
