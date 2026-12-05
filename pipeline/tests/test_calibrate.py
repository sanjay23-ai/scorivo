import numpy as np
import pandas as pd
import pytest

from predictor import calibrate
from predictor import dixon_coles as dc
from predictor import markets


def _simulate(n, seed=0, scale=0.8, w_home=1.0):
    """Goals-model chances, Elo differences, and outcomes drawn from a known calibration."""
    rng = np.random.default_rng(seed)
    p = rng.dirichlet([4, 2.5, 3], n)
    elo = rng.normal(0, 120, n)
    truth = calibrate.Calibration(scale, (0.1, 0.1, 0.0), (w_home, 0.5, 0.0), n)
    q = truth.adjust(p, elo)
    y = np.array([rng.choice(3, p=row) for row in q])
    return p, elo, y


def test_identity_changes_nothing():
    p = np.array([[0.5, 0.3, 0.2], [0.2, 0.3, 0.5]])
    assert calibrate.Calibration().adjust(p, [100, -50]) == pytest.approx(p)
    assert not calibrate.Calibration().active


def test_fit_recovers_a_known_calibration():
    p, elo, y = _simulate(30000)
    cal = calibrate.fit(p, elo, y)
    assert cal.active and cal.scale == pytest.approx(0.8, abs=0.08)
    assert cal.weight[0] == pytest.approx(1.0, abs=0.25)
    assert calibrate.Calibration.from_dict(cal.to_dict()).adjust(p[:3], elo[:3]) == pytest.approx(
        cal.adjust(p[:3], elo[:3]), abs=1e-4)


def test_too_few_predictions_leave_the_layer_off():
    p, elo, y = _simulate(calibrate.MIN_TRAIN - 1)
    assert not calibrate.fit(p, elo, y).active


def test_backtest_never_calibrates_a_season_with_its_own_results():
    n = 3 * calibrate.MIN_TRAIN
    p, elo, y = _simulate(n, seed=1)
    season = np.repeat([2021, 2022, 2023], calibrate.MIN_TRAIN)
    kickoff = pd.to_datetime([f"{s}-09-01" for s in season])
    g1, g2 = dc.score_grid(0.6, 0.5, -0.05), dc.score_grid(0.8, 0.6, -0.05)
    mk = markets.derive(g1, g2)
    raw = [dict(mk, **{"1x2": {"home": a, "draw": b, "away": c}}) for a, b, c in p]
    preds = pd.DataFrame({"season": season, "kickoff": kickoff, "y": y, "elo_diff": elo,
                          "grid": [{"h1": g1, "h2": g2}] * n, "markets": raw})
    out, live, used = calibrate.backtest(preds)
    assert not used[2021].active and used[2022].n == calibrate.MIN_TRAIN and used[2023].n == 2 * calibrate.MIN_TRAIN
    assert live.n == n
    tampered = preds.assign(y=np.where(preds.season == 2023, 0, preds.y))  # change 2023's results only
    out2, _, _ = calibrate.backtest(tampered)
    assert [m["1x2"] for m in out2.markets[preds.season == 2023]] == [m["1x2"] for m in out.markets[preds.season == 2023]]
    assert out.markets.iloc[0] is raw[0]  # first season: no earlier data, left as the goals model made it
