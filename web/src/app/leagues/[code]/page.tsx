import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { notFound } from "next/navigation";

import { GameweekNav } from "@/components/GameweekNav";
import { MatchGroup } from "@/components/MatchRow";
import { Section } from "@/components/Section";
import { FollowableStandings, StandingsTable } from "@/components/StandingsTable";
import { accountsEnabled } from "@/lib/account";
import { StatTile } from "@/components/StatTile";
import { api, ApiError, type LeagueDetail, type MatchCard } from "@/lib/api";
import { dayKey, kickoffDay } from "@/lib/format";

type Props = { params: Promise<{ code: string }>; searchParams: Promise<{ gameweek?: string }> };

async function load(code: string, gameweek?: string): Promise<LeagueDetail> {
  const gw = gameweek == null ? undefined : Number(gameweek);
  if (gw !== undefined && !Number.isInteger(gw)) notFound();
  try {
    return await api.league(code.toUpperCase(), gw);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const d = await load((await params).code);
  return { title: `${d.league.name} predictions` };
}

const season = (s: string) => s.replace("-", "/");

function byDay(matches: MatchCard[]) {
  const days = new Map<string, MatchCard[]>();
  for (const m of matches) days.set(dayKey(m.kickoff), [...(days.get(dayKey(m.kickoff)) ?? []), m]);
  return [...days.entries()];
}

export default async function LeaguePage({ params, searchParams }: Props) {
  const { code } = await params;
  const d = await load(code, (await searchParams).gameweek);
  const { league, backtest } = d;
  const base = `/leagues/${league.code}`;
  const r = backtest?.["1x2"];

  return (
    <>
      <nav aria-label="Breadcrumb">
        <Link href="/leagues" className="inline-flex min-h-[44px] items-center text-sm text-text-tertiary underline underline-offset-4 hover:text-text-primary">
          ‹ All leagues
        </Link>
      </nav>

      <header className="flex flex-col gap-3">
        <p className="text-sm font-semibold text-text-tertiary">{league.country} · {season(d.season)}</p>
        <h1 className="text-4xl font-semibold">{league.name}</h1>
      </header>

      <div className="grid items-start gap-11 lg:grid-cols-[3fr_2fr]">
        <div className="flex min-w-0 flex-col gap-10">
          {d.gameweeks && d.gameweek != null && d.current_gameweek != null ? (
            <>
              <GameweekNav weeks={d.gameweeks} selected={d.gameweek} current={d.current_gameweek} base={base} />
              {d.matches?.length ? byDay(d.matches).map(([key, ms]) => (
                <MatchGroup key={key} id={`day-${key}`} title={kickoffDay(ms[0].kickoff)} headingLevel={3} matches={ms} />
              )) : <Empty>No matches in this gameweek.</Empty>}
            </>
          ) : (
            <>
              {d.upcoming?.length
                ? <MatchGroup id="upcoming" title="Upcoming" eyebrow="Next fixtures we have" matches={d.upcoming} />
                : <Empty>
                    No upcoming fixtures published yet. This league has no season schedule in our data, so matches appear
                    a few days before kick-off, when bookmakers price them.
                  </Empty>}
              {d.recent?.length ? <MatchGroup id="recent" title="Recent results" matches={d.recent} /> : null}
            </>
          )}
        </div>

        <Section id="table" title="Table" intro="From results in our data. Points deductions are not applied.">
          {accountsEnabled ? (
            <Suspense fallback={<StandingsTable rows={d.standings} caption={`${league.name} ${season(d.season)} table`} />}>
              <FollowableStandings rows={d.standings} caption={`${league.name} ${season(d.season)} table`} league={league.code} />
            </Suspense>
          ) : <StandingsTable rows={d.standings} caption={`${league.name} ${season(d.season)} table`} />}
        </Section>
      </div>

      {r && (
        <Section id="record" title="How the model has done here"
                 intro={`Walk-forward backtest: every prediction made with only matches played before it. ${backtest.seasons.length} ${backtest.seasons.length === 1 ? "season" : "seasons"}.`}>
          <div className="grid grid-cols-2 gap-8 lg:grid-cols-4">
            <StatTile label="Model log loss" value={r.model.log_loss.toFixed(3)} note="Match result · lower is better" />
            <StatTile label="Bookmaker log loss" value={r.bookmaker ? r.bookmaker.log_loss.toFixed(3) : "–"} note="Closing price, margin removed" />
            <StatTile label="Matches scored" value={r.model.n.toLocaleString("en-GB")} />
            <StatTile label="Top pick right" value={`${Math.round(r.model.accuracy * 100)}%`} note="Shown, never the headline" />
          </div>
          <div>
            <Link href={`/track-record?league=${league.code}`}
                  className="motion-colors inline-flex min-h-[44px] items-center rounded-pill border border-border-strong px-10 text-sm font-semibold hover:bg-surface-hover active:bg-surface-card">
              Full track record for {league.name} ›
            </Link>
          </div>
        </Section>
      )}
    </>
  );
}

function Empty({ children }: { children: React.ReactNode }) {
  return <p className="rounded-card border border-border-subtle bg-surface-card p-10 text-text-tertiary">{children}</p>;
}
