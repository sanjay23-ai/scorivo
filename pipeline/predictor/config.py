"""Paths, leagues and season settings.

The football data lives in SQLite (data/predictor.db) unless DATABASE_URL says otherwise. The Neon project linked in
the repo's .env.local holds the website's user accounts only; the pipeline never reads it.
"""
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PIPELINE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"


def sqlalchemy_url(url: str) -> str:
    """postgres:// and postgresql:// URLs (as Neon gives them) use the installed psycopg 3 driver."""
    return re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", url)


DATABASE_URL = sqlalchemy_url(os.environ.get("DATABASE_URL") or f"sqlite:///{(DATA_DIR / 'predictor.db').as_posix()}")


@dataclass(frozen=True)
class League:
    code: str                    # football-data.co.uk division code
    name: str
    country: str
    schedule: str | None = None  # fixturedownload.com feed: full season with gameweeks
    history_from: int = 2019     # first season loaded
    backtest_from: int = 2023    # first walk-forward test season


# Display order is the order here (most followed first).
LEAGUES: dict[str, League] = {lg.code: lg for lg in [
    League("E0", "Premier League", "England", "epl", history_from=2005, backtest_from=2020),
    League("SP1", "La Liga", "Spain", "la-liga"),
    League("D1", "Bundesliga", "Germany", "bundesliga"),
    League("I1", "Serie A", "Italy", "serie-a"),
    League("F1", "Ligue 1", "France", "ligue-1"),
    League("E1", "Championship", "England", "championship"),
    League("N1", "Eredivisie", "Netherlands", "eredivisie"),
    League("P1", "Primeira Liga", "Portugal", "primeira-liga"),
    League("SC0", "Premiership", "Scotland", "scottish-premiership"),
    League("T1", "Süper Lig", "Turkey", "super-lig"),
    League("B1", "Pro League", "Belgium"),
    League("G1", "Super League", "Greece"),
    League("SP2", "Segunda División", "Spain"),
    League("D2", "2. Bundesliga", "Germany"),
    League("I2", "Serie B", "Italy"),
    League("F2", "Ligue 2", "France", "ligue-2"),
    League("E2", "League One", "England"),
    League("E3", "League Two", "England"),
    League("EC", "National League", "England"),
    League("SC1", "Championship", "Scotland"),
    League("SC2", "League One", "Scotland"),
    League("SC3", "League Two", "Scotland"),
]}


def active_leagues() -> list[League]:
    """All leagues, or the comma-separated codes in PREDICTOR_LEAGUES (handy for fast local runs)."""
    only = [c.strip() for c in os.environ.get("PREDICTOR_LEAGUES", "").split(",") if c.strip()]
    return [LEAGUES[c] for c in only] if only else list(LEAGUES.values())


TRAIN_FIRST_SEASON = 2014          # PRD training window starts 2014/15
TUNE_LEAGUE = "E0"
TUNE_SEASONS = (2017, 2018, 2019)  # hyperparameters are tuned here, never on test seasons

FD_SEASON_URL = "https://www.football-data.co.uk/mmz4281/{code}/{league}.csv"
FD_FIXTURES_URL = "https://www.football-data.co.uk/fixtures.csv"
SCHEDULE_URL = "https://fixturedownload.com/feed/json/{feed}-{year}"

# Background scheduler inside the API process.
SCHEDULER_ENABLED = os.environ.get("SCHEDULER", "on").lower() not in ("0", "off", "false", "no")
REFRESH_EVERY_HOURS = 6
RETRAIN_EVERY_DAYS = 7
RETRY_FAILED_AFTER_MINUTES = 30


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def current_season(today: datetime | None = None) -> int:
    """Season start year: Aug 2026 - May 2027 is 2026."""
    today = today or now_utc()
    return today.year if today.month >= 7 else today.year - 1


def season_code(year: int) -> str:
    return f"{year % 100:02d}{(year + 1) % 100:02d}"


def season_label(year: int) -> str:
    return f"{year}-{(year + 1) % 100:02d}"
