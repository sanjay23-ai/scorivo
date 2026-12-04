// Chart roles as CSS variables from globals.css, so charts follow the light and dark themes. Recharts writes them
// into SVG attributes, which resolve var() like CSS. See DESIGN.md "Data visualisation".
export const VIZ = {
  surface: "var(--color-surface-base)",
  text: "var(--color-text-tertiary)",
  axis: "var(--chart-axis)",
  grid: "var(--chart-grid)",
  reference: "var(--chart-reference)",
  model: "var(--color-data-model)",
  market: "var(--color-data-market)",
  home: "var(--color-data-home)",
  draw: "var(--color-data-draw)",
  away: "var(--color-data-away)",
} as const;

export function ChartLegend({ items }: { items: { label: string; color: string; shape: "dot" | "line" }[] }) {
  return (
    <ul aria-label="Chart key" className="flex flex-wrap gap-x-10 gap-y-3 text-sm text-text-tertiary">
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-4">
          <span aria-hidden style={{ backgroundColor: i.color }}
                className={i.shape === "dot" ? "inline-block size-7 rounded-pill" : "inline-block h-[2px] w-9 rounded-pill"} />
          {i.label}
        </li>
      ))}
    </ul>
  );
}

export function TooltipCard({ title, rows }: { title: string; rows: [string, string][] }) {
  return (
    <div className="tabular flex flex-col gap-3 rounded-card border border-border-strong bg-surface-base px-9 py-8 text-sm">
      <p className="font-semibold">{title}</p>
      <dl className="grid grid-cols-[auto_auto] gap-x-9 gap-y-1">
        {rows.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-text-tertiary">{k}</dt>
            <dd className="text-right">{v}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/** Every chart ships its numbers as a table too, so nothing depends on seeing the chart. */
export function DataTable({ caption, head, rows }: { caption: string; head: string[]; rows: string[][] }) {
  return (
    <details className="group text-sm">
      <summary className="inline-flex min-h-[44px] cursor-pointer items-center rounded-pill border border-border-strong px-9 font-semibold
                          hover:bg-surface-hover active:bg-surface-card">
        <span className="group-open:hidden">Show data table</span>
        <span className="hidden group-open:inline">Hide data table</span>
      </summary>
      <div className="mt-8 max-h-[320px] overflow-auto rounded-card border border-border-subtle">
        <table className="tabular w-full text-left">
          <caption className="sr-only">{caption}</caption>
          <thead className="sticky top-0 bg-surface-card text-xs text-text-tertiary">
            <tr>{head.map((h) => <th key={h} scope="col" className="px-8 py-5 font-normal">{h}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-t border-border-subtle">
                {r.map((c, j) => <td key={j} className="px-8 py-4">{c}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
