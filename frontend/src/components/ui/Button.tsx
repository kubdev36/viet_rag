import type { ButtonHTMLAttributes } from "react";

import { cn } from "../../lib/utils";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "outline";
type Size = "sm" | "md" | "lg" | "icon" | "icon-sm";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-fg text-canvas shadow-xs hover:bg-fg/90",
  secondary: "bg-card text-fg hover:bg-card-hover",
  outline: "border border-line bg-input text-fg-muted hover:bg-card-hover hover:text-fg hover:border-line-strong",
  ghost: "text-fg-muted hover:bg-card-hover hover:text-fg",
  danger: "bg-danger text-white hover:bg-danger/90",
};

const SIZES: Record<Size, string> = {
  sm: "h-7 rounded-md px-2 text-xs gap-1",
  md: "h-8 rounded-xl px-3 text-sm gap-2",
  lg: "h-10 rounded-lg px-4 text-sm gap-2",
  icon: "size-8 rounded-xl",
  "icon-sm": "size-7 rounded-md",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

export function Button({ variant = "secondary", size = "md", className, type = "button", ...props }: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex shrink-0 items-center justify-center font-medium transition-colors",
        "disabled:pointer-events-none disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-accent",
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...props}
    />
  );
}
