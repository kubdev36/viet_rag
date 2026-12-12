import { createContext, type ReactNode, useCallback, useContext, useMemo, useState } from "react";

const KEY = "rag-studio-sidebar-collapsed";

interface SidebarState {
  /** Thanh điều hướng chính bên trái. */
  collapsed: boolean;
  setCollapsed: (v: boolean) => void;
  /** Thanh bên thứ hai (trong một bộ tài liệu). */
  secondaryCollapsed: boolean;
  setSecondaryCollapsed: (v: boolean) => void;
}

const SidebarContext = createContext<SidebarState | null>(null);

export function SidebarProvider({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsedState] = useState(() => localStorage.getItem(KEY) === "1");
  const [secondaryCollapsed, setSecondaryCollapsed] = useState(false);

  const setCollapsed = useCallback((v: boolean) => {
    localStorage.setItem(KEY, v ? "1" : "0");
    setCollapsedState(v);
  }, []);

  const value = useMemo(
    () => ({ collapsed, setCollapsed, secondaryCollapsed, setSecondaryCollapsed }),
    [collapsed, setCollapsed, secondaryCollapsed],
  );
  return <SidebarContext.Provider value={value}>{children}</SidebarContext.Provider>;
}

export function useSidebar(): SidebarState {
  const ctx = useContext(SidebarContext);
  if (!ctx) throw new Error("useSidebar phải nằm trong SidebarProvider");
  return ctx;
}
