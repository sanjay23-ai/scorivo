"""Production goals model: Dixon-Coles fitted separately to each half, with time decay.

Each team's "goals" are half real goals, half shots on target converted to goals at the window's own rate (shots on
target are a less noisy sign of strength than goals). The match-result chances are then corrected by the Elo
calibration layer (calibrate.py). Research and results: pipeline/research/README.md.

Only matches that kicked off before the cutoff are used, so a fit "as of" a match's kick-off never
sees that match or anything after it.
"""
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from . import config, markets
from . import dixon_coles as dc

HALVES = {
    "h1": lambda d: (d.ht_home, d.ht_away),
    "h2": lambda d: (d.ft_home - d.ht_home, d.ft_away - d.ht_away),
    "ft": lambda d: (d.ft_home, d.ft_away),   # comparison model only
}


@dataclass
class Params:
    # Tuned on the two seasons before each league's test seasons (research/README.md), then frozen.
    xi: float = 0.004              # time decay per day (half-life ~6 months)
    l2: float = 0.8                # shrinkage of attack/defence towards the team prior
    promoted_shift: float = 0.1    # promoted teams' prior: weaker attack and defence
    window_days: int = 3 * 365
    sot_weight: float = 0.5        # share of each "goal" count taken from shots on target (0 = goals only)

    def to_dict(self) -> dict:
        return asdict(self)


def _priors(m: pd.DataFrame, season: int, team_list: list[str], shift: float):
    this = set(m.loc[m.season == season, "home_id"])
    prev = set(m.loc[m.season == season - 1, "home_id"])
    promoted = this - prev if prev else set()
    att = np.array([-shift if t in promoted else 0.0 for t in team_list])
    return att, -att


class HalvesModel:
    def __init__(self, fits: dict[str, dc.DixonColes]):
        self.fits = fits

    def predict(self, home: str, away: str, calibration=None, elo_diff: float = 0.0) -> dict:
        """Markets for one match. With a calibration layer and the pre-match Elo difference (home minus away), the
        match-result chances are corrected and the full-time grid rescaled to agree with them."""
        l1, m1 = self.fits["h1"].rates(home, away)
        l2, m2 = self.fits["h2"].rates(home, away)
        g1 = dc.score_grid(l1, m1, self.fits["h1"].rho)
        g2 = dc.score_grid(l2, m2, self.fits["h2"].rho)
        outcome = None
        if calibration is not None and calibration.active:
            outcome = calibration.adjust(markets.outcome_probs(markets.full_time_grid(g1, g2)), elo_diff)[0]
        return {"lambda_h1": l1, "mu_h1": m1, "lambda_h2": l2, "mu_h2": m2,
                "grid": {"h1": g1, "h2": g2}, "markets": markets.derive(g1, g2, outcome)}

    def predict_ft_direct(self, home: str, away: str) -> tuple[float, float, float]:
        lam, mu = self.fits["ft"].rates(home, away)
        g = dc.score_grid(lam, mu, self.fits["ft"].rho, max_goals=12)
        i, j = np.indices(g.shape)
        return float(g[i > j].sum()), float(g[i == j].sum()), float(g[i < j].sum())

    def warm(self) -> dict:
        return {k: (f.teams, f.params()) for k, f in self.fits.items()}


def _warm_init(warm, team_list, prior_att, prior_def):
    if warm is None:
        return None
    teams_prev, theta = warm
    n_prev, n = len(teams_prev), len(team_list)
    pos = {t: i for i, t in enumerate(teams_prev)}
    att = np.array([theta[3 + pos[t]] if t in pos else prior_att[k] for k, t in enumerate(team_list)])
    dfn = np.array([theta[3 + n_prev + pos[t]] if t in pos else prior_def[k] for k, t in enumerate(team_list)])
    return np.concatenate([theta[:3], att, dfn])


def fit_as_of(m: pd.DataFrame, cutoff: datetime, season: int, p: Params, warm: dict | None = None,
              halves=("h1", "h2")) -> HalvesModel:
    hist = m[(m.status == "finished") & (m.kickoff < cutoff) & (m.season >= config.TRAIN_FIRST_SEASON)
             & (m.kickoff >= cutoff - timedelta(days=p.window_days)) & m.ht_home.notna() & m.ht_away.notna()]
    season_teams = set(m.loc[m.season == season, "home_id"])
    team_list = sorted(set(hist.home_id) | set(hist.away_id) | season_teams)
    idx = {t: i for i, t in enumerate(team_list)}
    hi, ai = hist.home_id.map(idx).to_numpy(), hist.away_id.map(idx).to_numpy()
    w = np.exp(-p.xi * (cutoff - hist.kickoff).dt.total_seconds().to_numpy() / 86400)
    prior_att, prior_def = _priors(m, season, team_list, p.promoted_shift)

    fits = {}
    for half in halves:
        goals = tuple(np.asarray(v, dtype=float) for v in HALVES[half](hist))
        x, y = _targets(hist, w, half, goals, p.sot_weight)
        init = _warm_init((warm or {}).get(half), team_list, prior_att, prior_def)
        theta = dc.fit(hi, ai, x, y, w, len(team_list), prior_att, prior_def, p.l2, init, goals=goals)
        fits[half] = dc.from_params(team_list, theta)
    return HalvesModel(fits)


def _targets(hist: pd.DataFrame, w: np.ndarray, half: str, goals: tuple, sot_weight: float):
    """Poisson targets for one half: goals blended with shots on target, converted to goals at the window's own rate
    and split between the halves by the window's share of goals before half-time. Matches without shots on target
    (some lower leagues) keep their goals."""
    if sot_weight <= 0:
        return goals
    sh, sa = hist.home_sot.to_numpy(dtype=float), hist.away_sot.to_numpy(dtype=float)
    has = ~np.isnan(sh) & ~np.isnan(sa)
    if has.sum() < 100:
        return goals
    fh, fa = hist.ft_home.to_numpy(dtype=float), hist.ft_away.to_numpy(dtype=float)
    per_shot = np.sum(w[has] * (fh + fa)[has]) / max(np.sum(w[has] * (sh + sa)[has]), 1e-9)
    first = np.sum(w * (hist.ht_home + hist.ht_away).to_numpy(dtype=float)) / max(np.sum(w * (fh + fa)), 1e-9)
    share = {"h1": first, "h2": 1 - first, "ft": 1.0}[half]
    return tuple(np.where(has, (1 - sot_weight) * g + sot_weight * per_shot * share * np.nan_to_num(s), g)
                 for g, s in ((goals[0], sh), (goals[1], sa)))
