import { useRef, useState } from "react";

import { useDeleteDocument, useDocuments, useReprocessDocument, useUploadDocuments } from "../../api/queries";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, ErrorText } from "../../components/ui";
import { useKbId } from "../../hooks/useKbId";
import { ChunkList } from "./ChunkList";

const ACCEPT = ".pdf,.docx,.txt,.md";

export function DocumentsTab() {
  const kbId = useKbId();
  const { data: docs, isLoading, error } = useDocuments(kbId);
  const upload = useUploadDocuments(kbId);
  const reprocess = useReprocessDocument();
  const remove = useDeleteDocument();
  const fileInput = useRef<HTMLInputElement>(null);
  const [openDocId, setOpenDocId] = useState<string | null>(null);

  const onFilesChosen = (files: FileList | null) => {
    if (!files?.length) return;
    upload.mutate(Array.from(files), {
      onSettled: () => {
        if (fileInput.current) fileInput.current.value = "";
      },
    });
  };

  return (
    <div className="space-y-6">
      <Card>
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-medium">Tải tài liệu lên</h2>
            <p className="text-sm text-slate-500">PDF có sẵn chữ, DOCX, TXT, MD. Có thể chọn nhiều file.</p>
          </div>
          <Button variant="primary" onClick={() => fileInput.current?.click()} disabled={upload.isPending}>
            {upload.isPending ? "Đang tải lên…" : "Chọn file"}
          </Button>
          <input
            ref={fileInput}
            type="file"
            multiple
            accept={ACCEPT}
            className="hidden"
            onChange={(e) => onFilesChosen(e.target.files)}
          />
        </div>
        <ErrorText error={upload.error} />
      </Card>

      <Card className="p-0">
        {isLoading && <p className="p-5 text-sm text-slate-500">Đang tải…</p>}
        <ErrorText error={error} />
        {docs?.length === 0 && <p className="p-5 text-sm text-slate-500">Chưa có tài liệu nào.</p>}
        <ul className="divide-y divide-slate-200">
          {docs?.map((doc) => (
            <li key={doc.id} className="px-5 py-3">
              <div className="flex items-center gap-3">
                <span className="flex-1 truncate font-medium">{doc.filename}</span>
                <StatusBadge status={doc.status} />
                <span className="w-20 text-right text-sm text-slate-500">{doc.n_chunks} chunk</span>
                <Button
                  onClick={() => setOpenDocId(openDocId === doc.id ? null : doc.id)}
                  disabled={doc.status !== "done"}
                >
                  {openDocId === doc.id ? "Ẩn chunk" : "Xem chunk"}
                </Button>
                <Button onClick={() => reprocess.mutate(doc.id)} disabled={reprocess.isPending}>
                  Nạp lại
                </Button>
                <Button
                  variant="danger"
                  onClick={() => confirm(`Xoá "${doc.filename}"?`) && remove.mutate(doc.id)}
                  disabled={remove.isPending}
                >
                  Xoá
                </Button>
              </div>
              {doc.error && <p className="mt-2 text-sm text-red-600">{doc.error}</p>}
              {openDocId === doc.id && <ChunkList docId={doc.id} />}
            </li>
          ))}
        </ul>
        <div className="px-5">
          <ErrorText error={reprocess.error ?? remove.error} />
        </div>
      </Card>
    </div>
  );
}
