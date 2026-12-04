import pandas as pd
from sqlalchemy import select

from predictor import db, ingest, pipeline, teams


def test_schedule_names_map_to_football_data_names():
    fd = {"Ath Bilbao", "Ath Madrid", "Barcelona", "Espanol", "Real Madrid", "Sociedad", "Betis", "Vallecano"}
    sched = {"Athletic Club", "Atlético de Madrid", "FC Barcelona", "RCD Espanyol de Barcelona", "Real Madrid",
             "Real Sociedad", "Real Betis", "Rayo Vallecano"}
    mapping = teams.map_names(sched, fd)
    assert mapping["FC Barcelona"] == "Barcelona"
    assert mapping["RCD Espanyol de Barcelona"] == "Espanol"
    assert mapping["Atlético de Madrid"] == "Ath Madrid"
    assert mapping["Real Sociedad"] == "Sociedad"
    assert sorted(mapping.values()) == sorted(fd)  # one-to-one


def test_repeat_meetings_get_distinct_ids():
    home = pd.Series(["Celtic", "Rangers", "Celtic", "Celtic"])
    away = pd.Series(["Rangers", "Celtic", "Rangers", "Hearts"])
    meetings = ingest._meetings(home, away)
    assert meetings == [1, 1, 2, 1]
    ids = {ingest.match_id("SC0", 2026, h, a, k) for h, a, k in zip(home, away, meetings)}
    assert len(ids) == 4 and "sc0-2026-27-celtic-rangers-2" in ids


def test_slug_folds_accents():
    assert teams.slug("Málaga CF") == "malaga-cf"
    assert teams.slug("Nott'm Forest") == "nottm-forest"


def test_only_one_job_runs_at_a_time(tmp_path):
    engine = db.get_engine(f"sqlite:///{(tmp_path / 't.db').as_posix()}")
    inner = {}

    def outer_job():
        inner["status"] = pipeline.run_job(engine, "retrain", lambda: "never runs")
        return "done"

    assert pipeline.run_job(engine, "refresh", outer_job) == ("ok", "done")
    assert inner["status"][0] == "skipped"
    assert pipeline.run_job(engine, "refresh", lambda: 1 / 0)[0] == "failed"  # recorded, not raised
    with engine.connect() as conn:
        statuses = [r.status for r in conn.execute(select(db.pipeline_runs.c.status))]
    assert statuses == ["ok", "failed"]
