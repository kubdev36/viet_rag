import { useChunks } from "../../api/queries";
import { ErrorText } from "../../components/ui";

export function ChunkList({ docId }: { docId: string }) {
  const { data: chunks, isLoading, error } = useChunks(docId);

  return (
    <div className="mt-3 max-h-96 space-y-2 overflow-y-auto rounded-md bg-slate-50 p-3">
      {isLoading && <p className="text-sm text-slate-500">Đang tải…</p>}
      <ErrorText error={error} />
      {chunks?.map((chunk) => (
        <div key={chunk.id} className="rounded border border-slate-200 bg-white p-3">
          <p className="mb-1 text-xs text-slate-500">
            Chunk #{chunk.ord + 1}
            {chunk.page != null && ` · trang ${chunk.page}`} · {chunk.content.length} ký tự
          </p>
          <p className="whitespace-pre-wrap text-sm">{chunk.content}</p>
        </div>
      ))}
    </div>
  );
}
