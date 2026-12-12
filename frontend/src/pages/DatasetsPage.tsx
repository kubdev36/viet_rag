import { Database, Ellipsis, Pencil, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";

import type { KnowledgeBase } from "../api/types";
import {
  useCreateKnowledgeBase,
  useDeleteKnowledgeBase,
  useKnowledgeBases,
  useRenameKnowledgeBase,
} from "../api/queries";
import { Button } from "../components/ui/Button";
import { ConfirmDialog, Dialog } from "../components/ui/Dialog";
import { Input, SearchInput } from "../components/ui/Input";
import { Menu } from "../components/ui/Menu";
import { EmptyState, ErrorText, Spinner } from "../components/ui/misc";
import { colorFor, errorMessage, formatDate } from "../lib/utils";

function NameDialog({
  open,
  onClose,
  title,
  initial,
  submitLabel,
  pending,
  error,
  onSubmit,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  initial: string;
  submitLabel: string;
  pending: boolean;
  error: unknown;
  onSubmit: (name: string) => void;
}) {
  const [name, setName] = useState(initial);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (name.trim()) onSubmit(name.trim());
  };
  return (
    <Dialog open={open} onClose={onClose} title={title}>
      <form onSubmit={submit} className="space-y-3 pb-2">
        <label className="block space-y-1.5">
          <span className="text-fg-muted">Tên bộ tài liệu</span>
          <Input autoFocus value={name} onChange={(e) => setName(e.target.value)} maxLength={200} />
        </label>
        {error != null && <ErrorText>{errorMessage(error)}</ErrorText>}
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="outline" onClick={onClose}>
            Huỷ
          </Button>
          <Button type="submit" variant="primary" disabled={!name.trim() || pending}>
            {submitLabel}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export function DatasetCard({ kb }: { kb: KnowledgeBase }) {
  const navigate = useNavigate();
  const rename = useRenameKnowledgeBase();
  const remove = useDeleteKnowledgeBase();
  const [renaming, setRenaming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const open = () => {
    navigate(`/datasets/${kb.id}`);
  };

  return (
    <>
      <article
        role="link"
        tabIndex={0}
        onClick={open}
        onKeyDown={(e) => e.key === "Enter" && open()}
        className="group flex h-full w-full cursor-pointer items-start gap-2 rounded-xl border border-line bg-input px-2.5 py-4 shadow-sm transition-shadow hover:shadow-md"
      >
        <div
          className="flex size-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white"
          style={{ background: colorFor(kb.name) }}
        >
          {kb.name.charAt(0).toUpperCase()}
        </div>
        <div className="w-0 flex-1">
          <header className="flex items-center gap-2">
            <h3 className="flex-1 truncate text-base leading-snug font-bold" title={kb.name}>
              {kb.name}
            </h3>
            <Menu
              trigger={(p) => (
                <Button variant="ghost" size="icon-sm" aria-label="Tuỳ chọn" {...p}>
                  <Ellipsis className="size-4" />
                </Button>
              )}
              items={[
                { label: "Đổi tên", icon: Pencil, onSelect: () => setRenaming(true) },
                { label: "Xoá", icon: Trash2, danger: true, onSelect: () => setDeleting(true) },
              ]}
            />
          </header>
          <div className="mt-1 flex flex-col gap-1">
            <p className="truncate">{kb.n_documents} tệp</p>
            <p className="truncate text-fg-muted">{formatDate(kb.created_at)}</p>
          </div>
        </div>
      </article>

      {renaming && (
        <NameDialog
          open
          onClose={() => setRenaming(false)}
          title="Đổi tên bộ tài liệu"
          initial={kb.name}
          submitLabel="Lưu"
          pending={rename.isPending}
          error={rename.error}
          onSubmit={(name) => rename.mutate({ id: kb.id, name }, { onSuccess: () => setRenaming(false) })}
        />
      )}
      <ConfirmDialog
        open={deleting}
        onClose={() => setDeleting(false)}
        title="Xoá bộ tài liệu"
        message={
          <>
            Xoá <b className="text-fg">{kb.name}</b> cùng toàn bộ tài liệu và chunk bên trong? Không thể hoàn tác.
          </>
        }
        pending={remove.isPending}
        onConfirm={() => remove.mutate(kb.id, { onSuccess: () => setDeleting(false) })}
      />
    </>
  );
}

export function DatasetsPage() {
  const { data, isLoading, error } = useKnowledgeBases();
  const create = useCreateKnowledgeBase();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  // Trang chủ mở thẳng hộp thoại tạo mới bằng ?create=1.
  const [creating, setCreating] = useState(() => params.get("create") === "1");
  const [filter, setFilter] = useState("");

  const items = (data ?? []).filter((kb) => kb.name.toLowerCase().includes(filter.trim().toLowerCase()));

  return (
    <article className="flex size-full min-w-0 flex-col">
      <header className="mb-5 flex min-w-0 items-center justify-between gap-4 px-5 pt-5">
        <h1 className="truncate text-2xl font-semibold">Bộ tài liệu</h1>
        <div className="flex shrink-0 items-center gap-4" role="toolbar">
          <SearchInput value={filter} onChange={(e) => setFilter(e.target.value)} />
          <Button variant="primary" size="icon" onClick={() => setCreating(true)} aria-label="Tạo bộ tài liệu">
            <Plus className="size-4" />
          </Button>
        </div>
      </header>

      {error && (
        <div className="px-5">
          <ErrorText>{errorMessage(error)}</ErrorText>
        </div>
      )}

      {isLoading ? (
        <div className="flex flex-1 items-center justify-center">
          <Spinner className="size-6" />
        </div>
      ) : items.length > 0 ? (
        <div className="grid flex-1 auto-rows-auto content-start gap-6 overflow-auto px-5 pb-6 sm:grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 2xl:grid-cols-5">
          {items.map((kb) => (
            <DatasetCard key={kb.id} kb={kb} />
          ))}
        </div>
      ) : (
        data && (
          <div className="flex flex-1 items-center justify-center px-5">
            {filter ? (
              <EmptyState icon={Database} title="Không tìm thấy bộ tài liệu" />
            ) : (
              <button
                type="button"
                onClick={() => setCreating(true)}
                className="flex w-full max-w-[480px] flex-col items-start gap-4 rounded-xl border border-dashed border-line-strong p-14 text-left transition-colors hover:bg-card"
              >
                <Database className="size-10 text-fg-subtle" strokeWidth={1.25} />
                <div>
                  <p className="text-fg">Chưa có bộ tài liệu nào</p>
                  <p className="mt-1 text-fg-muted">Tạo bộ tài liệu rồi tải tệp PDF, DOCX, TXT hoặc MD lên.</p>
                </div>
                <Plus className="size-6 text-fg-muted" />
              </button>
            )}
          </div>
        )
      )}

      {creating && (
        <NameDialog
          open
          onClose={() => {
            setCreating(false);
            create.reset();
            if (params.has("create")) setParams({}, { replace: true });
          }}
          title="Tạo bộ tài liệu"
          initial=""
          submitLabel="Tạo"
          pending={create.isPending}
          error={create.error}
          onSubmit={(name) => create.mutate(name, { onSuccess: (kb) => navigate(`/datasets/${kb.id}`) })}
        />
      )}
    </article>
  );
}
