import { connection } from "next/server";
import { cache } from "react";

import { auth } from "@/lib/auth/server";
import { sql } from "@/lib/db";

/** Sign-in and the account database are both configured. */
export const accountsEnabled = Boolean(auth && sql);

export type Favourite = { team_id: string; team_name: string; league: string };

/** The signed-in user, or null. Reads cookies, so render callers inside Suspense. One lookup per request. */
export const currentUser = cache(async () => {
  if (!auth) return null;
  await connection(); // per request: never ask Neon for a session while prerendering
  const { data } = await auth.getSession();
  return data?.user ?? null;
});

/** Teams the signed-in user follows, in the order they followed them; null when signed out or not set up. */
export const favourites = cache(async (): Promise<Favourite[] | null> => {
  const user = await currentUser();
  if (!user || !sql) return null;
  try {
    return (await sql`select team_id, team_name, league from favourite_teams
                      where user_id = ${user.id} order by created_at`) as Favourite[];
  } catch (e) {
    console.error("favourite teams unavailable:", e instanceof Error ? e.message : e);
    return null; // pages still load, just without follow state
  }
});
