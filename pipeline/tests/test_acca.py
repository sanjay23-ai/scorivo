import itertools
import math
import random

from predictor import acca

MODEL = {"1x2": {"home": 0.55, "draw": 0.25, "away": 0.20},
         "total": {"over15": 0.78, "over25": 0.55, "over35": 0.32}, "btts": {"yes": 0.52}}


def _leg(mid, p, odds, key="home"):
    return acca.Leg(mid, key, "result", key, p, p, odds, True, None)


def test_target_mode_finds_the_most_likely_combination():
    rng = random.Random(7)
    for trial in range(25):
        pool = [[_leg(f"m{i}", p, round(rng.uniform(0.95, 1.12) / p, 2), k)
                 for k, p in (("a", rng.uniform(0.45, 0.85)), ("b", rng.uniform(0.3, 0.7)))]
                for i in range(6)]
        target = rng.choice([3.0, 5.0, 10.0])
        got = acca.build_target(pool, target)
        best = 0.0  # brute force: every way of taking at most one leg from each match
        for combo in itertools.product(*[[None, *legs] for legs in pool]):
            legs = [x for x in combo if x]
            odds = math.prod(x.odds for x in legs)
            # stay clear of the bucket edges, where rounding can legitimately decide either way
            if len(legs) >= 2 and target * 1.01 <= odds <= target * acca.TARGET_SLACK * 0.99:
                best = max(best, math.prod(x.p for x in legs))
        if best == 0:
            continue
        assert got is not None, trial
        assert len({x.match_id for x in got}) == len(got)  # one leg per match
        odds = math.prod(x.odds for x in got)
        assert target * 0.98 <= odds <= target * acca.TARGET_SLACK * 1.02
        assert math.prod(x.p for x in got) >= best * 0.98


def test_estimated_prices_carry_the_usual_margin():
    legs = acca.candidates("m", "Home", "Away", MODEL, {})
    assert legs and all(not x.priced for x in legs)
    for x in legs:  # fair price less margin, rounded to 2 dp
        assert abs(x.p * x.odds - 1 / acca.EST_MARGIN) < 0.01 * x.odds


def test_bookmaker_prices_are_used_when_published():
    prices = {("1x2", "H"): 1.80, ("1x2", "D"): 3.6, ("1x2", "A"): 4.5, ("ou25", "over"): 1.9, ("ou25", "under"): 1.95}
    legs = {x.key: x for x in acca.candidates("m", "Home", "Away", MODEL, prices)}
    assert legs["home"].priced and legs["home"].odds == 1.80 and legs["home"].label == "Home to win"
    implied_home = (1 / 1.8) / (1 / 1.8 + 1 / 3.6 + 1 / 4.5)
    assert abs(legs["home"].p - (0.55 + implied_home) / 2) < 1e-9 and legs["home"].model_p == 0.55
    assert legs["over25"].priced and legs["over25"].market_p is not None
    assert not legs["home_draw"].priced  # double chance: estimated from the bookmaker's own 1X2 view
    implied = (1 / 1.8 + 1 / 3.6) / (1 / 1.8 + 1 / 3.6 + 1 / 4.5)
    assert abs(legs["home_draw"].market_p - implied) < 1e-9
    only = acca.candidates("m", "Home", "Away", MODEL, prices, priced_only=True)
    assert {x.key for x in only} == {"home", "draw", "away", "over25", "under25"}


def test_filters_and_leg_results():
    legs = acca.candidates("m", "H", "A", MODEL, {}, groups=("goals",), min_p=0.6)  # no prices: model alone
    assert {x.key for x in legs} == {"over15", "under35"}
    assert acca.leg_result("home_draw", 1, 1) and not acca.leg_result("home_draw", 0, 1)
    assert acca.leg_result("btts_no", 2, 0) and not acca.leg_result("over25", 1, 1)
    assert acca.leg_result("home", None, None) is None


def test_likely_mode_takes_the_surest_leg_per_match():
    pool = [[_leg("m1", 0.9, 1.15), _leg("m1", 0.6, 1.6, "x")], [_leg("m2", 0.7, 1.4)], [_leg("m3", 0.8, 1.25)]]
    got = acca.build_likely(pool, 2)
    assert [(x.match_id, x.p) for x in got] == [("m1", 0.9), ("m3", 0.8)]


def test_backtest_settles_each_day():
    days = [("2026-01-01", [[_leg("a", 0.6, 1.8)], [_leg("b", 0.6, 1.8)]], {"a": (2, 0), "b": (1, 0)}),
            ("2026-01-02", [[_leg("c", 0.6, 1.8)], [_leg("d", 0.6, 1.8)]], {"c": (2, 0), "d": (0, 1)})]
    bt = acca.backtest(days, "target", 3.0, 4)
    assert bt["accas"] == 2 and bt["won"] == 1
    assert abs(bt["profit_units"] - (1.8 * 1.8 - 1 - 1)) < 1e-9
    assert bt["longest_losing_run"] == 1


def test_published_acca_settings_match_the_acca_page():
    """The pipeline publishes a backtest for every all-leagues choice the acca page offers; keep the lists in step."""
    import re
    from pathlib import Path

    from predictor import views
    page = (Path(__file__).resolve().parents[2] / "web" / "src" / "app" / "acca" / "page.tsx").read_text(encoding="utf8")
    as_list = lambda name: [float(x) for x in re.search(rf"const {name} = \[([^\]]+)\]", page).group(1).split(",")]  # noqa: E731
    assert as_list("TARGETS") == [float(t) for t in views.ACCA_TARGETS]
    assert as_list("MIN_CHANCES") == [float(p) for p in views.ACCA_MIN_P]
    assert re.search(r"length: 9 \}, \(_, i\) => i \+ 2", page) and list(views.ACCA_LEGS) == list(range(2, 11))
    assert views.acca_key("target", 10.0, 4, 0.6, ("result", "double", "goals", "btts"), None) == \
        "acca:target:10:0.6:result+goals:all"
