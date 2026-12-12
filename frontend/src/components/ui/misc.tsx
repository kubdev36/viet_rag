import type { LucideIcon } from "lucide-react";
import { FileText, FileType, LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";

import { cn, fileExt } from "../../lib/utils";

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: LucideIcon;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-20 text-center">
      <div className="rounded-xl bg-card p-3">
        <Icon className="size-6 text-fg-subtle" strokeWidth={1.5} />
      </div>
      <div>
        <p className="font-medium">{title}</p>
        {description && <p className="mt-1 text-fg-subtle">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function Spinner({ className }: { className?: string }) {
  return <LoaderCircle className={cn("size-4 animate-spin text-fg-subtle", className)} />;
}

export function ErrorText({ children }: { children: ReactNode }) {
  return <p className="rounded-md bg-danger/10 px-3 py-2 text-danger">{children}</p>;
}

const EXT_COLORS: Record<string, string> = {
  pdf: "text-red-400",
  docx: "text-blue-400",
  md: "text-emerald-400",
  txt: "text-fg-muted",
};

export function FileIcon({ filename, className }: { filename: string; className?: string }) {
  const ext = fileExt(filename);
  const Icon = ext === "pdf" ? FileType : FileText;
  return <Icon className={cn("size-4 shrink-0", EXT_COLORS[ext] ?? "text-fg-muted", className)} strokeWidth={1.5} />;
}
