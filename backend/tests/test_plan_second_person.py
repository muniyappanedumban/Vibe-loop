"""Changing what a plan costs needs a second person, except for the owner (owner, 26 Dec 2026), who still needs one while maker-checker is on; what people already pay doesn't change."""
import threading
import pytest
from app import models as M, makerchecker as MC
from app.db import SessionLocal
from tests.conftest import login, plan_approved
from tests.test_admin_roles import as_role

URL, P = "/admin/money/plans", "plan_backstage"
KEYS = ("id", "name", "perks", "period", "prices", "active", "sort", "trialDays", "features")
def plans(c, h): return [{k: p[k] for k in KEYS} for p in c.get(URL, headers=h).json()]
def put(c, h, **ch): return c.put(URL, headers=h, json=[{**p, **ch} if p["id"] == P else p for p in plans(c, h)])
def live(c, h): return next(p for p in plans(c, h) if p["id"] == P)
def decide(c, r, h, what="approve", **b): return c.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/{what}", headers=h, json=b)
def order(**kw):
    with SessionLocal() as db:
        o = M.Order(**{"user_id": "usr_riya", "kind": "subscription", "ref_id": P, "amount": 9900, "currency": "INR", "fee": 0, "provider": "razorpay", "status": "paid", "paid_at": M.now_ms(), **kw}); db.add(o); db.commit(); return o.id

@pytest.fixture(autouse=True)
def two_people(client, admin, request):
    """The owner asks for two people here; without it the owner saves plans at once (last test)."""
    if "alone" not in request.node.name: assert client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin).status_code == 200

CHANGES = [{"prices": {"IN": 1}}, {"prices": {}}, {"period": "year"}, {"active": True}, {"trialDays": 7}]

@pytest.mark.parametrize("ch", CHANGES)
def test_with_two_people_asked_for_the_owner_changes_nothing(client, admin, ch):
    before = plans(client, admin); r = put(client, admin, **ch)
    assert r.status_code == 202 and plans(client, admin) == before
    assert decide(client, r, admin).status_code == 403
    assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=admin).status_code == 403
    assert plans(client, admin) == before

@pytest.mark.parametrize("ch", CHANGES)
def test_the_second_person_makes_exactly_that_change(client, admin, ch):
    before = plans(client, admin); plan_approved(client, put(client, admin, **ch))
    assert plans(client, admin) == [{**p, **ch} if p["id"] == P else p for p in before]

def test_a_new_plan_waits(client, admin):
    n = len(plans(client, admin)); new = {"name": "New", "prices": {"IN": 500}}
    r = client.put(URL, headers=admin, json=[*plans(client, admin), new]); assert r.status_code == 202 and len(plans(client, admin)) == n
    plan_approved(client, r); assert [p["prices"] for p in plans(client, admin) if p["name"] == "New"] == [{"IN": 500}]

@pytest.mark.parametrize("ch", [{"name": "Other"}, {"perks": ["x"]}, {"sort": 9}, {"features": ["hd_download"]}])
def test_what_changes_no_price_needs_nobody(client, admin, ch):
    assert put(client, admin, **ch).status_code == 200; assert {k: live(client, admin)[k] for k in ch} == ch

def test_taking_a_plan_off_sale_is_instant_but_back_on_is_not(client, admin):
    plan_approved(client, put(client, admin, active=True))
    assert put(client, admin, active=False).status_code == 200 and not live(client, admin)["active"]
    assert put(client, admin, active=True).status_code == 202 and not live(client, admin)["active"]

@pytest.mark.parametrize("between", ["price", "name", "currency", "meta"])
def test_a_stale_request_fails(client, admin, between):
    r = put(client, admin, prices={"IN": 100})
    with SessionLocal() as db:
        if between == "price": db.get(M.Plan, P).prices = {"IN": 12345}
        elif between == "name": db.get(M.Plan, P).name = "Renamed"
        elif between == "meta": db.merge(M.KV(ns="plans", key=f"meta:{P}", value={"module": "both", "type": "individual", "seats": 0, "trialDays": 3}))
        else: db.merge(M.KV(ns="money", key="countries", value={"IN": {"currency": "USD", "symbol": "$"}}))
        db.commit()
    before = plans(client, admin); x = decide(client, r, as_role(client, "finance_approver")).json()
    assert x["status"] == "failed" and x["result"]["status"] == 409 and plans(client, admin) == before

def test_reject_and_expired_change_nothing(client, admin):
    before = plans(client, admin); h = as_role(client, "finance_approver")
    assert decide(client, put(client, admin, prices={"IN": 1}), h, "reject", note="not now").json()["status"] == "rejected"
    r = put(client, admin, prices={"IN": 1})
    with SessionLocal() as db: db.get(MC.ApprovalRequest, r.json()["request"]["id"]).at = 1; db.commit()
    assert decide(client, r, h).status_code == 409 and plans(client, admin) == before

@pytest.mark.parametrize("role", ["pricing_editor", "support_agent", "creator"])
def test_only_price_approvers_approve(client, admin, role):
    before = plans(client, admin); r = put(client, admin, prices={"IN": 1})
    assert decide(client, r, as_role(client, role)).status_code == 403 and plans(client, admin) == before

def test_members_and_signed_out_cannot_ask(client, riya):
    assert client.put(URL, json=[]).status_code == 401 and client.put(URL, json=[], headers=riya).status_code == 403

def test_the_trial_route_is_not_a_way_round(client, admin):
    u = f"{URL}/{P}/meta"; r = client.put(u, headers=admin, json={"trialDays": 30})
    assert r.status_code == 202 and client.get(u, headers=admin).json()["trialDays"] == 0
    assert client.put(u, headers=admin, json={"trialDays": 0, "seats": 3}).status_code == 200
    x = decide(client, r, as_role(client, "finance_approver")).json(); assert x["status"] == "failed" and client.get(u, headers=admin).json()["seats"] == 3
    plan_approved(client, client.put(u, headers=admin, json={"trialDays": 30, "seats": 3})); assert client.get(u, headers=admin).json()["trialDays"] == 30

def test_the_same_plan_twice_is_refused(client, admin):
    a = plans(client, admin); assert client.put(URL, headers=admin, json=[*a, {**a[0], "prices": {"IN": 1}}]).status_code == 400

@pytest.mark.parametrize("status", ["created", "paid"])
def test_what_people_already_pay_stays(client, admin, status):
    oid = order(status=status, paid_at=M.now_ms() if status == "paid" else None)
    plan_approved(client, put(client, admin, prices={"IN": 77700}))
    with SessionLocal() as db: o = db.get(M.Order, oid); assert (o.amount, o.status) == (9900, status)
    assert put(client, admin, period="week").status_code == 409 and live(client, admin)["period"] == "month"   # an ordered plan keeps its length

def test_an_order_after_the_request_keeps_its_length(client, admin):
    r = put(client, admin, period="week"); order(status="created", paid_at=None)
    x = decide(client, r, as_role(client, "finance_approver")).json()
    assert x["status"] == "failed" and x["result"]["status"] == 409 and live(client, admin)["period"] == "month"

def test_two_approvals_apply_one(client, admin):
    """Both asked against the same plans: the second is stale."""
    a, b = put(client, admin, prices={"IN": 100}), put(client, admin, prices={"IN": 200}); h = as_role(client, "finance_approver"); out = []
    ts = [threading.Thread(target=lambda r=r: out.append(decide(client, r, h).json()["status"])) for r in (a, b)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sorted(out) == ["executed", "failed"] and live(client, admin)["prices"]["IN"] in (100, 200)

def test_it_is_in_the_audit_with_both_names(client, admin):
    r = put(client, admin, prices={"IN": 100}); plan_approved(client, r); i = r.json()["request"]["id"]
    with SessionLocal() as db: rows = {x.action: (x.actor, x.detail) for x in db.query(M.Audit) if i in (x.detail or "")}
    assert {"approval.request", "approval.executed"} <= set(rows) and rows["approval.request"][0] != rows["approval.executed"][0] and P in rows["approval.request"][1]

@pytest.mark.parametrize("ch", CHANGES)
def test_the_owner_alone_saves_at_once_other_staff_wait(client, admin, ch):
    h = as_role(client, "finance_admin"); before = plans(client, admin); r = put(client, h, **ch)
    assert r.status_code == 202 and plans(client, admin) == before, r.text
    assert put(client, admin, **ch).status_code == 200 and {k: live(client, admin)[k] for k in ch} == ch
