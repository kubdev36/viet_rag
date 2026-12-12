import { ArrowLeft, FolderOpen, type LucideIcon, MessagesSquare, TextSearch } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router";

import { useKnowledgeBase } from "../../api/queries";
import { useKbId } from "../../hooks/useKbId";
import { cn, colorFor } from "../../lib/utils";

export function DatasetLayout() {
  const kbId = useKbId();
  const { data: kb } = useKnowledgeBase(kbId);

  const items: { to: string; label: string; icon: LucideIcon; end?: boolean }[] = [
    { to: `/datasets/${kbId}`, label: "Tệp tài liệu", icon: FolderOpen, end: true },
    { to: `/datasets/${kbId}/testing`, label: "Kiểm thử truy xuất", icon: TextSearch },
    { to: `/chat/${kbId}`, label: "Hỏi đáp", icon: MessagesSquare },
  ];

  return (
    <article className="flex size-full">
      <aside className="flex w-64 shrink-0 flex-col px-5 pt-2">
        <Link to="/datasets" className="flex h-8 items-center gap-1.5 text-fg-muted hover:text-fg">
          <ArrowLeft className="size-4" />
          Bộ tài liệu
        </Link>

        <div className="flex flex-col items-center gap-3 py-6">
          <div
            className="flex size-16 items-center justify-center rounded-full text-2xl font-semibold text-white"
            style={{ background: colorFor(kb?.name ?? "") }}
          >
            {kb?.name.charAt(0).toUpperCase() ?? ""}
          </div>
          <div className="w-full text-center">
            <h2 className="truncate text-base font-semibold" title={kb?.name}>
              {kb?.name ?? "…"}
            </h2>
            <p className="text-fg-muted">{kb ? `${kb.n_documents} tệp` : ""}</p>
          </div>
        </div>

        <nav className="border-t border-dashed border-line-strong pt-4">
          <ul className="space-y-1">
            {items.map(({ to, label, icon: Icon, end }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    cn(
                      "flex h-10 items-center gap-2.5 rounded-xl px-3 text-base transition-colors",
                      isActive ? "bg-card font-medium text-fg" : "text-fg-muted hover:bg-card-hover hover:text-fg",
                    )
                  }
                >
                  <Icon className="size-4 shrink-0" />
                  <span className="truncate">{label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </aside>

      <div className="min-h-0 min-w-0 flex-1 overflow-auto pt-2.5">
        <Outlet />
      </div>
    </article>
  );
}
