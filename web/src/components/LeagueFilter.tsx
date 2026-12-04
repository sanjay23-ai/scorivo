import Link from "next/link";

import type { DayView } from "@/lib/api";

const PILL = "motion-colors inline-flex min-h-[44px] shrink-0 items-center gap-4 whitespace-nowrap rounded-pill px-9 text-sm font-semibold";

/** One-row league filter for the day view. Only leagues with matches that day are offered. */
export function LeagueFilter({ view }: { view: DayView }) {
  const href = (league: string | null) => {
    const q = new URLSearchParams();
    if (view.date !== view.today) q.set("date", view.date);
    if (league) q.set("league", league);
    const s = q.toString();
    return s ? `/?${s}` : "/";
  };
  const all = view.available_leagues.reduce((n, l) => n + l.count, 0);
  const names = view.available_leagues.map((l) => l.name);
  const clash = (n: string) => names.indexOf(n) !== names.lastIndexOf(n); // e.g. Championship in England and Scotland
  const items = [
    { code: null, name: "All leagues", count: all },
    ...view.available_leagues.map((l) => ({ ...l, name: clash(l.name) ? `${l.name} (${l.country})` : l.name })),
  ];
  if (items.length <= 2 && !view.league) return null; // nothing to filter

  return (
    <nav aria-label="Filter by league">
      <ul className="flex gap-4 overflow-x-auto pb-5">
        {items.map((l) => {
          const on = (l.code ?? null) === view.league;
          return (
            <li key={l.code ?? "all"}>
              <Link href={href(l.code)} aria-current={on ? "page" : undefined}
                    className={`${PILL} ${on
                      ? "bg-surface-strong text-text-secondary"
                      : "border border-border-strong hover:bg-surface-hover"} active:bg-surface-card`}>
                {l.name}
                <span className={`tabular text-xs ${on ? "" : "text-text-tertiary"}`}>{l.count}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
