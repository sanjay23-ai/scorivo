"""Compare two experiment outputs match by match: per league and per season, with a paired bootstrap interval.

Usage (from pipeline/):  python -m research.compare base-test cand-test
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent / "out"


def match_ll(df: pd.DataFrame) -> pd.Series:
    y = np.where(df.ft_home > df.ft_away, 0, np.where(df.ft_home == df.ft_away, 1, 2))
    p = df[["pH", "pD", "pA"]].to_numpy()[np.arange(len(df)), y]
    return pd.Series(-np.log(np.clip(p, 1e-12, 1)), index=df.match_id)


def main(a: str, b: str):
    da, db_ = pd.read_pickle(OUT / f"{a}.pkl"), pd.read_pickle(OUT / f"{b}.pkl")
    j = da[["match_id", "league", "season"]].assign(a=match_ll(da).to_numpy())
    j = j.merge(pd.DataFrame({"match_id": db_.match_id, "b": match_ll(db_).to_numpy()}), on="match_id")
    j["d"] = j.b - j.a
    rng = np.random.default_rng(0)
    boots = [j.d.to_numpy()[rng.integers(0, len(j), len(j))].mean() for _ in range(2000)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    print(f"{len(j)} matches: {a} {j.a.mean():.4f} -> {b} {j.b.mean():.4f}  change {j.d.mean():+.4f} "
          f"(95% interval {lo:+.4f} to {hi:+.4f}); better in {(j.groupby('league').d.mean() < 0).sum()} "
          f"of {j.league.nunique()} leagues")
    print(j.groupby("league").agg(n=("d", "size"), a=("a", "mean"), b=("b", "mean"), change=("d", "mean"))
          .sort_values("change").round(4).to_string())
    print(j.groupby("season").agg(n=("d", "size"), change=("d", "mean")).round(4).T.to_string())


if __name__ == "__main__":
    main(*sys.argv[1:3])
