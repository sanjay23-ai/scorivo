import type { ReactNode } from "react";

const TONE = {
  default: "border border-border-strong text-text-primary",
  strong: "bg-surface-strong text-text-secondary shadow-ring",
  accent: "bg-surface-raised text-text-secondary",
} as const;

/** Non-interactive status label. Always carries text; colour is never the only signal. */
export function Chip({ children, tone = "default", title }: { children: ReactNode; tone?: keyof typeof TONE; title?: string }) {
  return (
    <span title={title} className={`inline-flex items-center rounded-pill px-5 py-1 text-xs font-semibold ${TONE[tone]}`}>
      {children}
    </span>
  );
}
