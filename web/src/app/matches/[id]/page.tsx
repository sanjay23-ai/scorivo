import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { Suspense } from "react";

import { Chip } from "@/components/Chip";
import { FollowButton } from "@/components/FollowButton";
import { LiveRefresh } from "@/components/LiveRefresh";
import { MarketTable } from "@/components/MarketTable";
import { OutcomeLegend, ProbabilityBar } from "@/components/ProbabilityBar";
import { ScoreHeatmap } from "@/components/ScoreHeatmap";
import { Section } from "@/components/Section";
import { FormChips } from "@/components/StatTile";
import { api, ApiError, type MatchDetail, type TeamFeatures } from "@/lib/api";
import { dayKey, kickoffDay, kickoffShort, kickoffTime, num, pct, shortDate, topPick } from "@/lib/format";
import { accountsEnabled, currentUser, favourites } from "@/lib/account";
import { matchState, STATE_LABEL, watched } from "@/lib/live";

type Props = { params: Promise<{ id: string }> };

async function load(id: string): Promise<MatchDetail> {
  try {
    return await api.match(id);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const m = await load((await params).id);
  return { title: `${m.home.name} v ${m.away.name}` };
}

function headline(m: MatchDetail): string {
  const p = m.prediction!;
  const pick = topPick(p);
  const share = p[`p_${pick}`];
  const market = m.market?.[`p_${pick}` as const];
  const vs = market != null ? ` The market says ${pct(market)}.` : "";
  if (pick === "draw") return `A draw is the single most likely outcome at ${pct(share)}.${vs}`;
  const team = pick === "home" ? m.home.name : m.away.name;
  return `The model makes ${team} favourites to win at ${pct(share)}.${vs}`;
}

export default async function MatchPage({ params }: Props) {
  const m = await load((await params).id);
  const p = m.prediction;
  const mk = m.markets;
  const { live, score, final } = matchState(m);
  const other = live && live.state !== "live" && live.state !== "finished" ? STATE_LABEL[live.state] : null;

  return (
    <>
      <LiveRefresh matches={watched([m])} />
      <nav aria-label="Breadcrumb">
        <ol className="flex flex-wrap items-center gap-x-5 text-sm text-text-tertiary">
          <li>
            <Link href={`/?date=${dayKey(m.kickoff)}`} className="inline-flex min-h-[44px] items-center underline underline-offset-4 hover:text-text-primary">
              ‹ All matches, {kickoffShort(m.kickoff)}
            </Link>
          </li>
          <li aria-hidden>·</li>
          <li>
            <Link href={`/leagues/${m.league.code}${m.gameweek ? `?gameweek=${m.gameweek}` : ""}`}
                  className="inline-flex min-h-[44px] items-center underline underline-offset-4 hover:text-text-primary">
              {m.league.name}{m.gameweek ? `, gameweek ${m.gameweek}` : ""}
            </Link>
          </li>
        </ol>
      </nav>

      <header className="flex flex-col gap-8">
        <div className="flex flex-wrap items-center gap-5 text-sm text-text-tertiary">
          <span>{m.league.country} · {m.league.name}</span>
          <span aria-hidden>·</span>
          <span>{kickoffDay(m.kickoff)}, {kickoffTime(m.kickoff)} UK</span>
          {final && <Chip tone="strong">Full time</Chip>}
          {live?.state === "live" && <Chip tone="accent"><span className="sr-only">Live, </span>{live.detail || "Live"}</Chip>}
          {other && <Chip>{other.long}</Chip>}
          {m.status === "awaiting_result" && !live && <Chip>Awaiting result</Chip>}
        </div>
        <h1 className="grid grid-cols-[1fr_auto_1fr] items-center gap-8 text-2xl font-semibold md:text-4xl">
          <span className="break-words">{m.home.name}</span>
          <span className="tabular rounded-pill border border-border-strong px-9 py-3 text-xl">
            {score ? `${score.home} – ${score.away}` : "v"}
          </span>
          <span className="break-words text-right">{m.away.name}</span>
        </h1>
        {accountsEnabled && (
          <Suspense fallback={<div className="min-h-[44px]" />}><FollowTeams m={m} /></Suspense>
        )}
        {m.score && <p className="tabular text-center text-sm text-text-tertiary">Half time {m.score.ht_home} – {m.score.ht_away}</p>}
        {live?.score && (
          <p className="text-center text-sm text-text-tertiary">
            {live.state === "live" ? "Live score" : "Score"} from ESPN. The track record counts the result once
            football-data.co.uk confirms it, usually within two days.
          </p>
        )}
        {p && <p className="max-w-prose text-xl">{headline(m)}</p>}
        {p && (
          <p className="text-sm text-text-tertiary">
            {p.source === "live"
              ? `Published ${shortDate(p.as_of)} ${kickoffTime(p.as_of)}, before kick-off. Model ${p.model_version}.`
              : `Walk-forward prediction: made with only matches that kicked off before ${shortDate(p.as_of)}. Model ${p.model_version}.`}
          </p>
        )}
      </header>

      {!p || !mk ? (
        <p className="rounded-card border border-border-subtle p-10 text-text-tertiary">
          {m.status === "scheduled"
            ? "No prediction for this match yet. The model publishes new predictions every six hours."
            : "No prediction was published for this match before kick-off, so there is nothing to show. We never add one afterwards."}
        </p>
      ) : (
        <>
          <Section id="result" title="Match result"
                   intro={m.market?.p_home != null
                     ? `Market = average ${m.market.is_closing ? "closing" : "pre-match"} bookmaker price, margin removed.`
                     : "No bookmaker price yet. Prices usually appear a few days before kick-off."}>
            <ProbabilityBar home={p.p_home} draw={p.p_draw} away={p.p_away} />
            <OutcomeLegend />
            <MarketTable caption="Match result: model versus market" rows={[
              { label: `${m.home.name} win`, model: p.p_home, market: m.market?.p_home },
              { label: "Draw", model: p.p_draw, market: m.market?.p_draw },
              { label: `${m.away.name} win`, model: p.p_away, market: m.market?.p_away },
            ]} />
          </Section>

          <div className="grid gap-11 lg:grid-cols-[3fr_2fr]">
            <Section id="scores" title="Scoreline chances" intro="Every market on this page is summed from this grid, so the numbers always agree.">
              <ScoreHeatmap grid={m.heatmap!} home={m.home.short} away={m.away.short} actual={final ? score : null} />
            </Section>
            <Section id="top" title="Most likely scores">
              <ol className="tabular flex flex-col">
                {m.top_scores!.map((s, i) => (
                  <li key={i} className="flex items-center justify-between border-b border-border-subtle py-5 last:border-0">
                    <span>{m.home.short} {s.home}–{s.away} {m.away.short}</span>
                    <span className="font-semibold">{pct(s.p, 1)}</span>
                  </li>
                ))}
              </ol>
              <p className="text-sm text-text-tertiary">
                Even the likeliest score happens less than one time in {Math.max(2, Math.floor(1 / m.top_scores![0].p))}.
              </p>
            </Section>
          </div>

          <div className="grid gap-11 lg:grid-cols-2">
            <Section id="goals" title="Goals"
                     intro={`Expected goals: ${m.home.short} ${num(mk.xg.home, 2)}, ${m.away.short} ${num(mk.xg.away, 2)}, total ${num(mk.xg.total, 2)}.`}>
              <MarketTable caption="Goals markets: model versus market" rows={[
                { label: "Over 1.5 goals", model: mk.total.over15 },
                { label: "Over 2.5 goals", model: mk.total.over25, market: m.market?.p_over25 },
                { label: "Over 3.5 goals", model: mk.total.over35 },
                { label: "Both teams score", model: mk.btts.yes },
              ]} />
            </Section>
            <Section id="halves" title="1st half v 2nd half" intro="Each half has its own model. More goals usually come after the break.">
              <HalfTable mk={mk} home={m.home.short} away={m.away.short} />
            </Section>
          </div>

          {m.features && (
            <Section id="features" title="Key numbers going in" intro="Calculated from matches played before kick-off only.">
              <FeatureTable home={m.home.name} away={m.away.name} h={m.features.home} a={m.features.away} />
            </Section>
          )}
        </>
      )}
    </>
  );
}

function HalfTable({ mk, home, away }: { mk: NonNullable<MatchDetail["markets"]>; home: string; away: string }) {
  const rows: [string, (h: typeof mk.h1) => string][] = [
    [`${home} expected goals`, (h) => num(h.xg_home)],
    [`${away} expected goals`, (h) => num(h.xg_away)],
    ["Over 0.5 goals", (h) => pct(h.over05)],
    ["Over 1.5 goals", (h) => pct(h.over15)],
  ];
  return (
    <table className="tabular w-full text-sm">
      <caption className="sr-only">First half versus second half</caption>
      <thead className="text-xs text-text-tertiary">
        <tr className="border-b border-border-subtle">
          <th scope="col" className="py-5 text-left font-normal"><span className="sr-only">Measure</span></th>
          <th scope="col" className="py-5 text-right font-normal">1st half</th>
          <th scope="col" className="py-5 text-right font-normal">2nd half</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([label, f]) => (
          <tr key={label} className="border-b border-border-subtle last:border-0">
            <th scope="row" className="py-5 text-left font-normal">{label}</th>
            <td className="py-5 text-right font-semibold">{f(mk.h1)}</td>
            <td className="py-5 text-right font-semibold">{f(mk.h2)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function FeatureTable({ home, away, h, a }: { home: string; away: string; h: TeamFeatures; a: TeamFeatures }) {
  const useXg = h.xg_for_5 != null && a.xg_for_5 != null;
  const rows: [string, (t: TeamFeatures) => React.ReactNode][] = [
    ["Form (last 5)", (t) => <FormChips form={t.form} />],
    ["Elo rating", (t) => num(t.elo, 0)],
    ["Goals for / against (last 5)", (t) => `${num(t.goals_for_5, 1)} / ${num(t.goals_against_5, 1)}`],
    useXg
      ? ["xG for / against (last 5)", (t) => `${num(t.xg_for_5, 2)} / ${num(t.xg_against_5, 2)}`]
      : ["Shots on target for / against (last 5)", (t) => `${num(t.shots_on_target_for_5, 1)} / ${num(t.shots_on_target_against_5, 1)}`],
    ["Days since last match", (t) => t.rest_days ?? "–"],
    ["Promoted this season", (t) => (t.promoted ? "Yes" : "No")],
  ];
  return (
    <div className="overflow-x-auto">
      <table className="tabular w-full text-sm">
        <caption className="sr-only">Team numbers before kick-off</caption>
        <thead className="text-xs text-text-tertiary">
          <tr className="border-b border-border-subtle">
            <th scope="col" className="py-5 text-left font-normal"><span className="sr-only">Measure</span></th>
            <th scope="col" className="py-5 pl-8 text-left font-normal">{home}</th>
            <th scope="col" className="py-5 pl-8 text-left font-normal">{away}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, f]) => (
            <tr key={label} className="border-b border-border-subtle last:border-0">
              <th scope="row" className="py-5 text-left font-normal text-text-tertiary">{label}</th>
              <td className="py-5 pl-8">{f(h)}</td>
              <td className="py-5 pl-8">{f(a)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Follow either side. Reads the session, so it streams in after the page. */
async function FollowTeams({ m }: { m: MatchDetail }) {
  const [user, teams] = await Promise.all([currentUser(), favourites()]);
  const ids = new Set(teams?.map((t) => t.team_id));
  return (
    <div className="flex flex-wrap items-center justify-between gap-5">
      {[m.home, m.away].map((t) => (
        <FollowButton key={t.id} team={{ id: t.id, name: t.name, league: m.league.code }} following={ids.has(t.id)}
                      signedIn={user != null} variant="pill" />
      ))}
    </div>
  );
}
