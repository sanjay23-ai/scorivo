"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { ChartLegend, DataTable, TooltipCard, VIZ } from "./common";

type Point = { date: string; model: number | null; market?: number | null };

const monthYear = (d: string) =>
  new Intl.DateTimeFormat("en-GB", { month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(d));

/** Rolling 100-match log loss: lower is better. Two series, one axis. */
export function RollingLogLossChart({ data }: { data: Point[] }) {
  const hasMarket = data.some((d) => d.market != null);
  // Clean ticks every 0.05 around the data.
  const values = data.flatMap((d) => [d.model, d.market]).filter((v): v is number => v != null);
  const lo = Math.floor(Math.min(...values) / 0.05) * 0.05;
  const hi = Math.ceil(Math.max(...values) / 0.05) * 0.05;
  const ticks = Array.from({ length: Math.round((hi - lo) / 0.05) + 1 }, (_, i) => +(lo + i * 0.05).toFixed(2));
  const legend: { label: string; color: string; shape: "line" }[] = [{ label: "Model", color: VIZ.model, shape: "line" }];
  if (hasMarket) legend.push({ label: "Bookmaker", color: VIZ.market, shape: "line" as const });
  return (
    <figure className="flex flex-col gap-8">
      {hasMarket && <ChartLegend items={legend} />}
      <div className="h-[300px] w-full" role="img"
           aria-label="Line chart of rolling 100-match log loss over time. The data table below lists every point.">
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: 16, bottom: 8, left: 4 }}>
            <CartesianGrid stroke={VIZ.grid} strokeWidth={1} vertical={false} />
            <XAxis dataKey="date" tickFormatter={monthYear} minTickGap={48} stroke={VIZ.axis}
                   tick={{ fill: VIZ.text, fontSize: 14 }} />
            <YAxis domain={[lo, hi]} ticks={ticks} tickFormatter={(v: number) => v.toFixed(2)} stroke={VIZ.axis}
                   tick={{ fill: VIZ.text, fontSize: 14 }} width={48} />
            <Tooltip cursor={{ stroke: VIZ.reference, strokeWidth: 1 }} content={({ active, payload, label }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as Point;
              const rows: [string, string][] = [["Model", p.model?.toFixed(3) ?? "–"]];
              if (hasMarket) rows.push(["Bookmaker", p.market?.toFixed(3) ?? "–"]);
              return <TooltipCard title={`Last 100 matches to ${label}`} rows={rows} />;
            }} />
            <Line dataKey="model" name="Model" stroke={VIZ.model} strokeWidth={2} dot={false} isAnimationActive={false}
                  activeDot={{ r: 5, stroke: VIZ.surface, strokeWidth: 2 }} connectNulls />
            {hasMarket && (
              <Line dataKey="market" name="Bookmaker" stroke={VIZ.market} strokeWidth={2} dot={false} isAnimationActive={false}
                    activeDot={{ r: 5, stroke: VIZ.surface, strokeWidth: 2 }} connectNulls />
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="text-sm text-text-tertiary">
        Log loss punishes confident wrong calls. Lower is better; a coin-flip-style guess on three outcomes scores about 1.10.
      </figcaption>
      <DataTable caption="Rolling log loss"
                 head={hasMarket ? ["Date", "Model", "Bookmaker"] : ["Date", "Model"]}
                 rows={data.map((d) => [d.date, d.model?.toFixed(3) ?? "–", ...(hasMarket ? [d.market?.toFixed(3) ?? "–"] : [])])} />
    </figure>
  );
}
