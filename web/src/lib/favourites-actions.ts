"use server";

import { refresh } from "next/cache";

import { auth } from "@/lib/auth/server";
import { sql } from "@/lib/db";

export type TeamRef = { id: string; name: string; league: string };
export type FollowResult = { ok: true } | { ok: false; error: string };

const TEAM_ID = /^[a-z0-9-]{1,64}$/;
const LEAGUE = /^[A-Z0-9]{1,4}$/;
const MAX_TEAMS = 50;

/** Follow or unfollow a team for the signed-in user, then refresh the page they're on. */
export async function setFollowing(team: TeamRef, follow: boolean): Promise<FollowResult> {
  const user = auth ? (await auth.getSession()).data?.user : null;
  if (!user) return { ok: false, error: "Sign in to follow teams." };
  if (!sql) return { ok: false, error: "Following teams isn't set up on this copy of Scorivo." };
  const name = String(team.name ?? "").trim();
  if (!TEAM_ID.test(team.id) || !LEAGUE.test(team.league) || !name || name.length > 80) {
    return { ok: false, error: "That team couldn't be found." };
  }
  try {
    if (follow) {
      const [{ n }] = await sql`select count(*)::int as n from favourite_teams where user_id = ${user.id}`;
      if (n >= MAX_TEAMS) return { ok: false, error: `You can follow up to ${MAX_TEAMS} teams.` };
      await sql`insert into favourite_teams (user_id, team_id, team_name, league)
                values (${user.id}, ${team.id}, ${name}, ${team.league}) on conflict do nothing`;
    } else {
      await sql`delete from favourite_teams where user_id = ${user.id} and team_id = ${team.id}`;
    }
  } catch {
    return { ok: false, error: "Couldn't save that. Try again." };
  }
  refresh();
  return { ok: true };
}
