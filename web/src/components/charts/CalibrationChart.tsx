"use client";

import { CartesianGrid, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";

import type { Bucket } from "@/lib/api";
import { pct } from "@/lib/format";
import { ChartLegend, DataTable, TooltipCard, VIZ } from "./common";

type Series = { key: string; label: string; color: string; buckets: Bucket[] };

/** Predicted chance (x) vs how often it happened (y). On the diagonal = well calibrated. */
export function CalibrationChart({ series }: { series: Series[] }) {
  return (
    <figure className="flex flex-col gap-8">
      {series.length > 1 && <ChartLegend items={series.map((s) => ({ label: s.label, color: s.color, shape: "dot" }))} />}
      <div className="h-[320px] w-full" role="img"
           aria-label="Calibration chart: predicted chance against observed frequency. The data table below lists every point.">
        <ResponsiveContainer>
          <ScatterChart margin={{ top: 8, right: 16, bottom: 24, left: 4 }}>
            <CartesianGrid stroke={VIZ.grid} strokeWidth={1} />
            <XAxis type="number" dataKey="predicted" domain={[0, 1]} ticks={[0, 0.2, 0.4, 0.6, 0.8, 1]}
                   tickFormatter={(v) => pct(v)} stroke={VIZ.axis} tick={{ fill: VIZ.text, fontSize: 14 }}
                   label={{ value: "Model's predicted chance", position: "insideBottom", offset: -16, fill: VIZ.text, fontSize: 14 }} />
            <YAxis type="number" dataKey="observed" domain={[0, 1]} ticks={[0, 0.2, 0.4, 0.6, 0.8, 1]}
                   tickFormatter={(v) => pct(v)} stroke={VIZ.axis} tick={{ fill: VIZ.text, fontSize: 14 }} width={48} />
            <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke={VIZ.reference} strokeWidth={1} ifOverflow="extendDomain" />
            <Tooltip cursor={false} content={({ active, payload }) => {
              const b = payload?.[0]?.payload as (Bucket & { series: string }) | undefined;
              if (!active || !b) return null;
              return (
                <TooltipCard title={`${b.series}: predicted ${pct(b.lo)}–${pct(b.hi)}`} rows={[
                  ["Average prediction", pct(b.predicted, 1)],
                  ["Actually happened", pct(b.observed, 1)],
                  ["Matches", String(b.n)],
                ]} />
              );
            }} />
            {series.map((s) => (
              <Scatter key={s.key} name={s.label} data={s.buckets.map((b) => ({ ...b, series: s.label }))}
                       fill={s.color} line={{ stroke: s.color, strokeWidth: 2 }} lineJointType="linear"
                       isAnimationActive={false}
                       shape={(props: { cx?: number; cy?: number }) => (
                         <circle cx={props.cx} cy={props.cy} r={5} fill={s.color} stroke={VIZ.surface} strokeWidth={2} />
                       )} />
            ))}
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="text-sm text-text-tertiary">
        Points on the diagonal line mean &ldquo;when the model says 40%, it happens about 40% of the time&rdquo;.
        Buckets with few matches wobble more.
      </figcaption>
      <DataTable caption="Calibration buckets"
                 head={["Outcome", "Bucket", "Matches", "Predicted", "Observed"]}
                 rows={series.flatMap((s) => s.buckets.map((b) => [s.label, `${pct(b.lo)}–${pct(b.hi)}`, String(b.n),
                   pct(b.predicted, 1), pct(b.observed, 1)]))} />
    </figure>
  );
}
