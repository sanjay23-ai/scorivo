import { createNeonAuth } from "@neon/auth/next/server";

/**
 * Neon Auth (Managed Better Auth) for optional Google sign-in. Every page works without an account, and without
 * these two variables the site simply hides sign-in (`auth` is null).
 */
const baseUrl = process.env.NEON_AUTH_BASE_URL;
const secret = process.env.NEON_AUTH_COOKIE_SECRET;

export const auth = baseUrl && secret ? createNeonAuth({ baseUrl, cookies: { secret } }) : null;
