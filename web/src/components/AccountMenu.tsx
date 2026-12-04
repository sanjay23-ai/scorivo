import Link from "next/link";
import { connection } from "next/server";

import { signOut } from "@/lib/auth/actions";
import { auth } from "@/lib/auth/server";

const PILL = "motion-colors inline-flex min-h-[44px] items-center whitespace-nowrap rounded-pill px-9 text-sm font-semibold";

/** Header account control: "Sign in", or the signed-in user with "Sign out". Reads cookies: render inside Suspense. */
export async function AccountMenu() {
  if (!auth) return null;
  await connection(); // per request: never ask Neon for a session while prerendering
  const { data: session } = await auth.getSession();
  const user = session?.user;
  if (!user) {
    return (
      <Link href="/sign-in" className={`${PILL} border border-border-strong text-text-primary hover:bg-surface-hover active:bg-surface-card`}>
        Sign in
      </Link>
    );
  }
  const name = user.name?.trim() || user.email;
  return (
    <div className="flex items-center gap-5">
      <span className="flex items-center gap-4 text-sm" title={user.email}>
        <span aria-hidden className="inline-flex size-11 items-center justify-center rounded-pill bg-surface-strong font-semibold text-text-secondary">
          {name.charAt(0).toUpperCase()}
        </span>
        <span className="hidden max-w-[12rem] truncate sm:inline"><span className="sr-only">Signed in as </span>{name}</span>
      </span>
      <form action={signOut}>
        <button type="submit" className={`${PILL} text-text-tertiary hover:bg-surface-hover hover:text-text-primary active:bg-surface-card`}>
          Sign out
        </button>
      </form>
    </div>
  );
}

/** Same footprint while the session loads, so the header doesn't jump. */
export function AccountPlaceholder() {
  return <span aria-hidden className="inline-block h-[44px] w-[88px]" />;
}
