"""The API's copy of the published database: GitHub's API first, the public download link when that refuses."""
import pytest
import requests

from api import published_db
from predictor import config


class _Resp:
    def __init__(self, status, json=None, body=b""):
        self.status_code, self._json, self.body = status, json, body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")

    def json(self):
        return self._json

    def iter_content(self, _size):
        yield self.body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


@pytest.fixture
def served(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(published_db, "REPO", "someone/scorivo")
    paths = []
    return paths, published_db.PublishedDB(paths.append)


def test_api_refused_falls_back_to_public_link(served, monkeypatch):
    paths, pdb = served
    urls = []

    def get(url, **_):
        urls.append(url)
        if url.startswith(published_db.GITHUB_API):
            return _Resp(403)  # rate limit shared with other servers
        return _Resp(200, body=b"public copy")
    monkeypatch.setattr(published_db.requests, "get", get)

    pdb.sync()
    assert urls[-1] == "https://github.com/someone/scorivo/releases/download/data/predictor.db"
    assert [p.name for p in paths] == ["published-public.db"] and paths[0].read_bytes() == b"public copy"
    assert pdb.updated_at == "unknown (public link)" and "403" in pdb.error

    # The next good check swaps in the API's copy and removes the public one.
    asset = {"name": "predictor.db", "id": 7, "url": "asset-url", "updated_at": "2026-12-04T12:06:20Z"}
    monkeypatch.setattr(published_db.requests, "get",
                        lambda url, **_: _Resp(200, json={"assets": [asset]}) if "releases/tags" in url
                        else _Resp(200, body=b"api copy"))
    pdb.sync()
    assert paths[-1].name == "published-7.db" and pdb.updated_at == asset["updated_at"] and pdb.error is None
    assert not (config.DATA_DIR / "published-public.db").exists()


def test_refused_check_keeps_the_copy_it_has(served, monkeypatch):
    paths, pdb = served
    pdb.updated_at = "2026-12-04T12:06:20Z"
    urls = []
    monkeypatch.setattr(published_db.requests, "get", lambda url, **_: urls.append(url) or _Resp(403))
    pdb.sync()
    assert len(urls) == 1 and paths == [] and pdb.updated_at == "2026-12-04T12:06:20Z"
