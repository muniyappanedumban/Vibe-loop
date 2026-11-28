"""FSI-1: Hush and Glow keep separate search histories and ranking configs; personalization switches."""
from app.db import SessionLocal
from app import models as M, ranking as RK


def test_search_history_is_per_module(client, riya):
    client.get("/search/v2?q=chai&save=1", headers=riya)                 # Glow (default, older clients)
    client.get("/search/v2?q=kovai%20hood&save=1&module=hush", headers=riya)
    g = [h["q"] for h in client.get("/me/search-history", headers=riya).json()]
    h = [x["q"] for x in client.get("/me/search-history?module=hush", headers=riya).json()]
    assert g == ["chai"] and h == ["kovai hood"]
    assert [s["text"] for s in client.get("/search/suggest?q=ch&module=hush", headers=riya).json() if s["kind"] == "history"] == []
    assert [s["text"] for s in client.get("/search/suggest?q=ch", headers=riya).json() if s["kind"] == "history"] == ["chai"]
    assert client.delete("/me/search-history?module=hush", headers=riya).json()["deleted"] == 1
    assert [x["q"] for x in client.get("/me/search-history", headers=riya).json()] == ["chai"]  # Glow untouched
    client.get("/search/v2?q=x1&save=1&module=hush", headers=riya)
    assert client.delete("/me/search-history?module=all", headers=riya).json()["deleted"] == 2
    exp = client.get("/me/export", headers=riya)
    assert exp.status_code in (200, 403)

def test_ranking_config_per_module(client, admin):
    r = client.put("/admin/ranking/config", json={"changes": {"pageSize": 15}, "module": "hush"}, headers=admin).json()
    assert r["pageSize"] == 15
    assert client.get("/admin/ranking/config", headers=admin).json()["current"]["pageSize"] == RK.DEFAULTS["pageSize"]  # Glow unchanged
    assert client.get("/admin/ranking/config?module=hush", headers=admin).json()["current"]["pageSize"] == 15
    assert len(client.get("/admin/ranking/history?module=hush", headers=admin).json()) == 1 and client.get("/admin/ranking/history", headers=admin).json() == []
    assert client.get("/admin/ranking/config?module=chat", headers=admin).status_code == 422

def test_personalization_switches(client, riya):
    assert client.get("/me/personalization", headers=riya).json() == {"activity": True, "crossModule": False, "at": None, "resetAt": None}  # cross-module off by default
    r = client.put("/me/personalization", json={"activity": False}, headers=riya).json()
    assert r["activity"] is False and r["crossModule"] is False and r["at"]
    db = SessionLocal(); u = db.get(M.User, "usr_riya")
    ctx = RK.user_context(db, u); db.close()
    assert ctx["interactions"] == {} and ctx["likedInterests"] == {}  # activity no longer used
    assert client.put("/me/personalization", json={"crossModule": True}, headers=riya).json()["crossModule"] is True
    db = SessionLocal(); assert db.query(M.Audit).filter_by(action="personalization.update").count() == 2; db.close()
    assert client.get("/me/personalization").status_code == 401
