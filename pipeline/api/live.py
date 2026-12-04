"""Live scores and match states (live, full time, postponed, abandoned...) from ESPN's public scoreboard.

Display only. The results the model learns from and the track record and accas are scored on still come from
football-data.co.uk, usually a day or two later. ESPN's feed is undocumented and may change or block us: any failure
just means no live information, and /health reports the last error. Set LIVE_SCORES=off to turn it off.
"""
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import numpy as np
import requests
from scipy.optimize import linear_sum_assignment

from predictor import config, teams as team_names

log = logging.getLogger(__name__)
ENABLED = os.environ.get("LIVE_SCORES", "on").lower() != "off"
URL = os.environ.get("LIVE_SCORES_URL", "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard")
SLUGS = {
    "E0": "eng.1", "E1": "eng.2", "E2": "eng.3", "E3": "eng.4", "EC": "eng.5",
    "SC0": "sco.1", "SC1": "sco.2", "SC2": "sco.3", "SC3": "sco.4",
    "D1": "ger.1", "D2": "ger.2", "I1": "ita.1", "I2": "ita.2", "SP1": "esp.1", "SP2": "esp.2",
    "F1": "fra.1", "F2": "fra.2", "N1": "ned.1", "B1": "bel.1", "P1": "por.1", "T1": "tur.1", "G1": "gre.1",
}
LOOKAHEAD = timedelta(days=3)  # postponements are announced before kick-off
FRESH_SECONDS, STALE_SECONDS = 60, 1800  # cache: days around today, other days
TIMEOUT_SECONDS = 4
# Name similarity needed to call an ESPN event one of our matches. At the same kick-off time one clear name is
# enough (ESPN calls La Coruna "Deportivo").
MIN_SIDE, MIN_PAIR, MIN_ONE_SIDE_SAME_TIME = 0.5, 0.7, 0.9
SPECIAL = {"STATUS_POSTPONED": "postponed", "STATUS_ABANDONED": "abandoned", "STATUS_CANCELED": "cancelled",
           "STATUS_CANCELLED": "cancelled", "STATUS_SUSPENDED": "suspended", "STATUS_DELAYED": "delayed"}
WITH_SCORE = {"live", "finished", "suspended", "abandoned"}

_cache: dict[tuple[str, str], tuple[float, list[dict]]] = {}
_lock = threading.Lock()
_health = {"last_ok": None, "error": None}
_session = requests.Session()
_session.headers["User-Agent"] = "Mozilla/5.0 (compatible; Scorivo)"


def _get(slug: str, day: str) -> dict:
    r = _session.get(URL.format(slug=slug), params={"dates": day}, timeout=TIMEOUT_SECONDS)
    r.raise_for_status()
    return r.json()


def _state(status: dict) -> tuple[str, str] | None:
    """(state, detail) for an ESPN status; None before kick-off."""
    t = status.get("type") or {}
    detail = t.get("shortDetail") or t.get("detail") or ""
    if t.get("name") in SPECIAL:
        return SPECIAL[t["name"]], detail
    if t.get("state") == "in":
        return "live", detail or status.get("displayClock") or ""
    if t.get("state") == "post":
        return "finished", detail or "FT"
    return None


def _kickoff(value) -> datetime | None:
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%MZ")
    except (TypeError, ValueError):
        return None


def _score(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse(payload: dict) -> list[dict]:
    out = []
    for e in payload.get("events") or []:
        try:
            sides = {c["homeAway"]: c for c in e["competitions"][0]["competitors"]}
            home, away = sides["home"], sides["away"]
        except (KeyError, IndexError):
            continue
        out.append({
            "home": [home["team"].get(k) for k in ("displayName", "shortDisplayName") if home["team"].get(k)],
            "away": [away["team"].get(k) for k in ("displayName", "shortDisplayName") if away["team"].get(k)],
            "kickoff": _kickoff(e.get("date")),
            "state": _state(e.get("status") or {}),
            "score": (_score(home.get("score")), _score(away.get("score"))),
        })
    return out


def _events(slug: str, day: date, today: date) -> list[dict]:
    key = (slug, day.strftime("%Y%m%d"))
    ttl = FRESH_SECONDS if abs((day - today).days) <= 1 else STALE_SECONDS
    with _lock:
        hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < ttl:
        return hit[1]
    try:
        events, ok = _parse(_get(*key)), True
    except Exception as exc:  # no live information is fine; keep the last good copy if there is one
        events, ok = (hit[1] if hit else []), False
        _health["error"] = f"{slug} {key[1]}: {type(exc).__name__}: {exc}"[:300]
        log.warning("live scores unavailable: %s", _health["error"])
    with _lock:
        if len(_cache) > 500:
            _cache.clear()
        # a failure is retried after a minute, not on every request
        _cache[key] = (time.monotonic() - (0 if ok else max(ttl - FRESH_SECONDS, 0)), events)
    if ok:
        _health.update(last_ok=config.now_utc().isoformat(timespec="seconds"), error=None)
    return events


def _similar(ours: str, theirs: list[str]) -> float:
    return max((team_names.similarity(ours, t) for t in theirs), default=0.0)


def _pair(rows: list, events: list[dict], names: dict) -> dict[str, dict]:
    """Our matches -> ESPN events: the one-to-one assignment with the most similar team names."""
    sims = np.array([[(_similar(names[r["home_id"]], e["home"]), _similar(names[r["away_id"]], e["away"]),
                       float(e["kickoff"] == r["kickoff"])) for e in events] for r in rows])  # rows x events x 3
    if sims.size == 0:
        return {}
    out = {}
    for i, j in zip(*linear_sum_assignment(-(sims[:, :, :2].sum(axis=2) + 0.5 * sims[:, :, 2]))):
        h, a, same_time = sims[i, j]
        e = events[j]
        names_agree = min(h, a) >= MIN_SIDE and (h + a) / 2 >= MIN_PAIR
        if e["state"] is None or not (names_agree or (same_time and max(h, a) >= MIN_ONE_SIDE_SAME_TIME)):
            continue
        state, detail = e["state"]
        home, away = e["score"]
        score = {"home": home, "away": away} if state in WITH_SCORE and home is not None and away is not None else None
        out[rows[i]["match_id"]] = {"state": state, "detail": detail, "score": score}
    return out


def lookup(rows, teams: dict) -> dict[str, dict]:
    """Live state per match_id, for matches with no verified result that kick off in the next three days or earlier."""
    if not ENABLED:
        return {}
    now = config.now_utc()
    todo: dict[tuple[str, date], list] = {}
    for r in rows:
        if r["status"] != "finished" and r["league"] in SLUGS and r["kickoff"] <= now + LOOKAHEAD:
            todo.setdefault((r["league"], r["kickoff"].date()), []).append(r)
    if not todo:
        return {}
    today = now.date()
    with ThreadPoolExecutor(max_workers=min(8, len(todo))) as pool:
        fetched = dict(zip(todo, pool.map(lambda k: _events(SLUGS[k[0]], k[1], today), todo)))
    names = {tid: t["name"] for tid, t in teams.items()}
    out = {}
    for key, group in todo.items():
        out.update(_pair(group, fetched[key], names))
    return out


def health() -> dict:
    return {"enabled": ENABLED, "source": "ESPN", **_health}
