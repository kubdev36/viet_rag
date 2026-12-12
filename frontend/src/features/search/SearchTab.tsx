import { type FormEvent, useState } from "react";

import { useSearch } from "../../api/queries";
import { Button, Card, ErrorText, inputClass } from "../../components/ui";
import { useKbId } from "../../hooks/useKbId";

/** Xem hệ thống tìm ra đoạn nào cho một câu hỏi, không gọi LLM. Dùng để tinh chỉnh tìm kiếm. */
export function SearchTab() {
  const kbId = useKbId();
  const search = useSearch(kbId);
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(10);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (query.trim()) search.mutate({ query: query.trim(), topK });
  };

  return (
    <div className="space-y-4">
      <form onSubmit={onSubmit} className="flex gap-2">
        <input
          className={`${inputClass} flex-1`}
          placeholder="Nhập câu hỏi để xem các đoạn được tìm thấy"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <input
          type="number"
          min={1}
          max={20}
          value={topK}
          onChange={(e) => setTopK(Number(e.target.value) || 10)}
          className={`${inputClass} w-16`}
          title="Số kết quả"
        />
        <Button type="submit" variant="primary" disabled={search.isPending || !query.trim()}>
          Tìm
        </Button>
      </form>
      <ErrorText error={search.error} />

      {search.data?.length === 0 && <p className="text-sm text-slate-500">Không có kết quả.</p>}
      {search.data?.map((hit, i) => (
        <Card key={hit.chunk_id} className="p-4">
          <div className="mb-2 flex items-center justify-between text-sm">
            <span>
              <span className="font-semibold">#{i + 1}</span> {hit.filename}
              {hit.page != null && `, trang ${hit.page}`}
            </span>
            <span className="font-mono text-slate-500">{hit.score.toFixed(4)}</span>
          </div>
          <div className="mb-2 h-1.5 rounded bg-slate-100">
            <div className="h-1.5 rounded bg-blue-500" style={{ width: `${Math.max(0, hit.score) * 100}%` }} />
          </div>
          <p className="whitespace-pre-wrap text-sm text-slate-700">{hit.content}</p>
        </Card>
      ))}
    </div>
  );
}
