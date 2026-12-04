"""Live scores from ESPN: matched to our fixtures by team names, never trusted for anything but display."""
from datetime import datetime, timedelta

import pytest

from api import live
from predictor import config

NOW = datetime(2026, 12, 4, 20, 40)
TEAMS = {t: {"id": t, "name": n, "short": n[:3].upper()} for t, n in {
    "tottenham": "Tottenham", "fulham": "Fulham", "wolves": "Wolves", "man-united": "Man United",
    "nottm-forest": "Nott'm Forest", "everton": "Everton", "arsenal": "Arsenal", "chelsea": "Chelsea",
    "la-coruna": "La Coruna", "barcelona": "Barcelona"}.items()}


def _row(mid, home, away, kickoff=NOW - timedelta(minutes=40), status="scheduled", league="E0"):
    return {"match_id": mid, "league": league, "kickoff": kickoff, "status": status, "home_id": home, "away_id": away}


def _event(home, home_short, away, away_short, name, state, detail, score=("", ""), date="2026-12-04T20:00Z"):
    return {"date": date, "competitions": [{"competitors": [
        {"homeAway": "away", "score": score[1], "team": {"displayName": away, "shortDisplayName": away_short}},
        {"homeAway": "home", "score": score[0], "team": {"displayName": home, "shortDisplayName": home_short}},
    ]}], "status": {"displayClock": "67'", "type": {"name": name, "state": state, "shortDetail": detail}}}


EVENTS = {"events": [
    _event("Wolverhampton Wanderers", "Wolves", "Manchester United", "Man United", "STATUS_SECOND_HALF", "in", "67'",
           ("0", "2")),
    _event("Tottenham Hotspur", "Spurs", "Fulham", "Fulham", "STATUS_FULL_TIME", "post", "FT", ("1", "1")),
    _event("Nottingham Forest", "Nottm Forest", "Everton", "Everton", "STATUS_POSTPONED", "post", "Postponed"),
    _event("Brentford", "Brentford", "Burnley", "Burnley", "STATUS_SCHEDULED", "pre", "8:00 PM"),
]}


@pytest.fixture
def espn(monkeypatch):
    calls = []

    def fake_get(slug, day):
        calls.append((slug, day))
        return EVENTS

    monkeypatch.setattr(live, "_get", fake_get)
    monkeypatch.setattr(live, "_cache", {})
    monkeypatch.setattr(live, "ENABLED", True)
    monkeypatch.setattr(config, "now_utc", lambda: NOW)
    return calls


def test_matches_espn_events_to_our_fixtures_by_team_names(espn):
    rows = [_row("e0-tot-ful", "tottenham", "fulham"), _row("e0-wol-mun", "wolves", "man-united"),
            _row("e0-not-eve", "nottm-forest", "everton"), _row("e0-ars-che", "arsenal", "chelsea")]
    got = live.lookup(rows, TEAMS)
    assert got["e0-wol-mun"] == {"state": "live", "detail": "67'", "score": {"home": 0, "away": 2}}
    assert got["e0-tot-ful"] == {"state": "finished", "detail": "FT", "score": {"home": 1, "away": 1}}
    assert got["e0-not-eve"] == {"state": "postponed", "detail": "Postponed", "score": None}
    assert "e0-ars-che" not in got  # ESPN doesn't list it: no guess from Brentford v Burnley
    assert espn == [("eng.1", "20261204")]  # one request per league and day


def test_skips_verified_results_and_distant_fixtures(espn):
    rows = [_row("done", "tottenham", "fulham", status="finished"),
            _row("later", "wolves", "man-united", kickoff=NOW + timedelta(days=5)),
            _row("other", "wolves", "man-united", league="XX")]
    assert live.lookup(rows, TEAMS) == {}
    assert espn == []


def test_cached_for_a_minute_today(espn, monkeypatch):
    rows = [_row("e0-tot-ful", "tottenham", "fulham")]
    live.lookup(rows, TEAMS)
    live.lookup(rows, TEAMS)
    assert len(espn) == 1


def test_a_failing_feed_means_no_live_information(monkeypatch):
    def broken(slug, day):
        raise ConnectionError("blocked")

    monkeypatch.setattr(live, "_get", broken)
    monkeypatch.setattr(live, "_cache", {})
    monkeypatch.setattr(live, "ENABLED", True)
    monkeypatch.setattr(config, "now_utc", lambda: NOW)
    assert live.lookup([_row("e0-tot-ful", "tottenham", "fulham")], TEAMS) == {}
    assert "blocked" in live.health()["error"]


def test_off_switch(monkeypatch, espn):
    monkeypatch.setattr(live, "ENABLED", False)
    assert live.lookup([_row("e0-tot-ful", "tottenham", "fulham")], TEAMS) == {}
    assert espn == []


def test_one_clear_name_is_enough_at_the_same_kick_off(espn, monkeypatch):
    deportivo = {"events": [_event("Deportivo", "Deportivo", "Barcelona", "Barcelona", "STATUS_FULL_TIME", "post", "FT",
                                   ("1", "5"), date="2026-12-04T20:00Z"),
                            _event("Deportivo", "Deportivo", "Barcelona", "Barcelona", "STATUS_FULL_TIME", "post", "FT",
                                   ("2", "2"), date="2026-12-04T13:00Z")]}
    monkeypatch.setattr(live, "_get", lambda slug, day: deportivo)
    got = live.lookup([_row("coruna-barca", "la-coruna", "barcelona", league="SP1"),
                       _row("other", "arsenal", "barcelona", kickoff=NOW - timedelta(hours=2), league="SP1")], TEAMS)
    assert got == {"coruna-barca": {"state": "finished", "detail": "FT", "score": {"home": 1, "away": 5}}}
