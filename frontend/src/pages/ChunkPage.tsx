import { ArrowLeft, Download, Eye, EyeOff, FileQuestion, Layers, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { api } from "../api/client";
import { useChunks, useCreateChunk, useDeleteChunk, useDocuments, useUpdateChunk } from "../api/queries";
import type { Chunk } from "../api/types";
import { Button } from "../components/ui/Button";
import { ConfirmDialog } from "../components/ui/Dialog";
import { SearchInput, Textarea } from "../components/ui/Input";
import { EmptyState, ErrorText, FileIcon, Spinner } from "../components/ui/misc";
import { useKbId } from "../hooks/useKbId";
import { cn, errorMessage, fileExt } from "../lib/utils";
import { Highlight } from "./Highlight";

const PREVIEWABLE = new Set(["pdf", "txt", "md"]);
const MAX_CHARS = 8000;

/** Ô soạn nội dung chunk, dùng khi sửa và khi thêm mới. */
function ChunkEditor({
  initial,
  pending,
  error,
  onSave,
  onCancel,
}: {
  initial: string;
  pending: boolean;
  error: unknown;
  onSave: (content: string) => void;
  onCancel: () => void;
}) {
  const [text, setText] = useState(initial);
  const trimmed = text.trim();
  const invalid = !trimmed || trimmed.length > MAX_CHARS || trimmed === initial.trim();
  return (
    <div className="space-y-2">
      <Textarea
        autoFocus
        rows={Math.min(16, Math.max(5, text.split("\n").length + 1))}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Escape") onCancel();
          if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && !invalid) onSave(trimmed);
        }}
        className="leading-relaxed"
      />
      {error != null && <ErrorText>{errorMessage(error)}</ErrorText>}
      <div className="flex items-center justify-between gap-2">
        <span
          className={cn(
            "text-xs tabular-nums",
            trimmed.length > MAX_CHARS ? "text-danger" : "text-fg-subtle",
          )}
        >
          {trimmed.length} / {MAX_CHARS} ký tự · Ctrl+Enter để lưu
        </span>
        <div className="flex gap-2">
          <Button size="sm" variant="ghost" onClick={onCancel} disabled={pending}>
            Huỷ
          </Button>
          <Button size="sm" variant="primary" onClick={() => onSave(trimmed)} disabled={invalid || pending}>
            {pending && <Spinner className="text-canvas" />}
            Lưu và nhúng lại
          </Button>
        </div>
      </div>
    </div>
  );
}

function ChunkCard({
  chunk,
  docId,
  filter,
  editable,
  onDelete,
}: {
  chunk: Chunk;
  docId: string;
  filter: string;
  editable: boolean;
  onDelete: (chunk: Chunk) => void;
}) {
  const update = useUpdateChunk(docId);
  const [editing, setEditing] = useState(false);
  const lockedHint = editable ? undefined : "Tài liệu đang xử lý, chưa sửa được";

  return (
    <article
      className={cn(
        "group relative rounded-lg border bg-card px-4 pt-7 pb-3",
        editing ? "border-accent" : "border-line",
        !chunk.enabled && !editing && "opacity-55",
      )}
    >
      <span className="absolute top-0 left-0 rounded-tl-lg rounded-br-lg bg-card-hover px-2 py-0.5 text-[11px] text-fg-subtle tabular-nums">
        #{chunk.ord + 1}
        {chunk.page != null && ` · trang ${chunk.page}`}
        {chunk.location && ` · ${chunk.location}`}
        {` · ${chunk.content.length} ký tự`}
        {chunk.edited_at && <span className="text-accent"> · đã sửa</span>}
        {!chunk.enabled && <span className="text-fg"> · đã tắt</span>}
      </span>

      {!editing && (
        <div className="absolute top-1 right-1 flex gap-0.5 opacity-0 transition-opacity group-focus-within:opacity-100 group-hover:opacity-100">
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Sửa chunk"
            title={lockedHint ?? "Sửa nội dung"}
            disabled={!editable}
            onClick={() => setEditing(true)}
          >
            <Pencil className="size-3.5" />
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={chunk.enabled ? "Tắt chunk" : "Bật chunk"}
            title={lockedHint ?? (chunk.enabled ? "Tắt: không dùng trong tìm kiếm và hỏi đáp" : "Bật lại")}
            disabled={!editable || update.isPending}
            onClick={() => update.mutate({ id: chunk.id, enabled: !chunk.enabled })}
          >
            {chunk.enabled ? <EyeOff className="size-3.5" /> : <Eye className="size-3.5" />}
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Xoá chunk"
            title={lockedHint ?? "Xoá"}
            className="hover:text-danger"
            disabled={!editable}
            onClick={() => onDelete(chunk)}
          >
            <Trash2 className="size-3.5" />
          </Button>
        </div>
      )}

      {chunk.heading && <p className="mb-1.5 text-xs font-medium text-fg">{chunk.heading}</p>}
      {editing ? (
        <ChunkEditor
          initial={chunk.content}
          pending={update.isPending}
          error={update.error}
          onCancel={() => {
            update.reset();
            setEditing(false);
          }}
          onSave={(content) =>
            update.mutate({ id: chunk.id, content }, { onSuccess: () => setEditing(false) })
          }
        />
      ) : (
        <p className="leading-relaxed whitespace-pre-wrap text-fg-muted">
          <Highlight text={chunk.content} query={filter} />
        </p>
      )}
      {!editing && update.error && (
        <div className="mt-2">
          <ErrorText>{errorMessage(update.error)}</ErrorText>
        </div>
      )}
    </article>
  );
}

export function ChunkPage() {
  const kbId = useKbId();
  const { docId = "" } = useParams();
  const { data: docs } = useDocuments(kbId);
  const { data: chunks, isLoading, error } = useChunks(docId);
  const create = useCreateChunk(docId);
  const remove = useDeleteChunk(docId);
  const [filter, setFilter] = useState("");
  const [adding, setAdding] = useState(false);
  const [toDelete, setToDelete] = useState<Chunk | null>(null);

  const doc = docs?.find((d) => d.id === docId);
  const editable = doc?.status === "done";
  const filename = doc?.filename ?? "";
  const fileUrl = api.documentFileUrl(docId);
  const q = filter.trim().toLowerCase();
  const shown = (chunks ?? []).filter((c) => !q || c.content.toLowerCase().includes(q));
  const nDisabled = (chunks ?? []).filter((c) => !c.enabled).length;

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
              {nDisabled > 0 && <span className="font-normal text-fg-subtle">· {nDisabled} đã tắt</span>}
            </span>
            <div className="flex items-center gap-2">
              <SearchInput
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                placeholder="Lọc chunk"
              />
              <Button
                size="md"
                onClick={() => setAdding(true)}
                disabled={!editable || adding}
                title={editable ? "Thêm một đoạn vào cuối tài liệu" : "Tài liệu đang xử lý, chưa sửa được"}
              >
                <Plus className="size-4" />
                Thêm chunk
              </Button>
            </div>
          </div>

          <div className="min-h-0 flex-1 space-y-3 overflow-auto px-6 pb-6">
            {adding && (
              <article className="rounded-lg border border-accent bg-card p-4">
                <p className="mb-2 text-xs font-medium text-fg">Chunk mới · thêm vào cuối tài liệu</p>
                <ChunkEditor
                  initial=""
                  pending={create.isPending}
                  error={create.error}
                  onCancel={() => {
                    create.reset();
                    setAdding(false);
                  }}
                  onSave={(content) => create.mutate(content, { onSuccess: () => setAdding(false) })}
                />
              </article>
            )}
            {isLoading && <Spinner className="mx-auto mt-12 size-6" />}
            {error && <ErrorText>{errorMessage(error)}</ErrorText>}
            {chunks && shown.length === 0 && !adding && (
              <EmptyState
                icon={Layers}
                title={q ? "Không có chunk khớp" : "Chưa có chunk"}
                description={q ? undefined : "Tài liệu chưa xử lý xong hoặc không có nội dung văn bản."}
              />
            )}
            {shown.map((c) => (
              <ChunkCard
                key={c.id}
                chunk={c}
                docId={docId}
                filter={filter}
                editable={editable}
                onDelete={setToDelete}
              />
            ))}
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={toDelete !== null}
        onClose={() => setToDelete(null)}
        title="Xoá chunk"
        message={
          <>
            Xoá chunk #{(toDelete?.ord ?? 0) + 1}? Nếu chỉ muốn tạm không dùng, hãy{" "}
            <b className="text-fg">tắt</b> chunk để có thể bật lại sau.
          </>
        }
        pending={remove.isPending}
        onConfirm={() => toDelete && remove.mutate(toDelete.id, { onSuccess: () => setToDelete(null) })}
      />
    </div>
  );
}
