import { pct } from "@/lib/format";

/** 7x7 scoreline grid as a real table (it is its own table view). One-hue sequential scale. */
export function ScoreHeatmap({ grid, home, away, actual }: {
  grid: number[][]; home: string; away: string; actual?: { home: number; away: number } | null;
}) {
  const max = Math.max(...grid.flat());
  return (
    <div className="overflow-x-auto">
      <table className="tabular w-full border-separate border-spacing-1 text-xs">
        <caption className="pb-5 text-left text-sm text-text-tertiary">
          Probability of each final score. Rows: {home} goals. Columns: {away} goals.
          {actual && " The outlined cell is the actual result."}
        </caption>
        <thead>
          <tr>
            <th scope="col" className="p-3 text-left font-normal text-text-tertiary">
              <span className="sr-only">{home} goals down, {away} goals across</span>
            </th>
            {grid[0].map((_, j) => (
              <th key={j} scope="col" className="p-3 font-semibold text-text-tertiary">{j}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {grid.map((row, i) => (
            <tr key={i}>
              <th scope="row" className="p-3 font-semibold text-text-tertiary">{i}</th>
              {row.map((p, j) => {
                // Ramp capped at 72% accent so cream text stays >= 4.5:1 on every cell.
                const share = Math.round((p / max) * 72);
                const isActual = actual && actual.home === i && actual.away === j;
                return (
                  <td key={j} title={`${home} ${i}-${j} ${away}: ${pct(p, 1)}`}
                      style={{ backgroundColor: `color-mix(in oklab, var(--color-data-home) ${share}%, var(--color-surface-card))` }}
                      className={`h-[40px] min-w-[44px] rounded-mark text-center text-text-primary ${share >= 50 ? "font-semibold" : ""}
                                  ${isActual ? "outline-2 -outline-offset-2 outline-text-primary" : ""}`}>
                    {p >= 0.005 ? pct(p, p >= 0.1 ? 0 : 1) : <span className="text-text-tertiary">&lt;1%</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
