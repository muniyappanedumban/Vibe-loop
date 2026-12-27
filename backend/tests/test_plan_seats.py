"""More people on a plan, at steps typed by staff (planSeatSteps, OFF)."""
import pytest
from app import models as M, plan_seats as PS
from app.db import SessionLocal
from tests.conftest import login, plan_approved
from tests.test_plan_terms import cost, price
from tests.test_subs_lifecycle import DAY, buy, fake_provider, get, pay, setup, shift      # noqa: F401
from tests.test_v5 import set_features
pytestmark = pytest.mark.usefixtures("dated")
P, D = "plan_backstage", "/admin/money/plan-seats"

def put(c, admin, steps, kind="graduated", pid=P): return c.put(D, headers=admin, json={"items": [{"planId": pid, "kind": kind, "steps": [{"to": t, "price": p} for t, p in steps]}]})
def ready(c, admin, steps=((5, 5000), (20, 4000)), kind="graduated"):
    setup(c, admin); set_features(c, admin, planSeatSteps=True); plan_approved(c, put(c, admin, steps, kind)); price(c, admin, P, 9900)
def begin(c, h, n):
    q = c.get(f"/money/plans/{P}/seats?extra={n}", headers=h).json(); r = c.post("/money/subscribe", headers=h, json={"planId": P, "seats": n, "amount": q["amount"]}); assert r.status_code == 200, r.text; pay(r.json()["orderId"])
    s = c.get("/me/subscription", headers=h).json()["subscription"]; return s["id"], q
def nxt(c, h, n): return c.put("/me/subscription/seats/next", headers=h, json={"extra": n})
def soon(sid): shift(sid, renews_at=M.now_ms() + DAY)
def renewal(c, h): return c.get("/me/subscription", headers=h).json()["subscription"]["renewal"]["amount"]
def renew(c, h): r = c.post("/me/subscription/renew", headers=h, json={"amount": renewal(c, h)}); assert r.status_code == 200, r.text; pay(r.json()["orderId"]); return cost(r.json())

def test_off_is_as_before(client, admin, riya):
    from app.config_resolver import BASE
    setup(client, admin)
    assert BASE["features"]["planSeatSteps"] is False and put(client, admin, [(5, 5000)]).status_code == 404 and not any("moreSeats" in p for p in client.get("/money/plans", headers=riya).json())
    assert client.get(f"/money/plans/{P}/seats?extra=2", headers=riya).status_code == 404 and client.post("/money/subscribe", headers=riya, json={"planId": P, "seats": 2, "amount": 1}).status_code == 409 and client.get(D, headers=riya).status_code == 403
    buy(); assert client.get("/me/subscription/seats", headers=riya).status_code == 409 and nxt(client, riya, 2).status_code == 404

def test_steps_are_checked_and_need_a_second_person(client, admin, riya):
    setup(client, admin); set_features(client, admin, planSeatSteps=True)
    for bad in ([(5, 5000), (5, 4000)], [(5, 50)], [(600, 5000)]): assert put(client, admin, bad).status_code == 422
    assert put(client, admin, [(5, 5000)], pid="plan_none").status_code == 404 and put(client, riya, [(5, 5000)]).status_code == 403
    r = put(client, admin, [(5, 5000), (20, 4000)], "volume"); assert r.status_code in (200, 202); plan_approved(client, r)
    p = next(p for p in client.get(D, headers=admin).json()["plans"] if p["id"] == P)
    assert [(s["from"], s["to"], s["price"], s["sum"], s["drops"]) for s in p["steps"]] == [(1, 5, 5000, 25000, False), (6, 20, 4000, 80000, True)]      # 6 people cost less than 5: staff see it
    m = next(x for x in client.get("/money/plans", headers=riya).json() if x["id"] == P)["moreSeats"]; assert m["most"] == 20 and m["kind"] == "volume" and m["steps"][1]["price"]["amount"] == 4000
    plan_approved(client, put(client, admin, [])); assert "moreSeats" not in next(x for x in client.get("/money/plans", headers=riya).json() if x["id"] == P)

def test_buying_giving_and_the_number_of_places(client, admin, riya):
    ready(client, admin); url = f"/money/plans/{P}/seats?extra="
    assert client.get(url + "7", headers=riya).json()["seats"]["amount"] == 5 * 5000 + 2 * 4000 and client.get(url + "21", headers=riya).status_code == 409
    base = client.get(url + "0", headers=riya).json()["amount"]; sub = lambda **k: client.post("/money/subscribe", headers=riya, json={"planId": P, "seats": 2, **k}).status_code      # noqa: E731
    assert sub() == 409 and sub(amount=base) == 409 and sub(amount=base + 10000, coupon="X1") == 409
    sid, q = begin(client, riya, 2); assert q["amount"] == base + 10000 and get(sid)[0] == "active"
    s = client.get("/me/subscription/seats", headers=riya).json(); assert s["seats"] == 2 and s["more"] == {"included": 0, "extra": 2, "next": None, "most": 20}
    a = login(client, "u4@demo.vibeloop.app"); give = lambda i: client.post("/me/subscription/seats", headers=riya, json={"userId": i}).status_code      # noqa: E731
    assert give("u4") == 200 and give("u5") == 200 and give("u6") == 409 and client.get("/me/entitlements", headers=a).json()["via"] == "seat"
    assert nxt(client, riya, 1).status_code == 409 and nxt(client, riya, 21).status_code == 409      # two people are on it

def test_the_number_changes_with_the_next_payment(client, admin, riya):
    ready(client, admin); sid, q = begin(client, riya, 1); base = q["plan"]["amount"]
    assert nxt(client, riya, 6).json()["more"]["next"] == 6 and client.get("/me/subscription/seats", headers=riya).json()["seats"] == 1; soon(sid)
    assert renew(client, riya) == base + 5 * 5000 + 4000 and client.get("/me/subscription/seats", headers=riya).json()["seats"] == 6
    assert nxt(client, riya, 0).status_code == 200; soon(sid); r = client.post("/me/subscription/renew", headers=riya, json={}).json(); assert cost(r) == base and nxt(client, riya, 3).status_code == 409      # the payment is open
    pay(r["orderId"]); assert client.get("/me/subscription/seats", headers=riya).json()["seats"] == 0

def test_who_has_bought_keeps_the_steps(client, admin, riya):
    ready(client, admin); sid, q = begin(client, riya, 4); soon(sid); assert renewal(client, riya) == q["amount"]
    plan_approved(client, put(client, admin, [(10, 9000)])); assert renewal(client, riya) == q["amount"]      # dearer: the old steps
    plan_approved(client, put(client, admin, [(10, 3000)])); assert renewal(client, riya) == q["amount"] - 4 * 2000      # cheaper: today's
    plan_approved(client, put(client, admin, [])); assert renewal(client, riya) == q["amount"]      # no longer sold: whoever has it keeps it
    set_features(client, admin, planSeatSteps=False); assert renew(client, riya) == q["amount"] and client.get("/me/subscription/seats", headers=riya).json()["seats"] == 4
    with SessionLocal() as db:
        s = db.get(M.Subscription, sid); PS.handed_over(db, sid); db.commit(); assert PS.of_sub(db, sid)["next"] == 0 and PS.room(db, s) == 4      # paid until the end, nothing after it

def test_fewer_places_take_the_last_people_off(client, admin, riya):
    ready(client, admin); sid, _ = begin(client, riya, 2)
    for i in ("u4", "u5"): client.post("/me/subscription/seats", headers=riya, json={"userId": i})
    with SessionLocal() as db:      # as after a change to a plan that sells no extra places
        o = M.Order(user_id="usr_riya", kind="subscription", ref_id=P, amount=9900, provider="razorpay", test_mode=True, note=f"renewal:{sid}"); db.add(o); db.commit(); pay(o.id); db.expire_all()
        from app.plan_extras import seats_of
        assert seats_of(db, sid) == [] and db.query(M.Notice).filter_by(user_id="u5", title="Your place in a plan has ended").count() == 1

def _rule(c, admin, code, body, want=202):
    r = c.post(f"/admin/prices/{code}/rules", headers=admin, json={"note": "seats by place", **body}); assert r.status_code == want, r.text
    if want == 202: plan_approved(c, r)

def test_a_place_has_its_own_steps(client, admin, riya):
    ready(client, admin); ask = lambda n: client.get(f"/money/plans/{P}/seats?extra={n}", headers=riya).json()["seats"]["amount"]; code = f"seats:{P}"      # noqa: E731
    try:
        assert ask(6) == 5 * 5000 + 4000 and code in {i["code"] for i in client.get("/admin/prices/by-place", headers=admin).json()["items"]}
        _rule(client, admin, "all:seats", {"pct": -20, "people": ["usr_riya"]}); assert ask(6) == 5 * 4000 + 3200
        steps = next(p for p in client.get("/money/plans", headers=riya).json() if p["id"] == P)["moreSeats"]["steps"]; assert [s["price"]["amount"] for s in steps] == [4000, 3200]
        _rule(client, admin, code, {"price": 3000}); assert ask(6) == 6 * 3000      # its own rule is nearer: one price for each person
        t = lambda *x: {"type": "graduated", "tiers": [{"from": a, "to": b, "unit": u} for a, b, u in x]}      # noqa: E731
        _rule(client, admin, code, {"price": 2000, "people": ["usr_riya"], "slab": t((1, 2, 2000), (3, None, 1000))}); assert ask(6) == 2 * 2000 + 4 * 1000
        assert client.get(f"/money/plans/{P}/seats?extra=21", headers=riya).status_code == 409      # an open end goes as far as the plan's own steps
        for bad in ({"price": 2000, "slab": t((1, 501, 2000))}, {"price": 2000, "slab": t((1, None, 50))}, {"price": 2000, "slab": {"type": "flat", "amount": 5000}}): _rule(client, admin, code, bad, 400)
        sid, q = begin(client, riya, 6); assert q["seats"]["amount"] == 8000
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "priceRules").delete(); db.commit()
    soon(sid); assert renewal(client, riya) == q["amount"]      # the rule is gone: whoever bought at it keeps it

def test_the_forecast_counts_the_places(client, admin, riya):
    from app import sales_split as SP
    ready(client, admin); sid, _ = begin(client, riya, 6)
    def money(test=True):
        with SessionLocal() as db: d = SP.outlook(db, 3, test); return sum(x["money"] for x in d["ahead"]), sum(p["money"] for x in d["ahead"] for p in x["plans"])
    a = money(); assert a[0] == a[1]
    assert nxt(client, riya, 0).status_code == 200; b = money(); assert a[0] - b[0] == 5 * 5000 + 4000 == a[1] - b[1]      # chosen for the next payment: none
    assert nxt(client, riya, 1).status_code == 200 and money()[0] - b[0] == 5000 and money(False)[0] <= b[0]

def test_the_page_of_the_ads_plan_offers_them_too(client, admin, riya, monkeypatch):
    from app import ads_plan as AP
    ready(client, admin)
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); p = db.get(M.Plan, P); monkeypatch.setattr(AP, "_plans", lambda d, x: [(9900, p, {"seats": 0})])
        assert AP.offers(db, u)[0]["moreSeats"]["most"] == 20
    set_features(client, admin, planSeatSteps=False)
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); assert "moreSeats" not in AP.offers(db, u)[0]
