import type { Metadata } from "next";
import { headers } from "next/headers";
import Image from "next/image";
import Link from "next/link";
import { redirect } from "next/navigation";
import { after } from "next/server";
import { Suspense } from "react";

import { Chip } from "@/components/Chip";
import { FollowButton } from "@/components/FollowButton";
import { Section } from "@/components/Section";
import { currentUser, favourites } from "@/lib/account";
import { api, type LeagueSummary } from "@/lib/api";
import { signOut } from "@/lib/auth/actions";
import { shortDate } from "@/lib/format";
import { sendWelcomeOnce } from "@/lib/welcome";

export const metadata: Metadata = { title: "Your profile" };

export default function AccountPage() {
  return (
    <Suspense fallback={<p role="status" className="text-text-tertiary">Loading your profile…</p>}>
      <Profile />
    </Suspense>
  );
}

async function Profile() {
  const user = await currentUser();
  if (!user) redirect("/sign-in");
  const h = await headers();
  const site = `${h.get("x-forwarded-proto") ?? "http"}://${h.get("host")}`;
  after(() => sendWelcomeOnce(user, site)); // once per account, after the page is sent
  const [teams, leagues] = await Promise.all([favourites(), api.leagues().catch(() => [] as LeagueSummary[])]);
  const leagueName = new Map(leagues.map((l) => [l.code, `${l.name}, ${l.country}`]));
  const name = user.name?.trim() || user.email;

  return (
    <>
      <header className="flex flex-wrap items-center gap-9">
        {user.image ? (
          <Image src={user.image} alt="" width={72} height={72} referrerPolicy="no-referrer"
                 className="size-[72px] rounded-pill border border-border-subtle" />
        ) : (
          <span aria-hidden className="inline-flex size-[72px] items-center justify-center rounded-pill bg-surface-strong text-2xl font-semibold text-text-inverse">
            {name.charAt(0).toUpperCase()}
          </span>
        )}
        <div className="flex min-w-0 flex-col gap-3">
          <h1 className="text-4xl font-semibold break-words">{name}</h1>
          <p className="break-all text-text-tertiary">{user.email}</p>
          <div className="flex flex-wrap gap-4">
            <Chip>Signed in with Google</Chip>
            {user.emailVerified && <Chip>Email verified</Chip>}
            {user.createdAt && <Chip>Member since {shortDate(new Date(user.createdAt).toISOString())}</Chip>}
          </div>
        </div>
      </header>

      <Section id="teams" title="Teams you follow"
               intro="Their matches come first on the day view. Follow a team with the star on a league table or match page.">
        {teams === null ? (
          <p className="text-text-tertiary">Following teams isn&apos;t available right now. Try again later.</p>
        ) : teams.length === 0 ? (
          <div className="flex flex-col items-start gap-8">
            <p className="text-text-tertiary">You don&apos;t follow any teams yet.</p>
            <Link href="/leagues"
                  className="motion-colors inline-flex min-h-[44px] items-center rounded-pill bg-surface-raised px-10 font-semibold text-text-secondary hover:bg-surface-strong hover:text-text-inverse">
              Find your team ›
            </Link>
          </div>
        ) : (
          <ul className="divide-y divide-border-subtle">
            {teams.map((t) => (
              <li key={t.team_id} className="flex flex-wrap items-center justify-between gap-5 py-5">
                <span className="flex min-w-0 flex-col">
                  <span className="font-semibold">{t.team_name}</span>
                  <Link href={`/leagues/${t.league}`} className="text-sm text-text-tertiary underline underline-offset-4 hover:text-text-primary">
                    {leagueName.get(t.league) ?? t.league}
                  </Link>
                </span>
                <FollowButton team={{ id: t.team_id, name: t.team_name, league: t.league }} following signedIn variant="pill" />
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section id="data" title="Your data"
               intro="Scorivo keeps your name, email address and profile picture from Google, and the teams you follow. Nothing is shared or sold, and you never need an account to see predictions.">
        <form action={signOut}>
          <button type="submit"
                  className="motion-colors inline-flex min-h-[44px] items-center rounded-pill border border-border-strong px-10 font-semibold hover:bg-surface-hover active:bg-surface-card">
            Sign out
          </button>
        </form>
      </Section>
    </>
  );
}
