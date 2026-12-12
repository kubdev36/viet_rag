import {
  BookOpenText,
  ChevronLeft,
  ChevronRight,
  Database,
  type LucideIcon,
  MessagesSquare,
  Moon,
  PanelLeftOpen,
  Sun,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link, NavLink, Outlet, useMatch } from "react-router";

import { SidebarProvider, useSidebar } from "../../lib/sidebar";
import { useTheme } from "../../lib/theme";
import { cn } from "../../lib/utils";
import { Button } from "../ui/Button";

const NAV: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/datasets", label: "Bộ tài liệu", icon: Database },
  { to: "/chat", label: "Hỏi đáp", icon: MessagesSquare },
];

const API_DOCS_URL = `${window.location.protocol}//${window.location.hostname}:8000/docs`;

const ITEM = "flex h-10 items-center gap-1 rounded-xl text-base transition-colors";

/** Một mục của thanh bên: icon nằm trong ô 40×40, nhãn ẩn khi thu gọn. */
function ItemInner({ icon: Icon, label, collapsed }: { icon: LucideIcon; label: string; collapsed: boolean }) {
  return (
    <>
      <span className="flex size-10 shrink-0 items-center justify-center">
        <Icon className="size-5" strokeWidth={1.5} />
      </span>
      {!collapsed && <span className="truncate pr-3">{label}</span>}
    </>
  );
}

function FooterItem({
  icon,
  label,
  collapsed,
  onClick,
  href,
}: {
  icon: LucideIcon;
  label: string;
  collapsed: boolean;
  onClick?: () => void;
  href?: string;
}): ReactNode {
  const className = cn(ITEM, "text-sm text-fg-muted hover:bg-card-hover hover:text-fg", collapsed && "w-10");
  const inner = <ItemInner icon={icon} label={label} collapsed={collapsed} />;
  return href ? (
    <a href={href} target="_blank" rel="noreferrer" title={label} className={className}>
      {inner}
    </a>
  ) : (
    <button type="button" onClick={onClick} title={label} className={className}>
      {inner}
    </button>
  );
}

function AppSidebar() {
  const { collapsed, setCollapsed, secondaryCollapsed, setSecondaryCollapsed } = useSidebar();
  const { theme, toggle } = useTheme();
  const inDataset = useMatch("/datasets/:kbId/*") !== null;
  const showExpandSecondary = inDataset && secondaryCollapsed;

  return (
    <aside
      className={cn(
        "flex h-full shrink-0 flex-col overflow-hidden bg-canvas transition-[width] duration-300 ease-in-out",
        collapsed ? "w-16" : "w-60",
        collapsed && inDataset && "border-r border-line",
      )}
    >
      <header className="flex h-16 shrink-0 items-center gap-2 px-3">
        {!(collapsed && showExpandSecondary) && (
          <Link to="/datasets" aria-label="RAG Studio" className="flex size-10 shrink-0 items-center justify-center">
            <img
              src="/logo-mark.png"
              alt="RAG Studio"
              className={cn("transition-[width,height] duration-300 ease-in-out", collapsed ? "size-6" : "size-8")}
            />
          </Link>
        )}
        {!collapsed && (
          <span className="text-lg font-bold tracking-tight whitespace-nowrap">
            RAG <span className="text-accent">Studio</span>
          </span>
        )}
        {showExpandSecondary && (
          <Button
            variant="ghost"
            size="icon-sm"
            className={cn(!collapsed && "ml-auto")}
            aria-label="Mở thanh bên"
            title="Mở thanh bên"
            onClick={() => setSecondaryCollapsed(false)}
          >
            <PanelLeftOpen className="size-4" />
          </Button>
        )}
      </header>

      <nav className="min-h-0 flex-1 overflow-y-auto px-3 py-3">
        <ul className="flex flex-col gap-1">
          {NAV.map(({ to, label, icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                title={collapsed ? label : undefined}
                className={({ isActive }) =>
                  cn(
                    ITEM,
                    collapsed && "w-10",
                    isActive ? "bg-card text-fg" : "text-fg-muted hover:bg-card-hover hover:text-fg",
                  )
                }
              >
                <ItemInner icon={icon} label={label} collapsed={collapsed} />
              </NavLink>
            </li>
          ))}
          <li aria-hidden className="my-2 h-px bg-line" />
        </ul>
      </nav>

      <footer className={cn("mt-auto flex shrink-0 flex-col gap-1", collapsed ? "p-3" : "p-3")}>
        <FooterItem icon={BookOpenText} label="Tài liệu API" collapsed={collapsed} href={API_DOCS_URL} />
        <FooterItem
          icon={theme === "dark" ? Sun : Moon}
          label={theme === "dark" ? "Giao diện sáng" : "Giao diện tối"}
          collapsed={collapsed}
          onClick={toggle}
        />
        <button
          type="button"
          onClick={() => setCollapsed(!collapsed)}
          aria-label={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
          title={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
          className={cn(
            "mt-1 flex h-8 w-full items-center rounded-xl px-3 text-fg-muted hover:bg-card hover:text-fg",
            collapsed ? "justify-center px-0" : "justify-end",
          )}
        >
          {collapsed ? <ChevronRight className="size-4" /> : <ChevronLeft className="size-4" />}
        </button>
      </footer>
    </aside>
  );
}

export function AppLayout() {
  return (
    <SidebarProvider>
      <div className="flex h-full min-w-0">
        <AppSidebar />
        <main className="size-full min-w-0 min-h-0 overflow-hidden">
          <Outlet />
        </main>
      </div>
    </SidebarProvider>
  );
}
