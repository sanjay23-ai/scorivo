import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { AccaTeaser } from "@/components/AccaCard";
import { DateStrip } from "@/components/DateStrip";
import { LeagueFilter } from "@/components/LeagueFilter";
import { LiveRefresh } from "@/components/LiveRefresh";
import { LeagueBlock, MatchGroup } from "@/components/MatchRow";
import { OutcomeLegend } from "@/components/ProbabilityBar";
import { accountsEnabled, favourites } from "@/lib/account";
import { api, ApiError, type AccaView, type DayView, type MatchCard } from "@/lib/api";
import { dayMonth, longDate, weekdayShort } from "@/lib/format";
import { watched } from "@/lib/live";

type Props = { searchParams: Promise<{ date?: string; league?: string }> };

async function load(date?: string, league?: string): Promise<DayView> {
  if (date && !/^\d{4}-\d{2}-\d{2}$/.test(date)) notFound();
  try {
    return await api.day(date, league);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
}

/** The day's Scorivo Acca at the builder's default settings. Optional: the day view never fails because of it. */
async function teaser(view: DayView): Promise<AccaView | null> {
  if (view.total === 0) return null;
  try {
    const a = await api.acca({ date: view.date, league: view.league ?? undefined, backtest: false });
    return a.acca ? a : null;
  } catch {
    return null;
  }
}

export default async function MatchesPage({ searchParams }: Props) {
  const { date, league } = await searchParams;
  const view = await load(date, league);
  const acca = await teaser(view);
  const accaHref = `/acca?${new URLSearchParams({
    ...(view.date !== view.today ? { date: view.date } : {}), ...(view.league ? { league: view.league } : {}),
  })}`.replace(/\?$/, "");
  const leagueCount = view.leagues.length;
  const nextDay = view.days.find((d) => d.date > view.date && d.count > 0);
  const walkForward = view.leagues.some((l) => l.matches.some((m) => m.prediction?.source === "backtest"));

  return (
    <>
      <LiveRefresh matches={watched(view.leagues.flatMap((l) => l.matches))} />
      <header className="flex flex-col gap-5">
        <h1 className="text-4xl font-semibold">
          {view.date === view.today ? "Today" : longDate(view.date)}
          {view.date === view.today && <span className="text-xl font-normal text-text-tertiary"> · {longDate(view.date)}</span>}
        </h1>
        <p className="max-w-prose text-text-tertiary">
          {view.total > 0
            ? `${view.total} ${view.total === 1 ? "match" : "matches"} in ${leagueCount} ${leagueCount === 1 ? "league" : "leagues"}. `
            : ""}
          Our model&apos;s chances of a home win (1), draw (X) and away win (2) for every match. Where bookmakers have priced
          it, their implied chance sits underneath. Times are UK.
        </p>
      </header>

      <DateStrip days={view.days} selected={view.date} today={view.today}
                 params={view.league ? { league: view.league } : {}} />
      {acca && <AccaTeaser view={acca} href={accaHref} />}
      <LeagueFilter view={view} />

      {view.total === 0 ? (
        <div className="flex flex-col items-start gap-8 rounded-card border border-border-subtle bg-surface-card p-10">
          <p className="text-text-tertiary">
            No matches on {longDate(view.date)}{view.league ? " in this league" : " in the leagues we cover"}.
            Leagues without a published schedule only appear a few days before kick-off.
          </p>
          {nextDay && (
            <Link href={`/?date=${nextDay.date}${view.league ? `&league=${view.league}` : ""}`}
                  className="motion-colors inline-flex min-h-[44px] items-center rounded-pill bg-surface-raised px-10 font-semibold text-text-secondary hover:bg-surface-strong hover:text-text-inverse">
              Next matches: {weekdayShort(nextDay.date)} {dayMonth(nextDay.date)} ({nextDay.count})
            </Link>
          )}
        </div>
      ) : (
        <>
          <Key />
          {walkForward && (
            <p className="max-w-prose text-sm text-text-tertiary">
              Some results here are scored against walk-forward predictions: made with only matches played before
              kick-off, but by a backtest rather than published live at the time.
            </p>
          )}
          <div className="flex flex-col gap-10">
            {accountsEnabled && (
              <Suspense fallback={null}><YourTeams matches={view.leagues.flatMap((l) => l.matches)} /></Suspense>
            )}
            {view.leagues.map((l) => (
              <LeagueBlock key={l.code} code={l.code} name={l.name} country={l.country} matches={l.matches} />
            ))}
          </div>
        </>
      )}
    </>
  );
}

function Key() {
  return (
    <div className="flex flex-col gap-5 text-xs text-text-tertiary md:flex-row md:flex-wrap md:items-center md:gap-x-10">
      <span className="flex items-center gap-4">
        <span aria-hidden className="inline-block rounded-mark bg-surface-strong px-4 font-semibold text-text-inverse">55%</span>
        Model&apos;s most likely outcome
      </span>
      <span>mkt = bookmaker&apos;s chance, margin removed</span>
      <span className="flex items-center gap-4">
        <span aria-hidden className="inline-flex size-[20px] items-center justify-center rounded-pill bg-status-good font-semibold text-text-secondary">✓</span>
        <span aria-hidden className="inline-flex size-[20px] items-center justify-center rounded-pill bg-status-critical font-semibold text-text-secondary">✕</span>
        Model&apos;s pick right / wrong
      </span>
      <OutcomeLegend />
    </div>
  );
}

/** The day's matches for teams the signed-in user follows, ahead of the league lists. */
async function YourTeams({ matches }: { matches: MatchCard[] }) {
  const teams = await favourites();
  if (!teams?.length) return null;
  const ids = new Set(teams.map((t) => t.team_id));
  const mine = matches.filter((m) => ids.has(m.home.id) || ids.has(m.away.id));
  if (mine.length === 0) return null;
  return <MatchGroup id="your-teams" title="Your teams" eyebrow="Teams you follow" matches={mine} />;
}
