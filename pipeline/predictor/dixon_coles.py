"""Dixon-Coles goals model with exponential time decay and ridge shrinkage towards a team prior.

log(lambda) = intercept + home + attack[home] + defence[away]
log(mu)     = intercept + attack[away] + defence[home]
P(x, y) = tau(x, y) * Poisson(x; lambda) * Poisson(y; mu), tau corrects 0-0, 1-0, 0-1, 1-1.
"""
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.stats import poisson

MAX_GOALS = 8  # per team per half; P(more) is negligible
RHO_BOUNDS = (-0.2, 0.2)


@dataclass
class DixonColes:
    teams: list[str]
    attack: np.ndarray
    defence: np.ndarray
    intercept: float
    home: float
    rho: float

    def rates(self, home_team: str, away_team: str) -> tuple[float, float]:
        i, j = self.teams.index(home_team), self.teams.index(away_team)
        lam = np.exp(self.intercept + self.home + self.attack[i] + self.defence[j])
        mu = np.exp(self.intercept + self.attack[j] + self.defence[i])
        return float(lam), float(mu)

    def params(self) -> np.ndarray:
        return np.concatenate([[self.intercept, self.home, self.rho], self.attack, self.defence])


def _tau_terms(x, y, lam, mu, rho):
    m00, m01 = (x == 0) & (y == 0), (x == 0) & (y == 1)
    m10, m11 = (x == 1) & (y == 0), (x == 1) & (y == 1)
    t = np.ones_like(lam)
    t = np.where(m00, 1 - lam * mu * rho, t)
    t = np.where(m01, 1 + lam * rho, t)
    t = np.where(m10, 1 + mu * rho, t)
    t = np.where(m11, 1 - rho, t)
    return np.maximum(t, 1e-9), m00, m01, m10, m11


def fit(hi, ai, x, y, w, n_teams, prior_att, prior_def, l2, init=None, goals=None) -> np.ndarray:
    """Weighted maximum likelihood with an L2 penalty pulling attack/defence towards their priors.

    x, y may be non-integer targets (goals blended with shots on target); `goals` = the real (home, away) goals, which
    the low-score correction needs. Without it, x and y are the goals.
    """
    hi, ai = np.asarray(hi), np.asarray(ai)
    x, y, w = (np.asarray(v, dtype=float) for v in (x, y, w))
    xm, ym = (x, y) if goals is None else (np.asarray(v, dtype=float) for v in goals)

    def nll(theta):
        c, h, rho = theta[:3]
        att, dfn = theta[3:3 + n_teams], theta[3 + n_teams:]
        eh = c + h + att[hi] + dfn[ai]
        ea = c + att[ai] + dfn[hi]
        lam, mu = np.exp(eh), np.exp(ea)
        t, m00, m01, m10, m11 = _tau_terms(xm, ym, lam, mu, rho)
        ll = x * eh - lam + y * ea - mu + np.log(t)
        ra, rd = att - prior_att, dfn - prior_def
        value = -np.sum(w * ll) + l2 * (ra @ ra + rd @ rd)

        g_eh = x - lam + (m00 * (-lam * mu * rho) + m01 * (lam * rho)) / t
        g_ea = y - mu + (m00 * (-lam * mu * rho) + m10 * (mu * rho)) / t
        g_rho = (m00 * (-lam * mu) + m01 * lam + m10 * mu - m11) / t
        g_eh, g_ea = w * g_eh, w * g_ea
        grad = np.empty_like(theta)
        grad[0] = -(g_eh.sum() + g_ea.sum())
        grad[1] = -g_eh.sum()
        grad[2] = -np.sum(w * g_rho)
        grad[3:3 + n_teams] = -(np.bincount(hi, g_eh, n_teams) + np.bincount(ai, g_ea, n_teams)) + 2 * l2 * ra
        grad[3 + n_teams:] = -(np.bincount(ai, g_eh, n_teams) + np.bincount(hi, g_ea, n_teams)) + 2 * l2 * rd
        return value, grad

    if init is None:
        mean_goals = max(np.average((x + y) / 2, weights=w), 0.05)
        init = np.concatenate([[np.log(mean_goals), 0.2, 0.0], prior_att, prior_def])
    bounds = [(None, None), (None, None), RHO_BOUNDS] + [(None, None)] * (2 * n_teams)
    res = minimize(nll, init, jac=True, method="L-BFGS-B", bounds=bounds, options={"maxiter": 500})
    return res.x


def from_params(teams: list[str], theta: np.ndarray) -> DixonColes:
    n = len(teams)
    return DixonColes(teams, theta[3:3 + n], theta[3 + n:], float(theta[0]), float(theta[1]), float(theta[2]))


def score_grid(lam: float, mu: float, rho: float, max_goals: int = MAX_GOALS) -> np.ndarray:
    """grid[x, y] = P(home scores x, away scores y), with the Dixon-Coles low-score correction."""
    goals = np.arange(max_goals + 1)
    g = np.outer(poisson.pmf(goals, lam), poisson.pmf(goals, mu))
    g[0, 0] *= 1 - lam * mu * rho
    g[0, 1] *= 1 + lam * rho
    g[1, 0] *= 1 + mu * rho
    g[1, 1] *= 1 - rho
    g = np.clip(g, 0, None)
    return g / g.sum()
