/** Loading state: shaped like the match lists so the layout does not jump when data arrives. */
export default function Loading() {
  return (
    <div role="status" aria-live="polite" className="flex flex-col gap-10">
      <span className="sr-only">Loading predictions…</span>
      <div aria-hidden className="h-[34px] w-1/3 animate-pulse rounded-pill bg-surface-card" />
      <div aria-hidden className="flex gap-4 overflow-hidden">
        {Array.from({ length: 9 }, (_, i) => (
          <div key={i} className="h-[72px] min-w-[72px] animate-pulse rounded-card bg-surface-card" />
        ))}
      </div>
      {Array.from({ length: 3 }, (_, i) => (
        <div key={i} aria-hidden className="flex flex-col overflow-hidden rounded-card border border-border-subtle">
          <div className="h-[56px] border-b border-border-subtle bg-surface-card" />
          {Array.from({ length: 4 }, (_, j) => (
            <div key={j} className="h-[64px] animate-pulse border-b border-border-subtle bg-surface-card last:border-0" />
          ))}
        </div>
      ))}
    </div>
  );
}
