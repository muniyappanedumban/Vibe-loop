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

def test_staff_see_only_what_many_people_look_for(client, riya, admin):
    def add(q, n, mod="glow"):
        with SessionLocal() as db: db.add_all([SearchHistory(user_id=f"sp_{q}_{i}", module=mod, q=q, at=M.now_ms()) for i in range(n)]); db.commit()
    add("pongal", P.PEOPLE); add("a name", P.PEOPLE - 1); add("hushword", P.PEOPLE, "hush")
    assert client.get("/admin/search/top", headers=riya).status_code == 403
    got = {x["q"] for x in client.get("/admin/search/top", headers=admin).json()["items"]}; assert "pongal" in got and not {"a name", "hushword"} & got
    with SessionLocal() as db: db.query(SearchHistory).filter(SearchHistory.user_id.startswith("sp_")).delete(synchronize_session=False); db.commit()
