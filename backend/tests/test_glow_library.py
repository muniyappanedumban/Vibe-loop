"""vlq #371 V2 F021 Library: OFF by default; history from real views; clear always works; saved from save edges."""
from tests.conftest import login

def _cfg(c, admin, **feats):
    r = c.put("/admin/config/base", json={"features": feats}, headers=admin); assert r.status_code < 400, r.text

def test_library(client, admin, riya):
    assert client.get("/me/library/history", headers=riya).status_code == 403
    assert client.delete("/me/library/history", headers=riya).status_code == 200     # data right works even when OFF
    _cfg(client, admin, library=True)
    u5 = login(client, "u5@demo.vibeloop.app")
    r = client.post("/me/views", headers=u5, json={"items": [{"postId": "p9", "watchMs": 4000, "completed": False, "source": "feed"}]})
    assert r.status_code in (200, 204), r.text
    h = client.get("/me/library/history", headers=u5).json(); assert [x["id"] for x in h["items"]][:1] == ["p9"] and h["items"][0]["watchedAt"]
    client.post("/edges/save/p9", headers=u5)
    assert [x["id"] for x in client.get("/me/library/saved", headers=u5).json()["items"]] == ["p9"]
    assert client.delete("/me/library/history", headers=u5).json()["removed"] >= 1
    assert client.get("/me/library/history", headers=u5).json()["items"] == []


import pytest

@pytest.mark.parametrize("how", ["I block", "they block", "suspended"])
def test_blocked_or_suspended_authors_leave_the_library(client, admin, riya, how):
    from app import models as M
    from app.db import SessionLocal
    from app.config_resolver import BASE
    from app.models_signals import PostView
    from tests.conftest import login
    client.put("/admin/config/base", json={"features": {"library": True}}, headers=admin); him = login(client, "u5@demo.vibeloop.app")
    with SessionLocal() as db:
        db.add(M.Post(id="lib1", author_id="u5", kind="thought", text="x", audience="public", at=M.now_ms())); db.add(M.Edge(user_id="usr_riya", kind="save", target="lib1"))
        db.add(PostView(post_id="lib1", viewer_id="usr_riya", day="2026-11-29", last_at=M.now_ms())); db.commit()
    has = lambda: ['"lib1"' in client.get(p, headers=riya).text for p in ("/me/library/history", "/me/library/saved")]
    assert has() == [True, True]
    if how == "I block": client.post("/edges/block/u5", headers=riya)
    elif how == "they block": client.post("/edges/block/usr_riya", headers=him)
    else:
        with SessionLocal() as db: db.get(M.User, "u5").suspended = True; db.commit()
    assert has() == [False, False]
