import {
  CircleAlert,
  Clock,
  Download,
  Ellipsis,
  Eye,
  FolderOpen,
  RefreshCw,
  Trash2,
  Upload,
} from "lucide-react";
import { type ChangeEvent, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import { ApiError, api } from "../api/client";
import { useDeleteDocument, useDocuments, useReprocessDocument, useUploadDocuments } from "../api/queries";
import type { DocumentItem } from "../api/types";
import { Button } from "../components/ui/Button";
import { ConfirmDialog, Dialog } from "../components/ui/Dialog";
import { SearchInput } from "../components/ui/Input";
import { Menu } from "../components/ui/Menu";
import { EmptyState, ErrorText, FileIcon, Spinner } from "../components/ui/misc";
import { useKbId } from "../hooks/useKbId";
import { cn, errorMessage, formatDate } from "../lib/utils";

const ACCEPT = ".pdf,.docx,.txt,.md";

const STEP_LABEL: Record<string, string> = { parsing: "Đang phân tích", embedding: "Đang nhúng vector" };

function StatusCell({ doc }: { doc: DocumentItem }) {
  const [showError, setShowError] = useState(false);

  switch (doc.status) {
    case "queued":
      // Có lỗi kèm theo nghĩa là lần trước thất bại và worker đã hẹn thử lại.
      return doc.error ? (
        <span className="flex items-center gap-1.5 text-warn" title={doc.error}>
          <RefreshCw className="size-3.5" />
          Chờ thử lại (lần {doc.attempts + 1})
        </span>
      ) : (
        <span className="flex items-center gap-1.5 text-fg-subtle">
          <Clock className="size-3.5" />
          Đang chờ
        </span>
      );
    case "parsing":
    case "embedding": {
      const known = doc.status === "embedding" && doc.progress_total > 0;
      const pct = known ? Math.round((doc.progress_done / doc.progress_total) * 100) : 0;
      return (
        <div className="w-36 space-y-1">
          <div className="flex justify-between text-xs text-fg-muted">
            <span>{STEP_LABEL[doc.status]}</span>
            {known && (
              <span className="tabular-nums">
                {doc.progress_done}/{doc.progress_total}
              </span>
            )}
          </div>
          <div className="h-1 overflow-hidden rounded-full bg-card-hover">
            {known ? (
              <div className="h-full rounded-full bg-accent transition-[width] duration-500" style={{ width: `${pct}%` }} />
            ) : (
              <div className="h-full w-2/5 animate-indeterminate rounded-full bg-accent" />
            )}
          </div>
        </div>
      );
    }
    case "done":
      return (
        <span className="flex items-center gap-1.5">
          <span className="size-2 rounded-full bg-ok" />
          Hoàn tất
        </span>
      );
    case "error":
      return (
        <>
          <button
            type="button"
            onClick={() => setShowError(true)}
            className="flex items-center gap-1.5 text-danger hover:underline"
          >
            <CircleAlert className="size-3.5" />
            Lỗi · Xem chi tiết
          </button>
          <Dialog open={showError} onClose={() => setShowError(false)} title={`Lỗi xử lý: ${doc.filename}`}>
            <pre className="mb-3 max-h-80 overflow-auto rounded-md bg-card p-3 text-xs whitespace-pre-wrap text-danger">
              {doc.error ?? "Không rõ lỗi"}
            </pre>
          </Dialog>
        </>
      );
  }
}

export function FilesPage() {
  const kbId = useKbId();
  const navigate = useNavigate();
  const { data, isLoading, error } = useDocuments(kbId);
  const upload = useUploadDocuments(kbId);
  const reprocess = useReprocessDocument();
  const remove = useDeleteDocument();
  const fileInput = useRef<HTMLInputElement>(null);

  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [toDelete, setToDelete] = useState<DocumentItem[] | null>(null);
  // Tài liệu có chunk đã sửa tay: máy chủ từ chối nạp lại (409) cho tới khi người dùng xác nhận.
  const [toReprocess, setToReprocess] = useState<DocumentItem[] | null>(null);

  const docs = (data ?? []).filter((d) => d.filename.toLowerCase().includes(filter.trim().toLowerCase()));
  // Bỏ chọn các tài liệu không còn tồn tại.
  const selectedDocs = docs.filter((d) => selected.has(d.id));
  const allChecked = docs.length > 0 && selectedDocs.length === docs.length;

  const toggle = (id: string) =>
    setSelected((s) => {
      const next = new Set(s);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const onFiles = (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? []);
    e.target.value = "";
    if (files.length) upload.mutate(files);
  };

  const startReprocess = async (items: DocumentItem[]) => {
    const results = await Promise.allSettled(items.map((d) => reprocess.mutateAsync({ id: d.id })));
    const edited = items.filter((_, i) => {
      const r = results[i];
      return r.status === "rejected" && r.reason instanceof ApiError && r.reason.status === 409;
    });
    if (edited.length) setToReprocess(edited);
  };

  const confirmReprocess = async () => {
    if (!toReprocess) return;
    await Promise.allSettled(toReprocess.map((d) => reprocess.mutateAsync({ id: d.id, force: true })));
    setToReprocess(null);
  };

  const confirmDelete = async () => {
    if (!toDelete) return;
    await Promise.allSettled(toDelete.map((d) => remove.mutateAsync(d.id)));
    setSelected(new Set());
    setToDelete(null);
  };

  return (
    <div className="px-5 pb-5">
      <header className="mb-5 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Tệp tài liệu</h1>
          <p className="mt-1 text-fg-muted">
            Tải tệp lên, hệ thống sẽ phân tích, chia chunk và nhúng vector. Bấm vào tên tệp để xem chunk.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <SearchInput value={filter} onChange={(e) => setFilter(e.target.value)} />
          <input ref={fileInput} type="file" multiple accept={ACCEPT} hidden onChange={onFiles} />
          <Button variant="primary" onClick={() => fileInput.current?.click()} disabled={upload.isPending}>
            {upload.isPending ? <Spinner className="text-canvas" /> : <Upload className="size-4" />}
            Tải tệp lên
          </Button>
        </div>
      </header>

      {upload.error && (
        <div className="mb-3">
          <ErrorText>{errorMessage(upload.error)}</ErrorText>
        </div>
      )}

      {selectedDocs.length > 0 && (
        <div className="mb-3 flex items-center gap-2 rounded-lg border border-line bg-card px-3 py-2">
          <span className="mr-2 text-fg-muted">Đã chọn {selectedDocs.length}</span>
          <Button size="sm" onClick={() => void startReprocess(selectedDocs)}>
            <RefreshCw className="size-3.5" />
            Nạp lại
          </Button>
          <Button size="sm" variant="ghost" className="text-danger" onClick={() => setToDelete(selectedDocs)}>
            <Trash2 className="size-3.5" />
            Xoá
          </Button>
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-line">
        <table className="w-full text-left">
          <thead className="bg-card text-xs text-fg-subtle">
            <tr>
              <th className="w-10 px-4 py-2.5">
                <input
                  type="checkbox"
                  className="accent-accent"
                  checked={allChecked}
                  onChange={() => setSelected(allChecked ? new Set() : new Set(docs.map((d) => d.id)))}
                  aria-label="Chọn tất cả"
                />
              </th>
              <th className="w-[45%] px-2 py-2.5 font-medium">Tên</th>
              <th className="px-2 py-2.5 font-medium whitespace-nowrap">Ngày tải lên</th>
              <th className="px-2 py-2.5 font-medium whitespace-nowrap">Số chunk</th>
              <th className="w-44 px-2 py-2.5 font-medium whitespace-nowrap">Trạng thái</th>
              <th className="w-24 px-4 py-2.5 text-right font-medium whitespace-nowrap">Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {docs.map((doc) => (
              <tr
                key={doc.id}
                className={cn(
                  "border-t border-line transition-colors hover:bg-card",
                  selected.has(doc.id) && "bg-accent-soft",
                )}
              >
                <td className="px-4 py-3">
                  <input
                    type="checkbox"
                    className="accent-accent"
                    checked={selected.has(doc.id)}
                    onChange={() => toggle(doc.id)}
                    aria-label={`Chọn ${doc.filename}`}
                  />
                </td>
                <td className="max-w-0 px-2 py-3">
                  <Link
                    to={`/datasets/${kbId}/documents/${doc.id}`}
                    className="flex min-w-0 items-center gap-2 hover:text-accent"
                  >
                    <FileIcon filename={doc.filename} />
                    <span className="truncate">{doc.filename}</span>
                  </Link>
                </td>
                <td className="px-2 py-3 whitespace-nowrap text-fg-muted">{formatDate(doc.created_at)}</td>
                <td className="px-2 py-3 tabular-nums text-fg-muted">{doc.n_chunks}</td>
                <td className="px-2 py-3">
                  <StatusCell doc={doc} />
                </td>
                <td className="px-4 py-3">
                  <div className="flex justify-end">
                    <Menu
                      trigger={(p) => (
                        <Button variant="ghost" size="icon-sm" aria-label="Thao tác" {...p}>
                          <Ellipsis className="size-4" />
                        </Button>
                      )}
                      items={[
                        {
                          label: "Xem chunk",
                          icon: Eye,
                          onSelect: () => navigate(`/datasets/${kbId}/documents/${doc.id}`),
                        },
                        {
                          label: "Tải xuống",
                          icon: Download,
                          onSelect: () => window.open(api.documentFileUrl(doc.id), "_blank"),
                        },
                        { label: "Nạp lại", icon: RefreshCw, onSelect: () => void startReprocess([doc]) },
                        { label: "Xoá", icon: Trash2, danger: true, onSelect: () => setToDelete([doc]) },
                      ]}
                    />
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {isLoading && <Spinner className="mx-auto my-12 size-6" />}
        {data && docs.length === 0 && (
          <EmptyState
            icon={FolderOpen}
            title={filter ? "Không tìm thấy tệp" : "Chưa có tệp nào"}
            description={filter ? undefined : "Hỗ trợ PDF, DOCX, TXT, MD."}
            action={
              !filter && (
                <Button variant="primary" onClick={() => fileInput.current?.click()}>
                  <Upload className="size-4" />
                  Tải tệp lên
                </Button>
              )
            }
          />
        )}
      </div>
      {error && (
        <div className="mt-3">
          <ErrorText>{errorMessage(error)}</ErrorText>
        </div>
      )}

      <ConfirmDialog
        open={toDelete !== null}
        onClose={() => setToDelete(null)}
        title="Xoá tài liệu"
        message={
          toDelete?.length === 1 ? (
            <>
              Xoá <b className="text-fg">{toDelete[0].filename}</b> cùng các chunk của nó?
            </>
          ) : (
            `Xoá ${toDelete?.length ?? 0} tài liệu đã chọn cùng các chunk?`
          )
        }
        pending={remove.isPending}
        onConfirm={confirmDelete}
      />

      <ConfirmDialog
        open={toReprocess !== null}
        onClose={() => setToReprocess(null)}
        title="Nạp lại tài liệu đã sửa"
        message={
          <>
            {toReprocess?.length === 1 ? (
              <b className="text-fg">{toReprocess[0].filename}</b>
            ) : (
              `${toReprocess?.length ?? 0} tài liệu`
            )}{" "}
            có chunk đã sửa tay hoặc đã tắt. Nạp lại sẽ chia chunk từ đầu và mất các chỉnh sửa, chunk tự thêm và
            trạng thái bật/tắt.
          </>
        }
        confirmLabel="Vẫn nạp lại"
        pending={reprocess.isPending}
        onConfirm={confirmReprocess}
      />
    </div>
  );
}
