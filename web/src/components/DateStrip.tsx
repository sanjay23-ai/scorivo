"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";

import { addDays, dayMonth, weekdayShort } from "@/lib/format";

const PILL = "motion-colors inline-flex min-h-[44px] items-center justify-center rounded-pill px-9 text-sm font-semibold";

/**
 * Day picker: previous / next day plus a strip of the fortnight around the selected date, each with its match count.
 * `params` are kept on every link (league filter, acca settings).
 */
export function DateStrip({ days, selected, today, base = "/", params = {} }: {
  days: { date: string; count: number }[]; selected: string; today: string; base?: string;
  params?: Record<string, string>;
}) {
  const strip = useRef<HTMLOListElement>(null);
  useEffect(() => {
    strip.current?.querySelector<HTMLElement>("[aria-current='date']")?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [selected]);

  const href = (date: string) => {
    const q = new URLSearchParams(params);
    if (date !== today) q.set("date", date);
    const s = q.toString();
    return s ? `${base}?${s}` : base;
  };

  return (
    <nav aria-label="Dates" className="flex flex-col gap-8">
      <div className="flex items-center justify-between gap-8">
        <Link href={href(addDays(selected, -1))} aria-label="Previous day"
              className={`${PILL} border border-border-strong hover:bg-surface-hover active:bg-surface-card`}>‹ Prev</Link>
        {selected !== today ? (
          <Link href={href(today)} className={`${PILL} text-text-tertiary underline underline-offset-4 hover:text-text-primary`}>
            Back to today
          </Link>
        ) : <span aria-hidden />}
        <Link href={href(addDays(selected, 1))} aria-label="Next day"
              className={`${PILL} border border-border-strong hover:bg-surface-hover active:bg-surface-card`}>Next ›</Link>
      </div>
      <ol ref={strip} className="flex snap-x gap-4 overflow-x-auto pb-5">
        {days.map((d) => {
          const on = d.date === selected;
          const label = d.date === today ? "Today" : weekdayShort(d.date);
          return (
            <li key={d.date} className="snap-center">
              <Link href={href(d.date)} aria-current={on ? "date" : undefined}
                    aria-label={`${label} ${dayMonth(d.date)}, ${d.count} ${d.count === 1 ? "match" : "matches"}`}
                    className={`motion-colors flex min-h-[44px] min-w-[72px] flex-col items-center rounded-card px-7 py-4 text-xs ${on
                      ? "bg-surface-raised text-text-secondary"
                      : d.count === 0
                        ? "border border-border-subtle text-text-tertiary hover:border-border-strong"
                        : "border border-border-strong hover:bg-surface-hover"} active:bg-surface-card`}>
                <span className="font-semibold">{label}</span>
                <span>{dayMonth(d.date)}</span>
                <span className={`tabular ${on ? "" : "text-text-tertiary"}`}>{d.count}</span>
              </Link>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
