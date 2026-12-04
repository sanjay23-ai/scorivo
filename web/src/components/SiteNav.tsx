"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Matches", match: (p: string) => p === "/" || p.startsWith("/matches") },
  { href: "/acca", label: "Acca", match: (p: string) => p.startsWith("/acca") },
  { href: "/leagues", label: "Leagues", match: (p: string) => p.startsWith("/leagues") },
  { href: "/track-record", label: "Track record", match: (p: string) => p.startsWith("/track-record") },
  { href: "/about", label: "Model card", match: (p: string) => p.startsWith("/about") },
];

export function SiteNav() {
  return <NavLinks path={usePathname()} />;
}

/** Also the Suspense fallback: same links, nothing marked current until the path is known. */
export function NavLinks({ path }: { path: string | null }) {
  return (
    <nav aria-label="Main" className="-mx-9 w-[calc(100%+32px)] overflow-x-auto px-9 sm:mx-0 sm:w-auto sm:px-0">
      <ul className="flex gap-1 sm:gap-3">
        {LINKS.map((l) => {
          const on = path != null && l.match(path);
          return (
            <li key={l.href}>
              <Link href={l.href} aria-current={on ? "page" : undefined}
                    className={`motion-colors inline-flex min-h-[44px] items-center whitespace-nowrap rounded-pill px-7 text-sm font-semibold sm:px-9 ${on
                      ? "bg-surface-strong text-text-secondary"
                      : "text-text-tertiary hover:bg-surface-hover hover:text-text-primary"} active:bg-surface-card`}>
                {l.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
