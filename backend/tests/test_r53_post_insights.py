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
    assert w["15m"]["sources"] == {"feed": 5, "search": "fewer than 5"}      # all 7 views fall inside 15 minutes
    assert w["1h"]["sources"]["search"] == "fewer than 5" and w["1h"]["paid"]["reach"] == 0


def test_growth_and_audience_quality(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.get("/me/growth?days=7", headers=riya).status_code == 403 and client.get("/me/audience/quality", headers=riya).status_code == 403
    monkeypatch.setitem(BASE["features"], "creatorAnalytics", True); monkeypatch.setitem(BASE["features"], "audienceGrowth", True)
    g = client.get("/me/growth?days=7", headers=riya); assert g.status_code == 200 and set(g.json()) >= {"followers", "reach7d", "topPosts", "organicVsPaid"}
    assert client.get("/me/growth?days=5", headers=riya).status_code == 422
    q = client.get("/me/audience/quality", headers=riya).json(); assert 0 <= q["score"] <= 100 and q["reviewState"] == "none"
    assert client.post("/me/audience/review-request", headers=riya).json() == {"reviewState": "requested"}
    assert client.get("/me/audience/quality", headers=riya).json()["reviewState"] == "requested"
    with SessionLocal() as db: assert db.get(M.User, "usr_riya") is not None    # nothing was removed by asking
