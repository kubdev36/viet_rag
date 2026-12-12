import type { LucideIcon } from "lucide-react";
import { type CSSProperties, type ReactNode, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { cn } from "../../lib/utils";

export interface MenuItem {
  label: string;
  icon?: LucideIcon;
  onSelect: () => void;
  danger?: boolean;
  disabled?: boolean;
}

interface MenuProps {
  trigger: (props: { onClick: () => void; "aria-expanded": boolean }) => ReactNode;
  items: MenuItem[];
  align?: "left" | "right";
}

const GAP = 4; // khoảng cách giữa nút và menu (px)
const MARGIN = 8; // chừa lề với mép màn hình (px)

/**
 * Menu thả xuống: đóng khi bấm ra ngoài, nhấn Esc, cuộn hoặc đổi kích thước cửa sổ.
 *
 * Menu được vẽ vào document.body (portal) với vị trí cố định, nên không bị cắt bởi các khung
 * có overflow-hidden/auto (bảng bo góc, vùng cuộn). Không đủ chỗ phía dưới thì tự lật lên trên.
 */
export function Menu({ trigger, items, align = "right" }: MenuProps) {
  const [open, setOpen] = useState(false);
  const [style, setStyle] = useState<CSSProperties>({ visibility: "hidden" });
  const anchorRef = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  // Tính vị trí sau khi menu đã được vẽ (cần biết chiều cao thật của nó), trước khi trình duyệt hiển thị.
  useLayoutEffect(() => {
    if (!open || !anchorRef.current || !menuRef.current) return;
    const anchor = anchorRef.current.getBoundingClientRect();
    const menu = menuRef.current.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;

    const fitsBelow = anchor.bottom + GAP + menu.height <= vh - MARGIN;
    const top = fitsBelow || anchor.top - GAP - menu.height < MARGIN ? anchor.bottom + GAP : anchor.top - GAP - menu.height;
    const preferredLeft = align === "right" ? anchor.right - menu.width : anchor.left;
    const left = Math.min(Math.max(preferredLeft, MARGIN), vw - menu.width - MARGIN);
    setStyle({ top, left });
  }, [open, align]);

  useEffect(() => {
    if (!open) return;
    const close = () => setOpen(false);
    const onDown = (e: MouseEvent) => {
      const target = e.target as Node;
      if (!anchorRef.current?.contains(target) && !menuRef.current?.contains(target)) close();
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close();
    // Menu đứng yên theo màn hình, nên khi trang cuộn thì đóng lại thay vì để nó lệch khỏi nút.
    const onScroll = (e: Event) => {
      if (!menuRef.current?.contains(e.target as Node)) close();
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    window.addEventListener("scroll", onScroll, true);
    window.addEventListener("resize", close);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", close);
    };
  }, [open]);

  const toggle = () => {
    setStyle({ visibility: "hidden" });
    setOpen((o) => !o);
  };

  return (
    <div ref={anchorRef} className="relative" onClick={(e) => e.stopPropagation()}>
      {trigger({ onClick: toggle, "aria-expanded": open })}
      {open &&
        createPortal(
          // Sự kiện trong portal vẫn nổi bọt theo cây React, nên stopPropagation ở div bao ngoài
          // vẫn chặn được việc bấm vào menu kích hoạt thẻ cha (ví dụ thẻ bộ tài liệu).
          <div
            ref={menuRef}
            role="menu"
            style={style}
            className="fixed z-50 min-w-40 rounded-xl border border-line bg-component p-1 shadow-xl"
          >
            {items.map(({ label, icon: Icon, onSelect, danger, disabled }) => (
              <button
                key={label}
                role="menuitem"
                type="button"
                disabled={disabled}
                onClick={() => {
                  setOpen(false);
                  onSelect();
                }}
                className={cn(
                  "flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-sm whitespace-nowrap hover:bg-card-hover",
                  "disabled:opacity-50",
                  danger ? "text-danger" : "text-fg",
                )}
              >
                {Icon && <Icon className="size-4" strokeWidth={1.5} />}
                {label}
              </button>
            ))}
          </div>,
          document.body,
        )}
    </div>
  );
}
