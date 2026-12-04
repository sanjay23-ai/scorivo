"""Load results, odds and fixtures for every league into the database.

Sources (all free):
- football-data.co.uk season CSVs: results, half-time goals, shots on target, xG (2026/27+), average odds.
- fixturedownload.com: full current-season schedules (gameweeks, UTC kick-offs) for the leagues it covers.
- football-data.co.uk fixtures.csv: the next few days' matches in every league, with odds.
Raw files are cached in data/raw so a source outage never blocks training. Past seasons are read once; a normal
refresh only re-reads the current season.

Match ids: {league}-{season}-{home}-{away}, plus "-2", "-3" for repeat meetings in the same season (Scotland).
"""
import io
import json
import logging
import time
from collections import defaultdict
from datetime import timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from sqlalchemy import and_, delete, func, select

from . import config, db, teams
from .config import League

log = logging.getLogger(__name__)
UK = ZoneInfo("Europe/London")
HEADERS = {"User-Agent": "football-predictor/0.2 (personal research project)"}
SCHEDULE_MIN_AGREEMENT = 0.9  # share of played fixtures the name mapping must reproduce

# (pre-match columns, closing columns) per market; older seasons use Betbrain averages (BbAv*).
ODDS_COLUMNS = {
    "1x2": {"H": (["AvgH", "BbAvH"], ["AvgCH"]), "D": (["AvgD", "BbAvD"], ["AvgCD"]), "A": (["AvgA", "BbAvA"], ["AvgCA"])},
    "ou25": {"over": (["Avg>2.5", "BbAv>2.5"], ["AvgC>2.5"]), "under": (["Avg<2.5", "BbAv<2.5"], ["AvgC<2.5"])},
}


def _fetch(url: str, name: str, refresh: bool) -> bytes | None:
    """Cached download. Returns None when the source has no such file (e.g. a season not yet published)."""
    path = config.RAW_DIR / name
    if path.exists() and not refresh:
        return path.read_bytes()
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
    except requests.RequestException:
        if path.exists():  # source down: fall back to the cached copy
            log.warning("fetch failed, using cached %s", name)
            return path.read_bytes()
        raise
    time.sleep(0.2)  # be polite to free data sites
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(resp.content)
    return resp.content


def _read_csv(raw: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(raw), encoding=enc, on_bad_lines="skip")
            break
        except UnicodeDecodeError:
            continue
    df.columns = [c.strip() for c in df.columns]
    return df.dropna(subset=["HomeTeam", "AwayTeam"])


def _uk_to_utc(dates: pd.Series, times: pd.Series) -> pd.Series:
    day = pd.to_datetime(dates, dayfirst=True, format="mixed")
    stamp = pd.to_datetime(day.dt.strftime("%Y-%m-%d") + " " + times.fillna("15:00").astype(str))
    return stamp.dt.tz_localize(UK, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC").dt.tz_localize(None)


def match_id(league: str, season: int, home: str, away: str, meeting: int = 1) -> str:
    base = f"{league.lower()}-{config.season_label(season)}-{teams.slug(home)}-{teams.slug(away)}"
    return base if meeting == 1 else f"{base}-{meeting}"


def _meetings(home: pd.Series, away: pd.Series) -> list[int]:
    """1 for the first home meeting of a pair in the data's order, 2 for the second, ..."""
    seen: dict = defaultdict(int)
    out = []
    for h, a in zip(home, away):
        seen[(h, a)] += 1
        out.append(seen[(h, a)])
    return out


def _num(row, col):
    v = None if row is None else row.get(col)
    return None if v is None or pd.isna(v) else v


def _int(row, col):
    v = _num(row, col)
    return None if v is None else int(v)


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    times = df["Time"] if "Time" in df else pd.Series([None] * len(df), index=df.index)
    df = df.assign(kickoff=_uk_to_utc(df["Date"], times)).dropna(subset=["kickoff"])
    df["HomeTeam"] = df["HomeTeam"].map(teams.canonical)
    df["AwayTeam"] = df["AwayTeam"].map(teams.canonical)
    df = df.sort_values("kickoff", kind="stable")
    return df.assign(meeting=_meetings(df.HomeTeam, df.AwayTeam))


def season_frame(league: str, season: int, refresh: bool) -> pd.DataFrame | None:
    url = config.FD_SEASON_URL.format(code=config.season_code(season), league=league)
    raw = _fetch(url, f"{league}_{config.season_code(season)}.csv", refresh)
    return None if raw is None else _prepare(_read_csv(raw))


def _odds_rows(mid: str, row, captured_at, only_prematch=False) -> list[dict]:
    out = []
    for market, sels in ODDS_COLUMNS.items():
        for is_closing in (False, True):
            if is_closing and only_prematch:
                continue
            prices = {}
            for sel, (pre_cols, close_cols) in sels.items():
                cols = close_cols if is_closing else pre_cols
                prices[sel] = next((float(row[c]) for c in cols if c in row and pd.notna(row[c]) and float(row[c]) > 1), None)
            if all(prices.values()):
                out += [{"match_id": mid, "bookmaker": "avg", "market": market, "selection": s, "price": p,
                         "is_closing": is_closing, "captured_at": captured_at} for s, p in prices.items()]
    return out


def _match_row(lg: League, season: int, home: str, away: str, kickoff, meeting: int = 1, r=None) -> dict:
    finished = r is not None and pd.notna(r.get("FTHG"))
    g = (lambda f, col: f(r, col) if finished else None)
    return {
        "match_id": match_id(lg.code, season, home, away, meeting), "league": lg.code, "season": season,
        "gameweek": None, "kickoff": pd.Timestamp(kickoff).to_pydatetime(),
        "home_id": teams.slug(home), "away_id": teams.slug(away),
        "ht_home": g(_int, "HTHG"), "ht_away": g(_int, "HTAG"), "ft_home": g(_int, "FTHG"), "ft_away": g(_int, "FTAG"),
        "home_xg": g(_num, "HxG"), "away_xg": g(_num, "AxG"), "home_sot": g(_int, "HST"), "away_sot": g(_int, "AST"),
        "status": "finished" if finished else "scheduled",
    }


def _apply_schedule(lg: League, season: int, played: pd.DataFrame, rows: dict, team_names: set, notes: list):
    """Add every scheduled match with its gameweek, if the team-name mapping reproduces the played fixtures."""
    raw = _fetch(config.SCHEDULE_URL.format(feed=lg.schedule, year=season), f"schedule_{lg.schedule}_{season}.json", True)
    if raw is None:
        notes.append(f"{lg.code}: no schedule feed for {season}")
        return
    sched = pd.DataFrame(json.loads(raw))
    sched["kickoff"] = pd.to_datetime(sched.DateUtc.str.replace("Z", ""))
    names = set(sched.HomeTeam) | set(sched.AwayTeam)
    target = set(played.HomeTeam) | set(played.AwayTeam)
    mapping = teams.map_names(names, target) if target else {n: teams.canonical(n) for n in names}
    sched["home"], sched["away"] = sched.HomeTeam.map(mapping), sched.AwayTeam.map(mapping)
    if sched[["home", "away"]].isna().any().any():
        notes.append(f"{lg.code}: schedule has teams missing from results, using fixtures.csv only")
        return
    sched = sched.sort_values("kickoff", kind="stable")
    sched["meeting"] = _meetings(sched.home, sched.away)
    if len(played):
        scores = {(r.home, r.away, r.meeting): (r.HomeTeamScore, r.AwayTeamScore) for r in sched.itertuples()}
        agree = sum(scores.get((r.HomeTeam, r.AwayTeam, r.meeting)) == (r.FTHG, r.FTAG) for r in played.itertuples())
        share = agree / len(played)
        if share < SCHEDULE_MIN_AGREEMENT:
            notes.append(f"{lg.code}: schedule did not verify ({share:.0%} of played fixtures), using fixtures.csv only")
            return
    for s in sched.itertuples():
        mid = match_id(lg.code, season, s.home, s.away, s.meeting)
        row = rows.get(mid) or _match_row(lg, season, s.home, s.away, s.kickoff, s.meeting)
        row["gameweek"] = int(s.RoundNumber)
        if row["status"] == "scheduled":  # played matches keep football-data's kick-off
            row["kickoff"] = s.kickoff.to_pydatetime()
        rows[mid] = row
        team_names.update([s.home, s.away])


def _loaded_seasons(engine) -> set[tuple[str, int]]:
    with engine.connect() as conn:
        return {(r.league, r.season) for r in conn.execute(
            select(db.matches.c.league, db.matches.c.season, func.count()).group_by(db.matches.c.league, db.matches.c.season))}


def ingest(engine, leagues: list[League] | None = None, refresh_history: bool = False) -> dict:
    leagues = leagues or config.active_leagues()
    current, now = config.current_season(), config.now_utc()
    loaded = set() if refresh_history else _loaded_seasons(engine)
    rows, odds_rows, team_rows, notes = {}, [], {}, []

    for lg in leagues:
        names = set()
        for season in range(lg.history_from, current + 1):
            if season < current and (lg.code, season) in loaded:
                continue  # past seasons don't change; read once
            df = season_frame(lg.code, season, refresh=refresh_history or season == current)
            if df is None:
                notes.append(f"{lg.code}: no data for {config.season_label(season)}")
                continue
            for _, r in df.iterrows():
                names.update([r["HomeTeam"], r["AwayTeam"]])
                row = _match_row(lg, season, r["HomeTeam"], r["AwayTeam"], r["kickoff"], r["meeting"], r)
                rows[row["match_id"]] = row
                odds_rows += _odds_rows(row["match_id"], r, r["kickoff"].to_pydatetime())
            if season == current and lg.schedule:
                _apply_schedule(lg, season, df[df.FTHG.notna()], rows, names, notes)
        team_rows.update({teams.slug(n): teams.team_row(n) for n in names})

    # The next few days' matches in every league, with odds (refreshed every 6 hours).
    raw = _fetch(config.FD_FIXTURES_URL, "fixtures.csv", refresh=True)
    if raw is not None:
        fx = _prepare(_read_csv(raw))
        codes = {lg.code for lg in leagues}
        by_pair = defaultdict(list)
        for x in rows.values():
            by_pair[(x["league"], x["season"], x["home_id"], x["away_id"])].append(x)
        for _, r in fx[fx["Div"].isin(codes)].iterrows():
            lg = config.LEAGUES[r["Div"]]
            season = config.current_season(r["kickoff"].to_pydatetime())
            home_id, away_id = teams.slug(r["HomeTeam"]), teams.slug(r["AwayTeam"])
            # Same fixture if a known meeting of this pair is within 4 days (kick-off times move).
            known = by_pair[(lg.code, season, home_id, away_id)]
            near = [x for x in known if abs(x["kickoff"] - r["kickoff"].to_pydatetime()) <= timedelta(days=4)]
            if near:
                row = near[0]
                if row["status"] == "scheduled" and row["gameweek"] is None:
                    row["kickoff"] = r["kickoff"].to_pydatetime()
            else:
                row = _match_row(lg, season, r["HomeTeam"], r["AwayTeam"], r["kickoff"], len(known) + 1)
                rows[row["match_id"]] = row
                known.append(row)
                team_rows.setdefault(home_id, teams.team_row(r["HomeTeam"]))
                team_rows.setdefault(away_id, teams.team_row(r["AwayTeam"]))
            if row["status"] == "scheduled":
                odds_rows += _odds_rows(row["match_id"], r, now, only_prematch=True)

    dedup = {(o["match_id"], o["bookmaker"], o["market"], o["selection"], o["is_closing"]): o for o in odds_rows}
    with engine.begin() as conn:
        db.upsert(conn, db.teams, list(team_rows.values()), ["team_id"])
        db.upsert(conn, db.matches, list(rows.values()), ["match_id"])
        db.upsert(conn, db.odds, list(dedup.values()), ["match_id", "bookmaker", "market", "selection", "is_closing"])
        # Rescheduled or cancelled fixtures: drop current-season scheduled rows no source lists any more.
        stale = [r.match_id for r in conn.execute(select(db.matches.c.match_id).where(and_(
            db.matches.c.season == current, db.matches.c.status == "scheduled",
            db.matches.c.league.in_([lg.code for lg in leagues]))))
            if r.match_id not in rows]
        if stale:
            conn.execute(delete(db.matches).where(db.matches.c.match_id.in_(stale)))
            notes.append(f"removed {len(stale)} fixtures no longer listed")
    for n in notes:
        log.info(n)
    return {"leagues": len(leagues), "teams": len(team_rows), "matches": len(rows), "odds": len(dedup), "notes": notes}
