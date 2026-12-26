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


def test_saved_costs_the_same_for_fifty_as_for_one(client, riya, monkeypatch):
    """vibeloop5 MED: no query per Drop."""
    from sqlalchemy import event
    from app.config_resolver import BASE
    from app import config
    from app.db import SessionLocal, engine
    from app import models as M
    monkeypatch.setitem(BASE["features"], "library", True); monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 300)
    def cost(n):
        with SessionLocal() as db:
            for i in range(n):
                db.merge(M.Post(id=f"lib_q{i}", author_id=f"u{1 + i % 5}", kind="thought", text="q")); db.merge(M.Edge(user_id="usr_riya", kind="save", target=f"lib_q{i}"))
            db.commit()
        client.get("/me/library/saved", headers=riya)       # warm
        asked = []; f = lambda *a: asked.append(1); event.listen(engine, "before_cursor_execute", f)
        try: r = client.get("/me/library/saved", headers=riya); assert r.status_code == 200
        finally: event.remove(engine, "before_cursor_execute", f)
        return len(asked)
    one = cost(1); fifty = cost(50)
    assert fifty <= one + 3, (one, fifty)


def test_resume_long_videos(client, admin, riya):
    """Item 30: where I stopped in a long video; nothing near the start or end, or for short clips; cleared with history."""
    assert client.get("/me/library/resume/p9", headers=riya).status_code == 403
    _cfg(client, admin, library=True)
    u5 = login(client, "u5@demo.vibeloop.app")
    assert client.put("/me/library/resume/p9", headers=u5, json={"at": 134, "dur": 600}).json()["at"] == 134
    assert client.get("/me/library/resume/p9", headers=u5).json()["at"] == 134
    assert client.put("/me/library/resume/p9", headers=u5, json={"at": 20, "dur": 40}).json()["at"] is None     # a short clip
    client.put("/me/library/resume/p9", headers=u5, json={"at": 134, "dur": 600})
    assert client.put("/me/library/resume/p9", headers=u5, json={"at": 595, "dur": 600}).json()["at"] is None   # watched to the end
    assert client.put("/me/library/resume/nope", headers=u5, json={"at": 50, "dur": 600}).status_code == 404
    client.put("/me/library/resume/p9", headers=u5, json={"at": 134, "dur": 600}); client.delete("/me/library/history", headers=u5)
    assert client.get("/me/library/resume/p9", headers=u5).json()["at"] is None


def test_a_list_cleared_in_recall_is_not_back_under_watched(client, admin, riya):
    """S20.7: Recall and Watched are one list."""
    _cfg(client, admin, library=True); u5 = login(client, "u5@demo.vibeloop.app"); ids = lambda p, k=None: [x["id"] for x in (client.get(p, headers=u5).json()[k] if k else client.get(p, headers=u5).json())]
    see = lambda: client.post("/me/views", headers=u5, json={"items": [{"postId": "p9", "watchMs": 4000, "completed": False, "source": "feed"}]})
    see(); assert "p9" in ids("/me/library/history", "items") and "p9" in ids("/me/recently-viewed")
    assert client.delete("/me/recently-viewed", headers=u5).json()["cleared"] is True
    assert ids("/me/library/history", "items") == [] and ids("/me/recently-viewed") == []
