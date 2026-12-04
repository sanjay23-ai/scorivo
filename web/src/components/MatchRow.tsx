import Link from "next/link";
import type { ReactNode } from "react";

import { HitMark } from "@/components/HitMark";
import { ProbabilityBar } from "@/components/ProbabilityBar";
import type { MatchCard } from "@/lib/api";
import { kickoffTime, pct, topPick } from "@/lib/format";
import { matchState, STATE_LABEL } from "@/lib/live";

const RESULT_KEY = { H: "home", D: "draw", A: "away" } as const;
const CELLS = [
  { key: "home", short: "1", label: "Home win" },
  { key: "draw", short: "X", label: "Draw" },
  { key: "away", short: "2", label: "Away win" },
] as const;

/**
 * One match in a list, SofaScore-style: time, teams, score, then the model's 1 / X / 2.
 * The model's top pick is the cream cell; the market's price sits under each number when there is one.
 * Until the verified result arrives, the live score, the final score or "Postponed" come from ESPN.
 */
export function MatchRow({ m }: { m: MatchCard }) {
  const p = m.prediction;
  const pick = p ? topPick(p) : null;
  const { live, score, final, result } = matchState(m);
  const winner = final ? result : null;
  const hit = final && pick != null && result != null && RESULT_KEY[result] === pick;
  const playing = live?.state === "live";
  const other = live && live.state !== "live" && live.state !== "finished" ? STATE_LABEL[live.state] : null;

  return (
    <Link href={`/matches/${m.id}`}
          className="motion-colors grid grid-cols-[52px_1fr_auto] items-center gap-x-8 gap-y-5 px-9 py-7 hover:bg-surface-hover active:bg-surface-card md:grid-cols-[60px_1fr_auto_244px]">
      <span className="tabular flex flex-col text-xs text-text-tertiary">
        {final ? (
          <><span className="font-semibold text-text-primary">FT</span><span>{kickoffTime(m.kickoff)}</span></>
        ) : playing ? (
          <>
            <span className="flex items-center gap-2 font-semibold text-text-primary">
              <span aria-hidden className="inline-block size-4 rounded-pill bg-surface-raised motion-safe:animate-pulse" />
              <span className="sr-only">Live, </span>{live.detail || "Live"}
            </span>
            <span>{kickoffTime(m.kickoff)}</span>
          </>
        ) : other ? (
          <>
            <abbr title={other.long} className="font-semibold text-text-primary no-underline">
              <span aria-hidden>{other.short}</span><span className="sr-only">{other.long}</span>
            </abbr>
            <span>{kickoffTime(m.kickoff)}</span>
          </>
        ) : (
          <>
            <span className="text-sm text-text-primary">{kickoffTime(m.kickoff)}</span>
            {m.status === "awaiting_result" && <span>Pending</span>}
          </>
        )}
      </span>

      <span className="flex min-w-0 flex-col">
        <span className={`truncate ${winner === "A" ? "text-text-tertiary" : ""} ${winner === "H" ? "font-semibold" : ""}`}>
          {m.home.name}
        </span>
        <span className="sr-only"> v </span>
        <span className={`truncate ${winner === "H" ? "text-text-tertiary" : ""} ${winner === "A" ? "font-semibold" : ""}`}>
          {m.away.name}
        </span>
      </span>

      <span className={`tabular flex flex-col items-end font-semibold ${final || playing ? "" : "text-text-tertiary"}`}
            aria-label={score ? `${playing ? "Live score" : "Score"} ${score.home}–${score.away}` : undefined}>
        {score ? (<><span aria-hidden>{score.home}</span><span aria-hidden>{score.away}</span></>) : null}
      </span>

      <span className="col-span-3 flex items-center gap-5 md:col-span-1">
        {p ? (
          <span className="flex flex-1 flex-col gap-3">
            <span className="sr-only">Model:</span>
            <span className="grid grid-cols-3 gap-3">
              {CELLS.map((c) => {
                const top = c.key === pick;
                const market = m.market?.[`p_${c.key}`];
                return (
                  <span key={c.key}
                        className={`tabular flex flex-col items-center rounded-mark px-3 py-2 ${top
                          ? "bg-surface-strong text-text-secondary"
                          : "border border-border-subtle"}`}>
                    <span className="flex items-baseline gap-3">
                      <span aria-hidden className={`text-xs ${top ? "" : "text-text-tertiary"}`}>{c.short}</span>
                      <span className="sr-only">{c.label}</span>
                      <span className="text-sm font-semibold">{pct(p[`p_${c.key}`])}</span>
                      {top && <span className="sr-only">(model&apos;s pick)</span>}
                    </span>
                    {market != null && (
                      <span className={`text-xs ${top ? "" : "text-text-tertiary"}`}>
                        <span className="sr-only">market </span><span aria-hidden>mkt </span>{pct(market)}
                      </span>
                    )}
                  </span>
                );
              })}
            </span>
            <ProbabilityBar home={p.p_home} draw={p.p_draw} away={p.p_away} size="hair" />
          </span>
        ) : (
          <span className="flex-1 text-xs text-text-tertiary">No prediction published before kick-off</span>
        )}
        {final && p && (
          <span className="flex w-[20px] justify-center">
            <HitMark hit={hit} />
            <span className="sr-only">{hit ? "Model's pick was right" : "Model's pick was wrong"}</span>
          </span>
        )}
      </span>
    </Link>
  );
}

/** A titled list of match rows: a league on the day view, a day on a league page. */
export function MatchGroup({ id, title, eyebrow, action, matches, headingLevel = 2 }: {
  id: string; title: ReactNode; eyebrow?: ReactNode; action?: ReactNode; matches: MatchCard[]; headingLevel?: 2 | 3;
}) {
  const H = headingLevel === 2 ? "h2" : "h3";
  return (
    <section aria-labelledby={id} className="overflow-hidden rounded-card border border-border-subtle bg-surface-card">
      <header className="flex min-h-[56px] items-center justify-between gap-8 border-b border-border-subtle px-9 py-4">
        <H id={id} className="flex flex-col">
          {eyebrow && <span className="text-xs text-text-tertiary">{eyebrow}</span>}
          <span className="font-semibold">{title}</span>
        </H>
        {action}
      </header>
      <ul className="divide-y divide-border-subtle">
        {matches.map((m) => <li key={m.id}><MatchRow m={m} /></li>)}
      </ul>
    </section>
  );
}

/** One league's matches on the day view, linking through to the league page. */
export function LeagueBlock({ code, name, country, matches }: { code: string; name: string; country: string; matches: MatchCard[] }) {
  return (
    <MatchGroup id={`league-${code}`} title={name} eyebrow={country} matches={matches}
                action={
                  <Link href={`/leagues/${code}`}
                        className="motion-colors inline-flex min-h-[44px] shrink-0 items-center rounded-pill px-8 text-sm text-text-tertiary hover:bg-surface-hover hover:text-text-primary">
                    Table &amp; fixtures<span className="sr-only">: {name}</span> ›
                  </Link>
                } />
  );
}
