"""Prices by place (place_prices.py): one rule engine for every price LoopVib sets: state, zone, district, city, PIN, person, tiers per place, a percentage for a whole group."""
import pytest
from app import geo_india as G, models as M, models_earn as E, place_prices as PP, price_book as PB, rji_limits as RL, rji_plans as RP
from app.db import SessionLocal
from tests.test_price_book import _add, _del

JOB = "jobs.part_time_job_posting"


@pytest.fixture(autouse=True)
def clean():
    def wipe():
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "priceRules").delete(); db.commit()
    wipe(); yield; wipe()


@pytest.fixture
def home(dated):
    """usr_riya lives in Coimbatore, 641001."""
    with SessionLocal() as db:
        G.ensure_seed(db); u = db.get(M.User, "usr_riya"); old = (u.state, dict(u.profile or {})); d = db.merge(G.GeoDistrict(id="TN:coimbatore", state_code="TN", name="Coimbatore")); db.flush()
        u.state = "TN"; u.profile = {**{k: v for k, v in old[1].items() if k not in ("state", "city")}, "district": d.id, "pin": "641001"}; db.commit()
    yield
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.state, u.profile = old; db.commit()


def total(client, h, qty=1, code=JOB):
    r = client.post("/pricing/quote", headers=h, json={"items": [{"code": code, "qty": qty}]}); assert r.status_code == 200, r.text; return r.json()["total"]


def test_the_nearest_place_decides(client, admin, riya, home):
    base = total(client, riya)
    for price, where in ((800, {"zones": ["IN-SOUTH"]}), (700, {"states": ["TN"]}), (600, {"districts": ["Coimbatore"]}), (500, {"cities": ["coimbatore"]}), (400, {"areas": ["641001"]}), (300, {"people": ["usr_riya"]})):
        _add(client, admin, JOB, {"price": price, **where, "note": "by place"}); assert total(client, riya) == price, where
    x = client.get("/admin/prices/by-place", headers=admin, params={"pin": ""}).json(); assert x["place"] is None and next(i for i in x["items"] if i["code"] == JOB)["rules"] == 6
    y = next(i for i in client.get("/admin/prices/by-place", headers=admin, params={"state": "TN", "district": "Coimbatore"}).json()["items"] if i["code"] == JOB); assert (y["here"], y["price"]) == (500, base)
    z = next(i for i in client.get("/admin/prices/by-place", headers=admin, params={"state": "KA", "district": "Mysuru"}).json()["items"] if i["code"] == JOB); assert z["here"] in (800, base)


def test_tiers_for_one_place_and_a_percentage_keeps_the_usual_tiers(client, admin, riya, home):
    _add(client, admin, JOB, {"price": 500, "states": ["TN"], "note": "tiers", "slab": {"type": "graduated", "tiers": [{"from": 1, "to": 10, "unit": 500}, {"from": 11, "to": None, "unit": 300}]}})
    assert total(client, riya, 12) == 5_600 and next(i for i in client.get("/pricing", headers=riya).json()["items"] if i["code"] == JOB)["slab"]["type"] == "graduated"
    r = client.get(f"/admin/prices/{JOB}/rules", headers=admin).json()[0]; _del(client, admin, JOB, r["id"]); base = total(client, riya, 10)
    _add(client, admin, "all:jobs", {"pct": -20, "states": ["TN"], "note": "less in TN"}); assert total(client, riya, 10) == base * 80 // 100
    _add(client, admin, "all:everything", {"pct": 50, "note": "never doubled"}); assert total(client, riya, 10) == base * 80 // 100      # the group's rule is nearer
    _add(client, admin, JOB, {"price": 450, "note": "its own"}); assert total(client, riya) == 450


def test_what_is_refused(client, admin, riya):
    ask = lambda code, b: client.post(f"/admin/prices/{code}/rules", headers=admin, json={"note": "try it", **b}).status_code  # noqa: E731
    assert [ask(JOB, b) for b in ({}, {"price": 100, "pct": 5}, {"pct": 0}, {"price": 100, "areas": ["12"]}, {"price": 100, "states": ["TN"], "cities": ["x"]}, {"price": 100, "slab": {"type": "odd"}})] == [400] * 6
    assert [ask("all:jobs", {"price": 100}), ask("gift:none", {"price": 100}), ask("all:none", {"pct": 5}), ask("join.joining_fee", {"pct": -5}), ask("all:join", {"pct": 5})] == [400, 404, 404, 400, 404]
    assert client.get("/admin/prices/by-place", headers=riya).status_code == 403 and "all:credit_packs" not in {g["code"] for g in client.get("/admin/prices/by-place", headers=admin).json()["groups"]}
    assert PP.chain("credit_packs.x") == ["credit_packs.x"] and PP.chain("rji:pro:year") == ["rji:pro:year", "all:rji", "all:everything"]


def test_plans_gifts_and_raji_follow_the_place(client, admin, riya, home):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); g = E.GiftItem(id="gft_place", name="Lamp", icon="lamp", price=10_000, animation="pop", active=True, sort=99); p = M.Plan(id="plan_place", name="Place", perks=[], prices={"IN": 20_000}, active=True); db.add_all([g, p]); db.commit()
    try:
        _add(client, admin, "gift:gft_place", {"price": 7_500, "cities": ["Coimbatore"], "note": "lamp"}); _add(client, admin, "all:plan", {"pct": -10, "states": ["TN"], "note": "plans"})
        with SessionLocal() as db:
            u = db.get(M.User, "usr_riya"); from app.plan_extras import area_price
            assert PP.price_at(db, u, "gift:gft_place", 10_000) == 7_500 and PP.price_at(db, u, "early:drop", None) is None
            pr = area_price(db, u, "plan_place", {"amount": 20_000, "currency": "INR", "display": "₹200"}); assert (pr["amount"], pr["display"]) == (18_000, "₹180")
            assert RL.priced(db, u, RP.plans(db)) == RP.plans(db)      # no rule for RAJI: nothing changes
            db.merge(M.KV(ns="priceRules", key="all:rji", value=[{"id": "x", "price": None, "pct": 100, "states": ["TN"], "zones": [], "at": 1}])); db.commit()
        with SessionLocal() as db:
            u = db.get(M.User, "usr_riya"); plans = RP.plans(db); plans["pro"] = {**plans["pro"], "month": 9_900, "year": None}; got = RL.priced(db, u, plans)["pro"]
            assert got["month"] == 19_800 and got["year"] is None and RL.priced(db, u, plans)["free"] == plans["free"]
    finally:
        with SessionLocal() as db: db.delete(db.get(E.GiftItem, "gft_place")); db.delete(db.get(M.Plan, "plan_place")); db.commit()
