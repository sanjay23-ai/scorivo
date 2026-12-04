/** Was the model's most likely outcome what happened? Shape (✓ / ✕) and colour both carry it. */
export function HitMark({ hit }: { hit: boolean }) {
  return (
    <span aria-hidden
          className={`inline-flex size-[20px] shrink-0 items-center justify-center rounded-pill text-xs font-semibold text-text-secondary ${
            hit ? "bg-status-good" : "bg-status-critical"}`}>
      {hit ? "✓" : "✕"}
    </span>
  );
}
