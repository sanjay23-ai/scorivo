"""Read-only API for the website. Requests only read stored predictions and precomputed views.

Run from pipeline/:  uvicorn api.main:app --port 8077
- By default the models run in a background scheduler inside this process (SCHEDULER=off to disable it).
- With DB_RELEASE_REPO=owner/repo it instead serves the database GitHub Actions publishes (see DEPLOY.md).
"""
import logging
import os
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import and_, desc, func, select

from api import live as live_scores, published_db
from predictor import acca, backtest, config, db, markets, views
from predictor.features import FEATURE_VERSION
from predictor.scheduler import Scheduler
from predictor.views import iso as _iso, league_meta as _league_meta, prices as _prices, teams as _teams, \
    uk_date as _uk_date

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
UK = ZoneInfo("Europe/London")
DISAGREE_PTS = 5.0
engine = db.get_engine()
scheduler: Scheduler | None = None
published: published_db.PublishedDB | None = None


def _use_database(path) -> None:
    global engine
    old, engine = engine, db.get_engine(f"sqlite:///{path.as_posix()}")
    old.dispose()


@asynccontextmanager
async def lifespan(_app):
    global scheduler, published
    if published_db.REPO:
        published = published_db.PublishedDB(_use_database)
        published.sync()  # before the first request
        published.start()
    elif config.SCHEDULER_ENABLED:
        scheduler = Scheduler(engine)
        scheduler.start()
    yield
    for worker in (scheduler, published):
        if worker:
            worker.stop()


app = FastAPI(title="Scorivo API", version="0.3.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
                   allow_methods=["GET"], allow_headers=["*"])

LIST_COLS = [c for c in db.predictions.c if c.name != "grid_json"]
LEAGUE_CODES = "^(" + "|".join(config.LEAGUES) + ")$"


# ---------- helpers ----------

def _uk_day_bounds(d: date) -> tuple[datetime, datetime]:
    start = datetime(d.year, d.month, d.day, tzinfo=UK)
    end = datetime.combine(d + timedelta(days=1), datetime.min.time(), tzinfo=UK)
    to_utc = lambda t: t.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)  # noqa: E731
    return to_utc(start), to_utc(end)


def _pick_predictions(conn, match_ids: list[str], with_grid: bool = False) -> dict[str, dict]:
    """Per match: the latest prediction published before kick-off, else the walk-forward backtest one."""
    cols = list(db.predictions.c) if with_grid else LIST_COLS
    best: dict[str, dict] = {}
    for start in range(0, len(match_ids), 500):
        rows = conn.execute(select(*cols).where(db.predictions.c.match_id.in_(match_ids[start:start + 500]))
                            .order_by(db.predictions.c.created_at)).mappings().all()
        for r in rows:
            cur = best.get(r["match_id"])
            rank = 1 if r["source"] == "live" else 0
            if cur is None or rank >= cur["_rank"]:
                best[r["match_id"]] = {**r, "_rank": rank}
    return best


def _market_probs(conn, match_ids: list[str]) -> dict[str, dict]:
    if not match_ids:
        return {}
    o = pd.concat([pd.read_sql(select(db.odds).where(db.odds.c.match_id.in_(match_ids[i:i + 500])), conn)
                   for i in range(0, len(match_ids), 500)])
    out: dict[str, dict] = {}
    for key in ("1x2", "ou25"):
        if o.empty or not (o.market == key).any():
            continue
        imp = backtest.closing_implied(o, key)
        for mid, r in imp.iterrows():
            d = out.setdefault(mid, {"is_closing": bool(r.is_closing)})
            if key == "1x2":
                d.update(p_home=float(r.H), p_draw=float(r.D), p_away=float(r.A))
            else:
                d["p_over25"] = float(r.over)
    return out


def _status(m) -> str:
    if m["status"] == "scheduled" and m["kickoff"] <= config.now_utc():
        return "awaiting_result"  # kicked off; the result arrives with the next refresh
    return m["status"]


def _result(m) -> str | None:
    if m["status"] != "finished":
        return None
    return "H" if m["ft_home"] > m["ft_away"] else "D" if m["ft_home"] == m["ft_away"] else "A"


def _card(m, teams, pred, market, live=None) -> dict:
    card = {
        "id": m["match_id"], "league": _league_meta(m["league"]), "kickoff": _iso(m["kickoff"]),
        "gameweek": m["gameweek"], "status": _status(m),
        "home": teams[m["home_id"]], "away": teams[m["away_id"]],
        "score": ({"home": m["ft_home"], "away": m["ft_away"], "ht_home": m["ht_home"], "ht_away": m["ht_away"]}
                  if m["status"] == "finished" else None),
        "result": _result(m), "prediction": None, "market": market, "disagreement": None,
        "live": live,  # ESPN: live score or postponed/abandoned, until football-data has the result
    }
    if pred:
        mk = pred["markets_json"]
        card["prediction"] = {
            "source": pred["source"], "model_version": pred["model_version"], "as_of": _iso(pred["as_of"]),
            "p_home": pred["p_home"], "p_draw": pred["p_draw"], "p_away": pred["p_away"],
            "xg_home": mk["xg"]["home"], "xg_away": mk["xg"]["away"], "xg_total": pred["xg_total"],
            "p_over25": pred["p_over25"], "p_btts": pred["p_btts"], "most_likely_score": mk["top_scores"][0],
        }
        if market and "p_home" in market:
            diffs = {s: 100 * (pred[f"p_{s}"] - market[f"p_{s}"]) for s in ("home", "draw", "away")}
            sel = max(diffs, key=lambda s: abs(diffs[s]))
            if abs(diffs[sel]) > DISAGREE_PTS:
                card["disagreement"] = {"selection": sel, "points": round(diffs[sel], 1)}
    return card


def _cards(conn, rows) -> list[dict]:
    ids = [r["match_id"] for r in rows]
    teams, preds, mkts = _teams(conn), _pick_predictions(conn, ids), _market_probs(conn, ids)
    live = live_scores.lookup(rows, teams)
    return [_card(r, teams, preds.get(r["match_id"]), mkts.get(r["match_id"]), live.get(r["match_id"])) for r in rows]


def _league_order(code: str) -> int:
    return list(config.LEAGUES).index(code)


def _production_metrics(conn) -> dict:
    return conn.execute(select(db.model_runs.c.metrics_json).where(db.model_runs.c.is_production)).scalar() or {}


def _day_strip(conn, day: date, codes: list[str]) -> list[dict]:
    """Match counts for the 15 UK days centred on `day`."""
    start, _ = _uk_day_bounds(day - timedelta(days=7))
    _, end = _uk_day_bounds(day + timedelta(days=7))
    kickoffs = conn.execute(select(db.matches.c.kickoff).where(and_(
        db.matches.c.kickoff >= start, db.matches.c.kickoff < end, db.matches.c.league.in_(codes)))).scalars().all()
    counts = pd.Series([_uk_date(k) for k in kickoffs]).value_counts() if kickoffs else pd.Series(dtype=int)
    return [{"date": (day + timedelta(days=i)).isoformat(), "count": int(counts.get(day + timedelta(days=i), 0))}
            for i in range(-7, 8)]


def _snapshot(conn, key: str):
    return conn.execute(select(db.snapshots.c.payload).where(db.snapshots.c.key == key)).scalar()


# ---------- endpoints ----------

@app.get("/matches")
def matches_by_date(day: date | None = Query(None, alias="date"), league: str | None = Query(None, pattern=LEAGUE_CODES)):
    """SofaScore-style day view: every match on a UK calendar day, grouped by league."""
    today = _uk_date(config.now_utc())
    day = day or today
    start, end = _uk_day_bounds(day)
    codes = [lg.code for lg in config.active_leagues()]
    with engine.connect() as conn:
        strip = _day_strip(conn, day, codes)
        rows = conn.execute(select(db.matches).where(and_(
            db.matches.c.kickoff >= start, db.matches.c.kickoff < end, db.matches.c.league.in_(codes)))
            .order_by(db.matches.c.kickoff)).mappings().all()
        available = pd.Series([r["league"] for r in rows]).value_counts().to_dict() if rows else {}
        chosen = [r for r in rows if league is None or r["league"] == league]
        cards = _cards(conn, chosen)
    groups: dict[str, list] = {}
    for c in cards:
        groups.setdefault(c["league"]["code"], []).append(c)
    return {
        "date": day.isoformat(), "today": today.isoformat(), "league": league,
        "days": strip,
        "total": len(cards),
        "available_leagues": [{**_league_meta(c), "count": int(n)} for c, n in
                              sorted(available.items(), key=lambda kv: _league_order(kv[0]))],
        "leagues": [{**_league_meta(c), "matches": ms}
                    for c, ms in sorted(groups.items(), key=lambda kv: _league_order(kv[0]))],
    }


@app.get("/leagues")
def leagues():
    now = config.now_utc()
    with engine.connect() as conn:
        nxt = dict(conn.execute(select(db.matches.c.league, func.min(db.matches.c.kickoff)).where(
            db.matches.c.kickoff > now).group_by(db.matches.c.league)).all())
        week = dict(conn.execute(select(db.matches.c.league, func.count()).where(and_(
            db.matches.c.kickoff > now, db.matches.c.kickoff < now + timedelta(days=7)))
            .group_by(db.matches.c.league)).all())
        per_league = _production_metrics(conn).get("leagues", {})
    out = []
    for lg in config.active_leagues():
        bt = (per_league.get(lg.code) or {}).get("1x2") or {}
        out.append({**_league_meta(lg.code), "next_kickoff": _iso(nxt[lg.code]) if lg.code in nxt else None,
                    "matches_next_7_days": int(week.get(lg.code, 0)),
                    "backtest": {"n": bt["model"]["n"], "model_log_loss": bt["model"]["log_loss"],
                                 "bookmaker_log_loss": (bt.get("bookmaker") or {}).get("log_loss")} if bt else None})
    return out


def _standings(fin: pd.DataFrame, teams: dict) -> list[dict]:
    if fin.empty:
        return []
    sides = [fin[[side, gf, ga]].rename(columns={side: "team", gf: "gf", ga: "ga"})
             for side, gf, ga in (("home_id", "ft_home", "ft_away"), ("away_id", "ft_away", "ft_home"))]
    t = pd.concat(sides)
    t["w"], t["d"], t["l"] = (t.gf > t.ga).astype(int), (t.gf == t.ga).astype(int), (t.gf < t.ga).astype(int)
    table = t.groupby("team").agg(played=("gf", "size"), won=("w", "sum"), drawn=("d", "sum"), lost=("l", "sum"),
                                  goals_for=("gf", "sum"), goals_against=("ga", "sum"))
    table["goal_difference"] = table.goals_for - table.goals_against
    table["points"] = 3 * table.won + table.drawn
    table = table.sort_values(["points", "goal_difference", "goals_for"], ascending=False)
    return [{"position": i + 1, "team": teams[team], **{k: int(v) for k, v in r.items()}}
            for i, (team, r) in enumerate(table.iterrows())]


@app.get("/leagues/{code}")
def league_detail(code: str, gameweek: int | None = Query(None, ge=1, le=60)):
    if code not in config.LEAGUES:
        raise HTTPException(404, "League not found")
    season, now = config.current_season(), config.now_utc()
    with engine.connect() as conn:
        rows = conn.execute(select(db.matches).where(and_(db.matches.c.league == code, db.matches.c.season == season))
                            .order_by(db.matches.c.kickoff)).mappings().all()
        teams = _teams(conn)
        out = {"league": _league_meta(code), "season": config.season_label(season),
               "standings": _standings(pd.DataFrame([dict(r) for r in rows if r["status"] == "finished"]), teams),
               "backtest": _production_metrics(conn).get("leagues", {}).get(code)}
        weeks: dict[int, list] = {}
        for r in rows:
            if r["gameweek"] is not None:
                weeks.setdefault(int(r["gameweek"]), []).append(r)
        if weeks:
            not_started = [gw for gw, ms in weeks.items() if any(x["kickoff"] > now for x in ms)]
            current = min(not_started) if not_started else max(weeks)
            gw = gameweek or current
            if gw not in weeks:
                raise HTTPException(404, f"Gameweek {gw} not found")

            def week_status(ms):
                done = sum(x["status"] == "finished" for x in ms)
                return "finished" if done == len(ms) else "upcoming" if done == 0 else "in_progress"

            out.update(gameweek=gw, current_gameweek=current, matches=_cards(conn, weeks[gw]),
                       gameweeks=[{"gameweek": g, "status": week_status(ms), "first_kickoff": _iso(ms[0]["kickoff"])}
                                  for g, ms in sorted(weeks.items())])
        else:
            upcoming = [r for r in rows if r["kickoff"] > now][:30]
            recent = [r for r in rows if r["kickoff"] <= now][-20:][::-1]
            out.update(upcoming=_cards(conn, upcoming), recent=_cards(conn, recent))
    return out


@app.get("/fixtures")
def fixtures(gameweek: int | None = Query(None, ge=1, le=60), league: str = Query("E0", pattern=LEAGUE_CODES)):
    """PRD endpoint: a gameweek's matches (Premier League by default)."""
    return league_detail(league, gameweek)


@app.get("/matches/{match_id}")
def match_detail(match_id: str):
    with engine.connect() as conn:
        m = conn.execute(select(db.matches).where(db.matches.c.match_id == match_id)).mappings().first()
        if m is None:
            raise HTTPException(404, "Match not found")
        teams = _teams(conn)
        pred = _pick_predictions(conn, [match_id], with_grid=True).get(match_id)
        market = _market_probs(conn, [match_id]).get(match_id)
        feats = conn.execute(select(db.features.c.feature_json).where(
            (db.features.c.match_id == match_id) & (db.features.c.feature_version == FEATURE_VERSION))).scalar()
    out = _card(m, teams, pred, market, live_scores.lookup([m], teams).get(match_id))
    out["features"] = feats
    if pred:
        mk = pred["markets_json"]
        out["markets"] = {k: v for k, v in mk.items() if k not in ("heatmap", "top_scores")}
        out["heatmap"] = mk["heatmap"]
        out["top_scores"] = mk["top_scores"]
        out["rates"] = {k: pred[k] for k in ("lambda_h1", "mu_h1", "lambda_h2", "mu_h2")}
    return out


_track_cache: dict = {}


@app.get("/track-record")
def track_record(market: str = Query("1x2", pattern="^(" + "|".join(markets.SCORED_MARKETS) + ")$"),
                 league: str | None = Query(None, pattern=LEAGUE_CODES),
                 limit: int = Query(views.TRACK_LIMIT, ge=1, le=200)):
    with engine.connect() as conn:
        result = _snapshot(conn, f"track:{market}:{league or 'all'}") if limit == views.TRACK_LIMIT else None
        stamp = (conn.execute(select(func.max(db.pipeline_runs.c.id))).scalar(), market, league, limit)
    if result is None:  # not published (yet): compute it here
        if stamp not in _track_cache:
            if len(_track_cache) > 64:
                _track_cache.clear()
            _track_cache[stamp] = views.track_payload(views.track_data(engine, market, league), market, league, limit)
        result = _track_cache[stamp]
    if result is None:
        raise HTTPException(404, "No scored predictions yet. The first backtest runs a few minutes after first start.")
    return result


ACCA_GROUPS = "^(" + "|".join(acca.GROUPS) + ")(,(" + "|".join(acca.GROUPS) + "))*$"
_acca_data: dict = {}
_acca_bt_cache: dict = {}


def _acca_backtest(mode: str, target: float, legs: int, min_p: float, groups: tuple, league: str | None) -> dict | None:
    """The same settings applied to every past UK day, with walk-forward predictions and real prices only.

    The pipeline publishes every setting the acca page offers; anything else is computed here and cached per model
    version (backtest predictions only change when the model is retrained).
    """
    bt_groups = tuple(g for g in acca.PRICED_GROUPS if g in groups)
    if not bt_groups:
        return None
    key = views.acca_key(mode, target, legs, min_p, bt_groups, league)
    with engine.connect() as conn:
        snap = _snapshot(conn, key)
        run = views.production_run(conn)
    if snap is not None:
        return snap["result"]
    if (run, key) not in _acca_bt_cache:
        if _acca_data.get("run") != run:
            _acca_data.clear()
            _acca_data.update(views.acca_data(engine))
        if len(_acca_bt_cache) > 64:
            _acca_bt_cache.clear()
        days = views.acca_days(_acca_data, min_p, bt_groups, league)
        _acca_bt_cache[(run, key)] = views.acca_backtest(days, mode, target, legs, bt_groups, league)
    return _acca_bt_cache[(run, key)]


@app.get("/acca")
def acca_builder(day: date | None = Query(None, alias="date"), days: int = Query(1, ge=1, le=3),
                 mode: str = Query("target", pattern="^(target|likely)$"), target: float = Query(10.0, ge=1.5, le=100),
                 legs: int = Query(4, ge=2, le=acca.MAX_LEGS), min_p: float = Query(0.6, ge=0.3, le=0.95),
                 groups: str = Query(",".join(acca.GROUPS), alias="markets", pattern=ACCA_GROUPS),
                 priced_only: bool = False, league: str | None = Query(None, pattern=LEAGUE_CODES),
                 include_backtest: bool = Query(True, alias="backtest")):
    """Accumulator for a UK day (or up to 3 days) from the model's predictions, plus how the same settings did before."""
    now, chosen_groups = config.now_utc(), tuple(g for g in acca.GROUPS if g in groups.split(","))
    today = _uk_date(now)
    day = day or today
    start, _ = _uk_day_bounds(day)
    _, end = _uk_day_bounds(day + timedelta(days=days - 1))
    review = end <= now  # the whole window is in the past: show the acca the builder would have made
    codes = [league] if league else [lg.code for lg in config.active_leagues()]
    with engine.connect() as conn:
        rows = conn.execute(select(db.matches).where(and_(
            db.matches.c.kickoff >= start, db.matches.c.kickoff < end, db.matches.c.league.in_(codes)))
            .order_by(db.matches.c.kickoff)).mappings().all()
        if not review:  # only matches you could still back
            rows = [r for r in rows if r["status"] == "scheduled" and r["kickoff"] > now]
        ids = [r["match_id"] for r in rows]
        teams, preds, mkts = _teams(conn), _pick_predictions(conn, ids), _market_probs(conn, ids)
        odds = pd.concat([pd.read_sql(select(db.odds).where(and_(db.odds.c.match_id.in_(ids[i:i + 500]),
                                                                  db.odds.c.bookmaker == "avg")), conn)
                          for i in range(0, len(ids), 500)]) if ids else pd.DataFrame()
        strip = _day_strip(conn, day, [lg.code for lg in config.active_leagues()])
    prices = _prices(odds)
    pool, cards = [], {}
    for r in rows:
        pred = preds.get(r["match_id"])
        if not pred:
            continue
        cards[r["match_id"]] = _card(r, teams, pred, mkts.get(r["match_id"]))
        ls = acca.candidates(r["match_id"], teams[r["home_id"]]["name"], teams[r["away_id"]]["name"],
                             pred["markets_json"], prices.get(r["match_id"], {}), chosen_groups, min_p, priced_only)
        if ls:
            pool.append(ls)
    chosen = acca.build(pool, mode, target, legs) if pool else None

    result, reason = None, None
    if chosen:
        out_legs = []
        for leg in chosen:
            c = cards[leg.match_id]
            won = acca.leg_result(leg.key, c["score"]["home"], c["score"]["away"]) if c["score"] else None
            out_legs.append({**leg.as_dict(), "match": c, "won": won})
        status = "lost" if any(x["won"] is False for x in out_legs) else \
            "won" if all(x["won"] for x in out_legs) else "pending"
        result = {**acca.summarise(chosen), "legs": out_legs, "status": status,
                  "walk_forward": any(c["match"]["prediction"]["source"] == "backtest" for c in out_legs)}
    elif not rows:
        reason = "no_matches"
    elif not pool:
        reason = "no_legs"  # nothing passes the minimum chance / market filters
    else:
        reason = "target_unreachable" if mode == "target" else "too_few_legs"

    return {
        "date": day.isoformat(), "today": today.isoformat(), "days": days, "review": review, "strip": strip,
        "settings": {"mode": mode, "target": target, "legs": legs, "min_p": min_p, "markets": list(chosen_groups),
                     "priced_only": priced_only, "league": league},
        "pool": {"matches": len(cards), "legs": sum(len(x) for x in pool)},
        "acca": result, "reason": reason, "est_margin": acca.EST_MARGIN,
        "backtest": _acca_backtest(mode, target, legs, min_p, chosen_groups, league) if include_backtest else None,
    }


@app.get("/model")
def model_card():
    with engine.connect() as conn:
        run = conn.execute(select(db.model_runs).where(db.model_runs.c.is_production)).mappings().first()
        history = conn.execute(select(db.model_runs.c.model_version, db.model_runs.c.trained_at)
                               .order_by(desc(db.model_runs.c.trained_at)).limit(10)).mappings().all()
    if run is None:
        raise HTTPException(404, "No production model yet. The first backtest runs a few minutes after first start.")
    return {"model_version": run["model_version"], "trained_at": _iso(run["trained_at"]),
            "train_seasons": run["train_seasons"], "params": run["params_json"], "metrics": run["metrics_json"],
            "history": [{"model_version": h["model_version"], "trained_at": _iso(h["trained_at"])} for h in history]}


@app.get("/health")
def health():
    with engine.connect() as conn:
        last = {}
        for job in ("refresh", "retrain"):
            r = conn.execute(select(db.pipeline_runs).where(db.pipeline_runs.c.job == job)
                             .order_by(desc(db.pipeline_runs.c.id)).limit(1)).mappings().first()
            if r:
                last[job] = {"status": r["status"], "started_at": _iso(r["started_at"]),
                             "finished_at": _iso(r["finished_at"]) if r["finished_at"] else None, "message": r["message"]}
        latest_result = conn.execute(select(func.max(db.matches.c.kickoff))
                                     .where(db.matches.c.status == "finished")).scalar()
        version = conn.execute(select(db.model_runs.c.model_version).where(db.model_runs.c.is_production)).scalar()
    ok = bool(last) and all(v["status"] in ("ok", "running") for v in last.values())
    return {"status": "ok" if ok else "degraded", "jobs": last, "model_version": version,
            "latest_result": _iso(latest_result) if latest_result else None,
            "scheduler": {"enabled": scheduler is not None and scheduler.is_alive(),
                          "running_job": scheduler.current_job if scheduler else None,
                          "refresh_every_hours": config.REFRESH_EVERY_HOURS,
                          "retrain_every_days": config.RETRAIN_EVERY_DAYS},
            "published_db": {"repo": published_db.REPO, "updated_at": published.updated_at,
                             "checked_at": published.checked_at, "error": published.error} if published else None,
            "live_scores": live_scores.health()}
