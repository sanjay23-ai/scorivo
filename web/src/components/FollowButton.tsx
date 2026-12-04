"use client";

import Link from "next/link";
import { useOptimistic, useState, useTransition } from "react";

import { setFollowing, type TeamRef } from "@/lib/favourites-actions";

/**
 * Star toggle for following a team. "icon" is a 44px star (league tables); "pill" adds the words (match pages,
 * the profile). Signed out, it links to sign-in instead.
 */
export function FollowButton({ team, following, signedIn, variant = "icon" }: {
  team: TeamRef; following: boolean; signedIn: boolean; variant?: "icon" | "pill";
}) {
  const [on, setOn] = useOptimistic(following);
  const [pending, start] = useTransition();
  const [error, setError] = useState<string | null>(null);
  const shape = variant === "pill"
    ? "min-h-[44px] gap-4 rounded-pill border border-border-strong px-8 text-sm font-semibold"
    : "size-[44px] rounded-pill";

  if (!signedIn) {
    return (
      <Link href="/sign-in" title="Sign in to follow teams"
            className={`motion-colors inline-flex shrink-0 items-center justify-center text-text-tertiary hover:bg-surface-hover hover:text-text-primary ${shape}`}>
        <Star filled={false} />
        {variant === "pill" ? <span>Follow<span className="sr-only"> {team.name} (sign in first)</span></span>
          : <span className="sr-only">Sign in to follow {team.name}</span>}
      </Link>
    );
  }

  function toggle() {
    setError(null);
    start(async () => {
      setOn(!on);
      const result = await setFollowing(team, !on);
      if (!result.ok) setError(result.error);
    });
  }

  return (
    <span className="inline-flex shrink-0 items-center gap-4">
      <button type="button" onClick={toggle} aria-pressed={on} disabled={pending} title={error ?? undefined}
              className={`motion-colors inline-flex items-center justify-center hover:bg-surface-hover active:bg-surface-card disabled:cursor-wait
                          ${on ? "text-text-accent" : "text-text-tertiary hover:text-text-primary"} ${shape}`}>
        <Star filled={on} />
        {variant === "pill" ? (
          <span className="text-text-primary">{on ? "Following" : "Follow"}<span className="sr-only"> {team.name}</span></span>
        ) : <span className="sr-only">Follow {team.name}</span>}
      </button>
      <span role="status" className={variant === "pill" && error ? "text-xs text-text-accent" : "sr-only"}>{error}</span>
    </span>
  );
}

function Star({ filled }: { filled: boolean }) {
  return (
    <svg aria-hidden viewBox="0 0 24 24" className="size-9" fill={filled ? "currentColor" : "none"} stroke="currentColor"
         strokeWidth="2" strokeLinejoin="round">
      <path d="M12 2.5l2.94 5.96 6.56.95-4.75 4.63 1.12 6.53L12 17.49l-5.87 3.08 1.12-6.53L2.5 9.41l6.56-.95L12 2.5z" />
    </svg>
  );
}
