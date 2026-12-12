import { Fragment } from "react";

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Tô sáng các từ (≥ 2 ký tự) của câu truy vấn trong văn bản, không phân biệt hoa thường. */
export function Highlight({ text, query }: { text: string; query: string }) {
  const terms = Array.from(
    new Set(
      query
        .toLowerCase()
        .split(/[\s\p{P}]+/u)
        .filter((t) => t.length >= 2),
    ),
  );
  if (terms.length === 0) return <>{text}</>;

  const re = new RegExp(`(${terms.map(escapeRegExp).join("|")})`, "giu");
  return (
    <>
      {text.split(re).map((part, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="rounded-sm bg-transparent font-medium text-accent">
            {part}
          </mark>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </>
  );
}
