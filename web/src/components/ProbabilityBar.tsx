import { pct } from "@/lib/format";

type Part = { key: "home" | "draw" | "away"; label: string; p: number };

const FILL = { home: "bg-data-home", draw: "bg-data-draw", away: "bg-data-away" } as const;
const MIN_LABEL_SHARE = 0.12; // narrower blocks print no label; the accessible name still carries it

/** Tall segmented bar: one whole (100%) split into home / draw / away. */
export function ProbabilityBar({ home, draw, away, size = "tall" }: {
  home: number; draw: number; away: number; size?: "tall" | "thin" | "hair";
}) {
  const parts: Part[] = [
    { key: "home", label: "Home win", p: home },
    { key: "draw", label: "Draw", p: draw },
    { key: "away", label: "Away win", p: away },
  ];
  const name = parts.map((x) => `${x.label} ${pct(x.p)}`).join(", ");
  const tall = size === "tall";
  // "hair" sits under numbers that already say the same thing, so it is decoration only
  const a11y = size === "hair" ? { "aria-hidden": true } : { role: "img", "aria-label": name, title: name };
  return (
    <div {...a11y}
         className={`flex w-full gap-1 ${tall ? "h-[28px]" : size === "thin" ? "h-5" : "h-[4px]"}`}>
      {parts.filter((x) => x.p > 0).map((x) => (
        <div key={x.key} style={{ flexGrow: x.p, flexBasis: 0 }}
             className={`segment ${FILL[x.key]} flex min-w-0 items-center ${tall ? "rounded-mark px-4" : "rounded-pill"}`}>
          {tall && x.p >= MIN_LABEL_SHARE && (
            <span aria-hidden className="tabular text-xs font-semibold text-text-secondary">{pct(x.p)}</span>
          )}
        </div>
      ))}
    </div>
  );
}

export function OutcomeLegend() {
  const items = [["bg-data-home", "Home win"], ["bg-data-draw", "Draw"], ["bg-data-away", "Away win"]];
  return (
    <ul aria-label="Colour key" className="flex flex-wrap gap-x-9 gap-y-3 text-xs text-text-tertiary">
      {items.map(([c, l]) => (
        <li key={l} className="flex items-center gap-4">
          <span aria-hidden className={`inline-block size-7 rounded-mark ${c}`} />
          {l}
        </li>
      ))}
    </ul>
  );
}
