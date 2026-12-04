"use client";

import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { DataTable, TooltipCard, VIZ } from "./common";

type Point = { date: string; profit: number };

const monthYear = (d: string) =>
  new Intl.DateTimeFormat("en-GB", { month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(d));

const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : "±"}${Math.abs(v).toFixed(1)}`;

/** Running profit in units, 1 unit staked on every acca. One series, one axis, zero marked. */
export function ProfitChart({ data }: { data: Point[] }) {
  const values = [0, ...data.map((d) => d.profit)];
  const span = Math.max(...values) - Math.min(...values) || 1;
  const step = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500].find((s) => span / s <= 6) ?? 1000;
  const lo = Math.floor(Math.min(...values) / step) * step;
  const hi = Math.ceil(Math.max(...values) / step) * step;
  const ticks = Array.from({ length: Math.round((hi - lo) / step) + 1 }, (_, i) => lo + i * step);
  return (
    <figure className="flex flex-col gap-8">
      <div className="h-[280px] w-full" role="img"
           aria-label={`Line chart of running profit in units, ending at ${signed(data.at(-1)?.profit ?? 0)}. The data table below lists every point.`}>
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: 16, bottom: 8, left: 4 }}>
            <CartesianGrid stroke={VIZ.grid} strokeWidth={1} vertical={false} />
            <XAxis dataKey="date" tickFormatter={monthYear} minTickGap={48} stroke={VIZ.axis}
                   tick={{ fill: VIZ.text, fontSize: 14 }} />
            <YAxis domain={[lo, hi]} ticks={ticks} tickFormatter={(v: number) => signed(v).replace(".0", "")}
                   stroke={VIZ.axis} tick={{ fill: VIZ.text, fontSize: 14 }} width={52} />
            <ReferenceLine y={0} stroke={VIZ.reference} strokeWidth={1} />
            <Tooltip cursor={{ stroke: VIZ.reference, strokeWidth: 1 }} content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as Point;
              return <TooltipCard title={p.date} rows={[["Running profit", `${signed(p.profit)} units`]]} />;
            }} />
            <Line dataKey="profit" name="Running profit" stroke={VIZ.model} strokeWidth={2} dot={false}
                  isAnimationActive={false} activeDot={{ r: 5, stroke: VIZ.surface, strokeWidth: 2 }} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="text-sm text-text-tertiary">
        1 unit on every acca. Below the grey zero line means more was staked than won.
      </figcaption>
      <DataTable caption="Running profit by day" head={["Date", "Running profit (units)"]}
                 rows={data.map((d) => [d.date, signed(d.profit)])} />
    </figure>
  );
}
