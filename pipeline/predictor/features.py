"""Match features computed strictly from matches that kicked off before this one (no leakage).

Shown on the match page now; the inputs for the Week 3 gradient-boosting challengers.
Form uses every competition we hold for a team (e.g. Championship results still count after promotion);
Elo is rated within each league.
"""
from datetime import timedelta

import numpy as np
import pandas as pd

from . import config, elo

FEATURE_VERSION = "v1"
_COLS = ["gf", "ga", "h1_gf", "h1_ga", "xgf", "xga", "sotf", "sota"]


def _team_history(m: pd.DataFrame) -> dict[str, dict[str, np.ndarray]]:
    fin = m[(m.status == "finished") & m.ft_home.notna()]
    home = pd.DataFrame({"team": fin.home_id, "kickoff": fin.kickoff, "gf": fin.ft_home, "ga": fin.ft_away,
                         "h1_gf": fin.ht_home, "h1_ga": fin.ht_away, "xgf": fin.home_xg, "xga": fin.away_xg,
                         "sotf": fin.home_sot, "sota": fin.away_sot, "home": True})
    away = pd.DataFrame({"team": fin.away_id, "kickoff": fin.kickoff, "gf": fin.ft_away, "ga": fin.ft_home,
                         "h1_gf": fin.ht_away, "h1_ga": fin.ht_home, "xgf": fin.away_xg, "xga": fin.home_xg,
                         "sotf": fin.away_sot, "sota": fin.home_sot, "home": False})
    long = pd.concat([home, away]).sort_values("kickoff", kind="stable")
    out = {}
    for team, g in long.groupby("team"):
        d = {c: g[c].to_numpy(dtype=float) for c in _COLS}
        d["kickoff"] = g.kickoff.to_numpy(dtype="datetime64[ns]")
        d["home"] = g.home.to_numpy(dtype=bool)
        out[team] = d
    return out


def _mean(a: np.ndarray):
    a = a[~np.isnan(a)]
    return None if a.size == 0 else round(float(a.mean()), 3)


def _share(part: np.ndarray, total: np.ndarray):
    ok = ~np.isnan(part) & ~np.isnan(total)
    t = total[ok].sum()
    return None if t == 0 else round(float(part[ok].sum() / t), 3)


def team_features(hist: dict | None, kickoff, venue: str) -> dict:
    if hist is None:
        return {"form": [], "matches_played": 0}
    k = np.datetime64(pd.Timestamp(kickoff).to_datetime64(), "ns")
    n = int(np.searchsorted(hist["kickoff"], k, side="left"))
    if n == 0:
        return {"form": [], "matches_played": 0}
    s5, s10 = slice(max(0, n - 5), n), slice(max(0, n - 10), n)
    gf5, ga5 = hist["gf"][s5], hist["ga"][s5]
    venue_idx = np.flatnonzero(hist["home"][:n] == (venue == "H"))[-5:]
    form = ["W" if f > a else "D" if f == a else "L" for f, a in zip(gf5, ga5)]
    last = pd.Timestamp(hist["kickoff"][n - 1])
    return {
        "form": form,
        "points_per_game_5": round(sum({"W": 3, "D": 1, "L": 0}[f] for f in form) / len(form), 2),
        "goals_for_5": _mean(gf5), "goals_against_5": _mean(ga5),
        "goals_for_10": _mean(hist["gf"][s10]), "goals_against_10": _mean(hist["ga"][s10]),
        "venue_goals_for_5": _mean(hist["gf"][venue_idx]), "venue_goals_against_5": _mean(hist["ga"][venue_idx]),
        "xg_for_5": _mean(hist["xgf"][s5]), "xg_against_5": _mean(hist["xga"][s5]),
        "shots_on_target_for_5": _mean(hist["sotf"][s5]), "shots_on_target_against_5": _mean(hist["sota"][s5]),
        "first_half_share_scored_10": _share(hist["h1_gf"][s10], hist["gf"][s10]),
        "first_half_share_conceded_10": _share(hist["h1_ga"][s10], hist["ga"][s10]),
        "rest_days": int((pd.Timestamp(kickoff) - last).days),
        "matches_last_14d": int(np.sum(hist["kickoff"][:n] >= k - np.timedelta64(14, "D"))),
        "matches_played": n,
    }


def build(m: pd.DataFrame, since_season: int | None = None) -> list[dict]:
    """Feature rows for matches from `since_season` on (default: last season and this one)."""
    since = since_season if since_season is not None else config.current_season() - 1
    elo_df, _ = elo.compute(m)
    elo_by_id = elo_df.set_index("match_id")
    hist = _team_history(m)
    teams_by_league_season = m.groupby(["league", "season"]).home_id.agg(set).to_dict()
    now = config.now_utc()
    rows = []
    for r in m[m.season >= since].itertuples(index=False):
        prev = teams_by_league_season.get((r.league, r.season - 1), set())
        e = elo_by_id.loc[r.match_id]
        feats = {
            "home": {**team_features(hist.get(r.home_id), r.kickoff, "H"), "elo": round(float(e.elo_home), 1),
                     "promoted": bool(prev) and r.home_id not in prev},
            "away": {**team_features(hist.get(r.away_id), r.kickoff, "A"), "elo": round(float(e.elo_away), 1),
                     "promoted": bool(prev) and r.away_id not in prev},
        }
        feats["elo_diff"] = round(feats["home"]["elo"] - feats["away"]["elo"], 1)
        feats["elo_home_win_expectancy"] = round(elo.expected_home(e.elo_home, e.elo_away), 3)
        rows.append({"match_id": r.match_id, "feature_version": FEATURE_VERSION,
                     "as_of": min(r.kickoff.to_pydatetime(), now), "feature_json": feats})
    return rows
