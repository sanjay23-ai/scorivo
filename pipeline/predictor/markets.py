"""Every market comes from the two half grids (and the full-time grid they make), so the numbers always agree."""
import numpy as np
from scipy.signal import convolve2d

HEATMAP_SIZE = 7  # 0-6 goals each side


def full_time_grid(h1: np.ndarray, h2: np.ndarray) -> np.ndarray:
    """Full-time score = 1st-half score + 2nd-half score (halves modelled independently)."""
    return convolve2d(h1, h2)


def _half(grid: np.ndarray) -> dict:
    i, j = np.indices(grid.shape)
    tot = i + j
    return {
        "xg_home": float((grid * i).sum()), "xg_away": float((grid * j).sum()), "xg": float((grid * tot).sum()),
        "over05": float(grid[tot >= 1].sum()), "over15": float(grid[tot >= 2].sum()),
    }


def outcome_probs(ft: np.ndarray) -> np.ndarray:
    """(home win, draw, away win) from a full-time grid."""
    i, j = np.indices(ft.shape)
    return np.array([ft[i > j].sum(), ft[i == j].sum(), ft[i < j].sum()])


def rescale(ft: np.ndarray, outcome) -> np.ndarray:
    """Scale the home-win, draw and away-win regions of a grid so they sum to `outcome` (the calibrated 1X2).
    Within each region the scorelines keep their relative chances."""
    i, j = np.indices(ft.shape)
    regions = (i > j, i == j, i < j)
    have = outcome_probs(ft)
    out = ft.copy()
    for region, now, want in zip(regions, have, outcome):
        if now > 0:
            out[region] *= want / now
    return out / out.sum()


def derive(h1: np.ndarray, h2: np.ndarray, outcome=None) -> dict:
    """All markets. With `outcome` (the calibrated home/draw/away chances) the full-time grid is rescaled to match it
    first, so result, goals, both-teams-to-score and scorelines still sum from one grid; half markets use the halves."""
    ft = full_time_grid(h1, h2)
    if outcome is not None:
        ft = rescale(ft, outcome)
    i, j = np.indices(ft.shape)
    tot = i + j
    flat = np.argsort(ft, axis=None)[::-1][:5]
    return {
        "1x2": {"home": float(ft[i > j].sum()), "draw": float(ft[i == j].sum()), "away": float(ft[i < j].sum())},
        "xg": {"home": float((ft * i).sum()), "away": float((ft * j).sum()), "total": float((ft * tot).sum())},
        "total": {"over15": float(ft[tot >= 2].sum()), "over25": float(ft[tot >= 3].sum()),
                  "over35": float(ft[tot >= 4].sum())},
        "h1": _half(h1),
        "h2": _half(h2),
        "btts": {"yes": float(ft[(i >= 1) & (j >= 1)].sum())},
        "top_scores": [{"home": int(k // ft.shape[1]), "away": int(k % ft.shape[1]), "p": float(ft.flat[k])}
                       for k in flat],
        "heatmap": np.round(ft[:HEATMAP_SIZE, :HEATMAP_SIZE], 5).tolist(),
    }


# Binary/multiclass markets scored in the track record: key -> (path into derive(), outcome function)
SCORED_MARKETS = {
    "1x2": "Match result",
    "ou25": "Over/Under 2.5 goals",
    "ou15": "Over/Under 1.5 goals",
    "ou35": "Over/Under 3.5 goals",
    "btts": "Both teams to score",
    "h1_ou05": "1st half over 0.5",
    "h1_ou15": "1st half over 1.5",
    "h2_ou05": "2nd half over 0.5",
    "h2_ou15": "2nd half over 1.5",
}


def market_prob(markets: dict, key: str):
    """Model probability for a scored market: a (home, draw, away) tuple for 1x2, else P(yes/over)."""
    if key == "1x2":
        m = markets["1x2"]
        return (m["home"], m["draw"], m["away"])
    if key == "btts":
        return markets["btts"]["yes"]
    if key.startswith("ou"):
        return markets["total"][f"over{key[2:]}"]
    half, line = key.split("_")
    return markets[half][f"over{line[2:]}"]


def market_outcome(key: str, ht_home, ht_away, ft_home, ft_away):
    """Observed outcome: 0/1/2 (home/draw/away) for 1x2, else 0/1."""
    if key == "1x2":
        return 0 if ft_home > ft_away else 1 if ft_home == ft_away else 2
    if key == "btts":
        return int(ft_home >= 1 and ft_away >= 1)
    if key.startswith("ou"):
        return int(ft_home + ft_away > int(key[2:]) / 10)
    half, line = key.split("_")
    goals = ht_home + ht_away if half == "h1" else (ft_home - ht_home) + (ft_away - ht_away)
    return int(goals > int(line[2:]) / 10)
