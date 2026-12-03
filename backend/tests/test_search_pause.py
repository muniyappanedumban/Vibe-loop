"""Search history can be paused; staff see only what many people look for. Off by default."""
import pytest
from app import config_resolver as R, models as M, search_pause as P
from app.cache import cache
from app.db import SessionLocal
from app.routes_search2 import SearchHistory

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "searchPause", True); cache.clear(); yield; cache.clear()

def pause(client, h, v): return client.put("/me/search-prefs", headers=h, json={"historyPaused": v}).status_code
def look(client, h, q):
    for v in ("v2", "v3"): assert client.get(f"/search/{v}", headers=h, params={"q": f"{q}{v}", "save": True, "type": "tags"}).status_code == 200
    return {x["q"] for x in client.get("/me/search-history", headers=h).json()}

def test_off_by_default(client, riya): assert pause(client, riya, True) == 404 and pause(client, riya, False) == 200

def test_paused_writes_nothing_and_keeps_what_is_there(client, riya, on):
    assert {"kaapiv2", "kaapiv3"} <= look(client, riya, "kaapi") and pause(client, riya, True) == 200
    h = look(client, riya, "secret"); assert "kaapiv2" in h and not {"secretv2", "secretv3"} & h
    assert pause(client, riya, False) == 200 and "againv3" in look(client, riya, "again")

def test_staff_see_only_what_many_people_look_for_and_never_a_private_person(client, riya, admin, monkeypatch):
    with SessionLocal() as db:
        db.add_all([M.User(id="sp_priv", email="sp1@x.example", handle="sp.private", name="Anjali Sptest", password_hash="x"), M.User(id="sp_star", email="sp2@x.example", handle="spstar", name="Star Sptest", password_hash="x", verified=True)])
        add = lambda q, n, mod="glow": db.add_all([SearchHistory(user_id=f"sp_{q}_{i}"[:40], module=mod, q=q, at=M.now_ms()) for i in range(n)])   # noqa: E731
        for q in ("pongal", "star sptest", "anjali sptest", "anjali sptest class 10", "sp.private", "@someone", "call 98765"): add(q, P.PEOPLE)
        add("few", P.PEOPLE - 1); add("hushword", P.PEOPLE, "hush"); db.commit()
    try:
        assert client.get("/admin/search/top", headers=admin).status_code == 404
        monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "searchTop", True); cache.clear()
        assert client.get("/admin/search/top", headers=riya).status_code == 403
        got = {x["q"] for x in client.get("/admin/search/top", headers=admin).json()["items"]}
        assert {"pongal", "star sptest"} <= got and not {"anjali sptest", "anjali sptest class 10", "sp.private", "@someone", "call 98765", "few", "hushword"} & got
    finally:
        cache.clear()
        with SessionLocal() as db: db.query(SearchHistory).filter(SearchHistory.user_id.startswith("sp_")).delete(synchronize_session=False); db.query(M.User).filter(M.User.id.in_(["sp_priv", "sp_star"])).delete(synchronize_session=False); db.commit()
