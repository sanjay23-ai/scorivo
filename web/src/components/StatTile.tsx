import type { ReactNode } from "react";

export function StatTile({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="flex flex-col gap-3 rounded-card border border-border-subtle bg-surface-card p-9">
      <p className="text-sm text-text-tertiary">{label}</p>
      <p className="text-4xl font-semibold">{value}</p>
      {note && <p className="text-xs text-text-tertiary">{note}</p>}
    </div>
  );
}

const FORM = {
  W: { label: "Won", cls: "bg-surface-strong text-text-secondary" },
  D: { label: "Drew", cls: "border border-border-strong text-text-primary" },
  L: { label: "Lost", cls: "border border-border-subtle text-text-tertiary" },
} as const;

/** Last five results, oldest first. The letter carries the meaning, not the colour. */
export function FormChips({ form }: { form: ("W" | "D" | "L")[] }) {
  if (!form.length) return <span className="text-sm text-text-tertiary">No matches yet</span>;
  return (
    <ol className="flex flex-wrap gap-3" aria-label={`Last ${form.length} results, oldest first: ${form.map((f) => FORM[f].label).join(", ")}`}>
      {form.map((f, i) => (
        <li key={i} aria-hidden className={`inline-flex size-[24px] items-center justify-center rounded-pill text-xs font-semibold ${FORM[f].cls}`}>
          {f}
        </li>
      ))}
    </ol>
  );
}
