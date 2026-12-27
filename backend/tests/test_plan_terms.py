"""One plan sold for a month, three months and a year; the agreed price at a renewal; days to pay late for each plan (planLengths, planAgreed, planGrace: all OFF)."""
import datetime as dt
import pytest
from app import models as M, plan_terms as PT
from app.db import SessionLocal
from tests.conftest import login, plan_approved
from tests.test_price_book import second
from tests.test_subs_lifecycle import DAY, buy, fake_provider, get, pay, setup, shift      # noqa: F401
from tests.test_v5 import set_features
pytestmark = pytest.mark.usefixtures("dated")
P, L, MV = "plan_backstage", "/admin/money/plan-lengths", "/admin/money/plan-moves"

def cost(r):
    with SessionLocal() as db: return db.get(M.Order, r["orderId"]).amount
def ids(c, h): return {p["id"]: p for p in c.get("/money/plans", headers=h).json()}
def put(c, admin, *items): return c.put(L, headers=admin, json={"items": [dict(zip(("planId", "length", "price", "active"), i)) for i in items]})
def price(c, admin, pid, paise):
    ps = c.get("/admin/money/plans", headers=admin).json()
    for p in ps:
        if p["id"] == pid: p["prices"] = {**p["prices"], "IN": paise}
    plan_approved(c, c.put("/admin/money/plans", headers=admin, json=[{k: p[k] for k in ("id", "name", "perks", "period", "prices", "sort", "active", "features") if k in p} for p in ps]))

def test_off_is_as_before(client, admin, riya):
    from app.config_resolver import BASE
    setup(client, admin)
    assert all(BASE["features"][k] is False for k in PT.SWITCHES) and put(client, admin, (P, "quarter", 27900, True)).status_code == 404 and not any("of" in p or "--" in i for i, p in ids(client, riya).items())
    assert client.get(L, headers=riya).status_code == 403 and client.get(MV, headers=riya).status_code == 403

def test_lengths_many_at_once(client, admin, riya):
    setup(client, admin); set_features(client, admin, planLengths=True)
    assert put(client, admin, (P, "quarter", None, True)).status_code == 422 and put(client, admin, (P, "year", 5, False), ).status_code == 422 and put(client, admin, ("plan_none", "year", 500, False)).status_code == 404
    assert put(client, admin, (P, "year", 500, False), (P, "year", 600, False)).status_code == 400
    plan_approved(client, put(client, admin, (P, "quarter", 26900, True), (P, "year", None, False))); have = ids(client, riya); q = have[P + "--quarter"]
    assert P + "--year" not in have and q["of"] == P and q["period"] == "quarter" and q["name"] == have[P]["name"] and 0 < q["less"] < 20 and have[P]["less"] == 0
    r = client.post("/money/subscribe", headers=riya, json={"planId": P + "--quarter"}).json(); assert cost(r) == 26900
    pay(r["orderId"]); s = client.get("/me/subscription", headers=riya).json()["subscription"]; assert s["planId"] == P + "--quarter" and 90 * DAY < s["renewsAt"] - M.now_ms() <= 91 * DAY
    db = SessionLocal(); from app.routes_subs import plan_features; assert plan_features(db, P + "--quarter") == plan_features(db, P); db.close()
    set_features(client, admin, planLengths=False); assert P + "--quarter" not in ids(client, riya)      # off again: not sold, whoever has it keeps it
    assert client.get("/me/subscription", headers=riya).json()["subscription"]["planId"] == P + "--quarter"

def test_a_closed_plan_closes_its_lengths(client, admin, riya):
    setup(client, admin); set_features(client, admin, planLengths=True); plan_approved(client, put(client, admin, (P, "year", 99900, True))); assert P + "--year" in ids(client, riya)
    ps = client.get("/admin/money/plans", headers=admin).json()
    plan_approved(client, client.put("/admin/money/plans", headers=admin, json=[{**{k: p[k] for k in ("id", "name", "perks", "period", "prices", "sort", "features") if k in p}, "active": p["active"] and p["id"] != P} for p in ps]))
    assert not [i for i in ids(client, riya) if i.startswith(P)] and client.post("/money/subscribe", headers=riya, json={"planId": P + "--year"}).status_code == 404

def test_no_trial_or_details_on_a_length(client, admin, riya):
    setup(client, admin); set_features(client, admin, planLengths=True); plan_approved(client, put(client, admin, (P, "year", 99900, True)))
    plan_approved(client, client.put(f"/admin/money/plans/{P}/meta", headers=admin, json={"trialDays": 7})); have = ids(client, riya)
    assert have[P]["trialDays"] == 7 and not have[P + "--year"]["trialDays"] and client.put(f"/admin/money/plans/{P}--year/meta", headers=admin, json={"trialDays": 7}).status_code >= 400
    assert client.post("/me/subscription/trial", headers=riya, json={"planId": P + "--year"}).status_code == 409

def test_agreed_price_stays_and_a_lower_one_counts(client, admin, riya):
    setup(client, admin); set_features(client, admin, planAgreed=True); sid = buy(); was = client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"]["amount"]
    price(client, admin, P, was + 5000); shift(sid, renews_at=M.now_ms() + 2 * DAY); assert client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"]["amount"] == was
    r = client.post("/me/subscription/renew", json={}, headers=riya).json(); assert cost(r) == was; pay(r["orderId"]); assert client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"]["amount"] == was      # kept after a renewal too
    price(client, admin, P, was - 1000); assert client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"]["amount"] == was - 1000
    price(client, admin, P, was + 5000); set_features(client, admin, planAgreed=False); assert client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"]["amount"] == was + 5000      # off: today's price, as before

def test_new_price_for_everybody_needs_two_people_a_day_and_a_notice(client, admin, riya):
    setup(client, admin); set_features(client, admin, planAgreed=True); sid = buy(); was = client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"]["amount"]; price(client, admin, P, was + 5000)
    day = lambda n: (dt.datetime.now(PT.IST).date() + dt.timedelta(days=n)).isoformat()      # noqa: E731
    assert client.put(f"{MV}/{P}", headers=admin, json={"day": day(10), "reason": "Costs rose"}).status_code == 422
    r = client.put(f"{MV}/{P}", headers=admin, json={"day": day(40), "reason": "Costs rose"}); assert r.status_code == 202; second(client, r)
    row = next(p for p in client.get(MV, headers=admin).json()["plans"] if p["id"] == P); assert row["from"] and row["people"] == 1 and row["lowest"] == was
    db = SessionLocal(); assert PT.tell(db) == 1 and PT.tell(db) == 0; n = db.query(M.Notice).filter_by(user_id="usr_riya", kind="subscription").order_by(M.Notice.at.desc()).first(); assert "changes" in n.title; db.close()
    amount = lambda: client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"]["amount"]      # noqa: E731
    shift(sid, renews_at=M.now_ms() + 20 * DAY); assert amount() == was
    shift(sid, renews_at=M.now_ms() + 60 * DAY); assert amount() == was + 5000
    assert client.delete(f"{MV}/{P}", headers=admin).status_code == 200 and amount() == was

def test_days_to_pay_late_for_a_plan(client, admin, riya):
    from app.routes_subs import SubLifecycle
    setup(client, admin); plan_approved(client, client.put(f"/admin/money/plans/{P}/meta", headers=admin, json={"graceDays": 12}))
    def left():
        sid = buy(); shift(sid, renews_at=M.now_ms() - 1000); client.get("/me/subscription", headers=riya); db = SessionLocal(); g = db.get(SubLifecycle, sid).grace_until; db.close(); shift(sid, status="expired"); return round((g - M.now_ms()) / DAY)
    usual = left(); assert usual != 12; set_features(client, admin, planGrace=True); assert left() == 12

def test_raji_and_my_day_for_three_months(client, admin, riya):
    from app import my_day, rji_plans
    db = SessionLocal(); assert PT.periods(db) == ("month", "year"); db.close()
    setup(client, admin); set_features(client, admin, rji=True, myDay=True)
    assert client.post("/rji/subscribe", headers=riya, json={"tier": "plus", "period": "quarter"}).status_code == 404
    set_features(client, admin, planLengths=True); r = client.post("/rji/subscribe", headers=riya, json={"tier": "plus", "period": "quarter"}); assert r.status_code == 409 and "no price" in r.json()["detail"]      # nothing is made up
    assert rji_plans.DEFAULT_PLANS["plus"]["quarter"] == 0 and my_day.DEFAULT["plan"]["quarter"] == 0

def test_a_plan_can_carry_a_raji_plan(client, admin, riya):
    setup(client, admin); ps = client.get("/admin/money/plans", headers=admin).json(); keep = ("id", "name", "perks", "period", "prices", "sort", "active", "features")
    r = client.put("/admin/money/plans", headers=admin, json=[{**{k: p[k] for k in keep if k in p}, **({"features": ["rji:plus"]} if p["id"] == P else {})} for p in ps]); plan_approved(client, r)
    assert "rji:plus" in next(p for p in client.get("/admin/money/plans", headers=admin).json() if p["id"] == P)["features"]
    assert client.put("/admin/money/plans", headers=admin, json=[{**{k: p[k] for k in keep if k in p}, "features": ["rji:everything"]} for p in ps]).status_code >= 400
