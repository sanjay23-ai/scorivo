"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";

import type { Gameweek } from "@/lib/api";

const PILL = "motion-colors inline-flex min-h-[44px] items-center justify-center rounded-pill px-9 text-sm font-semibold";

/** Round selector: previous / next plus a scrollable strip of every gameweek. */
export function GameweekNav({ weeks, selected, current, base }: {
  weeks: Gameweek[]; selected: number; current: number; base: string;
}) {
  const strip = useRef<HTMLOListElement>(null);
  useEffect(() => {
    strip.current?.querySelector<HTMLElement>("[aria-current='page']")?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [selected]);

  const first = weeks[0]?.gameweek ?? 1;
  const last = weeks.at(-1)?.gameweek ?? 38;
  return (
    <nav aria-label="Gameweeks" className="flex flex-col gap-8">
      <div className="flex items-center justify-between gap-8">
        <StepLink base={base} to={selected - 1} disabled={selected <= first} label="Previous gameweek" text="‹ Prev" />
        <div className="text-center">
          <h2 className="text-2xl font-semibold">Gameweek {selected}</h2>
          {selected !== current && (
            <Link href={base} className="text-sm text-text-tertiary underline underline-offset-4 hover:text-text-primary">
              Back to current (GW {current})
            </Link>
          )}
        </div>
        <StepLink base={base} to={selected + 1} disabled={selected >= last} label="Next gameweek" text="Next ›" />
      </div>
      <ol ref={strip} className="flex snap-x gap-4 overflow-x-auto pb-5" aria-label="All gameweeks">
        {weeks.map((w) => {
          const on = w.gameweek === selected;
          return (
            <li key={w.gameweek} className="snap-center">
              <Link href={`${base}?gameweek=${w.gameweek}`} aria-current={on ? "page" : undefined}
                    aria-label={`Gameweek ${w.gameweek}, ${w.status.replace("_", " ")}`}
                    className={`${PILL} min-w-[44px] px-7 ${on
                      ? "bg-surface-raised text-text-secondary"
                      : w.status === "finished"
                        ? "border border-border-subtle text-text-tertiary hover:border-border-strong hover:text-text-primary"
                        : "border border-border-strong text-text-primary hover:bg-surface-hover"} active:bg-surface-card`}>
                {w.gameweek}
              </Link>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

function StepLink({ base, to, disabled, label, text }: { base: string; to: number; disabled: boolean; label: string; text: string }) {
  if (disabled) {
    return <span aria-disabled="true" aria-label={label} className={`${PILL} border border-border-subtle text-text-tertiary opacity-60`}>{text}</span>;
  }
  return (
    <Link href={`${base}?gameweek=${to}`} aria-label={label}
          className={`${PILL} border border-border-strong hover:bg-surface-hover active:bg-surface-card`}>
      {text}
    </Link>
  );
}
