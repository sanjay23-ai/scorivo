"""Serve the database that the GitHub Actions pipeline publishes as a release asset (see DEPLOY.md).

Set DB_RELEASE_REPO=owner/repo to turn it on, and GITHUB_TOKEN (read-only) for a private repository or to avoid
GitHub's 60-requests-an-hour limit on shared server addresses. The API downloads the file before it starts serving
and checks for a newer one every 10 minutes; a failed check keeps the copy it has. With no copy yet, a public
repository's file comes from its download link instead.
"""
import logging
import os
import threading
from pathlib import Path

import requests

from predictor import config

log = logging.getLogger(__name__)
REPO = os.environ.get("DB_RELEASE_REPO")
TAG = os.environ.get("DB_RELEASE_TAG", "data")
ASSET = "predictor.db"
GITHUB_API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
CHECK_EVERY_SECONDS = int(os.environ.get("DB_CHECK_SECONDS", "600"))


def _headers(accept: str = "application/vnd.github+json") -> dict:
    h = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28"}
    if token := os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = f"Bearer {token}"
    return h


class PublishedDB(threading.Thread):
    """Keeps a local copy of the published database; calls on_new(path) each time a newer one is in place."""

    def __init__(self, on_new):
        super().__init__(name="published-db", daemon=True)
        self.on_new = on_new
        self.updated_at: str | None = None
        self.checked_at: str | None = None
        self.error: str | None = None
        self.stop_event = threading.Event()

    def sync(self) -> None:
        try:
            r = requests.get(f"{GITHUB_API}/repos/{REPO}/releases/tags/{TAG}", headers=_headers(), timeout=30)
            r.raise_for_status()
            asset = next((a for a in r.json()["assets"] if a["name"] == ASSET), None)
            self.checked_at, self.error = config.now_utc().isoformat(timespec="seconds"), None
            if asset is None or asset["updated_at"] == self.updated_at:
                return
            self._fetch(asset["url"], _headers("application/octet-stream"), f"published-{asset['id']}.db")
            self.updated_at = asset["updated_at"]
            log.info("serving the database published at %s", self.updated_at)
        except Exception as exc:  # keep serving the copy we have
            self.error = f"{type(exc).__name__}: {exc}"[:300]
            log.warning("published database check failed: %s", self.error)
            if self.updated_at is None:
                self._fetch_public()

    def _fetch_public(self) -> None:
        """Nothing to serve yet and GitHub's API said no (without a token, servers sharing an address share its hourly
        limit): take the file from the release's public download link. The next good check replaces it."""
        try:
            self._fetch(f"https://github.com/{REPO}/releases/download/{TAG}/{ASSET}", {}, "published-public.db")
            self.updated_at = "unknown (public link)"
            log.info("serving the database from the release's public link")
        except Exception as exc:
            log.warning("public download failed too: %s", f"{type(exc).__name__}: {exc}"[:300])

    def _fetch(self, url: str, headers: dict, name: str) -> None:
        path = config.DATA_DIR / name
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        with requests.get(url, headers=headers, stream=True, timeout=600) as d:
            d.raise_for_status()
            with open(part, "wb") as f:
                for chunk in d.iter_content(1 << 20):
                    f.write(chunk)
        part.replace(path)
        self.on_new(path)
        for old in config.DATA_DIR.glob("published-*.db"):  # the previous copy
            if old != path:
                _remove(old)

    def run(self) -> None:
        while not self.stop_event.wait(CHECK_EVERY_SECONDS):
            self.sync()

    def stop(self) -> None:
        self.stop_event.set()


def _remove(path: Path) -> None:
    for p in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
        try:
            p.unlink(missing_ok=True)
        except OSError:  # still open on Windows; it goes next time
            pass
