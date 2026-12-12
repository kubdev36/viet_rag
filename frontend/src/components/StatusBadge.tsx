import type { DocumentStatus } from "../api/types";

const STYLES: Record<DocumentStatus, { label: string; className: string }> = {
  queued: { label: "Đang chờ", className: "bg-slate-100 text-slate-600" },
  parsing: { label: "Đang đọc", className: "bg-amber-100 text-amber-700" },
  embedding: { label: "Đang tạo vector", className: "bg-amber-100 text-amber-700" },
  done: { label: "Xong", className: "bg-green-100 text-green-700" },
  error: { label: "Lỗi", className: "bg-red-100 text-red-700" },
};

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const { label, className } = STYLES[status];
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${className}`}>{label}</span>;
}
