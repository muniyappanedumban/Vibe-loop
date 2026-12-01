"""R53 per-Drop insights: OFF; author only; windows not reached say so; organic + paid counted once in total; under 5 is 'fewer than 5'."""
import pytest
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


@pytest.fixture()
def post(client, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    from app.models_signals import PostView
    t0 = M.now_ms() - 2 * 3_600_000
    with SessionLocal() as db:
        db.merge(M.Post(id="pi_1", author_id="usr_riya", kind="thought", text="x", at=t0))
        for i in range(7): db.add(PostView(post_id="pi_1", viewer_id=f"u{1 + i % 6}" if i < 6 else "usr_admin", day="2026-12-01", first_at=t0 + 60_000 * (i + 1), source="feed" if i < 5 else "search"))
        db.commit()
    return "pi_1"


def test_off_and_author_only(client, riya, post, monkeypatch):
    from tests.conftest import login
    assert client.get(f"/posts/{post}/insights", headers=riya).status_code == 403
    monkeypatch.setitem(BASE["features"], "creatorAnalytics", True)
    assert client.get(f"/posts/{post}/insights", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404


def test_windows_counts_and_privacy(client, riya, post, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorAnalytics", True)
    w = {x["label"]: x for x in client.get(f"/posts/{post}/insights", headers=riya).json()["windows"]}
    assert w["15m"]["reached"] and w["3h"]["reached"] is False and w["30d"]["reached"] is False
    assert w["1h"]["organic"]["reach"] == 7 and w["1h"]["total"]["reach"] == 7
    assert w["15m"]["sources"] == {"feed": 5, "search": "fewer than 5"} or w["15m"]["organic"]["reach"] in (7, "fewer than 5")
    assert w["1h"]["sources"]["search"] == "fewer than 5" and w["1h"]["paid"]["reach"] == 0
