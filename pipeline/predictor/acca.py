"""Accumulator (acca) builder on top of the model's probabilities.

One leg per match. Each leg carries a chance and a price.

Chance: the model's probability, averaged 50/50 with the bookmaker's margin-free probability whenever the bookmaker has
priced that market. On its own the model overrates the legs it picks, because "most likely at these odds" means "where
the model disagrees most with the market", and those disagreements are mostly the model's errors. In the daily
backtest from 2023/24 the blend made "most likely" accas honest (30.0% expected, 30.1% landed); model-only
predictions expected 32% and landed 23.6%.

Price:
- the average bookmaker price when football-data has one (match result, over/under 2.5 goals);
- otherwise an estimate: the fair price with the average bookmaker margin taken off, so an unpriced leg never looks
  better than a priced one just because nobody has charged a margin on it yet.

Two modes:
- "target": of every combination whose total odds land between `target` and 1.5 x `target`, the one the model rates
  most likely to win. The margin is charged on every leg, so this usually means a few longer-priced legs rather than
  many "bankers".
- "likely": the `legs` legs the model is most confident about, whatever the total odds.

Legs in different matches are treated as independent.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np

BLEND = 0.5          # weight on the model where the bookmaker has a view; the rest is the bookmaker's
EST_MARGIN = 1.065   # median overround of football-data's average pre-match 1X2 prices (O/U 2.5: 1.061)
MIN_LEG_ODDS = 1.10  # shorter prices are rarely offered and add nothing to an acca
MAX_LEGS = 10
TARGET_SLACK = 1.5   # accept total odds up to 1.5 x the target
GROUPS = ("result", "double", "goals", "btts")
PRICED_GROUPS = ("result", "goals")  # groups with at least some real bookmaker prices


@dataclass(frozen=True)
class Selection:
    group: str
    label: str           # {home} / {away} are filled with team names
    prob: callable       # model markets dict -> probability
    priced: tuple | None  # (odds market, selection) when football-data publishes a price
    wins: callable       # (home goals, away goals) -> bool


def _r(m, k):
    return m["1x2"][k]


SELECTIONS: dict[str, Selection] = {
    "home": Selection("result", "{home} to win", lambda m: _r(m, "home"), ("1x2", "H"), lambda h, a: h > a),
    "draw": Selection("result", "Draw", lambda m: _r(m, "draw"), ("1x2", "D"), lambda h, a: h == a),
    "away": Selection("result", "{away} to win", lambda m: _r(m, "away"), ("1x2", "A"), lambda h, a: h < a),
    "home_draw": Selection("double", "{home} or draw", lambda m: _r(m, "home") + _r(m, "draw"), None, lambda h, a: h >= a),
    "draw_away": Selection("double", "Draw or {away}", lambda m: _r(m, "draw") + _r(m, "away"), None, lambda h, a: h <= a),
    "home_away": Selection("double", "{home} or {away} (no draw)", lambda m: _r(m, "home") + _r(m, "away"), None,
                           lambda h, a: h != a),
    "over15": Selection("goals", "Over 1.5 goals", lambda m: m["total"]["over15"], None, lambda h, a: h + a >= 2),
    "under15": Selection("goals", "Under 1.5 goals", lambda m: 1 - m["total"]["over15"], None, lambda h, a: h + a <= 1),
    "over25": Selection("goals", "Over 2.5 goals", lambda m: m["total"]["over25"], ("ou25", "over"), lambda h, a: h + a >= 3),
    "under25": Selection("goals", "Under 2.5 goals", lambda m: 1 - m["total"]["over25"], ("ou25", "under"),
                         lambda h, a: h + a <= 2),
    "over35": Selection("goals", "Over 3.5 goals", lambda m: m["total"]["over35"], None, lambda h, a: h + a >= 4),
    "under35": Selection("goals", "Under 3.5 goals", lambda m: 1 - m["total"]["over35"], None, lambda h, a: h + a <= 3),
    "btts_yes": Selection("btts", "Both teams to score", lambda m: m["btts"]["yes"], None, lambda h, a: h > 0 and a > 0),
    "btts_no": Selection("btts", "Not both teams to score", lambda m: 1 - m["btts"]["yes"], None,
                         lambda h, a: not (h > 0 and a > 0)),
}


@dataclass(frozen=True)
class Leg:
    match_id: str
    key: str
    group: str
    label: str
    p: float                # chance used to build the acca (model, blended with the bookmaker where priced)
    model_p: float          # the model's own probability
    odds: float             # bookmaker average price, or estimate
    priced: bool            # True = real bookmaker price
    market_p: float | None  # bookmaker's margin-free probability, when it has priced this market

    def as_dict(self) -> dict:
        return asdict(self)


def _implied(prices: dict, market: str, sels: tuple) -> dict | None:
    got = [prices.get((market, s)) for s in sels]
    if not all(got):
        return None
    inv = [1 / x for x in got]
    return {s: v / sum(inv) for s, v in zip(sels, inv)}


def candidates(match_id: str, home: str, away: str, model: dict, prices: dict, groups=GROUPS,
               min_p: float = 0.0, priced_only: bool = False) -> list[Leg]:
    """Every allowed leg for one match. `prices` maps (market, selection) -> average decimal odds."""
    imp_1x2 = _implied(prices, "1x2", ("H", "D", "A"))
    imp_ou = _implied(prices, "ou25", ("over", "under"))
    market_of = {
        "home": imp_1x2 and imp_1x2["H"], "draw": imp_1x2 and imp_1x2["D"], "away": imp_1x2 and imp_1x2["A"],
        "home_draw": imp_1x2 and imp_1x2["H"] + imp_1x2["D"], "draw_away": imp_1x2 and imp_1x2["D"] + imp_1x2["A"],
        "home_away": imp_1x2 and imp_1x2["H"] + imp_1x2["A"],
        "over25": imp_ou and imp_ou["over"], "under25": imp_ou and imp_ou["under"],
    }
    legs = []
    for key, s in SELECTIONS.items():
        if s.group not in groups or (priced_only and not s.priced):
            continue
        model_p = float(s.prob(model))
        market_p = market_of.get(key)
        p = model_p if market_p is None else BLEND * model_p + (1 - BLEND) * market_p
        if p < min_p or p >= 0.999:
            continue
        price = prices.get(s.priced) if s.priced else None
        if price:
            odds, priced = float(price), True
        elif priced_only:
            continue
        else:  # what a bookmaker would roughly pay: its own view if it has one, else ours, less the usual margin
            odds, priced = 1 / ((market_p or model_p) * EST_MARGIN), False
        if odds < MIN_LEG_ODDS:
            continue
        legs.append(Leg(match_id, key, s.group, s.label.format(home=home, away=away), p, model_p, round(odds, 2),
                        priced, market_p))
    return legs


def build_target(pool: list[list[Leg]], target: float, max_legs: int = MAX_LEGS, min_legs: int = 2,
                 step: float = 0.002) -> list[Leg] | None:
    """Most likely combination (one leg per match) with total odds in [target, TARGET_SLACK x target].

    Dynamic programme over (legs used, total log-odds bucket) keeping the best total log-probability.
    """
    if target <= 1:
        return None
    lo, hi = math.log(target), math.log(target * TARGET_SLACK)
    n_b = int(math.ceil(hi / step)) + 1
    dp = np.full((max_legs + 1, n_b), -np.inf)
    dp[0, 0] = 0.0
    picks = []
    for legs in pool:
        new = dp.copy()
        pick = np.full(dp.shape, -1, dtype=np.int8)
        for ci, leg in enumerate(legs):
            k = int(round(math.log(leg.odds) / step))
            if k <= 0 or k >= n_b:
                continue
            src = dp[:-1, : n_b - k] + math.log(leg.p)
            dst = new[1:, k:]
            better = src > dst
            dst[better] = src[better]
            pick[1:, k:][better] = ci
        dp = new
        picks.append(pick)

    b_lo = int(math.ceil(lo / step))
    region = dp[min_legs:, b_lo:]
    if not np.isfinite(region).any():
        return None
    li, bi = np.unravel_index(np.argmax(region), region.shape)
    n, b = int(li) + min_legs, int(bi) + b_lo
    chosen = []
    for mi in range(len(pool) - 1, -1, -1):
        ci = picks[mi][n, b]
        if ci >= 0:
            leg = pool[mi][ci]
            chosen.append(leg)
            n -= 1
            b -= int(round(math.log(leg.odds) / step))
    return chosen[::-1] if len(chosen) >= min_legs else None


def build_likely(pool: list[list[Leg]], legs: int) -> list[Leg] | None:
    """The `legs` legs the model is most sure of, at most one per match."""
    best = [max(ls, key=lambda leg: (leg.p, leg.odds)) for ls in pool if ls]
    best.sort(key=lambda leg: leg.p, reverse=True)
    chosen = best[:legs]
    return chosen if len(chosen) >= 2 else None


def build(pool: list[list[Leg]], mode: str, target: float, legs: int) -> list[Leg] | None:
    return build_target(pool, target) if mode == "target" else build_likely(pool, legs)


def summarise(legs: list[Leg]) -> dict:
    odds = math.prod(leg.odds for leg in legs)
    chance = math.prod(leg.p for leg in legs)
    all_market = all(leg.market_p is not None for leg in legs)
    return {"total_odds": round(odds, 2), "chance": chance, "model_p": math.prod(leg.model_p for leg in legs),
            "market_p": math.prod(leg.market_p for leg in legs) if all_market else None,
            "priced_legs": sum(leg.priced for leg in legs), "expected_return": chance * odds}


def leg_result(key: str, ft_home, ft_away) -> bool | None:
    if ft_home is None or ft_away is None or (isinstance(ft_home, float) and math.isnan(ft_home)):
        return None
    return bool(SELECTIONS[key].wins(int(ft_home), int(ft_away)))


def backtest(days: list[tuple[str, list[list[Leg]], dict]], mode: str, target: float, legs: int) -> dict | None:
    """Build one acca per day from walk-forward predictions and settle it.

    `days` = [(iso date, pool, {match_id: (ft_home, ft_away)})]. Stake 1 unit per acca.
    """
    rows = []
    for day, pool, results in days:
        chosen = build_target(pool, target, step=0.01) if mode == "target" else build_likely(pool, legs)
        if not chosen:
            continue
        s = summarise(chosen)
        won = all(leg_result(leg.key, *results[leg.match_id]) for leg in chosen)
        rows.append({"date": day, "legs": len(chosen), "odds": s["total_odds"], "chance": s["chance"],
                     "market_p": s["market_p"], "won": won})
    if not rows:
        return None
    n = len(rows)
    wins = sum(r["won"] for r in rows)
    profit, cum, streak, worst = 0.0, [], 0, 0
    for r in rows:
        profit += r["odds"] - 1 if r["won"] else -1
        cum.append({"date": r["date"], "profit": round(profit, 2)})
        streak = 0 if r["won"] else streak + 1
        worst = max(worst, streak)
    stride = max(1, len(cum) // 300)  # keep the chart light
    series = cum[::stride] if cum[-1] in cum[::stride] else cum[::stride] + [cum[-1]]
    market = [r["market_p"] for r in rows if r["market_p"] is not None]
    return {
        "accas": n, "won": wins, "hit_rate": wins / n,
        "expected_hit_rate": float(np.mean([r["chance"] for r in rows])),
        "market_hit_rate": float(np.mean(market)) if market else None,
        "median_odds": float(np.median([r["odds"] for r in rows])),
        "mean_legs": float(np.mean([r["legs"] for r in rows])),
        "profit_units": round(profit, 2), "roi": profit / n, "longest_losing_run": worst,
        "first": rows[0]["date"], "last": rows[-1]["date"], "cumulative": series,
        "recent": rows[-10:][::-1],
    }
