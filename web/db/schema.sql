-- Scorivo's own account data, next to Neon Auth's tables (schema neon_auth). Safe to run again.
-- Run with: npm run db:migrate   (reads DATABASE_URL from web/.env.local)

-- Teams a signed-in user follows. Name and league are copied in so the profile page needs no API call.
create table if not exists public.favourite_teams (
  user_id    uuid        not null references neon_auth."user" (id) on delete cascade,
  team_id    text        not null check (team_id ~ '^[a-z0-9-]{1,64}$'),
  team_name  text        not null check (char_length(team_name) between 1 and 80),
  league     text        not null check (league ~ '^[A-Z0-9]{1,4}$'),
  created_at timestamptz not null default now(),
  primary key (user_id, team_id)
);

-- Accounts that have had their welcome email. The row is written before sending, so it goes out once.
create table if not exists public.welcome_emails (
  user_id uuid        primary key references neon_auth."user" (id) on delete cascade,
  sent_at timestamptz not null default now()
);
