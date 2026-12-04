import { NextResponse } from "next/server";

import { auth } from "@/lib/auth/server";

/**
 * Neon Auth's proxy. It finishes Google sign-in (swaps the one-time `neon_auth_session_verifier` code in the return
 * address for the session cookie) and keeps the session fresh. Every page is public except the profile, which
 * sends signed-out visitors to /sign-in. Without the auth env variables it does nothing.
 */
const PUBLIC = ["/", "/acca", "/leagues", "/matches", "/track-record", "/about", "/icon.svg"];

export default auth
  ? auth.middleware({ loginUrl: "/sign-in", publicRoutes: PUBLIC })
  : () => NextResponse.next();

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|api/auth).*)"],
};
