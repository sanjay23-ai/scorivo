import type { ReactNode } from "react";

export function Section({ id, title, intro, children }: { id: string; title: string; intro?: ReactNode; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="flex flex-col gap-8 rounded-card border border-border-subtle bg-surface-card p-9 md:p-10">
      <div className="flex flex-col gap-3">
        <h2 id={id} className="text-xl font-semibold">{title}</h2>
        {intro && <p className="text-sm text-text-tertiary">{intro}</p>}
      </div>
      {children}
    </section>
  );
}
