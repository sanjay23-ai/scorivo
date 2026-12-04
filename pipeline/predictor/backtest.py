"""Walk-forward backtest and scoring against the bookmaker.

Train on everything before a block of matches, predict the block, move on. Never shuffle.
"""
from datetime import timedelta

import numpy as np
import pandas as pd

from . import markets, metrics
from .model import HalvesModel, Params, fit_as_of

STEP_DAYS = 7


def walk_forward(m: pd.DataFrame, seasons, p: Params, include_scheduled: bool = False,
                 compare_ft: bool = False, step_days: int = STEP_DAYS) -> pd.DataFrame:
    """One prediction per match, each made with only matches that kicked off before its block."""
    rows = []
    halves = ("h1", "h2", "ft") if compare_ft else ("h1", "h2")
    for season in seasons:
        sm = m[m.season == season]
        if not include_scheduled:
            sm = sm[(sm.status == "finished") & sm.ht_home.notna()]
        sm = sm.sort_values("kickoff")
        warm, kickoffs = None, sm.kickoff.to_numpy()
        k = 0
        while k < len(sm):
            start = pd.Timestamp(kickoffs[k])
            end = start + timedelta(days=step_days)
            block = sm.iloc[k:][sm.kickoff.iloc[k:] < end]
            model: HalvesModel = fit_as_of(m, start.to_pydatetime(), season, p, warm, halves)
            warm = model.warm()
            for r in block.itertuples(index=False):
                pred = model.predict(r.home_id, r.away_id)
                pred.update(match_id=r.match_id, cutoff=start)
                if compare_ft:
                    pred["ft_direct"] = model.predict_ft_direct(r.home_id, r.away_id)
                rows.append(pred)
            k += len(block)
    return pd.DataFrame(rows)


TUNE_GRID = {"xi": [0.0019, 0.0025, 0.003], "l2": [0.4, 0.8, 1.5], "promoted_shift": [0.1, 0.2, 0.3]}


def tune(m: pd.DataFrame, seasons, grid: dict = TUNE_GRID) -> tuple[Params, list[dict]]:
    """Grid search on 1X2 log loss over tuning seasons only (never the test seasons)."""
    import itertools
    results = []
    for xi, l2, shift in itertools.product(grid["xi"], grid["l2"], grid["promoted_shift"]):
        p = Params(xi=xi, l2=l2, promoted_shift=shift)
        preds = walk_forward(m, seasons, p)
        df = preds.merge(m[["match_id", "ft_home", "ft_away"]], on="match_id")
        y = np.where(df.ft_home > df.ft_away, 0, np.where(df.ft_home == df.ft_away, 1, 2))
        ll = metrics.log_loss(np.array([markets.market_prob(mk, "1x2") for mk in df.markets]), y)
        results.append({**p.to_dict(), "log_loss_1x2": round(ll, 5)})
    best = min(results, key=lambda r: r["log_loss_1x2"])
    return Params(**{k: best[k] for k in Params().to_dict()}), sorted(results, key=lambda r: r["log_loss_1x2"])


def closing_implied(odds: pd.DataFrame, market: str) -> pd.DataFrame:
    """Market implied probabilities from average closing odds (pre-match average as fallback)."""
    sels = ["H", "D", "A"] if market == "1x2" else ["over", "under"]
    o = odds[odds.market == market].sort_values("is_closing")  # closing rows last, so they win
    wide = o.pivot_table(index=["match_id", "is_closing"], columns="selection", values="price").reset_index()
    wide = wide.dropna(subset=sels).drop_duplicates("match_id", keep="last").set_index("match_id")
    probs = metrics.implied(wide[sels].to_numpy())
    return pd.DataFrame(probs, index=wide.index, columns=sels).assign(is_closing=wide.is_closing)


def score(preds: pd.DataFrame, m: pd.DataFrame, odds: pd.DataFrame, key: str, bins: int = 10) -> dict | None:
    """Model vs market (and calibration) for one market over finished matches."""
    df = preds.merge(m[["match_id", "season", "kickoff", "ht_home", "ht_away", "ft_home", "ft_away", "status"]],
                     on="match_id")
    df = df[(df.status == "finished") & df.ht_home.notna() & df.ht_away.notna()].sort_values("kickoff")
    if df.empty:
        return None
    y = np.array([markets.market_outcome(key, *r) for r in
                  df[["ht_home", "ht_away", "ft_home", "ft_away"]].itertuples(index=False)])
    p = np.array([markets.market_prob(mk, key) for mk in df.markets])
    out = {"market": key, "label": markets.SCORED_MARKETS[key], "model": metrics.summary(p, y)}

    if key == "1x2":
        out["calibration"] = {name: metrics.calibration(p[:, c], y == c, bins)
                              for c, name in enumerate(["home", "draw", "away"])}
    else:
        out["calibration"] = {"yes": metrics.calibration(p, y, bins)}

    if key in ("1x2", "ou25"):
        imp = closing_implied(odds, key)
        has = df.match_id.isin(imp.index).to_numpy()
        if has.sum():
            q = imp.loc[df.match_id[has]]
            q = q[["H", "D", "A"]].to_numpy() if key == "1x2" else q["over"].to_numpy()
            out["model_on_market_subset"] = metrics.summary(p[has], y[has])
            out["bookmaker"] = metrics.summary(q, y[has])
            out["roi"] = simulated_roi(df[has], p[has], y[has], odds, key)

    # Rolling 100-match log loss, model vs market, for the track-record chart.
    ll_model = -np.log(np.clip(_picked(p, y), 1e-12, 1))
    series = pd.DataFrame({"kickoff": df.kickoff.to_numpy(), "model": ll_model})
    if "bookmaker" in out:
        ll_mkt = np.full(len(df), np.nan)
        ll_mkt[has] = -np.log(np.clip(_picked(q, y[has]), 1e-12, 1))
        series["market"] = ll_mkt
    roll = series.set_index("kickoff").rolling(100, min_periods=50).mean().iloc[::10].dropna(how="all")
    out["rolling_log_loss"] = [{"date": ts.strftime("%Y-%m-%d"), **{c: (None if pd.isna(v) else round(float(v), 4))
                                for c, v in r.items()}} for ts, r in roll.iterrows()]
    return out


def _picked(p, y):
    p = np.asarray(p)
    if p.ndim == 1:
        return np.where(y == 1, p, 1 - p)
    return p[np.arange(len(y)), y]


def simulated_roi(df: pd.DataFrame, p, y, odds: pd.DataFrame, key: str, edge: float = 0.05) -> dict:
    """Stake 1 unit whenever model probability x average closing price > 1 + edge."""
    sels = ["H", "D", "A"] if key == "1x2" else ["over", "under"]
    o = odds[(odds.market == key) & odds.is_closing].pivot_table(index="match_id", columns="selection", values="price")
    prices = o.reindex(df.match_id)[sels].to_numpy()
    probs = p if key == "1x2" else np.stack([p, 1 - p], axis=1)
    outcome = y if key == "1x2" else 1 - y  # column 0 = over
    value = probs * prices
    stakes = profit = 0.0
    for r in range(len(df)):
        if np.isnan(prices[r]).any():
            continue
        c = int(np.argmax(value[r]))
        if value[r, c] > 1 + edge:
            stakes += 1
            profit += prices[r, c] - 1 if outcome[r] == c else -1
    return {"bets": int(stakes), "profit_units": round(profit, 2), "roi": round(profit / stakes, 4) if stakes else None,
            "rule": f"bet when model% x average closing price > {1 + edge:.2f}"}
