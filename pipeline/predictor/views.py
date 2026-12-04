"""The API's heavy views (track record, acca backtests), and publishing them as precomputed snapshots.

The pipeline publishes every view the website can ask for after each refresh and retrain, so the API only reads
them: a small free server never has to score 30,000 predictions or replay 900 days of accas itself. The API still
computes a view on request when no snapshot exists (an odd setting, or a database the pipeline hasn't published to).
"""
import logging
from datetime import date
from zoneinfo import ZoneInfo

import pandas as pd
from sqlalchemy import and_, delete, select

from . import acca, backtest, checks, config, db, markets

log = logging.getLogger(__name__)
UK = ZoneInfo("Europe/London")
COLUMN_MARKETS = {"1x2", "ou25", "btts"}  # scored straight from columns, no JSON parsing
TRACK_LIMIT = 30                          # latest results shown with the track record

# The acca page's choices (web/src/app/acca/page.tsx): every all-leagues combination is published.
ACCA_TARGETS = (2, 3, 5, 10, 20, 50)
ACCA_LEGS = range(2, acca.MAX_LEGS + 1)
ACCA_MIN_P = (0.4, 0.5, 0.6, 0.7, 0.8)
ACCA_BT_GROUPS = (("result",), ("goals",), ("result", "goals"))


def iso(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%dT%H:%M:%SZ")


def uk_date(ts) -> date:
    return pd.Timestamp(ts).tz_localize("UTC").tz_convert(UK).date()


def league_meta(code: str) -> dict:
    lg = config.LEAGUES[code]
    return {"code": lg.code, "name": lg.name, "country": lg.country, "has_gameweeks": lg.schedule is not None}


def teams(conn) -> dict:
    return {r.team_id: {"id": r.team_id, "name": r.name, "short": r.short} for r in conn.execute(select(db.teams))}


def prices(odds: pd.DataFrame) -> dict[str, dict]:
    """Average bookmaker prices per match, {(market, selection): price}; pre-match beats closing."""
    if odds.empty:
        return {}
    o = odds.sort_values("is_closing", ascending=False).drop_duplicates(["match_id", "market", "selection"], keep="last")
    wide = o.pivot_table(index="match_id", columns=["market", "selection"], values="price")
    return {mid: {k: v for k, v in row.items() if pd.notna(v)} for mid, row in wide.to_dict("index").items()}


# ---------- track record ----------

def track_data(engine, market: str | None = None, league: str | None = None) -> dict:
    """Finished matches with their prediction (live beats backtest), prices, results and team names.

    market=None loads what every market needs, for publishing them all from one load.
    """
    p, mt = db.predictions.c, db.matches.c
    cols = [p.match_id, p.source, p.created_at, p.p_home, p.p_draw, p.p_away, p.p_over25, p.p_btts]
    if market not in COLUMN_MARKETS:
        cols.append(p.markets_json)
    q = select(*cols).join(db.matches, mt.match_id == p.match_id).where(mt.status == "finished")
    oq = select(db.odds).join(db.matches, mt.match_id == db.odds.c.match_id).where(
        and_(mt.status == "finished", db.odds.c.market.in_(["1x2", "ou25"])))
    with engine.connect() as conn:
        preds = pd.read_sql(q.where(mt.league == league) if league else q, conn)
        odds = pd.read_sql(oq.where(mt.league == league) if league else oq, conn)
        names = teams(conn)
    preds = preds.assign(_live=preds.source == "live").sort_values(["match_id", "_live", "created_at"]) \
        .drop_duplicates("match_id", keep="last")
    m = checks.load_matches(engine, league)
    return {"preds": preds, "odds": odds, "matches": m[m.match_id.isin(preds.match_id)], "teams": names}


def track_payload(data: dict, market: str, league: str | None = None, limit: int = TRACK_LIMIT) -> dict | None:
    """Model v bookmaker for one market (and league): metrics, calibration, rolling log loss, latest results."""
    preds, odds, m = data["preds"], data["odds"], data["matches"]
    if league:
        m = m[m.league == league]
        preds, odds = preds[preds.match_id.isin(m.match_id)], odds[odds.match_id.isin(m.match_id)]
    if preds.empty:
        return None
    if market in COLUMN_MARKETS:
        preds = preds.assign(markets=[{"1x2": {"home": h, "draw": d, "away": a}, "total": {"over25": o},
                                       "btts": {"yes": b}} for h, d, a, o, b in
                                      preds[["p_home", "p_draw", "p_away", "p_over25", "p_btts"]].itertuples(index=False)])
    else:
        preds = preds.assign(markets=preds.markets_json)
    scored = backtest.score(preds[["match_id", "markets", "source"]], m, odds, market)
    recent = preds.merge(m, on="match_id").sort_values("kickoff", ascending=False).head(limit)
    imp = backtest.closing_implied(odds[odds.match_id.isin(recent.match_id)], market) \
        if market in ("1x2", "ou25") and len(odds) else pd.DataFrame()
    table = []
    for r in recent.itertuples(index=False):
        pr = markets.market_prob(r.markets, market)
        row = {"id": r.match_id, "league": league_meta(r.league), "kickoff": iso(r.kickoff), "source": r.source,
               "home": data["teams"][r.home_id], "away": data["teams"][r.away_id],
               "score": {"home": r.ft_home, "away": r.ft_away, "ht_home": r.ht_home, "ht_away": r.ht_away},
               "model": list(pr) if isinstance(pr, tuple) else pr,
               "outcome": markets.market_outcome(market, r.ht_home, r.ht_away, r.ft_home, r.ft_away), "market": None}
        if r.match_id in imp.index:
            q = imp.loc[r.match_id]
            row["market"] = [float(q.H), float(q.D), float(q.A)] if market == "1x2" else float(q.over)
        table.append(row)
    return {**scored, "league": league_meta(league) if league else None,
            "counts": {k: int(v) for k, v in preds.source.value_counts().items()}, "recent": table,
            "markets_available": markets.SCORED_MARKETS}


# ---------- acca backtest ----------

def production_run(conn) -> tuple | None:
    run = conn.execute(select(db.model_runs.c.model_version, db.model_runs.c.trained_at)
                       .where(db.model_runs.c.is_production)).first()
    return tuple(run) if run else None


def acca_data(engine) -> dict:
    """Walk-forward predictions of finished matches with their real average prices, oldest first."""
    p, mt = db.predictions.c, db.matches.c
    with engine.connect() as conn:
        run = production_run(conn)
        df = pd.read_sql(select(p.match_id, p.p_home, p.p_draw, p.p_away, p.p_over25, mt.kickoff, mt.league,
                                mt.ft_home, mt.ft_away)
                         .join(db.matches, mt.match_id == p.match_id)
                         .where(and_(p.source == "backtest", mt.status == "finished")), conn)
        odds = pd.read_sql(select(db.odds.c.match_id, db.odds.c.market, db.odds.c.selection, db.odds.c.price,
                                  db.odds.c.is_closing)
                           .join(db.predictions, and_(db.predictions.c.match_id == db.odds.c.match_id,
                                                      p.source == "backtest"))
                           .join(db.matches, mt.match_id == db.odds.c.match_id)
                           .where(and_(mt.status == "finished", db.odds.c.bookmaker == "avg")), conn)
    df["day"] = [uk_date(k).isoformat() for k in df.kickoff]
    return {"run": run, "df": df.sort_values("kickoff"), "prices": prices(odds)}


def acca_days(data: dict, min_p: float, bt_groups: tuple, league: str | None) -> list:
    """[(day, pool of priced candidate legs, results)] for every past UK day in the backtest window."""
    first = config.LEAGUES[league].backtest_from if league else max(lg.backtest_from for lg in config.active_leagues())
    codes = [league] if league else [lg.code for lg in config.active_leagues()]
    df = data["df"]
    df = df[(df.day >= f"{first}-07-01") & df.league.isin(codes)]
    days: list = []
    for r in df.itertuples(index=False):  # one pass: rows are in kick-off order, so days arrive in order
        if not days or days[-1][0] != r.day:
            days.append((r.day, [], {}))
        model = {"1x2": {"home": r.p_home, "draw": r.p_draw, "away": r.p_away}, "total": {"over25": r.p_over25}}
        legs = acca.candidates(r.match_id, "", "", model, data["prices"].get(r.match_id, {}), bt_groups, min_p,
                               priced_only=True)
        if legs:
            days[-1][1].append(legs)
            days[-1][2][r.match_id] = (r.ft_home, r.ft_away)
    return days


def acca_key(mode: str, target: float, legs: int, min_p: float, groups, league: str | None) -> str:
    bt = "+".join(g for g in acca.PRICED_GROUPS if g in groups)
    size = f"{target:g}" if mode == "target" else str(legs)
    return f"acca:{mode}:{size}:{min_p:g}:{bt}:{league or 'all'}"


def acca_backtest(days: list, mode: str, target: float, legs: int, bt_groups: tuple, league: str | None) -> dict | None:
    result = acca.backtest(days, mode, target, legs)
    if result:
        result["scope"] = {"groups": list(bt_groups), "from": result["first"], "league": league}
    return result


# ---------- publishing ----------

def _store(engine, rows: list[dict], prefix: str) -> None:
    with engine.begin() as conn:
        conn.execute(delete(db.snapshots).where(db.snapshots.c.key.like(f"{prefix}%")))
        for i in range(0, len(rows), 100):
            conn.execute(db.snapshots.insert(), rows[i:i + 100])


def publish(engine) -> str:
    """Store every track record, and (once per model version) every acca backtest the website offers."""
    now, rows = config.now_utc(), []
    leagues = [lg.code for lg in config.active_leagues()]
    data = track_data(engine)
    for market in markets.SCORED_MARKETS:
        for league in [None, *leagues]:
            payload = track_payload(data, market, league)
            if payload:
                rows.append({"key": f"track:{market}:{league or 'all'}", "version": "", "created_at": now,
                             "payload": payload})
    _store(engine, rows, "track:")
    out = f"{len(rows)} track records"

    with engine.connect() as conn:
        run = production_run(conn)
        have = conn.execute(select(db.snapshots.c.version).where(db.snapshots.c.key.like("acca:%")).limit(1)).scalar()
    version = f"{run[0]}|{iso(run[1])}" if run else None
    if version is None or have == version:
        return out
    data, accas = acca_data(engine), []
    settings = [(min_p, g, None) for min_p in ACCA_MIN_P for g in ACCA_BT_GROUPS] + \
               [(0.6, ("result", "goals"), lg) for lg in leagues]  # each league at the default settings
    for min_p, groups, league in settings:
        days = acca_days(data, min_p, groups, league)
        sizes = [("target", t, 4) for t in ACCA_TARGETS] + [("likely", 10.0, n) for n in ACCA_LEGS] \
            if league is None else [("target", 10.0, 4), ("likely", 10.0, 4)]
        for mode, target, legs in sizes:
            key = acca_key(mode, target, legs, min_p, groups, league)
            accas.append({"key": key, "version": version, "created_at": now,
                          "payload": {"result": acca_backtest(days, mode, target, legs, groups, league)}})
    _store(engine, accas, "acca:")
    return f"{out}, {len(accas)} acca backtests"
