import { ArrowLeft, Download, FileQuestion, Layers } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { api } from "../api/client";
import { useChunks, useDocuments } from "../api/queries";
import { Button } from "../components/ui/Button";
import { SearchInput } from "../components/ui/Input";
import { EmptyState, ErrorText, FileIcon, Spinner } from "../components/ui/misc";
import { useKbId } from "../hooks/useKbId";
import { errorMessage, fileExt } from "../lib/utils";
import { Highlight } from "./Highlight";

const PREVIEWABLE = new Set(["pdf", "txt", "md"]);

export function ChunkPage() {
  const kbId = useKbId();
  const { docId = "" } = useParams();
  const { data: docs } = useDocuments(kbId);
  const { data: chunks, isLoading, error } = useChunks(docId);
  const [filter, setFilter] = useState("");

  const doc = docs?.find((d) => d.id === docId);
  const filename = doc?.filename ?? "";
  const fileUrl = api.documentFileUrl(docId);
  const q = filter.trim().toLowerCase();
  const shown = (chunks ?? []).filter((c) => !q || c.content.toLowerCase().includes(q));

  return (
    <div className="flex h-full flex-col">
      <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line px-6">
        <Link to={`/datasets/${kbId}`} className="text-fg-subtle hover:text-fg" aria-label="Quay lại">
          <ArrowLeft className="size-4" />
        </Link>
        {filename && <FileIcon filename={filename} />}
        <h1 className="truncate font-semibold">{filename || "…"}</h1>
      </header>

      <div className="flex min-h-0 flex-1">
        <div className="flex w-[45%] shrink-0 flex-col border-r border-line bg-card">
          {!doc ? (
            <Spinner className="m-auto size-6" />
          ) : PREVIEWABLE.has(fileExt(filename)) ? (
            <iframe title={filename} src={fileUrl} className="h-full w-full bg-white" />
          ) : (
            <EmptyState
              icon={FileQuestion}
              title="Không xem trước được định dạng này"
              description="Tải tệp xuống để xem nội dung gốc."
              action={
                <a href={fileUrl} target="_blank" rel="noreferrer">
                  <Button>
                    <Download className="size-4" />
                    Tải xuống
                  </Button>
                </a>
              }
            />
          )}
        </div>

        <div className="flex min-w-0 flex-1 flex-col">
          <div className="flex shrink-0 items-center justify-between gap-3 px-6 py-3">
            <span className="flex items-center gap-1.5 font-medium">
              <Layers className="size-4 text-fg-subtle" />
              {chunks ? `${shown.length}${q ? ` / ${chunks.length}` : ""} chunk` : "Chunk"}
            </span>
            <SearchInput value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Lọc chunk" />
          </div>

          <div className="min-h-0 flex-1 space-y-3 overflow-auto px-6 pb-6">
            {isLoading && <Spinner className="mx-auto mt-12 size-6" />}
            {error && <ErrorText>{errorMessage(error)}</ErrorText>}
            {chunks && shown.length === 0 && (
              <EmptyState
                icon={Layers}
                title={q ? "Không có chunk khớp" : "Chưa có chunk"}
                description={q ? undefined : "Tài liệu chưa xử lý xong hoặc không có nội dung văn bản."}
              />
            )}
            {shown.map((c) => (
              <article key={c.id} className="relative rounded-lg border border-line bg-card px-4 pt-7 pb-3">
                <span className="absolute top-0 left-0 rounded-tl-lg rounded-br-lg bg-card-hover px-2 py-0.5 text-[11px] text-fg-subtle tabular-nums">
                  #{c.ord + 1}
                  {c.page != null && ` · trang ${c.page}`}
                  {c.location && ` · ${c.location}`}
                  {` · ${c.content.length} ký tự`}
                </span>
                {c.heading && <p className="mb-1.5 text-xs font-medium text-fg">{c.heading}</p>}
                <p className="leading-relaxed whitespace-pre-wrap text-fg-muted">
                  <Highlight text={c.content} query={filter} />
                </p>
              </article>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
