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
