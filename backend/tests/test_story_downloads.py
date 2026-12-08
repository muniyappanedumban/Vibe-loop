"""R187 section 20 (bg vibeloop4): a person saves their own Blink; both switches must be on; nobody else gets it."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests.test_signature import u


def _blink(author="usr_riya", media="/media/blinkfile.jpg"):
    with SessionLocal() as db:
        s = M.Spark(author_id=author, hue=1, text="hi", media_url=media); db.add(s); db.commit(); return s.id


def test_both_switches_must_be_on(client, riya, monkeypatch):
    sid = _blink()
    monkeypatch.setitem(BASE["features"], "mediaDownloads", True); monkeypatch.setitem(BASE["features"], "storiesDownloads", False)
    assert client.get(f"/sparks/{sid}/download", headers=riya).status_code == 403
    monkeypatch.setitem(BASE["features"], "mediaDownloads", False); monkeypatch.setitem(BASE["features"], "storiesDownloads", True)
    assert client.get(f"/sparks/{sid}/download", headers=riya).status_code == 403


def test_the_author_gets_a_signed_link_and_nobody_else(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "mediaDownloads", True); monkeypatch.setitem(BASE["features"], "storiesDownloads", True)
    sid = _blink()
    r = client.get(f"/sparks/{sid}/download", headers=riya).json()
    assert r["url"].startswith("/media/blinkfile.jpg?exp=") and "&sig=" in r["url"] and r["watermark"] is None
    assert client.get(f"/sparks/{sid}/download", headers=u(client, "u1")).status_code == 404
    assert client.get(f"/sparks/{_blink(media=None)}/download", headers=riya).status_code == 409
