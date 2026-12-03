"""EM-13-072: custom Blink audience + hide-from on every read path; close/custom Blinks can't be boosted."""
import pytest
from fastapi import HTTPException
from app.db import SessionLocal
from tests.conftest import login


@pytest.fixture(autouse=True)
def _blink_choose_on(monkeypatch):
    """Since the Krishna35250 merge, choosing who sees a Blink sits behind features.blinkChoose (OFF by default; off is tested in test_blink_choose)."""
    from app import realtime
    keep = realtime.feature
    monkeypatch.setattr(realtime, "feature", lambda db, u, f: True if f == "blinkChoose" else keep(db, u, f))


def blink(client, h, **kw):
    r = client.post("/sparks", headers=h, json={"text": "hi", **kw}); assert r.status_code == 200, r.text; return r.json()

def tray(client, h): return {s["id"] for s in client.get("/bootstrap", headers=h).json()["social"]["sparks"]}


def test_custom_and_hide_from(client, riya):
    a, b = login(client, "u4@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    assert client.post("/sparks", headers=riya, json={"text": "x", "audience": "custom"}).status_code == 422
    assert client.post("/sparks", headers=riya, json={"text": "x", "audience": "custom", "include": ["nobody"]}).status_code == 422
    c = blink(client, riya, audience="custom", include=["u4"])
    assert c["audience"] == "custom" and c["includeCount"] == 1
    h = blink(client, riya, hideFrom=["u5"])
    assert c["id"] in tray(client, a) and c["id"] not in tray(client, b)
    assert h["id"] in tray(client, a) and h["id"] not in tray(client, b)
    assert client.post(f"/sparks/{c['id']}/view", headers=b).status_code == 404
    assert client.post(f"/sparks/{h['id']}/view", headers=b).status_code == 404
    assert c["id"] in tray(client, riya)


def test_boost_refuses_non_public_blinks(client, riya):
    from app import spark_boost as SB
    c = blink(client, riya, close=True)
    with SessionLocal() as db, pytest.raises(HTTPException) as e: SB._target(db, "blink", c["id"], "usr_riya")
    assert "everyone" in e.value.detail
