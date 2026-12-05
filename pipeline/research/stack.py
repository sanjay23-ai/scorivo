"""A learned correction layer on top of the Dixon-Coles probabilities, fitted walk-forward by season.

p(outcome) = softmax(s * log p_dc + b + w . x), with x = Elo difference, expected-goals total and their
interactions; trained only on matches that kicked off before the season being predicted.

Usage (from pipeline/):  python -m research.stack g-a0.5-x0.004
"""
import platform
import sys

if sys.platform == "win32":  # see experiment.py: skip the stuck WMI lookup while scipy loads
    def _skip_wmi(*args, **kwargs):
        raise OSError("WMI lookup skipped")

    platform._wmi_query = _skip_wmi

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import minimize  # noqa: E402

from predictor import checks, db, elo  # noqa: E402
from research.compare import OUT  # noqa: E402


def design(df: pd.DataFrame, feats: list[str]) -> tuple[np.ndarray, np.ndarray]:
    logp = np.log(np.clip(df[["pH", "pD", "pA"]].to_numpy(), 1e-9, 1))
    cols = {
        "elo": (df.elo_home - df.elo_away).to_numpy() / 400,
        "goals": np.log(df.xg_h + df.xg_a).to_numpy(),
        "elo_x_goals": (df.elo_home - df.elo_away).to_numpy() / 400 * np.log(df.xg_h + df.xg_a).to_numpy(),
        "dc_gap": np.log(df.pH / df.pA).to_numpy(),
    }
    x = np.column_stack([cols[f] for f in feats]) if feats else np.zeros((len(df), 0))
    return logp, x


def fit(logp, x, y, l2=1.0):
    k = x.shape[1]

    def unpack(th):
        s, b = th[0], np.array([th[1], th[2], 0.0])
        w = np.zeros((k, 3))
        w[:, 0], w[:, 1] = th[3:3 + k], th[3 + k:3 + 2 * k]
        return s, b, w

    def nll(th):
        s, b, w = unpack(th)
        z = s * logp + b + x @ w
        z -= z.max(axis=1, keepdims=True)
        lz = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
        return -lz[np.arange(len(y)), y].mean() + l2 * np.sum(th[3:] ** 2) / len(y)

    th0 = np.concatenate([[1.0, 0.0, 0.0], np.zeros(2 * k)])
    return unpack(minimize(nll, th0, method="L-BFGS-B").x)


def predict(params, logp, x):
    s, b, w = params
    z = s * logp + b + x @ w
    z -= z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def ll(p, y):
    return float(-np.log(np.clip(p[np.arange(len(y)), y], 1e-12, 1)).mean())


def main(name: str):
    pool = pd.concat([pd.read_pickle(OUT / f"{name}-valid.pkl").assign(split="valid"),
                      pd.read_pickle(OUT / f"{name}-test.pkl").assign(split="test")], ignore_index=True)
    ratings, _ = elo.compute(checks.load_matches(db.get_engine()))
    pool = pool.merge(ratings, on="match_id")
    pool["y"] = np.where(pool.ft_home > pool.ft_away, 0, np.where(pool.ft_home == pool.ft_away, 1, 2))
    test = pool[pool.split == "test"]
    print(f"{len(test)} test matches; Dixon-Coles alone {ll(test[['pH', 'pD', 'pA']].to_numpy(), test.y.to_numpy()):.4f}")
    for feats in ([], ["elo"], ["goals"], ["elo", "goals"], ["elo", "goals", "elo_x_goals"]):
        preds = []
        for season in sorted(test.season.unique()):
            start = pd.Timestamp(season, 7, 1)
            train = pool[pool.kickoff < start]
            target = test[test.season == season]
            params = fit(*design(train, feats), train.y.to_numpy())
            preds.append(pd.DataFrame(predict(params, *design(target, feats)), index=target.index))
        p = pd.concat(preds).loc[test.index].to_numpy()
        print(f"  stack {feats or ['scale + intercepts only']}: {ll(p, test.y.to_numpy()):.4f}")


if __name__ == "__main__":
    main(sys.argv[1])
