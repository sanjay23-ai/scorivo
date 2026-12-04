# Deploy Scorivo for free

Three free services, no credit card:

| Piece | Runs on | Does |
|---|---|---|
| Pipeline | GitHub Actions | Every 6 hours: new results, fixtures and prices, predictions for every upcoming match, the track record and acca backtests. Once a week: the full backtest. Saves the database as a file on a GitHub release. |
| API | Render (free web service) | Downloads that database file, checks for a newer one every 10 minutes, answers the website. |
| Website | Vercel (Hobby) | The pages. Asks the API for fresh numbers at most every 2 minutes. |

You don't run anything on your own computer after setup. It takes about 45 minutes, most of it waiting for the first
pipeline run.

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

## 3. Make a read-only token for the API

The API uses it to download the database. It's required if the repository is private, and recommended if it's
public, because servers on Render share addresses and GitHub limits anonymous requests.

1. GitHub, your picture, **Settings**, **Developer settings**, **Personal access tokens**, **Fine-grained tokens**,
   **Generate new token**.
2. Name: `scorivo-api`. Expiration: pick a date you'll remember (see [When something breaks](#when-something-breaks)).
3. Repository access: **Only select repositories**, then `scorivo`.
4. Permissions, **Repository permissions**, **Contents**: **Read-only**. Nothing else.
5. **Generate token** and copy it. GitHub shows it only once.

## 4. Start the API on Render

1. Sign up at render.com with your GitHub account.
2. **New**, **Web Service**, then pick the `scorivo` repository.
3. Fill in:

   | Setting | Value |
   |---|---|
   | Name | `scorivo-api` |
   | Language | Docker |
   | Branch | `main` |
   | Root Directory | `pipeline` |
   | Instance Type | Free |

4. **Environment Variables**:

   | Key | Value |
   |---|---|
   | `SCHEDULER` | `off` |
   | `DB_RELEASE_REPO` | `YOUR-NAME/scorivo` |
   | `GITHUB_TOKEN` | the token from step 3 |

5. Under **Advanced**, set **Health Check Path** to `/health`.
6. **Deploy Web Service**. The first build takes about 5 minutes.
7. Open `https://scorivo-api.onrender.com/health` (Render shows your exact address). You should see `"status": "ok"`
   and, under `published_db`, an `updated_at` time.

## 5. Put the website on Vercel

1. Sign up at vercel.com with your GitHub account.
2. **Add New**, **Project**, then import `scorivo`.
3. **Root Directory**: click **Edit** and choose `web`. Vercel detects Next.js.
4. **Environment Variables**: `API_URL` = your Render address, for example `https://scorivo-api.onrender.com`
   (no slash at the end).
5. **Deploy**. About 2 minutes later your site is live at an address like `https://scorivo.vercel.app`.

Check it: the home page shows today's matches, and **Model card** shows when the data was last refreshed.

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

## When something breaks

| You see | Check | Fix |
|---|---|---|
| A red cross in Actions | The run's log. GitHub also emails you. | Usually a data source was down; the next run retries. The site keeps the last good data. |
| The site shows an error | `https://…onrender.com/health` | If it doesn't answer, the API may be waking up (wait a minute) or the deploy failed (Render's **Logs**). |
| `published_db.error` mentions 401 or 403 | The token | It expired or lost access. Make a new one (step 3) and replace `GITHUB_TOKEN` on Render. |
| Numbers stop changing | `published_db.updated_at` on `/health` and the Actions tab | If Actions stopped running, re-enable the workflow. |

## Other hosts

The API is a plain Docker image (`pipeline/Dockerfile`). Any host that runs Docker works with the same three
environment variables. To use a Postgres database instead of the published file, set `DATABASE_URL` (see README);
it works, but free Postgres plans limit data transfer to about 5 GB a month, which this site would run into.
