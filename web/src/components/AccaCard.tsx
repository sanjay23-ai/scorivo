import Link from "next/link";

import { HitMark } from "@/components/HitMark";
import type { AccaLeg, AccaView } from "@/lib/api";
import { addDays, dayMonth, kickoffShort, kickoffTime, longDate, pct } from "@/lib/format";

type Acca = NonNullable<AccaView["acca"]>;

export const oneIn = (p: number) => `about 1 in ${Math.max(1, Math.round(1 / p)).toLocaleString("en-GB")}`;

export const windowLabel = (v: Pick<AccaView, "date" | "days">) =>
  v.days === 1 ? longDate(v.date) : `${dayMonth(v.date)} – ${dayMonth(addDays(v.date, v.days - 1))}`;

function AccaStatus({ status }: { status: Acca["status"] }) {
  if (status === "pending") {
    return <span className="inline-flex items-center rounded-pill border border-border-strong px-7 py-1 text-xs font-semibold">Pending</span>;
  }
  return (
    <span className="inline-flex items-center gap-4 text-sm font-semibold">
      <HitMark hit={status === "won"} />
      {status === "won" ? "Landed" : "Lost"}
    </span>
  );
}

/** The full acca: headline numbers, every leg with its chance and price, and what the numbers mean. */
export function AccaCard({ view }: { view: AccaView }) {
  const a = view.acca!;
  const multiDay = view.days > 1;
  const margin = `${((view.est_margin - 1) * 100).toFixed(1)}%`;
  return (
    <section aria-labelledby="acca-title" className="overflow-hidden rounded-card border border-border-strong bg-surface-card">
      <header className="flex flex-wrap items-start justify-between gap-8 border-b border-border-subtle px-9 py-8">
        <div className="flex flex-col gap-1">
          <p className="text-xs text-text-tertiary">Scorivo Acca · {windowLabel(view)}</p>
          <h2 id="acca-title" className="text-xl font-semibold">
            {a.legs.length} legs at odds of {a.total_odds.toFixed(2)}
          </h2>
        </div>
        <AccaStatus status={a.status} />
      </header>

      <dl className="tabular grid grid-cols-2 gap-x-8 gap-y-9 border-b border-border-subtle px-9 py-9 md:grid-cols-4">
        <Stat label="Total odds" value={a.total_odds.toFixed(2)} note={`1 unit returns ${a.total_odds.toFixed(2)} if every leg wins`} />
        <Stat label="Scorivo chance" value={pct(a.chance, 1)} note={oneIn(a.chance)} />
        <Stat label="Bookmaker's chance" value={a.market_p != null ? pct(a.market_p, 1) : "–"}
              note={a.market_p != null ? "From its prices, margin removed" : "Not every leg is priced yet"} />
        <Stat label="Real prices" value={`${a.priced_legs} of ${a.legs.length}`}
              note={a.priced_legs === a.legs.length ? "All legs at bookmaker prices" : "Others are estimates (est.)"} />
      </dl>

      <ol aria-label="Legs" className="divide-y divide-border-subtle">
        {a.legs.map((leg, i) => <LegRow key={leg.match_id} leg={leg} n={i + 1} multiDay={multiDay} />)}
      </ol>

      <div className="flex flex-col gap-3 border-t border-border-subtle px-9 py-8 text-sm text-text-tertiary">
        {a.priced_legs < a.legs.length && (
          <p>
            <span className="font-semibold text-text-primary">est.</span> = estimated price: the leg&apos;s fair price less
            the average bookmaker margin ({margin}). Real prices usually appear two or three days before kick-off.
          </p>
        )}
        <p>
          Scorivo chance = our model&apos;s probability, averaged with the bookmaker&apos;s wherever it has priced that market.
          Legs are treated as independent.
        </p>
        {a.walk_forward && (
          <p>Some legs use walk-forward predictions from the backtest, not ones published live before kick-off.</p>
        )}
      </div>
    </section>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="flex flex-col gap-1">
      <dt className="text-xs text-text-tertiary">{label}</dt>
      <dd className="text-2xl font-semibold">{value}</dd>
      <dd className="text-xs text-text-tertiary">{note}</dd>
    </div>
  );
}

function LegRow({ leg, n, multiDay }: { leg: AccaLeg; n: number; multiDay: boolean }) {
  const m = leg.match;
  return (
    <li className="grid grid-cols-[52px_1fr_auto] items-center gap-x-8 gap-y-4 px-9 py-7 md:grid-cols-[60px_1fr_140px_100px_20px]">
      <span className="tabular flex flex-col text-xs text-text-tertiary">
        <span className="sr-only">Leg {n}, </span>
        {multiDay && <span>{kickoffShort(m.kickoff)}</span>}
        <span className="text-sm text-text-primary">{kickoffTime(m.kickoff)}</span>
      </span>

      <span className="flex min-w-0 flex-col gap-1">
        <span className="truncate text-xs text-text-tertiary">{m.league.name}, {m.league.country}</span>
        <span className="font-semibold">{leg.label}</span>
        <Link href={`/matches/${m.id}`} className="truncate text-sm text-text-tertiary underline-offset-4 hover:text-text-primary hover:underline">
          {m.home.name} v {m.away.name}
          {m.score && <span className="tabular"> · {m.score.home}–{m.score.away}</span>}
        </Link>
      </span>

      <span className="tabular flex flex-col items-end text-right md:hidden">
        <span className="font-semibold">{leg.odds.toFixed(2)}{!leg.priced && <Est />}</span>
        <span className="text-xs text-text-tertiary">{pct(leg.p)} chance</span>
      </span>

      <span className="tabular col-span-3 flex items-center justify-between gap-5 text-xs text-text-tertiary md:col-span-1 md:flex-col md:items-end md:justify-center md:gap-1">
        <span className="hidden text-sm font-semibold text-text-primary md:inline">{pct(leg.p)}<span className="sr-only"> Scorivo chance</span></span>
        {leg.market_p != null ? (
          <span className="flex gap-3 md:flex-col md:items-end md:gap-0">
            <span>model {pct(leg.model_p)}<span className="md:hidden"> ·</span></span>
            <span>bookmaker {pct(leg.market_p)}</span>
          </span>
        ) : <span>model only</span>}
        {leg.won != null && (
          <span className="flex items-center gap-3 md:hidden">
            <HitMark hit={leg.won} /><span>{leg.won ? "Won" : "Lost"}</span>
          </span>
        )}
      </span>

      <span className="tabular hidden flex-col items-end md:flex">
        <span className="font-semibold">{leg.odds.toFixed(2)}{!leg.priced && <Est />}</span>
        <span className="text-xs text-text-tertiary">{leg.priced ? "bookmaker" : "estimate"}</span>
      </span>

      <span className="hidden justify-center md:flex">
        {leg.won != null && <><HitMark hit={leg.won} /><span className="sr-only">{leg.won ? "Won" : "Lost"}</span></>}
      </span>
    </li>
  );
}

function Est() {
  return (
    <abbr title="Estimated price" className="ml-3 rounded-pill border border-border-strong px-3 text-xs font-normal text-text-tertiary no-underline">
      est.
    </abbr>
  );
}

/** One-line acca summary for the day view, linking to the builder. */
export function AccaTeaser({ view, href }: { view: AccaView; href: string }) {
  const a = view.acca!;
  return (
    <section aria-labelledby="acca-teaser" className="flex flex-col gap-8 rounded-card border border-border-strong bg-surface-card px-9 py-8 md:flex-row md:items-center md:justify-between">
      <div className="flex min-w-0 flex-col gap-3">
        <h2 id="acca-teaser" className="flex flex-wrap items-center gap-x-5 gap-y-1">
          <span className="font-semibold">Scorivo Acca</span>
          <span className="tabular text-sm text-text-tertiary">
            {a.legs.length} legs · odds {a.total_odds.toFixed(2)} · chance {pct(a.chance, 1)} ({oneIn(a.chance)})
          </span>
          {a.status !== "pending" && <AccaStatus status={a.status} />}
        </h2>
        <p className="truncate text-sm text-text-tertiary">{a.legs.map((l) => l.label).join(" · ")}</p>
      </div>
      <Link href={href}
            className="motion-colors inline-flex min-h-[44px] shrink-0 items-center justify-center rounded-pill bg-surface-raised px-10 text-sm font-semibold text-text-secondary hover:bg-surface-strong hover:text-text-inverse active:bg-surface-card active:text-text-primary">
        Open acca builder ›
      </Link>
    </section>
  );
}
