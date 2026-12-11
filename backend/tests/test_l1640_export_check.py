"""L1640 (features.exportCheck, OFF): a post export answers only when every one of its files exists; a missing file is named, never a dead link."""
import os
from app.config_resolver import BASE
from app.routes_media import MEDIA_DIR
from tests.test_v4 import upload
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _post(client, h):
    url = upload(client, h, "e.png", PNG)["url"]
    pid = client.post("/posts", headers=h, json={"kind": "photo", "text": "export me", "media": [{"url": url}]}).json()["id"]
    return pid, url


def test_off_by_default_then_a_missing_file_stops_the_export(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorTools", True)
    assert BASE["features"]["exportCheck"] is False
    pid, url = _post(client, riya)
    assert client.get(f"/posts/{pid}/export", headers=riya).json()["media"] == [url]
    monkeypatch.setitem(BASE["features"], "exportCheck", True)
    assert client.get(f"/posts/{pid}/export", headers=riya).json()["media"] == [url]          # the file is there: exported
    path = os.path.join(MEDIA_DIR, url.rsplit("/", 1)[-1]); os.replace(path, path + ".away")
    try:
        r = client.get(f"/posts/{pid}/export", headers=riya)
        assert r.status_code == 409 and r.json()["detail"]["missing"] == [url]
    finally: os.replace(path + ".away", path)
    assert client.get(f"/posts/{pid}/export", headers=riya).status_code == 200
