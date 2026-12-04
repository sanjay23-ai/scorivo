import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { GoogleSignIn } from "@/components/GoogleSignIn";
import { currentUser } from "@/lib/account";
import { auth } from "@/lib/auth/server";

export const metadata: Metadata = { title: "Sign in" };

export default function SignInPage() {
  return (
    <section aria-labelledby="sign-in" className="mx-auto flex w-full max-w-[26rem] flex-col gap-9 py-10">
      <Suspense fallback={null}><SignedInGoesToProfile /></Suspense>
      <header className="flex flex-col gap-5">
        <h1 id="sign-in" className="text-4xl font-semibold">Sign in to Scorivo</h1>
        <p className="text-text-tertiary">
          New here? Continuing with Google creates your account. You don&apos;t need one: every match, acca and stat on
          Scorivo stays free to view.
        </p>
      </header>
      {auth ? <GoogleSignIn /> : (
        <p role="status" className="rounded-card border border-border-subtle px-9 py-8 text-sm text-text-tertiary">
          Sign-in isn&apos;t set up on this copy of Scorivo yet.
        </p>
      )}
      <p className="text-sm text-text-tertiary">
        By continuing you confirm you&apos;re 18 or over. Google shares your name, email address and profile picture with
        Scorivo.{" "}
        <Link href="/" className="text-text-primary underline underline-offset-4 hover:text-text-accent">Back to matches</Link>
      </p>
    </section>
  );
}

/** Already signed in: there's nothing to do here, so show the profile. */
async function SignedInGoesToProfile() {
  if (await currentUser()) redirect("/account");
  return null;
}
