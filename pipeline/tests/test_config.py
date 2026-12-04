from predictor import config


def test_neon_style_urls_use_psycopg():
    assert config.sqlalchemy_url("postgresql://u:p@ep-x.neon.tech/neondb?sslmode=require") == \
        "postgresql+psycopg://u:p@ep-x.neon.tech/neondb?sslmode=require"
    assert config.sqlalchemy_url("postgres://a@b/c") == "postgresql+psycopg://a@b/c"
    assert config.sqlalchemy_url("sqlite:///x.db") == "sqlite:///x.db"


def test_football_data_stays_in_sqlite_by_default(monkeypatch):
    """The repo's .env.local (Neon, for user accounts) must not switch the pipeline's database."""
    import importlib
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert importlib.reload(config).DATABASE_URL.startswith("sqlite:///")
