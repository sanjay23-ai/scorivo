import { neon } from "@neondatabase/serverless";

/**
 * Neon Postgres, for account data only (followed teams; tables in db/schema.sql). Football data comes from the
 * API. Null without DATABASE_URL: the site then works without favourites.
 */
export const sql = process.env.DATABASE_URL ? neon(process.env.DATABASE_URL) : null;
