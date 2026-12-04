"""Data-quality checks. The pipeline stops before training if any check fails."""
import pandas as pd
from sqlalchemy import select

from . import config, db


class DataQualityError(RuntimeError):
    pass


def load_matches(engine, league: str | None = None) -> pd.DataFrame:
    q = select(db.matches)
    if league:
        q = q.where(db.matches.c.league == league)
    with engine.connect() as conn:
        return pd.read_sql(q, conn, parse_dates=["kickoff"])


def run_checks(engine) -> list[str]:
    m = load_matches(engine)
    errors, warnings = [], []
    fin = m[m.status == "finished"]

    if fin[["ft_home", "ft_away"]].isna().any().any():
        errors.append("finished matches with missing full-time scores")
    no_ht = fin[fin[["ht_home", "ht_away"]].isna().any(axis=1)]
    if len(no_ht):  # these are left out of the half-by-half model
        share = no_ht.groupby(["league", "season"]).size() / fin.groupby(["league", "season"]).size()
        if (share.dropna() > 0.1).any():
            errors.append(f"half-time scores missing for >10% of a season: {share[share > 0.1].index.tolist()}")
        warnings.append(f"{len(no_ht)} finished matches without half-time scores (excluded from training)")
    if ((fin.ht_home > fin.ft_home) | (fin.ht_away > fin.ft_away)).any():
        errors.append("half-time goals exceed full-time goals")
    if (fin[["ft_home", "ft_away"]] < 0).any().any():
        errors.append("negative goals")
    if (m.home_id == m.away_id).any():
        errors.append("team playing itself")
    if (fin.kickoff > config.now_utc()).any():
        errors.append("finished matches dated in the future")

    # A team in two leagues in the same season means two clubs share a name slug.
    per_season = pd.concat([m[["season", "league", "home_id"]].rename(columns={"home_id": "team"}),
                            m[["season", "league", "away_id"]].rename(columns={"away_id": "team"})]).drop_duplicates()
    clash = per_season.groupby(["season", "team"]).league.nunique()
    clash = clash[clash > 1]
    if len(clash):
        errors.append(f"team ids shared across leagues: {clash.index.tolist()[:5]}")

    current = config.current_season()
    for (league, season), g in m[m.status == "finished"].groupby(["league", "season"]):
        played = pd.concat([g.home_id, g.away_id]).value_counts()
        if len(played) < 8:
            errors.append(f"{league} {season}: only {len(played)} teams")
        elif season < current and (played < 0.8 * played.median()).any():
            warnings.append(f"{league} {season}: uneven match counts (curtailed season?)")

    for league, g in m[(m.season == current) & m.gameweek.notna()].groupby("league"):
        n = len(set(g.home_id) | set(g.away_id))
        if len(g) != n * (n - 1) and league != "SC0":  # Scotland splits after 33 rounds
            errors.append(f"{league}: schedule has {len(g)} matches for {n} teams")

    with engine.connect() as conn:
        o = pd.read_sql(select(db.odds.c.match_id, db.odds.c.is_closing, db.odds.c.price)
                        .where(db.odds.c.market == "1x2"), conn)
    if len(o):
        book = o.assign(inv=1 / o.price).groupby(["match_id", "is_closing"]).inv.agg(["sum", "count"])
        book = book[book["count"] == 3]
        bad = book[(book["sum"] < 0.98) | (book["sum"] > 1.35)]
        if len(bad) > 0.01 * len(book):
            errors.append(f"{len(bad)} 1X2 books with implausible overround")

    if errors:
        raise DataQualityError("; ".join(errors))
    return [f"{len(m)} matches ({len(fin)} finished) in {m.league.nunique()} leagues passed all checks", *warnings]
