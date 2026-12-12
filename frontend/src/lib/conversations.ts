import { useCallback, useEffect, useState } from "react";

import type { ChatResponse } from "../api/types";

export interface Turn {
  id: string;
  question: string;
  response?: ChatResponse;
  error?: string;
}

export interface Conversation {
  id: string;
  title: string;
  createdAt: string;
  turns: Turn[];
}

/** Khoá lưu lịch sử của chế độ hỏi trên mọi bộ tài liệu. */
export const ALL_DATASETS = "all";

const storageKey = (kbId: string) => `rag-studio-conversations:${kbId}`;

function load(kbId: string): Conversation[] {
  try {
    const raw = localStorage.getItem(storageKey(kbId));
    const list = raw ? (JSON.parse(raw) as Conversation[]) : [];
    // Câu hỏi đang chờ khi tải lại trang sẽ không bao giờ có trả lời.
    return list.map((c) => ({
      ...c,
      turns: c.turns.map((t) => (t.response || t.error ? t : { ...t, error: "Bị gián đoạn khi tải lại trang." })),
    }));
  } catch {
    return [];
  }
}

/** Lịch sử hội thoại của một bộ tài liệu, lưu ở localStorage của trình duyệt. */
export function useConversations(kbId: string) {
  const [items, setItems] = useState<Conversation[]>(() => load(kbId));

  useEffect(() => {
    localStorage.setItem(storageKey(kbId), JSON.stringify(items));
  }, [kbId, items]);

  const create = useCallback((title: string): Conversation => {
    const conv: Conversation = {
      id: crypto.randomUUID(),
      title: title.slice(0, 80),
      createdAt: new Date().toISOString(),
      turns: [],
    };
    setItems((list) => [conv, ...list]);
    return conv;
  }, []);

  const remove = useCallback((id: string) => setItems((list) => list.filter((c) => c.id !== id)), []);

  const updateTurns = useCallback((convId: string, fn: (turns: Turn[]) => Turn[]) => {
    setItems((list) => list.map((c) => (c.id === convId ? { ...c, turns: fn(c.turns) } : c)));
  }, []);

  return { items, create, remove, updateTurns };
}

export interface ConversationRef extends Conversation {
  kbId: string;
}

/** Các cuộc hội thoại gần đây của mọi bộ tài liệu (mới nhất trước), cho trang chủ. */
export function recentConversations(limit: number): ConversationRef[] {
  const prefix = storageKey("");
  const all: ConversationRef[] = [];
  for (let i = 0; i < localStorage.length; i++) {
    const key = localStorage.key(i);
    if (!key?.startsWith(prefix)) continue;
    const kbId = key.slice(prefix.length);
    for (const c of load(kbId)) all.push({ ...c, kbId });
  }
  return all.sort((a, b) => b.createdAt.localeCompare(a.createdAt)).slice(0, limit);
}
