"""Staff edit the interests people choose from. Off by default; nobody loses what they chose."""
from app import config_resolver as R, models as M
from app.cache import cache
from app.db import SessionLocal
from app.routes_onboarding import INTERESTS

def test_list(client, riya, admin, monkeypatch):
    new = ["Food", "Kolam", "Music", "Cricket", "Books"]; put = lambda v, h=admin: client.put("/admin/interests", headers=h, json={"interests": v}).status_code   # noqa: E731
    mine = lambda v: client.put("/me/interests", headers=riya, json={"interests": v}).status_code   # noqa: E731
    assert put(new) == 404 and client.get("/me/interests", headers=riya).json()["catalog"] == INTERESTS and mine(["Travel", "Food"]) == 200
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "interestList", True); cache.clear()
    try:
        assert put(new, riya) == 403 and put(new[:4]) == 422 and put(new + ["food"]) == 400 and put(new + ["<b>"]) == 400 and put(new) == 200
        assert client.get("/me/interests", headers=riya).json() == {"interests": ["Travel", "Food"], "catalog": new}
        assert mine(["travel", "Kolam"]) == 200 and mine(["Comedy"]) == 400      # Travel was theirs; Comedy isn't offered any more
        assert mine(["Kolam"]) == 200 and mine(["Travel"]) == 400
    finally:
        with SessionLocal() as db:
            if (r := db.get(M.KV, ("interests", "list"))): db.delete(r); db.commit()
        cache.clear(); monkeypatch.undo(); cache.clear(); client.put("/me/interests", headers=riya, json={"interests": []})
