import { type FormEvent, useState } from "react";

import { useChat } from "../../api/queries";
import type { ChatResponse } from "../../api/types";
import { Button, Card, ErrorText, inputClass } from "../../components/ui";
import { useKbId } from "../../hooks/useKbId";
import { CitedAnswer } from "./CitedAnswer";

interface Turn {
  question: string;
  response?: ChatResponse;
  error?: unknown;
}

export function ChatTab() {
  const kbId = useKbId();
  const chat = useChat(kbId);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [topK, setTopK] = useState(5);

  const ask = (e?: FormEvent) => {
    e?.preventDefault();
    const q = question.trim();
    if (!q || chat.isPending) return;
    setQuestion("");
    setTurns((prev) => [...prev, { question: q }]);
    const update = (patch: Partial<Turn>) =>
      setTurns((prev) => prev.map((t, i) => (i === prev.length - 1 ? { ...t, ...patch } : t)));
    chat.mutate(
      { query: q, topK },
      { onSuccess: (response) => update({ response }), onError: (error) => update({ error }) },
    );
  };

  return (
    <div className="space-y-4">
      {turns.length === 0 && (
        <p className="text-sm text-slate-500">Đặt câu hỏi về các tài liệu trong bộ này. Câu trả lời kèm trích dẫn [n].</p>
      )}

      {turns.map((turn, i) => (
        <div key={i} className="space-y-2">
          <div className="ml-auto w-fit max-w-[80%] rounded-lg bg-blue-600 px-4 py-2 text-white">{turn.question}</div>
          <Card>
            {turn.response ? (
              <CitedAnswer response={turn.response} />
            ) : turn.error ? (
              <ErrorText error={turn.error} />
            ) : (
              <p className="text-sm text-slate-500">Đang suy nghĩ…</p>
            )}
          </Card>
        </div>
      ))}

      <form onSubmit={ask} className="sticky bottom-0 bg-slate-50 pt-2">
        <textarea
          className={`${inputClass} min-h-20 w-full`}
          placeholder="Nhập câu hỏi… (Ctrl+Enter để gửi)"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && e.ctrlKey && ask()}
        />
        <div className="mt-2 flex items-center gap-3">
          <Button type="submit" variant="primary" disabled={chat.isPending || !question.trim()}>
            Hỏi
          </Button>
          <label className="text-sm text-slate-600">
            Số đoạn tìm:{" "}
            <input
              type="number"
              min={1}
              max={20}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value) || 5)}
              className={`${inputClass} w-16`}
            />
          </label>
        </div>
      </form>
    </div>
  );
}
