import { ArrowUp, Info, TextSearch } from "lucide-react";
import { type FormEvent, useState } from "react";

import { useSearch } from "../api/queries";
import { Button } from "../components/ui/Button";
import { Textarea } from "../components/ui/Input";
import { EmptyState, ErrorText, FileIcon, Spinner } from "../components/ui/misc";
import { Slider } from "../components/ui/Slider";
import { useKbId } from "../hooks/useKbId";
import { errorMessage } from "../lib/utils";
import { Highlight } from "./Highlight";

export function TestingPage() {
  const kbId = useKbId();
  const search = useSearch(kbId);
  const [minScore, setMinScore] = useState(0.2);
  const [topK, setTopK] = useState(8);
  const [query, setQuery] = useState("");
  const [askedQuery, setAskedQuery] = useState("");

  const submit = (e?: FormEvent) => {
    e?.preventDefault();
    const q = query.trim();
    if (!q || search.isPending) return;
    setAskedQuery(q);
    search.mutate({ query: q, topK, minScore });
  };

  return (
    <div className="flex h-full">
      <form onSubmit={submit} className="flex w-96 shrink-0 flex-col gap-6 px-5 pb-5">
        <div>
          <h1 className="text-2xl font-semibold">Kiểm thử truy xuất</h1>
          <p className="mt-1 text-fg-muted">Xem các chunk nào được lấy ra cho một câu hỏi.</p>
        </div>

        <div className="space-y-5 rounded-xl border border-line bg-card p-4">
          <p className="font-medium">Cấu hình</p>
          <Slider
            label="Ngưỡng tương đồng"
            value={minScore}
            onChange={setMinScore}
            min={0}
            max={1}
            step={0.01}
            format={(v) => v.toFixed(2)}
            hint="Bỏ các chunk có độ tương đồng cosine thấp hơn ngưỡng."
          />
          <Slider label="Top-K" value={topK} onChange={setTopK} min={1} max={20} step={1} />
          <p className="flex gap-2 text-xs text-fg-subtle">
            <Info className="mt-0.5 size-3.5 shrink-0" />
            Hiện chỉ dùng tìm kiếm vector. Tìm kiếm lai (BM25) và rerank sẽ có ở tuần 4–5.
          </p>
        </div>

        <div className="mt-auto space-y-2">
          <span className="font-medium">Câu hỏi thử</span>
          <div className="relative">
            <Textarea
              rows={5}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  submit();
                }
              }}
              placeholder="Nhập câu hỏi…"
              className="resize-none pr-12"
            />
            <Button
              type="submit"
              variant="primary"
              size="icon"
              className="absolute right-2 bottom-3 rounded-full"
              disabled={!query.trim() || search.isPending}
              aria-label="Kiểm thử"
            >
              {search.isPending ? <Spinner className="text-canvas" /> : <ArrowUp className="size-4" />}
            </Button>
          </div>
        </div>
      </form>

      <div className="min-w-0 flex-1 overflow-auto rounded-tl-xl border-t border-l border-line px-6 py-5">
        <div className="mb-4 flex items-baseline gap-2">
          <h2 className="font-semibold">Kết quả</h2>
          {search.data && <span className="text-fg-subtle">· Tổng: {search.data.length}</span>}
        </div>

        {search.error && <ErrorText>{errorMessage(search.error)}</ErrorText>}
        {!search.data && !search.isPending && !search.error && (
          <EmptyState icon={TextSearch} title="Chưa có kết quả" description="Nhập câu hỏi bên trái để kiểm thử." />
        )}
        {search.data?.length === 0 && (
          <EmptyState
            icon={TextSearch}
            title="Không có chunk nào vượt ngưỡng"
            description="Thử hạ ngưỡng tương đồng hoặc đổi câu hỏi."
          />
        )}

        <div className="space-y-3">
          {search.data?.map((hit) => (
            <article key={hit.chunk_id} className="rounded-xl border border-line bg-card p-4">
              <p className="mb-2 text-xs text-fg-subtle italic">
                Độ tương đồng vector{" "}
                <span className="font-medium text-accent not-italic tabular-nums">
                  {(hit.score * 100).toFixed(2)}%
                </span>
              </p>
              <p className="leading-relaxed whitespace-pre-wrap text-fg-muted">
                <Highlight text={hit.content} query={askedQuery} />
              </p>
              <div className="mt-3 flex items-center justify-end gap-1.5 text-xs text-fg-subtle">
                <FileIcon filename={hit.filename} className="size-3.5" />
                <span className="truncate">{hit.filename}</span>
                {hit.page != null && <span>· trang {hit.page}</span>}
              </div>
            </article>
          ))}
        </div>
      </div>
    </div>
  );
}
