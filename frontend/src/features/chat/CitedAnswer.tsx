import { useState } from "react";

import type { ChatResponse } from "../../api/types";

/** Hiện câu trả lời, biến [n] thành nút bấm làm nổi bật nguồn tương ứng. */
export function CitedAnswer({ response }: { response: ChatResponse }) {
  const [active, setActive] = useState<number | null>(null);
  const parts = response.answer.split(/(\[\d+\])/g);

  return (
    <div>
      <p className="whitespace-pre-wrap leading-relaxed">
        {parts.map((part, i) => {
          const match = /^\[(\d+)\]$/.exec(part);
          if (!match) return <span key={i}>{part}</span>;
          const n = Number(match[1]);
          return (
            <button
              key={i}
              type="button"
              onClick={() => setActive(active === n ? null : n)}
              className="mx-0.5 align-super text-xs font-semibold text-blue-600 hover:underline"
            >
              [{n}]
            </button>
          );
        })}
      </p>

      {response.sources.length > 0 && (
        <div className="mt-4 space-y-2 border-t border-slate-200 pt-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Nguồn</p>
          {response.sources.map((s) => (
            <details
              key={s.n}
              open={active === s.n}
              className={`rounded-md border p-2 text-sm ${
                active === s.n ? "border-blue-400 bg-blue-50" : s.cited ? "border-slate-300" : "border-slate-200 opacity-70"
              }`}
            >
              <summary className="cursor-pointer">
                <span className="font-semibold">[{s.n}]</span> {s.filename}
                {s.page != null && `, trang ${s.page}`}
                <span className="text-slate-500">
                  {" "}
                  · độ tương đồng {s.score.toFixed(3)}
                  {s.cited && " · được trích dẫn"}
                </span>
              </summary>
              <p className="mt-2 whitespace-pre-wrap text-slate-700">{s.content}</p>
            </details>
          ))}
        </div>
      )}
    </div>
  );
}
