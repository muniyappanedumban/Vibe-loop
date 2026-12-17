"""Ways to go: OFF by default, works with no key at all, never live, a fare only when the staff typed one, official sites without a partner mark."""
from app import models as M, trip_go as G, travel as T
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_travel import on  # noqa: F401
CBE, MAS = (11.0168, 76.9558), (13.0827, 80.2707)
def ask(c, h, a=CBE, b=MAS): return c.get("/travel/go", headers=h, params={"flat": a[0], "flng": a[1], "tlat": b[0], "tlng": b[1]})
def by(r): return {w["by"]: w for w in r.json()["ways"]}

def test_off_by_default(client, riya):
    assert BASE["features"]["travelGo"] is False and ask(client, riya).status_code == 403
    assert client.get("/admin/travel/go", headers=riya).status_code == 403

def test_all_ways_with_no_key_and_nothing_made_up(client, admin, riya, on, monkeypatch):
    import httpx
    def no(*a, **k): raise AssertionError("no outside service may be asked")
    monkeypatch.setattr(httpx, "get", no); monkeypatch.setattr(httpx, "post", no)
    with SessionLocal() as db:
        y, x = T._cell(*CBE); db.merge(T.TravelPlace(id="goStation", area="Gotest", name="Go Junction", kind="station", cell=f"{y}:{x}", lat=CBE[0], lng=CBE[1])); db.commit()
    try:
        r = ask(client, riya); assert r.status_code == 200, r.text
        w = by(r); assert set(w) == {"car", "two", "bus", "train", "flight"} and r.json()["live"] is False
        assert w["train"]["start"]["name"] == "Go Junction" and w["train"]["end"] is None      # none known there: none named
        assert all(v["fare"] is None and 0 < v["minutes"][0] <= v["minutes"][1] for v in w.values()) and [s["name"] for s in w["train"]["sites"]][0] == "IRCTC" and w["flight"]["sites"] == []
        near = by(ask(client, riya, CBE, (11.0268, 76.9658))); assert "flight" not in near and "train" not in near and "car" in near
        assert ask(client, riya, CBE, CBE).status_code == 422 and ask(client, riya, CBE, (51.5, -0.1)).status_code == 422
    finally:
        with SessionLocal() as db: db.delete(db.get(T.TravelPlace, "goStation")); db.commit()

def test_staff_type_a_fare_and_choose_the_sites(client, admin, riya, on):
    put = lambda **b: client.put("/admin/travel/go", headers=admin, json=b)      # noqa: E731
    try:
        assert put(by="bus", fare={"low": 1, "high": 2}, sites=[{"name": "State buses", "url": "https://www.tnstc.in/home.html"}]).status_code == 200
        b = by(ask(client, riya))["bus"]; assert b["fare"]["low"] < b["fare"]["high"] and b["fare"]["at"] and b["sites"][0]["name"] == "State buses"
        assert put(by="train", sites=[]).status_code == 200 and by(ask(client, riya))["train"]["sites"] == []      # staff may take a button away
        for url in ("http://a.in", "https://a.in/?ref=me", "javascript:alert(1)", "https://a.in/x y"): assert put(by="bus", sites=[{"name": "Bad", "url": url}]).status_code == 422, url
        assert put(by="bus", fare={"low": 3, "high": 2}).status_code == 422 and client.put("/admin/travel/go", headers=riya, json={"by": "bus"}).status_code == 403
    finally:
        with SessionLocal() as db:
            if r := db.get(M.KV, ("settings", G.KEY)): db.delete(r); db.commit()

def test_every_outside_key_is_optional_and_says_what_works_without(client, admin):
    items = [i for i in client.get("/admin/keys", headers=admin).json()["items"] if i["controlledIn"] == "admin"]
    assert items and all(i["optional"] and i["without"] for i in items), [i["id"] for i in items if not i.get("without")]
