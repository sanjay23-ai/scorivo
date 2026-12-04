"""Elo ratings (feature generator). Every rating is the one held before kick-off."""
import numpy as np
import pandas as pd

K = 20.0
HOME_ADV = 65.0
SEASON_REGRESSION = 0.2   # pull every rating 20% back to 1500 each summer
START = 1500.0


def _gd_multiplier(gd: int) -> float:
    gd = abs(gd)
    return 1.0 if gd <= 1 else 1.5 if gd == 2 else (11 + gd) / 8


def expected_home(r_home: float, r_away: float) -> float:
    return 1.0 / (1.0 + 10 ** ((r_away - r_home - HOME_ADV) / 400))


def compute(matches: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    """Pre-match Elo for every match (finished or scheduled), rated separately within each league."""
    if "league" in matches and matches.league.nunique() > 1:
        parts = [_compute_league(g) for _, g in matches.groupby("league")]
        return pd.concat([p[0] for p in parts], ignore_index=True), {k: v for p in parts for k, v in p[1].items()}
    return _compute_league(matches)


def _compute_league(matches: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    ratings: dict[str, float] = {}
    prev_teams: set[str] = set()
    out = []
    for season, g in matches.sort_values("kickoff").groupby("season", sort=True):
        season_teams = set(g.home_id) | set(g.away_id)
        relegated = prev_teams - season_teams
        promoted_start = np.mean([ratings[t] for t in relegated]) if relegated else START
        for t in list(ratings):
            ratings[t] = START + (ratings[t] - START) * (1 - SEASON_REGRESSION)
        for t in season_teams - prev_teams:
            ratings[t] = promoted_start
        for row in g.itertuples(index=False):
            rh, ra = ratings[row.home_id], ratings[row.away_id]
            out.append((row.match_id, rh, ra))
            if row.status != "finished" or pd.isna(row.ft_home):
                continue
            score = 1.0 if row.ft_home > row.ft_away else 0.5 if row.ft_home == row.ft_away else 0.0
            delta = K * _gd_multiplier(row.ft_home - row.ft_away) * (score - expected_home(rh, ra))
            ratings[row.home_id] = rh + delta
            ratings[row.away_id] = ra - delta
        prev_teams = season_teams
    return pd.DataFrame(out, columns=["match_id", "elo_home", "elo_away"]), ratings
