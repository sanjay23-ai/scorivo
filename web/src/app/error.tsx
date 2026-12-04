"use client";

import { useEffect, useState } from "react";

/** Error state: says what failed and offers one clear action. */
export default function ErrorPage({ error, retry }: { error: unknown; retry: () => void }) {
  const [busy, setBusy] = useState(false);
  useEffect(() => console.error(error), [error]);
  const message = error instanceof Error ? error.message : "Unknown error";

  return (
    <div role="alert" className="flex max-w-prose flex-col gap-8 rounded-card border border-border-strong bg-surface-card p-10">
      <h1 className="text-2xl font-semibold">Predictions could not be loaded</h1>
      <p className="text-text-tertiary">
        {message.includes("not reachable")
          ? "The prediction service is offline. Nothing is wrong with the predictions themselves; try again in a minute."
          : "Something went wrong while loading this page."}
      </p>
      <div>
        <button type="button" disabled={busy}
                onClick={() => { setBusy(true); retry(); setTimeout(() => setBusy(false), 1500); }}
                className="motion-colors inline-flex min-h-[44px] items-center rounded-pill bg-surface-raised px-10 font-semibold text-text-secondary
                           hover:bg-surface-strong hover:text-text-inverse active:bg-surface-card active:text-text-primary disabled:cursor-not-allowed disabled:bg-border-strong disabled:text-text-tertiary">
          {busy ? "Retrying…" : "Try again"}
        </button>
      </div>
    </div>
  );
}
