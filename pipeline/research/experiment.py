"""Walk-forward experiments on model variants, scored exactly like the production backtest.

Usage (from pipeline/):  python -m research.experiment <name> [key=value ...]
  e.g.  python -m research.experiment base
        python -m research.experiment sot50 alpha=0.5 split=valid

Variant settings:
  alpha   share of each team's "goals" taken from shots on target (0 = production: goals only)
  xi, l2, promoted_shift, window_days   as in predictor.model.Params
  split   valid = tuning seasons (before each league's test seasons), test = the production backtest seasons

Writes research/out/<name>-<split>.pkl (one row per match) and prints 1X2 and over/under 2.5 log loss.
Nothing here touches the database or the production model.
"""
import platform
import sys
import time

if sys.platform == "win32":
    # Python 3.12+ asks Windows' WMI service for machine details while scipy and SQLAlchemy load. When WMI is stuck
    # that blocks for many minutes (seen on the dev machine, 2026-12-05); without it, platform falls back to env vars.
    def _skip_wmi(*args, **kwargs):
        raise OSError("WMI lookup skipped")

    platform._wmi_query = _skip_wmi

from dataclasses import replace
from datetime import timedelta
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from predictor import backtest, checks, config, db, markets, metrics
from predictor import dixon_coles as dc
from predictor.model import HALVES, Params, _priors, _warm_init

OUT = Path(__file__).resolve().parent / "out"


def fit_dc(hi, ai, x, y, xm, ym, w, n_teams, prior_att, prior_def, l2, init=None):
    """dixon_coles.fit, except the low-score correction uses the real goals (xm, ym) while the Poisson part may
    use a blended, non-integer target (x, y)."""
    hi, ai = np.asarray(hi), np.asarray(ai)

    def nll(theta):
        c, h, rho = theta[:3]
        att, dfn = theta[3:3 + n_teams], theta[3 + n_teams:]
        eh = c + h + att[hi] + dfn[ai]
        ea = c + att[ai] + dfn[hi]
        lam, mu = np.exp(eh), np.exp(ea)
        t, m00, m01, m10, m11 = dc._tau_terms(xm, ym, lam, mu, rho)
        ll = x * eh - lam + y * ea - mu + np.log(t)
        ra, rd = att - prior_att, dfn - prior_def
        value = -np.sum(w * ll) + l2 * (ra @ ra + rd @ rd)
        g_eh = w * (x - lam + (m00 * (-lam * mu * rho) + m01 * (lam * rho)) / t)
        g_ea = w * (y - mu + (m00 * (-lam * mu * rho) + m10 * (mu * rho)) / t)
        g_rho = (m00 * (-lam * mu) + m01 * lam + m10 * mu - m11) / t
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
    bounds = [(None, None), (None, None), dc.RHO_BOUNDS] + [(None, None)] * (2 * n_teams)
    return minimize(nll, init, jac=True, method="L-BFGS-B", bounds=bounds, options={"maxiter": 500}).x


def targets(hist: pd.DataFrame, w: np.ndarray, alpha: float) -> dict:
    """Per half: (home, away) Poisson targets. With alpha > 0, goals are blended with shots on target converted to
    goals at the window's own rate, split between halves by the window's share of goals before half-time."""
    g = {half: tuple(np.asarray(v, dtype=float) for v in HALVES[half](hist)) for half in ("h1", "h2")}
    if alpha <= 0:
        return g
    sh, sa = hist.home_sot.to_numpy(dtype=float), hist.away_sot.to_numpy(dtype=float)
    has = ~np.isnan(sh) & ~np.isnan(sa)
    if has.sum() < 100:
        return g
    fh, fa = hist.ft_home.to_numpy(dtype=float), hist.ft_away.to_numpy(dtype=float)
    k = np.sum(w[has] * (fh + fa)[has]) / np.sum(w[has] * (sh + sa)[has])
    share1 = np.sum(w * (hist.ht_home + hist.ht_away)) / np.sum(w * (fh + fa))
    out = {}
    for half, share in (("h1", share1), ("h2", 1 - share1)):
        gh, ga = g[half]
        out[half] = (np.where(has, (1 - alpha) * gh + alpha * k * share * np.nan_to_num(sh), gh),
                     np.where(has, (1 - alpha) * ga + alpha * k * share * np.nan_to_num(sa), ga))
    return out


def fit_as_of(m, cutoff, season, p: Params, alpha: float, warm=None):
    hist = m[(m.status == "finished") & (m.kickoff < cutoff) & (m.season >= config.TRAIN_FIRST_SEASON)
             & (m.kickoff >= cutoff - timedelta(days=p.window_days)) & m.ht_home.notna() & m.ht_away.notna()]
    season_teams = set(m.loc[m.season == season, "home_id"])
    team_list = sorted(set(hist.home_id) | set(hist.away_id) | season_teams)
    idx = {t: i for i, t in enumerate(team_list)}
    hi, ai = hist.home_id.map(idx).to_numpy(), hist.away_id.map(idx).to_numpy()
    w = np.exp(-p.xi * (cutoff - hist.kickoff).dt.total_seconds().to_numpy() / 86400)
    prior_att, prior_def = _priors(m, season, team_list, p.promoted_shift)
    tg = targets(hist, w, alpha)
    fits = {}
    for half in ("h1", "h2"):
        xm, ym = (np.asarray(v, dtype=float) for v in HALVES[half](hist))
        x, y = tg[half]
        init = _warm_init((warm or {}).get(half), team_list, prior_att, prior_def)
        theta = fit_dc(hi, ai, x, y, xm, ym, w, len(team_list), prior_att, prior_def, p.l2, init)
        fits[half] = dc.from_params(team_list, theta)
    return fits


def walk(args):
    """Walk-forward over one league's seasons; returns one row per finished match."""
    ml, seasons, p, alpha = args
    rows = []
    for season in seasons:
        sm = ml[(ml.season == season) & (ml.status == "finished") & ml.ht_home.notna()].sort_values("kickoff")
        warm, kickoffs, k = None, sm.kickoff.to_numpy(), 0
        while k < len(sm):
            start = pd.Timestamp(kickoffs[k])
            block = sm.iloc[k:][sm.kickoff.iloc[k:] < start + timedelta(days=backtest.STEP_DAYS)]
            fits = fit_as_of(ml, start.to_pydatetime(), season, p, alpha, warm)
            warm = {h: (f.teams, f.params()) for h, f in fits.items()}
            for r in block.itertuples(index=False):
                rates = {h: fits[h].rates(r.home_id, r.away_id) for h in ("h1", "h2")}
                g1 = dc.score_grid(*rates["h1"], fits["h1"].rho)
                g2 = dc.score_grid(*rates["h2"], fits["h2"].rho)
                ft = markets.full_time_grid(g1, g2)
                i, j = np.indices(ft.shape)
                rows.append({"match_id": r.match_id, "league": r.league, "season": season, "kickoff": r.kickoff,
                             "pH": ft[i > j].sum(), "pD": ft[i == j].sum(), "pA": ft[i < j].sum(),
                             "pO25": ft[i + j > 2].sum(), "xg_h": rates["h1"][0] + rates["h2"][0],
                             "xg_a": rates["h1"][1] + rates["h2"][1], "ft_home": r.ft_home, "ft_away": r.ft_away})
            k += len(block)
    return pd.DataFrame(rows)


def seasons_for(lg, ml, split: str, current: int) -> list[int]:
    have = set(ml.season)
    if split == "test":
        return [s for s in range(lg.backtest_from, current + 1) if s in have]
    if lg.code == config.TUNE_LEAGUE:
        return list(config.TUNE_SEASONS)
    return [s for s in (lg.backtest_from - 2, lg.backtest_from - 1) if s in have]


def score(df: pd.DataFrame, implied: pd.DataFrame) -> dict:
    y = np.where(df.ft_home > df.ft_away, 0, np.where(df.ft_home == df.ft_away, 1, 2))
    p = df[["pH", "pD", "pA"]].to_numpy()
    over = (df.ft_home + df.ft_away > 2).to_numpy()
    out = {"n": len(df), "ll_1x2": metrics.log_loss(p, y), "ll_ou25": metrics.log_loss(df.pO25.to_numpy(), over)}
    has = df.match_id.isin(implied.index).to_numpy()
    if has.any():
        q = implied.loc[df.match_id[has], ["H", "D", "A"]].to_numpy()
        out.update(n_mkt=int(has.sum()), ll_1x2_on_mkt=metrics.log_loss(p[has], y[has]),
                   ll_bookmaker=metrics.log_loss(q, y[has]))
    return out


def main(argv):
    name, opts = argv[0], dict(a.split("=", 1) for a in argv[1:])
    split = opts.pop("split", "test")
    opts_workers = opts.pop("workers", "4")
    alpha = float(opts.pop("alpha", 0))
    p = replace(Params(), **{k: (int(v) if k == "window_days" else float(v)) for k, v in opts.items()})
    engine = db.get_engine()
    m = checks.load_matches(engine)
    with engine.connect() as conn:
        odds = pd.read_sql(db.odds.select(), conn)
    implied = backtest.closing_implied(odds, "1x2")
    current = config.current_season()
    workers = int(opts_workers)
    cols = ["match_id", "league", "season", "kickoff", "home_id", "away_id", "ht_home", "ht_away", "ft_home",
            "ft_away", "home_sot", "away_sot", "status"]
    jobs = []
    for lg in config.active_leagues():
        ml = m.loc[m.league == lg.code, cols]
        for season in seasons_for(lg, ml, split, current):
            jobs.append((ml[ml.season <= season], [season], p, alpha))
    jobs.sort(key=lambda j: -len(j[0]))  # biggest first, so the pool finishes evenly
    t0 = time.time()
    with Pool(workers) as pool:  # each worker holds pandas + scipy: keep this small on a 16 GB machine
        df = pd.concat(pool.imap_unordered(walk, jobs), ignore_index=True)
    OUT.mkdir(exist_ok=True)
    df.to_pickle(OUT / f"{name}-{split}.pkl")
    s = score(df, implied)
    print(f"{name} [{split}] alpha={alpha} {p}  {time.time() - t0:.0f}s")
    print("  " + "  ".join(f"{k}={v:.4f}" if isinstance(v, float) else f"{k}={v}" for k, v in s.items()))


if __name__ == "__main__":
    main(sys.argv[1:])
