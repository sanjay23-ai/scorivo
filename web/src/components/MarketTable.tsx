import { pct, pts } from "@/lib/format";

export type MarketRow = { label: string; model: number; market?: number | null };

/** Model % next to the market's implied %, with the gap in points. */
export function MarketTable({ caption, rows }: { caption: string; rows: MarketRow[] }) {
  const hasMarket = rows.some((r) => r.market != null);
  return (
    <div className="overflow-x-auto">
      <table className="tabular w-full text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="text-xs text-text-tertiary">
          <tr className="border-b border-border-subtle">
            <th scope="col" className="py-5 pr-8 font-normal">Outcome</th>
            <th scope="col" className="py-5 pr-8 text-right font-normal">Model</th>
            {hasMarket && <th scope="col" className="py-5 pr-8 text-right font-normal">Market</th>}
            {hasMarket && <th scope="col" className="py-5 text-right font-normal">Gap</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.label} className="border-b border-border-subtle last:border-0">
              <th scope="row" className="py-5 pr-8 font-normal">{r.label}</th>
              <td className="py-5 pr-8 text-right font-semibold">{pct(r.model)}</td>
              {hasMarket && <td className="py-5 pr-8 text-right text-text-tertiary">{r.market != null ? pct(r.market) : "–"}</td>}
              {hasMarket && <td className="py-5 text-right">{r.market != null ? pts(r.model, r.market) : "–"}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
