# Scorivo: AI football predictions and accumulators

Every match in 22 European leagues, laid out by day like a live-score site, with our model's probabilities next to
the bookmaker's, an acca builder, and an honest public track record.

**Live:** https://scorivo-amber.vercel.app (API: https://scorivo-api.onrender.com/health; the free API sleeps when
idle, so the first visit after a quiet spell takes about a minute).

```
pipeline/    Python: data ingest, checks, features, Dixon-Coles model, walk-forward backtest, scheduler, FastAPI
web/         Next.js 16 + Tailwind 4 + Recharts frontend (design tokens in DESIGN.md)
DESIGN.md    UI design system: tokens, component states, accessibility acceptance criteria
DEPLOY.md    Free hosting, step by step: GitHub Actions + Render + Vercel
```

## Run it locally

```bash
# 1. API + models (Python 3.12+)
cd pipeline
pip install -r requirements.txt
uvicorn api.main:app --port 8077
```

That's all the backend needs. On an empty database the API's built-in scheduler downloads 22 leagues of data, checks
it and predicts every upcoming match (about 7 minutes the first time, 1 minute after that). It then runs the walk-forward
backtest (about 3 minutes). After that it refreshes every 6 hours and re-runs the backtest every 7 days. Progress is at
`GET /health`.

```bash
# 2. Website (Node 20+)
cd web
npm install
API_URL=http://127.0.0.1:8077 npm run dev     # http://localhost:3000
```

Optional:

```bash
python -m predictor refresh     # run a refresh by hand (the scheduler and the CLI never overlap: a job lock stops it)
python -m predictor retrain     # re-run the backtest by hand
python -m predictor auto        # refresh, then retrain if none in the last 7 days (what GitHub Actions runs)
python -m pytest                # 35 tests incl. leakage checks, name mapping, the job lock and the acca optimiser
SCHEDULER=off uvicorn api.main:app # serve only
PREDICTOR_LEAGUES=E0,SP1 …         # limit to some leagues
```

Run the API with a single worker (uvicorn's default) so there is one scheduler. The local database is SQLite
(`pipeline/data/predictor.db`). `DATABASE_URL=postgresql+psycopg://…` switches to Postgres (tested end to end:
refresh and retrain on an empty database take about 12 minutes, and the data is about 225 MB).

## Deploy it for free

[DEPLOY.md](DEPLOY.md) walks through it: no credit card, about 45 minutes.

```
GitHub Actions, every 6 h ──► predictor.db on a GitHub release ──► API on Render (free) ──► website on Vercel
  refresh, weekly retrain,      (the pipeline's state between       downloads it, checks       asks the API at most
  precomputed views              runs, about 230 MB)                  for a new one every 10 min  every 2 minutes
```

The heavy views (the track record for 9 markets × 23 league filters, and the acca backtest for every setting the acca
page offers) are computed by the pipeline and stored in a `snapshots` table, so the API stays under about 320 MB of
memory and answers from stored results. Anything not published (an unusual setting) is computed on request and
cached.

## The website

| Page | What it shows |
|---|---|
| `/` | Matches by day (UK time): a date strip with match counts, a league filter, then every league's matches with the model's 1 / X / 2, the bookmaker's implied chance underneath, the live score and minute, Postponed / Abandoned labels, the score and ✓/✕ once played. Refreshes itself every minute while a match is live |
| `/acca` | Acca builder: the day's accumulator at your target odds (or the surest legs), every leg's chance and price, and the same settings backtested on every day since 2023 |
| `/leagues` | All 22 leagues by country, with next kick-off and backtest log loss |
| `/leagues/{code}` | Gameweek navigator (or upcoming / recent where there is no schedule), league table, backtest summary |
| `/matches/{id}` | Every market, scoreline heatmap, top scores, half-by-half split, pre-match numbers |
| `/track-record` | Model v bookmaker by market and league: log loss over time, calibration, simulated return, latest results |
| `/about` | Model card: how it works, how it stays up to date, per-league backtest, limitations |
| `/account` | Signed in: your profile (Google name, picture, email) and the teams you follow, with sign-out |

Signing in is optional and only with Google (Neon Auth). Signed in, a star on league tables and match pages follows a
team: its matches come first on the day view under **Your teams**. Followed teams live in Neon Postgres
(`web/db/schema.sql`, created by `npm run db:migrate`); the football data never touches it. With SMTP settings, each
new account gets one welcome email (see DEPLOY.md step 7).

## How it predicts

1. For each league, Dixon-Coles models are fitted separately to **1st-half** and **2nd-half** goals, with exponential time
   decay (half-life ≈ 6 months), ridge shrinkage and a weaker prior for promoted teams. Each team's "goals" are half
   real goals, half **shots on target** converted to goals at the league's own rate: shots are a steadier sign of
   strength than goals.
2. Each half gives a scoreline grid; their convolution is the full-time grid.
3. An **Elo calibration layer** corrects the match-result chances: on its own the goals model was slightly
   overconfident, and Elo remembers more than its three-year window. The layer is fitted only on earlier walk-forward
   predictions, and the full-time grid is rescaled to agree with it.
4. Every market is summed from those grids, so the numbers always agree: 1X2, total goals O/U 1.5/2.5/3.5, 1st- and
   2nd-half goals O/U 0.5/1.5, BTTS, top scorelines and a 7×7 heatmap.

No prediction ever sees its own match or anything after it: fits use only matches that kicked off before the cutoff, and
the tests tamper with future results to prove it. A prediction is frozen at kick-off; a match with no prediction before
kick-off stays blank.

## Acca builder

- **Target odds** (default 10): of every combination of the day's matches (one leg per match, up to 10 legs) whose
  total odds land between the target and 1.5 × it, the one most likely to win. A dynamic programme over legs and
  log-odds finds it exactly (checked against brute force in the tests).
- **Most likely legs:** the N surest legs, whatever the odds.
- Legs: match result, double chance, over/under 1.5/2.5/3.5, both teams to score. Each leg needs a minimum chance
  (default 60%).
- **Chance** = the model's probability, averaged 50/50 with the bookmaker's margin-free probability wherever the
  bookmaker has priced that market. On its own the model overrated the legs it picked, because "most likely at these
  odds" means "where the model disagrees most with the market".
- **Price** = average bookmaker price (match result, over/under 2.5) or, where there is none, an estimate: the fair price
  less the median bookmaker margin in our data (6.5%).

Daily backtest, 2023/24 to 3 Dec 2026, walk-forward predictions and real average prices only:

| Setting (model + bookmaker, shipped) | Accas | Expected to land | Landed | Bookmaker expected | Return |
|---|---|---|---|---|---|
| Target odds 10 | 401 | 9.4% | 7.7% | 6.8% | −21% |
| 4 most likely legs | 679 | 30.1% | 32.6% | 28.9% | −15% |

With the previous, goals-only model the same settings returned −31% and −18%. Using the model's chance alone, without
the bookmaker average, overrated the legs it picked (target odds 10: 19.7% expected, 6.9% landed).

Every setting tested lost money: the margin is charged on every leg. The builder shows this check, for the user's own
settings, under every acca.

## Backtest results (walk-forward, to 3 Dec 2026)

27,157 predictions in 22 leagues (Premier League from 2020/21, the others from 2023/24).

| Market | Model log loss | Previous model | Bookmaker (avg closing) |
|---|---|---|---|
| Match result (1X2), all leagues | 1.011 | 1.018 | 0.994 |
| Match result (1X2), Premier League | 0.981 | 0.986 | 0.966 |
| Over/Under 2.5, Premier League | 0.681 | 0.686 | 0.676 |

- Shots on target and the Elo layer closed about 29% of the gap to the bookmakers on match results, and every other
  market improved too (all leagues: O/U 2.5 0.690 → 0.684, BTTS 0.692 → 0.688).
- The bookmaker is still ahead in every league, by 0.009 (2. Bundesliga) to 0.026 (Süper Lig).
- Calibration is close to the diagonal for home, draw and away.
- Premier League 2026/27 so far: model 1.023 v bookmaker 1.025 (130 matches, too few to call).
- Simulated value betting at average closing prices loses money (−5% on Premier League 1X2). This is a baseline, not an edge.

Settings were chosen on the two seasons before each league's scored seasons, never on the seasons above. Research,
sources and every experiment: [pipeline/research/README.md](pipeline/research/README.md). **PRD target not met yet:**
1X2 must get within 0.01 of the bookmaker; the gap is now 0.017.

## Data sources

| Source | Used for |
|---|---|
| football-data.co.uk season CSVs, 22 leagues | Results, half-time scores, shots on target, xG (2026/27), average opening and closing odds |
| football-data.co.uk `fixtures.csv` | The next few days' matches and odds, for every league |
| fixturedownload.com | Full season schedule, gameweeks and UTC kick-offs for 11 leagues (names mapped automatically and checked against played results) |
| ESPN public scoreboard (undocumented) | Display only: live scores and minute, the final score on the night, Postponed / Abandoned / Cancelled. Matched to our fixtures by league, day and team names (two weeks checked: 420 of 429 matched, no score different). Never used for the model, the track record or accas, which wait for football-data's result |

Leagues without a fixturedownload feed (Belgium, Greece, the second tiers, English League One/Two/National League and
Scottish lower leagues) show matches once football-data lists them, usually a few days ahead. Raw files are cached in
`pipeline/data/raw`. **Understat serves a block page to scripts**, so xG history is not loaded; features fall back to
shots on target, plus football-data's own xG for 2026/27.

**ESPN's feed is undocumented** and ESPN hasn't given permission to use it, so it may change or block requests
without warning. The API asks it only for matches without a verified result, at most once a minute for today and
every 30 minutes for other days. If it fails, matches show "Pending" as before and `/health` reports the error under
`live_scores`. `LIVE_SCORES=off` turns it off.

## API

| Endpoint | Returns |
|---|---|
| `GET /matches?date=&league=` | One UK day: every league's matches with predictions, market, results and `live` (ESPN state until the result is verified), plus match counts for ±7 days |
| `GET /acca?date=&days=&mode=&target=&legs=&min_p=&markets=&priced_only=&league=&backtest=` | The acca for a day (or up to 3), every leg with chance and price, and the backtest of the same settings |
| `GET /leagues` | Leagues with next kick-off, matches in the next 7 days and backtest log loss |
| `GET /leagues/{code}?gameweek=` | A league's round (or upcoming and recent matches), table and backtest |
| `GET /matches/{id}` | Full prediction: all markets, heatmap, top scores, half split, as-of-kick-off features |
| `GET /track-record?market=&league=` | Model v bookmaker metrics, calibration buckets, rolling log loss, latest results |
| `GET /model` | Production model card with per-league and per-season metrics |
| `GET /health` | Last pipeline runs, scheduler or published-database state, data freshness, live-score feed state |

## Status against the 6-week plan

- [x] **Week 1:** data loaded, team mapping, data-quality checks (Understat blocked; fallback in place). Extended to 22 leagues.
- [x] **Week 2:** as-of-kick-off features, Elo, Dixon-Coles per half with time decay, walk-forward backtest.
- [ ] **Week 3:** LightGBM / XGBoost / CatBoost, Bayesian Poisson, logistic regression on the same splits; MLflow.
- [ ] **Week 4:** stacked ensemble, isotonic calibration, gate decision against Dixon-Coles. *API done early.*
- [x] **Week 5 (early):** day view across all leagues, league pages, match detail, track record, model card; scheduler in the API.
- [x] **Added:** Scorivo branding and the acca builder with its daily backtest.
- [ ] **Week 6:** deploy. Ready to go: GitHub Actions pipeline, Dockerfile for the API, step-by-step guide in
  [DEPLOY.md](DEPLOY.md). Needs your GitHub, Render and Vercel accounts.

Scorivo is for information, not advice: 18+, no affiliate links, and it doesn't take bets. Help: BeGambleAware.org,
National Gambling Helpline 0808 8020 133.
