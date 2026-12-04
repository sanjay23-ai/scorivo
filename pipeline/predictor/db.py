"""Core tables from the PRD schema. SQLite locally, Postgres in production (same code)."""
from sqlalchemy import (JSON, Boolean, Column, DateTime, Float, Integer, MetaData, String, Table, Text,
                        UniqueConstraint, create_engine, event)
from sqlalchemy.dialects import postgresql, sqlite

from . import config

metadata = MetaData()

teams = Table(
    "teams", metadata,
    Column("team_id", String, primary_key=True),      # slug, e.g. man-united
    Column("name", String, nullable=False),            # display name (football-data spelling)
    Column("short", String(3), nullable=False),
    Column("understat_name", String),
    Column("api_football_id", Integer),
)

matches = Table(
    "matches", metadata,
    Column("match_id", String, primary_key=True),     # e0-2026-27-arsenal-coventry
    Column("league", String, nullable=False, index=True),  # football-data division code, e.g. E0
    Column("season", Integer, nullable=False, index=True),
    Column("gameweek", Integer, index=True),
    Column("kickoff", DateTime, nullable=False, index=True),  # UTC
    Column("home_id", String, nullable=False),
    Column("away_id", String, nullable=False),
    Column("ht_home", Integer), Column("ht_away", Integer),
    Column("ft_home", Integer), Column("ft_away", Integer),
    Column("home_xg", Float), Column("away_xg", Float),
    Column("home_sot", Integer), Column("away_sot", Integer),
    Column("status", String, nullable=False),         # scheduled | finished
)

odds = Table(
    "odds", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("match_id", String, nullable=False, index=True),
    Column("bookmaker", String, nullable=False),      # avg = average across bookmakers
    Column("market", String, nullable=False),         # 1x2 | ou25
    Column("selection", String, nullable=False),      # H D A | over under
    Column("price", Float, nullable=False),
    Column("is_closing", Boolean, nullable=False),
    Column("captured_at", DateTime, nullable=False),
    UniqueConstraint("match_id", "bookmaker", "market", "selection", "is_closing"),
)

features = Table(
    "features", metadata,
    Column("match_id", String, primary_key=True),
    Column("feature_version", String, primary_key=True),
    Column("as_of", DateTime, nullable=False),
    Column("feature_json", JSON, nullable=False),
)

predictions = Table(
    "predictions", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("match_id", String, nullable=False, index=True),
    Column("model_version", String, nullable=False),
    Column("source", String, nullable=False),         # backtest (walk-forward) | live (published before kick-off)
    Column("created_at", DateTime, nullable=False),
    Column("as_of", DateTime, nullable=False),        # data cutoff: only matches before this were used
    Column("lambda_h1", Float), Column("mu_h1", Float),
    Column("lambda_h2", Float), Column("mu_h2", Float),
    Column("grid_json", JSON, nullable=False),        # {"h1": [[...]], "h2": [[...]]}
    Column("markets_json", JSON, nullable=False),
    Column("p_home", Float), Column("p_draw", Float), Column("p_away", Float),
    Column("p_over25", Float), Column("p_btts", Float), Column("xg_total", Float),
    UniqueConstraint("match_id", "model_version", "source"),
)

model_runs = Table(
    "model_runs", metadata,
    Column("model_version", String, primary_key=True),
    Column("trained_at", DateTime, nullable=False),
    Column("train_seasons", String, nullable=False),
    Column("params_json", JSON, nullable=False),
    Column("metrics_json", JSON, nullable=False),
    Column("is_production", Boolean, nullable=False, default=False),
)

pipeline_runs = Table(
    "pipeline_runs", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("job", String, nullable=False),
    Column("started_at", DateTime, nullable=False),
    Column("finished_at", DateTime),
    Column("status", String, nullable=False),         # running | ok | failed
    Column("message", Text),
)

snapshots = Table(  # precomputed API views (see views.py)
    "snapshots", metadata,
    Column("key", String, primary_key=True),          # e.g. track:1x2:all, acca:target:10:0.6:result+goals:all
    Column("version", String, nullable=False),        # what it was built from (the model version for accas)
    Column("created_at", DateTime, nullable=False),
    Column("payload", JSON, nullable=False),
)


def get_engine(url: str | None = None):
    url = url or config.DATABASE_URL
    if url.startswith("sqlite"):
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url, future=True, connect_args={"timeout": 30})

        @event.listens_for(engine, "connect")
        def _wal(dbapi_conn, _record):  # readers never wait for the scheduler's writes
            dbapi_conn.execute("PRAGMA journal_mode=WAL")
            dbapi_conn.execute("PRAGMA synchronous=NORMAL")
    else:
        engine = create_engine(url, future=True, pool_pre_ping=True)
    metadata.create_all(engine)
    return engine


def upsert(conn, table: Table, rows: list[dict], keys: list[str]) -> None:
    """Insert or update on the given unique keys. Works on SQLite and Postgres."""
    if not rows:
        return
    insert = postgresql.insert if conn.dialect.name == "postgresql" else sqlite.insert
    cols = [c for c in rows[0] if c not in keys]
    for start in range(0, len(rows), 500):
        stmt = insert(table).values(rows[start:start + 500])
        stmt = stmt.on_conflict_do_update(index_elements=keys, set_={c: stmt.excluded[c] for c in cols})
        conn.execute(stmt)
