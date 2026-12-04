import type { Metadata } from "next";
import { Reddit_Sans } from "next/font/google";
import Link from "next/link";
import { Suspense } from "react";

import { AccountMenu, AccountPlaceholder } from "@/components/AccountMenu";
import { NavLinks, SiteNav } from "@/components/SiteNav";
import { ThemeToggle } from "@/components/ThemeToggle";
import { THEME_SCRIPT } from "@/lib/theme";
import "./globals.css";

const redditSans = Reddit_Sans({ subsets: ["latin"], variable: "--font-reddit-sans", display: "swap" });

export const metadata: Metadata = {
  title: { default: "Scorivo — football predictions and accumulators", template: "%s — Scorivo" },
  description:
    "Scorivo: model probabilities for every match in 22 European leagues, next to the bookmaker's, an acca builder, and a public track record.",
  applicationName: "Scorivo",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    // The theme script sets data-theme on <html> before React loads, so React must not flag the difference.
    <html lang="en-GB" className={redditSans.variable} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="min-h-screen antialiased">
        <a href="#main"
           className="sr-only rounded-pill bg-surface-raised px-9 py-5 font-semibold text-text-secondary focus:not-sr-only focus:fixed focus:left-9 focus:top-9 focus:z-10">
          Skip to content
        </a>
        <header className="border-b border-border-subtle">
          <div className="mx-auto flex max-w-page flex-wrap items-center justify-between gap-x-8 gap-y-3 px-9 py-8">
            <Link href="/" className="flex min-h-[44px] items-center gap-5 text-2xl font-semibold tracking-tight">
              <span aria-hidden className="inline-block size-9 rounded-pill bg-surface-raised" />
              Scorivo
            </Link>
            <div className="flex items-center gap-3 sm:order-last">
              <ThemeToggle />
              <Suspense fallback={<AccountPlaceholder />}><AccountMenu /></Suspense>
            </div>
            <div className="w-full sm:ml-auto sm:w-auto">
              <Suspense fallback={<NavLinks path={null} />}><SiteNav /></Suspense>
            </div>
          </div>
        </header>
        <main id="main" className="mx-auto flex max-w-page flex-col gap-11 px-9 py-11">{children}</main>
        <footer className="border-t border-border-subtle">
          <div className="mx-auto flex max-w-page flex-col gap-5 px-9 py-10 text-sm text-text-tertiary">
            <p>
              <strong className="font-semibold text-text-primary">18+. For information, not advice.</strong> Scorivo shows
              model probabilities and model-built accumulators. No model can tell you the result of a football match, and
              accumulators lose money on average.
            </p>
            <p>
              If gambling stops being fun, get free, confidential help at{" "}
              <a href="https://www.begambleaware.org" rel="noopener noreferrer" target="_blank"
                 className="text-text-primary underline underline-offset-4 hover:text-text-accent">
                BeGambleAware.org<span className="sr-only"> (opens in a new tab)</span>
              </a>
              .
            </p>
            <p>
              Data: football-data.co.uk, fixturedownload.com; live scores from ESPN. Market figures are implied
              probabilities. Scorivo doesn&apos;t take bets and isn&apos;t paid by bookmakers.
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}
