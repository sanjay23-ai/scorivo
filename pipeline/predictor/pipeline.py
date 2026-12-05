"""Pipeline jobs. The API server runs them on a schedule (see scheduler.py); they also run from the CLI:

    python -m predictor refresh            # data, checks, features, predictions for upcoming matches
    python -m predictor retrain [--tune]   # walk-forward backtest for every league, log the model run, then predict
    python -m predictor auto               # refresh, then retrain if none succeeded in the last 7 days (for a cron)
"""
import argparse
import logging
import sys
import traceback
from datetime import timedelta

import numpy as np
import pandas as pd
from sqlalchemy import and_, delete, func, select, update

from . import backtest, calibrate, checks, config, db, elo, features, ingest, markets, metrics, views
from .model import Params, fit_as_of

log = logging.getLogger(__name__)
MODEL_FAMILY = "dc-sot-elo"  # Dixon-Coles per half on goals + shots on target, Elo calibration
STALE_RUN = timedelta(hours=3)


class JobBusy(RuntimeError):
    pass


def run_job(engine, job: str, fn) -> tuple[str, str]:
    """Run fn() as a recorded pipeline job. One job at a time across processes; failures are recorded, not raised."""
    now = config.now_utc()
    with engine.begin() as conn:
        conn.execute(update(db.pipeline_runs).where(and_(
            db.pipeline_runs.c.status == "running", db.pipeline_runs.c.started_at < now - STALE_RUN))
            .values(status="failed", finished_at=now, message="interrupted"))
        busy = conn.execute(select(db.pipeline_runs.c.job).where(db.pipeline_runs.c.status == "running")).scalar()
        if busy:
            return "skipped", f"{busy} already running"
        run_id = conn.execute(db.pipeline_runs.insert().values(
            job=job, started_at=now, status="running")).inserted_primary_key[0]
    try:
        message, status = fn(), "ok"
    except Exception as exc:
        message, status = f"{type(exc).__name__}: {exc}", "failed"
        log.error("job %s failed\n%s", job, traceback.format_exc())
    with engine.begin() as conn:
        conn.execute(update(db.pipeline_runs).where(db.pipeline_runs.c.id == run_id).values(
            finished_at=config.now_utc(), status=status, message=str(message)[:4000]))
    log.info("[%s] %s: %s", job, status, message)
    return status, str(message)


def _load(engine):
    m = checks.load_matches(engine)
    with engine.connect() as conn:
        odds = pd.read_sql(select(db.odds), conn)
    return m, odds


def production(engine) -> tuple[str, Params, calibrate.Calibration]:
    """The production run's version, goals-model settings and calibration layer. A run from an older model family
    keeps its version label until the next retrain, but its settings are not reused."""
    with engine.connect() as conn:
        row = conn.execute(select(db.model_runs).where(db.model_runs.c.is_production)).mappings().first()
    if row is None:
        return f"{MODEL_FAMILY}-untrained", Params(), calibrate.Calibration()
    if not row["model_version"].startswith(f"{MODEL_FAMILY}-"):
        return row["model_version"], Params(), calibrate.Calibration()
    stored = dict(row["params_json"])
    cal = calibrate.Calibration.from_dict(stored.pop("calibration", None))
    return row["model_version"], Params(**{k: v for k, v in stored.items() if k in Params.__dataclass_fields__}), cal


def _prediction_row(match_id: str, version: str, source: str, pred: dict, as_of, keep_grid: bool) -> dict:
    mk = pred["markets"]
    return {
        "match_id": match_id, "model_version": version, "source": source, "created_at": config.now_utc(),
        "as_of": pd.Timestamp(as_of).to_pydatetime(),
        "lambda_h1": pred["lambda_h1"], "mu_h1": pred["mu_h1"], "lambda_h2": pred["lambda_h2"], "mu_h2": pred["mu_h2"],
        "grid_json": {h: np.round(g, 6).tolist() for h, g in pred["grid"].items()} if keep_grid else {},
        "markets_json": mk,
        "p_home": mk["1x2"]["home"], "p_draw": mk["1x2"]["draw"], "p_away": mk["1x2"]["away"],
        "p_over25": mk["total"]["over25"], "p_btts": mk["btts"]["yes"], "xg_total": mk["xg"]["total"],
    }


def predict_upcoming(engine) -> str:
    version, params, cal = production(engine)
    m = checks.load_matches(engine)
    ratings, _ = elo.compute(m)
    elo_diff = dict(zip(ratings.match_id, ratings.elo_home - ratings.elo_away))
    now, season = config.now_utc(), config.current_season()
    rows = []
    for lg in config.active_leagues():
        ml = m[m.league == lg.code]
        upcoming = ml[(ml.status == "scheduled") & (ml.kickoff > now)]
        if upcoming.empty:
            continue
        model = fit_as_of(ml, now, season, params)
        rows += [_prediction_row(r.match_id, version, "live",
                                 model.predict(r.home_id, r.away_id, cal, elo_diff.get(r.match_id, 0.0)), now,
                                 keep_grid=True)
                 for r in upcoming.itertuples(index=False)]
    with engine.begin() as conn:  # only matches not yet kicked off are (re)written
        db.upsert(conn, db.predictions, rows, ["match_id", "model_version", "source"])
    return f"{len(rows)} live predictions with {version}"


def refresh(engine) -> str:
    counts = ingest.ingest(engine)
    report = checks.run_checks(engine)
    m = checks.load_matches(engine)
    feats = features.build(m)
    with engine.begin() as conn:
        db.upsert(conn, db.features, feats, ["match_id", "feature_version"])
    notes = "; ".join(counts.pop("notes")[:5])
    return f"ingested {counts}; {report[0]}; {len(feats)} feature rows; {predict_upcoming(engine)}; " \
           f"published {views.publish(engine)}" + (f"; notes: {notes}" if notes else "")


def retrain_due(engine) -> bool:
    with engine.connect() as conn:
        last = conn.execute(select(func.max(db.pipeline_runs.c.started_at)).where(and_(
            db.pipeline_runs.c.job == "retrain", db.pipeline_runs.c.status == "ok"))).scalar()
    return last is None or config.now_utc() - last >= timedelta(days=config.RETRAIN_EVERY_DAYS)


def _summary(scored: dict) -> dict:
    return {k: v for k, v in scored.items() if k not in ("calibration", "rolling_log_loss")}


def retrain(engine, tune: bool = False) -> str:
    m, odds = _load(engine)
    if m.empty:
        raise RuntimeError("no data yet: run refresh first")
    if tune:
        params, tuning = backtest.tune(m[m.league == config.TUNE_LEAGUE], config.TUNE_SEASONS)
    else:
        params, tuning = Params(), None
    current = config.current_season()
    version = f"{MODEL_FAMILY}-{config.now_utc():%Y%m%d}"

    # 1. Walk-forward goals-model predictions. Two warm-up seasons per league come first: they only train the
    #    calibration layer and are never scored or stored.
    raw, scored_seasons = [], {}
    for lg in config.active_leagues():
        ml = m[m.league == lg.code]
        scored = [s for s in range(lg.backtest_from, current + 1) if (ml.season == s).any()]
        warmup = [s for s in range(lg.backtest_from - calibrate.WARMUP_SEASONS, lg.backtest_from)
                  if (ml.season == s).any()]
        preds = backtest.walk_forward(ml, warmup + scored, params, compare_ft=lg.code == config.TUNE_LEAGUE)
        if preds.empty:
            continue
        raw.append(preds.assign(league=lg.code))
        scored_seasons[lg.code] = set(scored)
        log.info("backtest %s: %d predictions (%d warm-up seasons)", lg.code, len(preds), len(warmup))

    # 2. Elo calibration, season by season, each season fitted only on matches before it.
    ratings, _ = elo.compute(m)
    preds = (pd.concat(raw, ignore_index=True)
             .merge(m[["match_id", "season", "kickoff", "ft_home", "ft_away"]], on="match_id")
             .merge(ratings, on="match_id"))
    preds["elo_diff"] = preds.elo_home - preds.elo_away
    preds["y"] = np.where(preds.ft_home > preds.ft_away, 0, np.where(preds.ft_home == preds.ft_away, 1, 2))
    preds, live_cal, used = calibrate.backtest(preds)
    preds = preds[[s in scored_seasons[lg] for lg, s in zip(preds.league, preds.season)]].reset_index(drop=True)
    extra = ["league", "season", "kickoff", "ft_home", "ft_away", "elo_home", "elo_away", "elo_diff", "y"]

    # 3. Score: per league, per season, overall.
    per_league, epl_extra = {}, {}
    for lg in config.active_leagues():
        lp = preds[preds.league == lg.code]
        if lp.empty:
            continue
        ml, sc = m[m.league == lg.code], lp.drop(columns=extra)
        lg_odds = odds[odds.match_id.isin(lp.match_id)]
        s1, s2 = backtest.score(sc, ml, lg_odds, "1x2"), backtest.score(sc, ml, lg_odds, "ou25")
        seasons_out = []
        for season in sorted(scored_seasons[lg.code]):
            s = backtest.score(sc[(lp.season == season).to_numpy()], ml, lg_odds, "1x2")
            if s:
                seasons_out.append({"season": config.season_label(season), "n": s["model"]["n"],
                                    "model_log_loss": round(s["model"]["log_loss"], 4),
                                    "bookmaker_log_loss": round(s["bookmaker"]["log_loss"], 4) if "bookmaker" in s else None})
        per_league[lg.code] = {"name": lg.name, "country": lg.country, "1x2": _summary(s1) if s1 else None,
                               "ou25": _summary(s2) if s2 else None, "seasons": seasons_out}
        if lg.code == config.TUNE_LEAGUE and "ft_direct" in lp:
            epl_extra = {"per_season_1x2": seasons_out, "ft_direct_1x2_log_loss": round(
                metrics.log_loss(np.array(lp.ft_direct.tolist()), lp.y.to_numpy()), 4)}

    scoring = preds.drop(columns=extra + ["ft_direct"], errors="ignore")
    overall = {k: _summary(s) for k in markets.SCORED_MARKETS if (s := backtest.score(scoring, m, odds, k))}
    metrics_json = {"markets": overall, "leagues": per_league, **epl_extra, "tuning_top5": (tuning or [])[:5],
                    "calibration": {"live": live_cal.to_dict(),
                                    "by_season": {str(k): v.to_dict() for k, v in sorted(used.items())}}}
    rows = [_prediction_row(r.match_id, version, "backtest", r._asdict(), r.cutoff, keep_grid=False)
            for r in scoring.itertuples(index=False)]

    with engine.begin() as conn:
        conn.execute(delete(db.predictions).where(db.predictions.c.source == "backtest"))  # one backtest at a time
        db.upsert(conn, db.predictions, rows, ["match_id", "model_version", "source"])
        conn.execute(update(db.model_runs).values(is_production=False))
        db.upsert(conn, db.model_runs, [{
            "model_version": version, "trained_at": config.now_utc(),
            "train_seasons": f"each league from its first loaded season (Premier League from "
                             f"{config.season_label(config.TRAIN_FIRST_SEASON)}), rolling {params.window_days}-day window",
            "params_json": {**params.to_dict(), "calibration": live_cal.to_dict()},
            "metrics_json": _jsonable(metrics_json), "is_production": True}],
            ["model_version"])
    one = overall["1x2"]
    return (f"{version}: {len(rows)} walk-forward predictions in {len(per_league)} leagues; 1X2 log loss "
            f"{one['model']['log_loss']:.4f} v bookmaker {one['bookmaker']['log_loss']:.4f}; {predict_upcoming(engine)}; "
            f"published {views.publish(engine)}")


def _jsonable(obj):
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (np.floating, np.integer)):
        return obj.item()
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(prog="python -m predictor")
    ap.add_argument("job", choices=["refresh", "retrain", "predict", "auto"])
    ap.add_argument("--tune", action="store_true", help="re-tune hyperparameters on the tuning seasons (~4 min)")
    args = ap.parse_args(argv)
    engine = db.get_engine()
    jobs = {"refresh": lambda: refresh(engine), "retrain": lambda: retrain(engine, args.tune),
            "predict": lambda: predict_upcoming(engine)}
    job = "refresh" if args.job == "auto" else args.job
    status, message = run_job(engine, job, jobs[job])
    print(f"[{job}] {status}: {message}")
    if args.job == "auto" and status == "ok" and retrain_due(engine):
        status, message = run_job(engine, "retrain", jobs["retrain"])
        print(f"[retrain] {status}: {message}")
    sys.exit(0 if status == "ok" else 1)
