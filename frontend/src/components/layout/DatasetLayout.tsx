import { ArrowLeft, FolderOpen, type LucideIcon, MessagesSquare, PanelLeftClose, TextSearch } from "lucide-react";
import { useEffect } from "react";
import { NavLink, Outlet, useNavigate } from "react-router";

import { useKnowledgeBase } from "../../api/queries";
import { useKbId } from "../../hooks/useKbId";
import { useSidebar } from "../../lib/sidebar";
import { cn } from "../../lib/utils";
import { Button } from "../ui/Button";

export function DatasetLayout() {
  const kbId = useKbId();
  const navigate = useNavigate();
  const { data: kb } = useKnowledgeBase(kbId);
  const { setCollapsed, secondaryCollapsed, setSecondaryCollapsed } = useSidebar();

  // Vào một bộ tài liệu thì luôn mở thanh bên thứ hai.
  useEffect(() => setSecondaryCollapsed(false), [kbId, setSecondaryCollapsed]);

  const items: { to: string; label: string; icon: LucideIcon; end?: boolean }[] = [
    { to: `/datasets/${kbId}`, label: "Tệp tài liệu", icon: FolderOpen, end: true },
    { to: `/datasets/${kbId}/testing`, label: "Kiểm thử truy xuất", icon: TextSearch },
    { to: `/chat/${kbId}`, label: "Hỏi đáp", icon: MessagesSquare },
  ];

  return (
    <article className="flex size-full">
      {!secondaryCollapsed && (
        <aside className="flex w-64 shrink-0 flex-col">
          <header className="flex h-16 shrink-0 items-center gap-2 px-5">
            <Button variant="ghost" size="icon-sm" aria-label="Quay lại" onClick={() => navigate("/datasets")}>
              <ArrowLeft className="size-4" />
            </Button>
            <h2 className="min-w-0 flex-1 truncate text-base" title={kb?.name}>
              {kb?.name ?? "…"}
            </h2>
            <Button
              variant="ghost"
              size="icon-sm"
              className="translate-x-1"
              aria-label="Thu gọn thanh bên"
              title="Thu gọn thanh bên"
              onClick={() => {
                setSecondaryCollapsed(true);
                setCollapsed(true);
              }}
            >
              <PanelLeftClose className="size-4" />
            </Button>
          </header>

          <nav className="overflow-y-auto px-5 pt-1 pb-5">
            <ul className="space-y-2">
              {items.map(({ to, label, icon: Icon, end }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    end={end}
                    onClick={() => setCollapsed(true)}
                    className={({ isActive }) =>
                      cn(
                        "flex h-10 items-center gap-2.5 rounded-xl px-3 text-base transition-colors",
                        isActive ? "bg-card text-fg" : "text-fg-muted hover:bg-card-hover hover:text-fg",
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
      )}

      <div className="min-h-0 min-w-0 flex-1 overflow-auto pt-2.5">
        <Outlet />
      </div>
    </article>
  );
}
