import type { Metadata } from "next";
import Link from "next/link";

import { api, type LeagueSummary } from "@/lib/api";
import { kickoffShort, kickoffTime } from "@/lib/format";

export const metadata: Metadata = { title: "Leagues" };

export default async function LeaguesPage() {
  const leagues = await api.leagues();
  const byCountry = new Map<string, LeagueSummary[]>();
  for (const l of leagues) byCountry.set(l.country, [...(byCountry.get(l.country) ?? []), l]);

  return (
    <>
      <header className="flex flex-col gap-5">
        <h1 className="text-4xl font-semibold">Leagues</h1>
        <p className="max-w-prose text-text-tertiary">
          {leagues.length} leagues in {byCountry.size} countries. Each has its own model, refitted every week on that
          league&apos;s results, and its own track record.
        </p>
      </header>

      {[...byCountry.entries()].map(([country, ls]) => (
        <section key={country} aria-labelledby={`c-${country}`} className="flex flex-col gap-8">
          <h2 id={`c-${country}`} className="text-xl font-semibold">{country}</h2>
          <ul className="grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
            {ls.map((l) => (
              <li key={l.code} className="flex flex-col [&>a]:flex-1">
                <Link href={`/leagues/${l.code}`}
                      className="motion-colors flex flex-col gap-5 rounded-card border border-border-subtle bg-surface-card p-9 hover:border-border-strong hover:bg-surface-hover active:bg-surface-card">
                  <span className="text-lg font-semibold">{l.name}</span>
                  <span className="text-sm text-text-tertiary">
                    {l.next_kickoff
                      ? <>Next match {kickoffShort(l.next_kickoff)}, {kickoffTime(l.next_kickoff)} · {l.matches_next_7_days} in the next 7 days</>
                      : "No fixtures published yet"}
                  </span>
                  {l.backtest && (
                    <span className="tabular text-xs text-text-tertiary">
                      Log loss: model {l.backtest.model_log_loss.toFixed(3)}
                      {l.backtest.bookmaker_log_loss != null && <> · bookmaker {l.backtest.bookmaker_log_loss.toFixed(3)}</>}
                      {" "}({l.backtest.n.toLocaleString("en-GB")} matches)
                    </span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}
