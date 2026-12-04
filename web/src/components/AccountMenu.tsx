import Image from "next/image";
import Link from "next/link";

import { currentUser } from "@/lib/account";
import { auth } from "@/lib/auth/server";

const PILL = "motion-colors inline-flex min-h-[44px] items-center whitespace-nowrap rounded-pill px-9 text-sm font-semibold";

/** Header account control: "Sign in", or the signed-in user's picture and name linking to their profile. */
export async function AccountMenu() {
  if (!auth) return null;
  const user = await currentUser();
  if (!user) {
    return (
      <Link href="/sign-in" className={`${PILL} border border-border-strong text-text-primary hover:bg-surface-hover active:bg-surface-card`}>
        Sign in
      </Link>
    );
  }
  const name = user.name?.trim() || user.email;
  return (
    <Link href="/account" title={user.email}
          className={`${PILL} gap-4 pl-3 text-text-primary hover:bg-surface-hover active:bg-surface-card`}>
      {user.image ? (
        <Image src={user.image} alt="" width={36} height={36} referrerPolicy="no-referrer" className="size-[36px] rounded-pill" />
      ) : (
        <span aria-hidden className="inline-flex size-[36px] items-center justify-center rounded-pill bg-surface-strong font-semibold text-text-inverse">
          {name.charAt(0).toUpperCase()}
        </span>
      )}
      <span className="hidden max-w-[10rem] truncate sm:inline">{name.split(" ")[0]}</span>
      <span className="sr-only">Your profile ({name})</span>
    </Link>
  );
}

/** Same footprint while the session loads, so the header doesn't jump. */
export function AccountPlaceholder() {
  return <span aria-hidden className="inline-block h-[44px] w-[88px]" />;
}
