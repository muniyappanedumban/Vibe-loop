"""Staff edit the interests people choose from. Off by default; nobody loses what they chose."""
from types import SimpleNamespace as NS
from app import ads_auction as AU, config_resolver as R, interest_list as I, models as M, routes_advertisers as RA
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

def test_ads_never_match_an_interest_that_staff_added(client, monkeypatch):
    u = M.User(id="x", social={"interests": ["Food", "Diabetes"]}); assert I.for_ads(u) == {"food"}
    monkeypatch.setattr(AU, "personalized", lambda u, db: True); monkeypatch.setattr(AU, "reporters", lambda db, c: 0)
    q = lambda *t: AU.quality(None, NS(targeting={"interests": list(t)}), u, 0, {"ctrPrior": 1, "reportMinPeople": 5})   # noqa: E731
    assert q("Diabetes") == q("Chess") < q("Food")
    for m in ("_no_sale", "hidden_ads"): monkeypatch.setattr(RA, m, lambda *a: ())
    monkeypatch.setattr(RA.CRV, "servable", lambda *a: True); monkeypatch.setattr(RA.MEAS, "allowed", lambda *a: True)
    c = lambda *t: NS(id="c", placements=["feed"], start_at=0, end_at=9, targeting={"interests": list(t)}, spent=0, budget=9, daily_cap=0, pricing="cpc")   # noqa: E731
    with SessionLocal() as db: assert RA.eligible(db, u, c("Food"), "feed", 1) is True and RA.eligible(db, u, c("Diabetes"), "feed", 1) is False      # nobody, not everybody
