import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { AccaCard, oneIn, windowLabel } from "@/components/AccaCard";
import { ProfitChart } from "@/components/charts/ProfitChart";
import { DateStrip } from "@/components/DateStrip";
import { HitMark } from "@/components/HitMark";
import { Section } from "@/components/Section";
import { StatTile } from "@/components/StatTile";
import { api, ApiError, type AccaGroup, type AccaView, type LeagueSummary } from "@/lib/api";
import { dayMonth, pct, shortDate, weekdayShort } from "@/lib/format";

export const metadata: Metadata = { title: "Acca builder" };

type Search = Partial<Record<"date" | "days" | "mode" | "target" | "legs" | "min_p" | "priced_only" | "league", string>> & {
  markets?: string | string[];
};

const GROUPS: { key: AccaGroup; label: string; note: string }[] = [
  { key: "result", label: "Match result", note: "home, draw, away" },
  { key: "double", label: "Double chance", note: "e.g. home or draw" },
  { key: "goals", label: "Total goals", note: "over/under 1.5, 2.5, 3.5" },
  { key: "btts", label: "Both teams to score", note: "yes or no" },
];
const TARGETS = [2, 3, 5, 10, 20, 50];
const MIN_CHANCES = [0.4, 0.5, 0.6, 0.7, 0.8];

const inRange = (v: string | undefined, lo: number, hi: number, fallback: number) => {
  const n = Number(v);
  return v != null && Number.isFinite(n) && n >= lo && n <= hi ? n : fallback;
};

function settingsFrom(sp: Search, leagues: LeagueSummary[]) {
  if (sp.date && !/^\d{4}-\d{2}-\d{2}$/.test(sp.date)) notFound();
  const raw = (Array.isArray(sp.markets) ? sp.markets : sp.markets ? sp.markets.split(",") : []);
  const markets = GROUPS.map((g) => g.key).filter((k) => raw.includes(k));
  return {
    date: sp.date,
    days: Math.round(inRange(sp.days, 1, 3, 1)),
    mode: sp.mode === "likely" ? "likely" : "target",
    target: inRange(sp.target, 1.5, 100, 10),
    legs: Math.round(inRange(sp.legs, 2, 10, 4)),
    min_p: inRange(sp.min_p, 0.3, 0.95, 0.6),
    markets: markets.length ? markets : GROUPS.map((g) => g.key),
    priced_only: sp.priced_only === "true" || sp.priced_only === "on",
    league: leagues.find((l) => l.code === sp.league?.toUpperCase())?.code,
  };
}

export default async function AccaPage({ searchParams }: { searchParams: Promise<Search> }) {
  const sp = await searchParams;
  const leagues = await api.leagues();
  const s = settingsFrom(sp, leagues);
  let view: AccaView;
  try {
    view = await api.acca({ ...s, markets: s.markets.join(","), priced_only: s.priced_only || undefined });
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }

  // every link on the date strip keeps the current settings
  const keep: Record<string, string> = { mode: s.mode, target: String(s.target), legs: String(s.legs), min_p: String(s.min_p) };
  if (s.days > 1) keep.days = String(s.days);
  if (s.markets.length < GROUPS.length) keep.markets = s.markets.join(",");
  if (s.priced_only) keep.priced_only = "true";
  if (s.league) keep.league = s.league;

  return (
    <>
      <header className="flex flex-col gap-5">
        <h1 className="text-4xl font-semibold">Acca builder</h1>
        <p className="max-w-prose text-text-tertiary">
          Scorivo searches every match on the day for the accumulator our model rates most likely to land, at the odds you
          choose, or simply stacks its surest picks. Below it, the same settings tested on every day since 2023.
        </p>
      </header>

      <DateStrip days={view.strip} selected={view.date} today={view.today} base="/acca" params={keep} />

      <Settings s={s} date={sp.date} leagues={leagues} />

      {view.review && view.acca && (
        <p className="max-w-prose text-sm text-text-tertiary">
          This day is over. This is the acca Scorivo would have built before kick-off, settled against the results.
        </p>
      )}

      {view.acca ? <AccaCard view={view} /> : <Empty view={view} keep={keep} />}

      <Backtest view={view} />

      <Section id="how" title="How Scorivo builds an acca">
        <ul className="flex max-w-prose list-disc flex-col gap-3 pl-10">
          <li><strong className="font-semibold">Target odds:</strong> of every combination of the day&apos;s matches whose
            total odds land between your target and one and a half times it, Scorivo picks the one with the best chance
            of every leg winning. One leg per match.</li>
          <li><strong className="font-semibold">Most likely legs:</strong> the legs Scorivo is surest about, one per match,
            whatever the total odds.</li>
          <li>Every leg carries the bookmaker&apos;s margin (about {((view.est_margin - 1) * 100).toFixed(1)}% on average), so
            at the same total odds, fewer legs usually beat many &ldquo;bankers&rdquo;.</li>
          <li>On its own our model overrated the legs it picked, so where a bookmaker has priced a market, Scorivo averages
            the two. That made the &ldquo;most likely&rdquo; accas honest in the backtest.</li>
          <li>Only matches that haven&apos;t kicked off are used. Picks update every six hours with new data and prices.</li>
        </ul>
      </Section>

      <Section id="safer" title="Before you bet">
        <ul className="flex max-w-prose list-disc flex-col gap-3 pl-10">
          <li>18+ only. Scorivo doesn&apos;t take bets and isn&apos;t paid by bookmakers.</li>
          <li>Accumulators are the bets bookmakers earn most from, because the margin is charged on every leg. Every
            setting we tested lost money over time.</li>
          <li>Decide your limit before you start, only stake what you can afford to lose, and never chase losses.</li>
          <li>
            Free, confidential help:{" "}
            <a href="https://www.begambleaware.org" rel="noopener noreferrer" target="_blank"
               className="underline underline-offset-4 hover:text-text-accent">
              BeGambleAware.org<span className="sr-only"> (opens in a new tab)</span>
            </a>{" "}
            or the National Gambling Helpline on <a href="tel:08088020133" className="tabular underline underline-offset-4 hover:text-text-accent">0808 8020 133</a>.
          </li>
        </ul>
      </Section>
    </>
  );
}

type S = ReturnType<typeof settingsFrom>;
const FIELD = "flex flex-col gap-3 text-sm";
const SELECT = "motion-colors min-h-[44px] rounded-pill border border-border-strong bg-surface-base px-9 text-text-primary hover:bg-surface-hover";
const CHECK = "flex min-h-[44px] cursor-pointer items-center gap-5 rounded-pill border border-border-subtle px-8 hover:bg-surface-hover has-[:checked]:border-border-strong";

function summary(s: S, leagues: LeagueSummary[]) {
  const league = leagues.find((l) => l.code === s.league);
  return [
    s.mode === "target" ? `Target odds ${s.target}` : `${s.legs} most likely legs`,
    `each leg ${pct(s.min_p)}+`,
    s.markets.length === GROUPS.length ? "all markets" : GROUPS.filter((g) => s.markets.includes(g.key)).map((g) => g.label.toLowerCase()).join(", "),
    league ? league.name : "all leagues",
    ...(s.days > 1 ? [`${s.days} days`] : []),
    ...(s.priced_only ? ["bookmaker prices only"] : []),
  ].join(" · ");
}

function Settings({ s, date, leagues }: { s: S; date?: string; leagues: LeagueSummary[] }) {
  const targets = TARGETS.includes(s.target) ? TARGETS : [...TARGETS, s.target].sort((a, b) => a - b);
  return (
    <details className="group rounded-card border border-border-subtle bg-surface-card">
      <summary className="motion-colors flex min-h-[56px] cursor-pointer list-none flex-wrap items-center justify-between gap-x-8 gap-y-3 rounded-card px-9 py-5 hover:bg-surface-hover [&::-webkit-details-marker]:hidden">
        <span className="flex flex-col">
          <span className="text-xs text-text-tertiary">Settings</span>
          <span className="text-sm font-semibold">{summary(s, leagues)}</span>
        </span>
        <span className="inline-flex min-h-[44px] items-center rounded-pill border border-border-strong px-9 text-sm font-semibold">
          <span className="group-open:hidden">Change</span><span className="hidden group-open:inline">Close</span>
        </span>
      </summary>
    <form action="/acca" aria-label="Acca settings"
          className="flex flex-col gap-9 border-t border-border-subtle p-9 md:p-10">
      {date && <input type="hidden" name="date" value={date} />}
      <fieldset className="flex flex-col gap-5">
        <legend className="mb-5 text-sm text-text-tertiary">Build for</legend>
        <div className="flex flex-wrap gap-5">
          <label className={CHECK}>
            <input type="radio" name="mode" value="target" defaultChecked={s.mode === "target"} className="size-[18px] accent-surface-raised" />
            <span><span className="font-semibold">Target odds</span> <span className="text-text-tertiary">best chance at your odds</span></span>
          </label>
          <label className={CHECK}>
            <input type="radio" name="mode" value="likely" defaultChecked={s.mode === "likely"} className="size-[18px] accent-surface-raised" />
            <span><span className="font-semibold">Most likely legs</span> <span className="text-text-tertiary">surest picks, any odds</span></span>
          </label>
        </div>
      </fieldset>

      <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-5">
        <label className={FIELD}>
          <span className="text-text-tertiary">Target odds</span>
          <select name="target" defaultValue={String(s.target)} className={SELECT}>
            {targets.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </label>
        <label className={FIELD}>
          <span className="text-text-tertiary">Legs (most likely)</span>
          <select name="legs" defaultValue={String(s.legs)} className={SELECT}>
            {Array.from({ length: 9 }, (_, i) => i + 2).map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
        <label className={FIELD}>
          <span className="text-text-tertiary">Each leg at least</span>
          <select name="min_p" defaultValue={String(s.min_p)} className={SELECT}>
            {[...new Set([...MIN_CHANCES, s.min_p])].sort().map((p) => <option key={p} value={p}>{pct(p)} likely</option>)}
          </select>
        </label>
        <label className={FIELD}>
          <span className="text-text-tertiary">Matches from</span>
          <select name="days" defaultValue={String(s.days)} className={SELECT}>
            <option value="1">This day</option>
            <option value="2">This day + next</option>
            <option value="3">3 days</option>
          </select>
        </label>
        <label className={FIELD}>
          <span className="text-text-tertiary">League</span>
          <select name="league" defaultValue={s.league ?? ""} className={SELECT}>
            <option value="">All leagues</option>
            {leagues.map((l) => <option key={l.code} value={l.code}>{l.country}: {l.name}</option>)}
          </select>
        </label>
      </div>

      <fieldset className="flex flex-col gap-5">
        <legend className="mb-5 text-sm text-text-tertiary">Markets</legend>
        <div className="flex flex-wrap gap-5">
          {GROUPS.map((g) => (
            <label key={g.key} className={CHECK}>
              <input type="checkbox" name="markets" value={g.key} defaultChecked={s.markets.includes(g.key)}
                     className="size-[18px] accent-surface-raised" />
              <span><span className="font-semibold">{g.label}</span> <span className="text-text-tertiary">{g.note}</span></span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="flex flex-wrap items-center justify-between gap-8">
        <label className={CHECK}>
          <input type="checkbox" name="priced_only" value="true" defaultChecked={s.priced_only} className="size-[18px] accent-surface-raised" />
          <span><span className="font-semibold">Only legs with a bookmaker price</span> <span className="text-text-tertiary">no estimates</span></span>
        </label>
        <button type="submit"
                className="motion-colors inline-flex min-h-[44px] items-center rounded-pill bg-surface-raised px-11 font-semibold text-text-secondary hover:bg-surface-strong hover:text-text-inverse active:bg-surface-card active:text-text-primary">
          Build acca
        </button>
      </div>
    </form>
    </details>
  );
}

function Empty({ view, keep }: { view: AccaView; keep: Record<string, string> }) {
  const st = view.settings;
  const next = view.strip.find((d) => d.date > view.date && d.count > 0);
  const message = {
    no_matches: view.review ? "There were no matches in this window." : "No matches left to back in this window.",
    no_legs: `No leg reaches your minimum of ${pct(st.min_p)} in the markets you picked. Lower the minimum or add markets.`,
    target_unreachable: `No combination of up to 10 legs, each at least ${pct(st.min_p)} likely, reaches odds of ${st.target}. Lower the target or the minimum chance, or add another day.`,
    too_few_legs: "Fewer than two matches have a leg that qualifies. Lower the minimum chance or add markets.",
  }[view.reason ?? "no_matches"];
  return (
    <div className="flex flex-col items-start gap-8 rounded-card border border-border-subtle bg-surface-card p-10">
      <p className="max-w-prose text-text-tertiary">{message}</p>
      {view.reason === "no_matches" && next && (
        <Link href={`/acca?${new URLSearchParams({ ...keep, date: next.date })}`}
              className="motion-colors inline-flex min-h-[44px] items-center rounded-pill bg-surface-raised px-10 font-semibold text-text-secondary hover:bg-surface-strong hover:text-text-inverse">
          Next matches: {weekdayShort(next.date)} {dayMonth(next.date)} ({next.count})
        </Link>
      )}
    </div>
  );
}

function Backtest({ view }: { view: AccaView }) {
  const b = view.backtest;
  const st = view.settings;
  if (!b) {
    return (
      <Section id="record" title="Honest check">
        <p className="max-w-prose text-text-tertiary">
          {st.markets.some((g) => g === "result" || g === "goals")
            ? "No past day had legs that fit these settings, so there is nothing to test. Try a lower target or minimum chance."
            : "These settings can't be tested: we have no past bookmaker prices for double chance or both teams to score. Add match result or total goals to see a backtest."}
        </p>
      </Section>
    );
  }
  const verdict = b.hit_rate < b.expected_hit_rate - 0.01
    ? `Scorivo expected ${pct(b.expected_hit_rate, 1)}, so it was too optimistic about accas like this.`
    : `Scorivo expected ${pct(b.expected_hit_rate, 1)}, so its chances were about right.`;
  return (
    <Section id="record" title="Honest check: how these settings did"
             intro={`One acca a day, built the same way from ${shortDate(b.first)} to ${shortDate(b.last)} with walk-forward predictions (each made using only earlier matches) and real average bookmaker prices.`}>
      <p className="max-w-prose text-xl">
        {b.won.toLocaleString("en-GB")} of {b.accas.toLocaleString("en-GB")} accas landed ({pct(b.hit_rate, 1)}, {oneIn(b.hit_rate)}).{" "}
        {verdict} Staking 1 unit on each would have {b.profit_units >= 0 ? "made" : "lost"}{" "}
        {Math.abs(b.profit_units).toLocaleString("en-GB", { maximumFractionDigits: 1 })} units ({pct(Math.abs(b.roi), 0)} of
        what was staked).
      </p>
      <div className="grid grid-cols-2 gap-8 lg:grid-cols-4">
        <StatTile label="Landed" value={pct(b.hit_rate, 1)} note={`${b.won} of ${b.accas} · median odds ${b.median_odds.toFixed(2)}`} />
        <StatTile label="Scorivo expected" value={pct(b.expected_hit_rate, 1)} note="Average chance it gave" />
        <StatTile label="Bookmaker expected" value={b.market_hit_rate != null ? pct(b.market_hit_rate, 1) : "–"} note="From its prices, margin removed" />
        <StatTile label="Return" value={`${b.roi > 0 ? "+" : "−"}${pct(Math.abs(b.roi), 0)}`}
                  note={`Longest losing run: ${b.longest_losing_run} days`} />
      </div>
      <ProfitChart data={b.cumulative} />
      <div className="overflow-x-auto">
        <table className="tabular w-full min-w-[520px] text-left text-sm">
          <caption className="mb-5 text-left text-sm font-semibold">Last {b.recent.length} accas</caption>
          <thead className="text-xs text-text-tertiary">
            <tr className="border-b border-border-subtle">
              <th scope="col" className="py-5 pr-8 font-normal">Day</th>
              <th scope="col" className="py-5 pr-8 text-right font-normal">Legs</th>
              <th scope="col" className="py-5 pr-8 text-right font-normal">Odds</th>
              <th scope="col" className="py-5 pr-8 text-right font-normal">Scorivo chance</th>
              <th scope="col" className="py-5 font-normal">Result</th>
            </tr>
          </thead>
          <tbody>
            {b.recent.map((r) => (
              <tr key={r.date} className="border-b border-border-subtle last:border-0">
                <th scope="row" className="py-5 pr-8 font-normal">{windowLabel({ date: r.date, days: 1 })}</th>
                <td className="py-5 pr-8 text-right">{r.legs}</td>
                <td className="py-5 pr-8 text-right">{r.odds.toFixed(2)}</td>
                <td className="py-5 pr-8 text-right">{pct(r.chance, 1)}</td>
                <td className="py-5">
                  <span className="flex items-center gap-4"><HitMark hit={r.won} />{r.won ? "Landed" : "Lost"}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="max-w-prose text-sm text-text-tertiary">
        The test uses only legs with real past prices (match result and over/under 2.5 goals), so it covers part of what
        the builder can pick today. Past results don&apos;t guarantee future ones.
      </p>
    </Section>
  );
}
