import type { Metadata } from "next";
import Link from "next/link";

import { CalibrationChart } from "@/components/charts/CalibrationChart";
import { VIZ } from "@/components/charts/common";
import { RollingLogLossChart } from "@/components/charts/RollingLogLossChart";
import { HitMark } from "@/components/HitMark";
import { Section } from "@/components/Section";
import { StatTile } from "@/components/StatTile";
import { api, type TrackRecord } from "@/lib/api";
import { pct, shortDate } from "@/lib/format";

export const metadata: Metadata = { title: "Track record" };

const MARKETS: Record<string, string> = {
  "1x2": "Match result", ou25: "Over/Under 2.5", btts: "Both teams score", ou15: "Over/Under 1.5",
  ou35: "Over/Under 3.5", h1_ou05: "1st half 0.5", h1_ou15: "1st half 1.5", h2_ou05: "2nd half 0.5", h2_ou15: "2nd half 1.5",
};

function verdict(t: TrackRecord): string {
  if (!t.bookmaker || !t.model_on_market_subset) {
    return `No free bookmaker feed covers this market yet, so it is judged on calibration alone: when the model says 60%, does it happen about 60% of the time?`;
  }
  const gap = t.model_on_market_subset.log_loss - t.bookmaker.log_loss;
  const n = t.bookmaker.n.toLocaleString("en-GB");
  if (gap < -0.002) return `Over ${n} matches the model beat the bookmaker's closing prices (log loss ${gap.toFixed(3)} lower).`;
  if (gap <= 0.01) return `Over ${n} matches the model is within ${gap.toFixed(3)} log loss of the bookmaker's closing prices: close to the market, not ahead of it.`;
  return `Over ${n} matches the bookmaker is still ahead by ${gap.toFixed(3)} log loss. Closing that gap is the next modelling milestone.`;
}

type Props = { searchParams: Promise<{ market?: string; league?: string }> };

export default async function TrackRecordPage({ searchParams }: Props) {
  const params = await searchParams;
  const market = params.market && params.market in MARKETS ? params.market : "1x2";
  const leagues = await api.leagues();
  const league = leagues.find((l) => l.code === params.league?.toUpperCase())?.code;
  const t = await api.trackRecord(market, league);
  const is1x2 = market === "1x2";
  const marketHref = (key: string) => `/track-record?market=${key}${league ? `&league=${league}` : ""}`;

  const calibration = is1x2
    ? [
        { key: "home", label: "Home win", color: VIZ.home, buckets: t.calibration.home },
        { key: "draw", label: "Draw", color: VIZ.draw, buckets: t.calibration.draw },
        { key: "away", label: "Away win", color: VIZ.away, buckets: t.calibration.away },
      ]
    : [{ key: "yes", label: t.label, color: VIZ.model, buckets: t.calibration.yes }];

  return (
    <>
      <header className="flex flex-col gap-5">
        <h1 className="text-4xl font-semibold">Track record{t.league ? `: ${t.league.name}, ${t.league.country}` : ""}</h1>
        <p className="max-w-prose text-text-tertiary">
          Every prediction scored against what happened{t.league ? "" : `, across all ${leagues.length} leagues`}.{" "}
          {t.counts.live ? `${t.counts.live.toLocaleString("en-GB")} were published before kick-off; ` : "None published live have been settled yet; "}
          {(t.counts.backtest ?? 0).toLocaleString("en-GB")} are walk-forward predictions, each made with only the matches
          played before it.
        </p>
      </header>

      <form action="/track-record" className="flex flex-wrap items-end gap-5">
        <input type="hidden" name="market" value={market} />
        <label className="flex flex-col gap-3 text-sm">
          <span className="text-text-tertiary">League</span>
          <select name="league" defaultValue={league ?? ""}
                  className="motion-colors min-h-[44px] rounded-pill border border-border-strong bg-surface-base px-9 text-text-primary hover:bg-surface-hover">
            <option value="">All leagues</option>
            {leagues.map((l) => <option key={l.code} value={l.code}>{l.country}: {l.name}</option>)}
          </select>
        </label>
        <button type="submit"
                className="motion-colors inline-flex min-h-[44px] items-center rounded-pill bg-surface-raised px-10 text-sm font-semibold text-text-secondary hover:bg-surface-strong hover:text-text-inverse active:bg-surface-card active:text-text-primary">
          Show
        </button>
      </form>

      <nav aria-label="Markets">
        <ul className="flex gap-4 overflow-x-auto pb-5">
          {Object.entries(MARKETS).map(([key, label]) => (
            <li key={key} className="shrink-0">
              <Link href={marketHref(key)} aria-current={key === market ? "page" : undefined}
                    className={`motion-colors inline-flex min-h-[44px] items-center rounded-pill px-9 text-sm font-semibold ${key === market
                      ? "bg-surface-raised text-text-secondary"
                      : "border border-border-strong hover:bg-surface-hover"} active:bg-surface-card`}>
                {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>

      <p className="max-w-prose text-xl">{verdict(t)}</p>

      <div className="grid grid-cols-2 gap-8 lg:grid-cols-4">
        <StatTile label="Model log loss" value={t.model.log_loss.toFixed(3)} note={`${t.model.n.toLocaleString("en-GB")} matches · lower is better`} />
        {t.bookmaker
          ? <StatTile label="Bookmaker log loss" value={t.bookmaker.log_loss.toFixed(3)} note="Average closing price, margin removed" />
          : <StatTile label="Brier score" value={t.model.brier.toFixed(3)} note="Lower is better" />}
        {is1x2 && t.model.rps != null
          ? <StatTile label="Ranked probability score" value={t.model.rps.toFixed(3)} note={t.bookmaker?.rps != null ? `Bookmaker ${t.bookmaker.rps.toFixed(3)}` : undefined} />
          : <StatTile label="Brier score" value={t.model.brier.toFixed(3)} note={t.bookmaker ? `Bookmaker ${t.bookmaker.brier.toFixed(3)}` : "Lower is better"} />}
        <StatTile label="Top pick right" value={pct(t.model.accuracy)}
                  note={t.bookmaker ? `Bookmaker ${pct(t.bookmaker.accuracy)} · not the headline` : "Shown, never the headline"} />
      </div>

      <Section id="rolling" title="Log loss over time" intro="Average over the last 100 matches at each point.">
        <RollingLogLossChart data={t.rolling_log_loss} />
      </Section>

      <Section id="calibration" title="Calibration" intro="Predictions grouped into 10-point buckets.">
        <CalibrationChart series={calibration} />
      </Section>

      {t.roi && (
        <Section id="roi" title="Simulated betting return"
                 intro="A stress test, not advice. It shows whether the model finds prices the market got wrong.">
          <p>
            Rule: {t.roi.rule}. {t.roi.bets.toLocaleString("en-GB")} bets, {t.roi.profit_units > 0 ? "+" : ""}
            {t.roi.profit_units} units, return {t.roi.roi != null ? pct(t.roi.roi, 1) : "–"}. Bookmaker margins make a
            negative number the normal result.
          </p>
        </Section>
      )}

      <Section id="recent" title="Latest predictions v results">
        <RecentTable t={t} is1x2={is1x2} />
      </Section>
    </>
  );
}

function RecentTable({ t, is1x2 }: { t: TrackRecord; is1x2: boolean }) {
  const label = is1x2 ? ["Home win", "Draw", "Away win"] : ["No", "Yes"];
  return (
    <div className="overflow-x-auto">
      <table className="tabular w-full min-w-[760px] text-left text-sm">
        <caption className="sr-only">Latest {t.recent.length} predictions against results for {t.label}</caption>
        <thead className="text-xs text-text-tertiary">
          <tr className="border-b border-border-subtle">
            <th scope="col" className="py-5 pr-8 font-normal">Date</th>
            <th scope="col" className="py-5 pr-8 font-normal">League</th>
            <th scope="col" className="py-5 pr-8 font-normal">Match</th>
            <th scope="col" className="py-5 pr-8 font-normal">Score</th>
            <th scope="col" className="py-5 pr-8 text-right font-normal">{is1x2 ? "Model H / D / A" : "Model (yes)"}</th>
            <th scope="col" className="py-5 pr-8 text-right font-normal">{is1x2 ? "Market H / D / A" : "Market (yes)"}</th>
            <th scope="col" className="py-5 font-normal">Outcome</th>
          </tr>
        </thead>
        <tbody>
          {t.recent.map((r) => {
            const model = Array.isArray(r.model) ? r.model : [1 - r.model, r.model];
            const fmt = (v: number | number[] | null) =>
              v == null ? "–" : Array.isArray(v) ? v.map((x) => pct(x)).join(" / ") : pct(v);
            const hit = model.indexOf(Math.max(...model)) === r.outcome;
            return (
              <tr key={r.id} className="border-b border-border-subtle last:border-0">
                <td className="py-5 pr-8 text-text-tertiary">{shortDate(r.kickoff)}</td>
                <td className="py-5 pr-8 text-text-tertiary">{r.league.name}, {r.league.country}</td>
                <td className="py-5 pr-8">
                  <Link href={`/matches/${r.id}`} className="underline-offset-4 hover:underline">{r.home.short} v {r.away.short}</Link>
                </td>
                <td className="py-5 pr-8">{r.score.home}–{r.score.away}</td>
                <td className="py-5 pr-8 text-right">{fmt(r.model)}</td>
                <td className="py-5 pr-8 text-right text-text-tertiary">{fmt(r.market)}</td>
                <td className="py-5">
                  <span className="flex items-center gap-4">
                    <HitMark hit={hit} />
                    {label[r.outcome]}<span className="sr-only">{hit ? ", model's top pick" : ", not the model's top pick"}</span>
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
