import type { LiveState, MatchCard } from "@/lib/api";

/** Labels for states other than live and full time. `short` fits the match list's time column. */
export const STATE_LABEL: Record<Exclude<LiveState, "live" | "finished">, { short: string; long: string }> = {
  postponed: { short: "Postp.", long: "Postponed" },
  abandoned: { short: "Aband.", long: "Abandoned" },
  cancelled: { short: "Canc.", long: "Cancelled" },
  suspended: { short: "Susp.", long: "Suspended" },
  delayed: { short: "Delayed", long: "Kick-off delayed" },
};

/**
 * What a match shows: football-data.co.uk's verified result, else ESPN's live or final score.
 * The verified result arrives a day or two later and is the only one the track record counts.
 */
export function matchState(m: MatchCard) {
  const live = m.status === "finished" ? null : m.live;
  const score = m.score ?? live?.score ?? null;
  const final = m.status === "finished" || live?.state === "finished";
  const result = m.result ?? (final && score
    ? score.home > score.away ? "H" : score.home === score.away ? "D" : "A"
    : null);
  return { live, score, final, result } as const;
}

/** The matches a page's LiveRefresh should watch: those without a verified result. */
export function watched(matches: MatchCard[]): { kickoff: string; state: LiveState | null }[] {
  return matches.filter((m) => m.status !== "finished").map((m) => ({ kickoff: m.kickoff, state: m.live?.state ?? null }));
}
