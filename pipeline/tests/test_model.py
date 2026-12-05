from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest
from scipy.stats import poisson

from predictor import dixon_coles as dc
from predictor import features, markets, metrics
from predictor.model import Params, fit_as_of


def test_grid_is_a_distribution_and_tau_preserves_mass():
    lam, mu, rho = 1.4, 1.1, -0.1
    base = np.outer(poisson.pmf(range(16), lam), poisson.pmf(range(16), mu))
    adj = base.copy()
    adj[0, 0] *= 1 - lam * mu * rho
    adj[0, 1] *= 1 + lam * rho
    adj[1, 0] *= 1 + mu * rho
    adj[1, 1] *= 1 - rho
    assert adj.sum() == pytest.approx(base.sum())  # Dixon-Coles tau moves mass, never adds it
    g = dc.score_grid(lam, mu, rho, max_goals=15)
    assert g.sum() == pytest.approx(1.0) and (g >= 0).all()
    assert np.allclose(g, adj / adj.sum())


def test_markets_agree_with_each_other():
    h1, h2 = dc.score_grid(0.6, 0.5, -0.05), dc.score_grid(0.8, 0.6, -0.05)
    mk = markets.derive(h1, h2)
    assert sum(mk["1x2"].values()) == pytest.approx(1.0)
    assert mk["xg"]["total"] == pytest.approx(mk["h1"]["xg"] + mk["h2"]["xg"])
    assert mk["xg"]["home"] == pytest.approx(0.6 + 0.8, abs=0.02)
    assert mk["total"]["over15"] >= mk["total"]["over25"] >= mk["total"]["over35"]
    top = mk["top_scores"]
    assert [t["p"] for t in top] == sorted((t["p"] for t in top), reverse=True)


@pytest.mark.parametrize("key,score,expected", [
    ("1x2", (0, 0, 2, 1), 0), ("1x2", (1, 1, 1, 1), 1), ("1x2", (0, 1, 0, 3), 2),
    ("ou25", (1, 0, 2, 1), 1), ("ou25", (1, 0, 1, 1), 0), ("btts", (0, 0, 1, 1), 1), ("btts", (0, 0, 3, 0), 0),
    ("h1_ou05", (0, 0, 2, 2), 0), ("h2_ou05", (1, 1, 1, 1), 0), ("h2_ou15", (0, 0, 1, 1), 1),
])
def test_market_outcomes(key, score, expected):
    assert markets.market_outcome(key, *score) == expected


def test_metrics_on_known_values():
    p = np.array([[0.5, 0.3, 0.2]])
    assert metrics.log_loss(p, [0]) == pytest.approx(-np.log(0.5))
    assert metrics.rps(p, [0]) == pytest.approx(((0.5 - 1) ** 2 + (0.8 - 1) ** 2) / 2)
    assert metrics.brier([0.7], [1]) == pytest.approx(0.09)
    assert metrics.implied([2.0, 4.0, 4.0]).sum() == pytest.approx(1.0)


def _toy_league(n_rounds=12, seed=0):
    rng = np.random.default_rng(seed)
    teams = ["a", "b", "c", "d"]
    strength = {"a": 0.5, "b": 0.1, "c": -0.1, "d": -0.5}
    rows, t0 = [], datetime(2018, 8, 1)
    for r in range(n_rounds):
        for h in teams:
            for a in teams:
                if h == a:
                    continue
                lam, mu = np.exp(0.2 + strength[h] - strength[a]), np.exp(strength[a] - strength[h])
                ht = rng.poisson(lam / 2), rng.poisson(mu / 2)
                ft = ht[0] + rng.poisson(lam / 2), ht[1] + rng.poisson(mu / 2)
                rows.append({"match_id": f"{r}-{h}-{a}", "season": 2018, "kickoff": t0 + timedelta(days=7 * r),
                             "home_id": h, "away_id": a, "ht_home": ht[0], "ht_away": ht[1], "ft_home": ft[0],
                             "ft_away": ft[1], "status": "finished", "home_xg": None, "away_xg": None,
                             "home_sot": rng.poisson(3 * lam), "away_sot": rng.poisson(3 * mu), "gameweek": r + 1})
    return pd.DataFrame(rows)


def test_fit_recovers_team_order():
    m = _toy_league()
    model = fit_as_of(m, datetime(2020, 1, 1), 2018, Params(l2=0.1))
    p = model.predict("a", "d")["markets"]["1x2"]
    assert p["home"] > 0.6 > p["away"]


def test_fit_never_sees_the_cutoff_match_or_later():
    m = _toy_league()
    cutoff = m.kickoff.iloc[60]
    before = fit_as_of(m, cutoff, 2018, Params()).predict("a", "b")["markets"]["1x2"]
    future = m.copy()
    future.loc[future.kickoff >= cutoff, ["ft_home", "ht_home"]] = 9  # tamper with matches from the cutoff on
    after = fit_as_of(future, cutoff, 2018, Params()).predict("a", "b")["markets"]["1x2"]
    assert before == after


def test_features_use_only_earlier_matches():
    m = _toy_league(n_rounds=3)
    hist = features._team_history(m)
    first = m.kickoff.min()
    assert features.team_features(hist["a"], first, "H") == {"form": [], "matches_played": 0}
    later = m.kickoff.max() + timedelta(days=1)
    f = features.team_features(hist["a"], later, "H")
    assert f["matches_played"] == 18 and len(f["form"]) == 5


def test_shots_on_target_blend_is_optional_and_keeps_goals_without_shots():
    m = _toy_league()
    cutoff = datetime(2020, 1, 1)
    goals_only = fit_as_of(m, cutoff, 2018, Params(sot_weight=0)).predict("a", "d")["markets"]["1x2"]
    no_shots = m.assign(home_sot=np.nan, away_sot=np.nan)
    assert fit_as_of(no_shots, cutoff, 2018, Params()).predict("a", "d")["markets"]["1x2"] == goals_only
    blended = fit_as_of(m, cutoff, 2018, Params()).predict("a", "d")["markets"]["1x2"]
    assert blended != goals_only and blended["home"] > blended["away"]


def test_rescaled_grid_matches_the_calibrated_result_and_stays_a_distribution():
    h1, h2 = dc.score_grid(0.6, 0.5, -0.05), dc.score_grid(0.8, 0.6, -0.05)
    target = (0.40, 0.30, 0.30)
    mk = markets.derive(h1, h2, target)
    assert [mk["1x2"][k] for k in ("home", "draw", "away")] == pytest.approx(target)
    raw = markets.derive(h1, h2)
    assert mk["h1"] == raw["h1"]  # half markets come from the halves, untouched
    assert sum(mk["1x2"].values()) == pytest.approx(1.0) and 0 < mk["btts"]["yes"] < 1
