# Deploy Scorivo for free

Three free services, no credit card:

| Piece | Runs on | Does |
|---|---|---|
| Pipeline | GitHub Actions | Every 6 hours: new results, fixtures and prices, predictions for every upcoming match, the track record and acca backtests. Once a week: the full backtest. Saves the database as a file on a GitHub release. |
| API | Render (free web service) | Downloads that database file, checks for a newer one every 10 minutes, answers the website. |
| Website | Vercel (Hobby) | The pages. Asks the API for fresh numbers at most every 2 minutes. |
| Accounts (optional) | Neon (free) | Google sign-in. Stores users and their sessions, nothing else. |

You don't run anything on your own computer after setup. It takes about 45 minutes, most of it waiting for the first
pipeline run. Sign-in is optional: without step 6 the site works the same, just without a **Sign in** button.

## 1. Put the code on GitHub

1. On github.com, create a new repository called `scorivo`. Public or private both work (see [Limits](#limits)).
   Don't add a README or licence.
2. In a terminal in the project folder:

   ```bash
   git remote add origin https://github.com/YOUR-NAME/scorivo.git
   git push -u origin main
   ```

## 2. Build the database (first run, about 20 minutes)

1. In the repository, open the **Actions** tab. If GitHub asks, enable workflows.
2. Click **pipeline** on the left, then **Run workflow**, keep `auto`, and press **Run workflow**.
3. Wait for the green tick. The first run downloads 22 leagues of history and runs the backtest.
4. The repository's **Releases** now show **Scorivo database** with `predictor.db` (about 230 MB).

From now on it runs by itself at 00:17, 06:17, 12:17 and 18:17 UTC.

## 3. Make a read-only token for the API (private repository only)

The API uses it to download the database. A public repository doesn't need one: when GitHub's API turns the API
away (Render's servers share addresses, and so share GitHub's hourly limit), it takes the file from the release's
public download link instead.

1. GitHub, your picture, **Settings**, **Developer settings**, **Personal access tokens**, **Fine-grained tokens**,
   **Generate new token**.
2. Name: `scorivo-api`. Expiration: pick a date you'll remember (see [When something breaks](#when-something-breaks)).
3. Repository access: **Only select repositories**, then `scorivo`.
4. Permissions, **Repository permissions**, **Contents**: **Read-only**. Nothing else.
5. **Generate token** and copy it. GitHub shows it only once.

## 4. Start the API on Render

1. Sign up at render.com with your GitHub account.
2. **New**, **Blueprint**, then connect the `scorivo` repository. Render reads `render.yaml`: a free Docker web
   service called `scorivo-api` in Frankfurt, built from `pipeline/`, with `SCHEDULER=off`, `DB_RELEASE_REPO` and the
   `/health` check. If you forked the repository, change `DB_RELEASE_REPO` in `render.yaml` to `YOUR-NAME/scorivo`
   first.
3. **Deploy Blueprint**. The first build takes about 5 minutes.
4. Private repository: the service's **Environment**, add `GITHUB_TOKEN` = the token from step 3, **Save**.
5. Open `https://scorivo-api.onrender.com/health` (Render shows your exact address). You should see `"status": "ok"`
   and, under `published_db`, an `updated_at` time.

## 5. Put the website on Vercel

1. Sign up at vercel.com with your GitHub account.
2. **Add New**, **Project**, then import `scorivo`.
3. **Root Directory**: click **Edit** and choose `web`. Vercel detects Next.js.
4. **Environment Variables**: `API_URL` = your Render address, for example `https://scorivo-api.onrender.com`
   (no slash at the end).
5. **Deploy**. About 2 minutes later your site is live at an address like `https://scorivo.vercel.app`.
   `web/vercel.json` runs its server in London, next to Neon; change `regions` if your database is elsewhere.

Check it: the home page shows today's matches, and **Model card** shows when the data was last refreshed.

## 6. Turn on Google sign-in (optional)

Viewing never needs an account. Signing in with Google creates one on first use.

1. **Neon Auth.** In the Neon Console, open your project, then **Auth**, and enable it if it isn't already. Copy the
   **Auth URL** (it ends in `/neondb/auth`).
2. **Google credentials.** Neon's shared Google credentials are for testing, and Google rejects them for this
   project, so make your own:
   1. At console.cloud.google.com, create a project called `Scorivo`.
   2. **Google Auth Platform**, **Get started**: app name `Scorivo`, your support email, audience **External**.
   3. **Clients**, **Create client**, type **Web application**, name `Scorivo`.
   4. **Authorized redirect URIs**: the Auth URL from step 1 followed by `/callback/google`.
   5. **Create**, and keep the window open: you need the client ID and secret next.
   6. **Audience**, **Publish app**, so anyone with a Google account can sign in, not only test users.
3. **Give them to Neon.** Neon Console, **Auth**, **OAuth providers**, **Google**: paste the client ID and secret.
   Or in a terminal, typing the values yourself:

   ```bash
   neon neon-auth oauth-provider update --provider-id google --oauth-client-id YOUR-ID --oauth-client-secret YOUR-SECRET
   ```

4. **Vercel.** The project's **Settings**, **Environment Variables**, add:

   | Key | Value |
   |---|---|
   | `NEON_AUTH_BASE_URL` | the Auth URL from step 1 |
   | `NEON_AUTH_COOKIE_SECRET` | a new random secret: run `node -e "console.log(require('crypto').randomBytes(32).toString('base64'))"` |
   | `DATABASE_URL` | Neon's connection string (**Dashboard**, **Connect**). It stores the teams people follow. |

   Then **Deployments**, the latest one, **Redeploy**.
6. **Create the tables, once.** On your computer, put the same `DATABASE_URL` line in `web/.env.local`, then
   `cd web` and `npm run db:migrate`. It's safe to run again.
5. **Trust your address.** Neon only sends people back to addresses it knows. Neon Console, **Auth**, **Domains**, add
   your Vercel address, for example `https://scorivo.vercel.app`. Or:
   `neon neon-auth domain add https://scorivo.vercel.app`

Check it: the header shows **Sign in**; **Continue with Google** opens your profile, with your picture and first
name in the header. Press the star next to a team on a league table: it appears on your profile and under
**Your teams** on the day view.

## 7. Send a welcome email (optional)

Each new account gets one email, the first time it opens its profile. Google has already confirmed the address, so
there is no verification email. Without these settings Scorivo sends nothing.

**With Gmail** (free, about 500 emails a day; they come from your Gmail address):

1. Turn on 2-Step Verification for the Google account at myaccount.google.com/security.
2. Open myaccount.google.com/apppasswords, type `Scorivo`, **Create**. Copy the 16-letter password.
3. Vercel, **Settings**, **Environment Variables**: `SMTP_USER` = the Gmail address, `SMTP_PASSWORD` = the app
   password. **Redeploy**.

**With another provider**, also set `SMTP_HOST`, `SMTP_PORT` (default 465) and `MAIL_FROM`, for example
`Scorivo <hello@your-domain.com>`. Resend's free plan works this way (`smtp.resend.com`, user `resend`, password
your API key) once you've added your own domain there.

To send it to accounts made before you set this up, they only need to open their profile.

## How it stays up to date

- Every 6 hours GitHub runs the pipeline and uploads the new database.
- Within 10 minutes the API swaps to the new file, without restarting.
- Within 2 more minutes the website shows the new numbers.
- When you push code to `main`, Render and Vercel redeploy by themselves.

To run the pipeline right now, for example after changing the model: **Actions**, **pipeline**, **Run workflow**.
`retrain` re-runs the backtest straight away; `auto` only does that once a week.

## Limits

- **The free API sleeps** after 15 minutes without visitors. The next visitor waits about a minute while it wakes
  up and downloads the database. Render's paid Starter plan removes the wait (the settings stay the same).
- **GitHub can start scheduled runs late** when it's busy, sometimes by an hour. Predictions are still published
  well before kick-off.
- **Public repository:** GitHub pauses scheduled workflows after 60 days with no commits. It emails you first;
  re-enable it in the Actions tab. Anyone can also download `predictor.db`. It holds only football data and
  predictions, no personal data.
- **Private repository:** 2,000 free Actions minutes a month. Scorivo uses about 500.
- **Vercel's Hobby plan** is for personal, non-commercial sites. Ads or paid features need its Pro plan.
- **Neon's free plan** covers sign-in comfortably: each account and session takes a few kilobytes.

## When something breaks

| You see | Check | Fix |
|---|---|---|
| A red cross in Actions | The run's log. GitHub also emails you. | Usually a data source was down; the next run retries. The site keeps the last good data. |
| The site shows an error | `https://…onrender.com/health` | If it doesn't answer, the API may be waking up (wait a minute) or the deploy failed (Render's **Logs**). |
| `published_db.error` mentions 401 or 403 | The token, if you set one | It expired or lost access. Make a new one (step 3) and replace `GITHUB_TOKEN` on Render. Without a token, a 403 is GitHub's hourly limit on a shared address: the site keeps its copy and the next check usually works. |
| Numbers stop changing | `published_db.updated_at` on `/health` and the Actions tab | If Actions stopped running, re-enable the workflow. |
| Google says `redirect_uri_mismatch` | The redirect URI in your Google client | It must be exactly the Auth URL plus `/callback/google`. With Neon's shared credentials, make your own (step 6.2). |
| No live scores, matches say "Pending" | `live_scores.error` on `/health` | ESPN's feed is undocumented and may have changed or blocked the server. Predictions are unaffected; results arrive from football-data.co.uk within a day or two. `LIVE_SCORES=off` on Render stops the attempts. |
| Sign-in returns an "untrusted origin" error | Neon's **Auth**, **Domains** | Add the address the site is on (step 6.5). |
| Stars don't appear, or the profile says following isn't available | `DATABASE_URL` on Vercel | Set it (step 6.4) and create the tables (step 6.6). |
| No welcome email | Vercel's **Logs** for `welcome email not sent` | Usually a wrong app password, or 2-Step Verification is off. Also check the spam folder. |

## Other hosts

The API is a plain Docker image (`pipeline/Dockerfile`). Any host that runs Docker works with the same three
environment variables (`SCHEDULER`, `DB_RELEASE_REPO`, and `GITHUB_TOKEN` if private). To use a Postgres database instead of the published file, set `DATABASE_URL` (see README);
it works, but free Postgres plans limit data transfer to about 5 GB a month, which this site would run into.
