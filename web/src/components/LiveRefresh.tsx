"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

export type Watched = { kickoff: string; state: string | null };

const MINUTE = 60_000;

/**
 * Refreshes the page every minute while one of its matches is live or about to start, and the tab is visible.
 * Pass only matches without a verified result; state is the live state from the API, if any.
 */
export function LiveRefresh({ matches }: { matches: Watched[] }) {
  const router = useRouter();
  useEffect(() => {
    if (matches.length === 0) return;
    const timer = setInterval(() => {
      if (document.visibilityState !== "visible") return;
      const now = Date.now();
      const active = matches.some(({ kickoff, state }) => {
        if (state === "live" || state === "suspended" || state === "delayed") return true;
        const since = now - Date.parse(kickoff);
        return state === null && since > -10 * MINUTE && since < 3 * 60 * MINUTE; // kicking off, no news yet
      });
      if (active) router.refresh();
    }, MINUTE);
    return () => clearInterval(timer);
  }, [matches, router]);
  return null;
}

