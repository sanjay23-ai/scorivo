"""Background scheduler that runs inside the API server, so the site keeps itself up to date.

- First start on an empty database: refresh (download + predict), then retrain (backtest + model run).
- Then: refresh every REFRESH_EVERY_HOURS, retrain every RETRAIN_EVERY_DAYS.
- A failed job is retried after RETRY_FAILED_AFTER_MINUTES, never in a tight loop.
Run one API worker (uvicorn default) so only one scheduler exists; the job lock in pipeline.run_job also
stops a CLI run and the scheduler from overlapping.
"""
import logging
import threading
from datetime import timedelta

from sqlalchemy import desc, select

from . import config, db, pipeline

log = logging.getLogger(__name__)


class Scheduler(threading.Thread):
    def __init__(self, engine, poll_seconds: int = 60):
        super().__init__(name="predictor-scheduler", daemon=True)
        self.engine = engine
        self.poll_seconds = poll_seconds
        self.stop_event = threading.Event()
        self.current_job: str | None = None

    def _last(self, job: str):
        with self.engine.connect() as conn:
            return conn.execute(select(db.pipeline_runs).where(db.pipeline_runs.c.job == job)
                                .order_by(desc(db.pipeline_runs.c.id)).limit(1)).mappings().first()

    def _due(self, job: str, every: timedelta) -> bool:
        last = self._last(job)
        if last is None:
            return True
        if last["status"] == "running":
            return False
        wait = timedelta(minutes=config.RETRY_FAILED_AFTER_MINUTES) if last["status"] != "ok" else every
        return config.now_utc() - last["started_at"] >= wait

    def _run(self, job: str, fn):
        self.current_job = job
        try:
            pipeline.run_job(self.engine, job, fn)
        finally:
            self.current_job = None

    def tick(self):
        if self._due("refresh", timedelta(hours=config.REFRESH_EVERY_HOURS)):
            self._run("refresh", lambda: pipeline.refresh(self.engine))
        last_refresh = self._last("refresh")
        if last_refresh and last_refresh["status"] == "ok" and \
                self._due("retrain", timedelta(days=config.RETRAIN_EVERY_DAYS)):
            self._run("retrain", lambda: pipeline.retrain(self.engine))

    def run(self):
        log.info("scheduler started")
        while not self.stop_event.is_set():
            try:
                self.tick()
            except Exception:
                log.exception("scheduler tick failed")
            self.stop_event.wait(self.poll_seconds)

    def stop(self):
        self.stop_event.set()
