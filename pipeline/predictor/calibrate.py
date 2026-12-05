"""Elo calibration layer on top of the goals model's match-result chances.

The goals model sees three years of one league's goals and shots, and on its own is slightly overconfident. Elo
ratings (elo.py) carry a longer memory of results. This layer combines the two:

    p = softmax(scale * log p_goals + bias + weight * elo_diff / 400)      (away win is the reference class)

It is fitted by maximum likelihood on walk-forward predictions only, pooled across leagues. In the backtest each
season is calibrated using only predictions for matches that kicked off before that season. Live predictions use the
layer fitted on every finished walk-forward prediction. Research and results: pipeline/research/README.md.
"""
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from . import markets

MIN_TRAIN = 5000     # with fewer past predictions the layer stays off (one league's two seasons was too few)
L2 = 1.0             # ridge penalty on the Elo weights, per prediction
WARMUP_SEASONS = 2   # seasons predicted before each league's scored backtest, only to train this layer


@dataclass(frozen=True)
class Calibration:
    scale: float = 1.0
    bias: tuple = (0.0, 0.0, 0.0)
    weight: tuple = (0.0, 0.0, 0.0)
    n: int = 0       # predictions it was fitted on; 0 = off

    @property
    def active(self) -> bool:
        return self.n > 0

    def adjust(self, p, elo_diff) -> np.ndarray:
        """Corrected (home, draw, away) chances; p has shape (n, 3) or (3,), elo_diff = home minus away rating."""
        p, e = np.atleast_2d(np.asarray(p, dtype=float)), np.atleast_1d(np.asarray(elo_diff, dtype=float)) / 400
        z = self.scale * np.log(np.clip(p, 1e-9, 1)) + np.asarray(self.bias) + e[:, None] * np.asarray(self.weight)
        z -= z.max(axis=1, keepdims=True)
        ez = np.exp(z)
        return ez / ez.sum(axis=1, keepdims=True)

    def to_dict(self) -> dict:
        d = asdict(self)
        return {**d, "bias": [round(float(v), 5) for v in d["bias"]], "weight": [round(float(v), 5) for v in d["weight"]],
                "scale": round(float(d["scale"]), 5)}

    @classmethod
    def from_dict(cls, d: dict | None) -> "Calibration":
        if not d:
            return cls()
        return cls(float(d["scale"]), tuple(d["bias"]), tuple(d["weight"]), int(d.get("n", 0)))


def fit(p: np.ndarray, elo_diff: np.ndarray, y: np.ndarray) -> Calibration:
    """Fit the layer; y = 0/1/2 for home/draw/away. Returns the identity (off) with fewer than MIN_TRAIN rows."""
    n = len(y)
    if n < MIN_TRAIN:
        return Calibration()
    logp = np.log(np.clip(np.asarray(p, dtype=float), 1e-9, 1))
    e, y = np.asarray(elo_diff, dtype=float) / 400, np.asarray(y)

    def nll(th):
        z = th[0] * logp + np.array([th[1], th[2], 0.0]) + e[:, None] * np.array([th[3], th[4], 0.0])
        z -= z.max(axis=1, keepdims=True)
        lz = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
        return -lz[np.arange(n), y].mean() + L2 * (th[3] ** 2 + th[4] ** 2) / n

    th = minimize(nll, np.array([1.0, 0, 0, 0, 0]), method="L-BFGS-B").x
    return Calibration(float(th[0]), (float(th[1]), float(th[2]), 0.0), (float(th[3]), float(th[4]), 0.0), n)


def season_start(season: int) -> pd.Timestamp:
    return pd.Timestamp(season, 7, 1)


def backtest(preds: pd.DataFrame) -> tuple[pd.DataFrame, Calibration, dict]:
    """Calibrate walk-forward predictions season by season, never using a season's own matches.

    preds needs: season, kickoff, y (0/1/2), elo_diff, grid ({"h1", "h2"}) and markets (uncalibrated).
    Returns the calibrated predictions, the layer fitted on all of them (for live predictions) and the layer used for
    each season.
    """
    preds = preds.reset_index(drop=True)
    raw = np.array([markets.market_prob(mk, "1x2") for mk in preds.markets])
    elo_diff, y = preds.elo_diff.to_numpy(dtype=float), preds.y.to_numpy()
    new_markets, used = list(preds.markets), {}
    for season in sorted(preds.season.unique()):
        train = (preds.kickoff < season_start(season)).to_numpy()
        cal = fit(raw[train], elo_diff[train], y[train])
        used[int(season)] = cal
        if not cal.active:
            continue
        idx = np.flatnonzero((preds.season == season).to_numpy())
        adj = cal.adjust(raw[idx], elo_diff[idx])
        for k, i in enumerate(idx):
            g = preds.grid.iloc[i]
            new_markets[i] = markets.derive(g["h1"], g["h2"], adj[k])
    return preds.assign(markets=new_markets), fit(raw, elo_diff, y), used
