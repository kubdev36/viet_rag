import { CircleHelp, House, type LucideIcon, Moon, Sun } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router";

import { useTheme } from "../../lib/theme";
import { cn } from "../../lib/utils";

const NAV: { to: string; label?: string; icon?: LucideIcon; end?: boolean }[] = [
  { to: "/", icon: House, end: true },
  { to: "/datasets", label: "Bộ tài liệu" },
  { to: "/chat", label: "Hỏi đáp" },
];

const API_DOCS_URL = `${window.location.protocol}//${window.location.hostname}:8000/docs`;
const REPO_URL = "https://github.com/kubdev36/viet_rag";

function GithubIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden className={className}>
      <path d="M12 .5a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.42-2.7 5.39-5.26 5.68.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .5Z" />
    </svg>
  );
}

const ICON_LINK =
  "flex size-8 items-center justify-center rounded-full text-fg-muted transition-colors hover:bg-card hover:text-fg";

function AppHeader() {
  const { theme, toggle } = useTheme();

  return (
    <header className="relative flex h-16 shrink-0 items-center justify-between px-5">
      <Link to="/" className="flex items-center gap-2" aria-label="RAG Studio – trang chủ">
        <img src="/logo-mark.png" alt="" className="size-8" />
        <span className="text-lg font-bold tracking-tight whitespace-nowrap">
          RAG <span className="text-accent">Studio</span>
        </span>
      </Link>

      {/* Nhóm tab dạng viên thuốc, căn giữa màn hình. */}
      <nav
        aria-label="Điều hướng chính"
        className="absolute left-1/2 flex -translate-x-1/2 items-center gap-1 rounded-full border border-line bg-card p-1"
      >
        {NAV.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            aria-label={label ?? "Trang chủ"}
            className={({ isActive }) =>
              cn(
                "flex h-9 items-center justify-center rounded-full text-base transition-colors",
                Icon ? "w-16" : "px-6",
                isActive
                  ? "bg-fg text-canvas shadow-[inset_0_-2px_0_var(--color-accent)]"
                  : "text-fg hover:bg-card-hover",
              )
            }
          >
            {Icon ? <Icon className="size-5" strokeWidth={1.75} /> : label}
          </NavLink>
        ))}
      </nav>

      <div className="flex items-center gap-2">
        <a href={REPO_URL} target="_blank" rel="noreferrer" className={ICON_LINK} title="Mã nguồn trên GitHub">
          <GithubIcon className="size-4" />
        </a>
        <a href={API_DOCS_URL} target="_blank" rel="noreferrer" className={ICON_LINK} title="Tài liệu API">
          <CircleHelp className="size-4" />
        </a>
        <button
          type="button"
          onClick={toggle}
          className={ICON_LINK}
          title={theme === "dark" ? "Giao diện sáng" : "Giao diện tối"}
        >
          {theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
        </button>
      </div>
    </header>
  );
}

export function AppLayout() {
  return (
    <div className="flex h-full min-w-0 flex-col">
      <AppHeader />
      <main className="min-h-0 min-w-0 flex-1 overflow-hidden">
        <Outlet />
      </main>
    </div>
  );
}
