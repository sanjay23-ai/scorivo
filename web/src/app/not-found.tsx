import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex max-w-prose flex-col gap-8 rounded-card border border-border-subtle bg-surface-card p-10">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="text-text-tertiary">
        We couldn&apos;t find that match, league or date. A match may have been rescheduled, or the link may be mistyped.
      </p>
      <div className="flex flex-wrap gap-5">
        <Link href="/" className="motion-colors inline-flex min-h-[44px] items-center rounded-pill bg-surface-raised px-10 font-semibold text-text-secondary hover:bg-surface-strong hover:text-text-inverse">
          Today&apos;s matches
        </Link>
        <Link href="/leagues" className="motion-colors inline-flex min-h-[44px] items-center rounded-pill border border-border-strong px-10 font-semibold hover:bg-surface-hover">
          All leagues
        </Link>
      </div>
    </div>
  );
}
