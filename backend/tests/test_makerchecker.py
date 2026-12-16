from app.db import SessionLocal
from app import models as M
from app import ledger as L
from app.routes_money import mark_paid
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


def finance_staff(client):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "finance_admin"; db.commit(); email = u.email; db.close()
    return login(client, email)

def on(client, admin, **x):
    verified_kyc()
    client.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True}, headers=admin)
    r = client.put("/admin/approvals/settings", json={"enabled": True, **x}, headers=admin); assert r.status_code == 200, r.text

def paid(amount=10000):
    db = SessionLocal(); o = M.Order(id=M.nid("ord"), user_id="u4", kind="tip", ref_id="x", creator_id="usr_riya", amount=amount, provider="razorpay", test_mode=False)
    db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); db.commit(); oid = o.id; db.close(); return oid


def test_off_by_default_executes_directly(client, admin):
    assert client.get("/admin/approvals/settings", headers=admin).json()["enabled"] is False
    r = client.post("/admin/ledger/adjustments", json={"creatorId": "u4", "amount": 500, "reason": "goodwill", "idempotencyKey": "mc-off-0001"}, headers=admin)
    assert r.status_code == 200 and r.json()["net"] == 500


def test_adjustment_needs_a_second_person(client, admin):
    on(client, admin)
    fin = finance_staff(client)
    r = client.post("/admin/ledger/adjustments", json={"creatorId": "u4", "amount": 500, "reason": "goodwill", "idempotencyKey": "mc-adj-0001"}, headers=admin)
    assert r.status_code == 202 and r.json()["approvalRequired"]
    rid = r.json()["request"]["id"]
    db = SessionLocal(); assert db.query(L.LedgerEntry).filter_by(kind="adjustment").count() == 0; db.close()  # nothing moved yet
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=admin).status_code == 403  # own request, even as owner
    lst = client.get("/admin/approvals/requests", headers=fin).json()
    assert lst[0]["id"] == rid and lst[0]["mine"] is False and lst[0]["requestedBy"] == "@vibeloop.staff"
    done = client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "checked"}, headers=fin).json()
    assert done["status"] == "executed" and done["result"]["net"] == 500 and done["decidedBy"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=fin).status_code == 409
    assert client.get("/admin/ledger/creators/u4", headers=admin).json()["available"] == 500


def test_refund_threshold_and_reject(client, admin):
    on(client, admin, refundAbove=5000)
    fin = finance_staff(client)
    oid = paid(10000)
    small = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 1000}, headers=admin)
    assert small.status_code == 200  # under threshold → immediate
    big = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 6000}, headers=admin).json()
    rid = big["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/reject", json={"note": ""}, headers=fin).status_code == 400
    rej = client.post(f"/admin/approvals/requests/{rid}/reject", json={"note": "customer already got a coupon"}, headers=fin).json()
    assert rej["status"] == "rejected"
    assert len(client.get(f"/admin/money/refunds?orderId={oid}", headers=admin).json()) == 1


def test_commission_rules_and_failed_execution(client, admin):
    on(client, admin)
    fin = finance_staff(client)
    r = client.post("/admin/commission/rules", json={"scope": "global", "creatorSharePct": 75}, headers=fin).json()
    assert r["approvalRequired"]
    ok = client.post(f"/admin/approvals/requests/{r['request']['id']}/approve", headers=admin).json()
    assert ok["status"] == "executed" and ok["result"]["creatorSharePct"] == 75
    # a request that fails when executed is recorded as failed, not half-applied
    bad = client.post("/admin/ledger/adjustments", json={"creatorId": "nobody", "amount": 5, "reason": "x-test", "idempotencyKey": "mc-bad-0001"}, headers=fin).json()
    f = client.post(f"/admin/approvals/requests/{bad['request']['id']}/approve", headers=admin).json()
    assert f["status"] == "failed" and f["result"]["status"] == 404


def test_loosening_needs_approval_and_payout_paid(client, admin, riya):
    on(client, admin, payoutAbove=1000)
    fin = finance_staff(client)
    off = client.put("/admin/approvals/settings", json={"enabled": False}, headers=admin)
    assert off.status_code == 202  # switching it off is itself four-eyes
    assert client.get("/admin/approvals/settings", headers=admin).json()["enabled"] is True
    assert client.put("/admin/approvals/settings", json={"refundAbove": 10}, headers=admin).status_code == 200  # tightening is immediate
    # payout paid above threshold
    client.put("/admin/money/settings", json={"holdDays": 0, "minPayout": 1000}, headers=admin)
    db = SessionLocal(); from app import ledger; ledger.adjust(db, "usr_riya", 100000, "seed for test", "mc-seed-0001", "t"); db.commit(); db.close()
    t = client.post("/approvals", headers=riya, json={"action": "payout", "payload": "100"}).json()["token"]
    p = client.post("/payouts", headers=riya, json={"amount": 100, "approvalToken": t}).json()
    at = client.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{p['id']}:approved"}).json()["token"]
    client.post(f"/admin/payouts/{p['id']}/decide", headers=admin, json={"decision": "approved", "approvalToken": at})
    req = client.post(f"/admin/payouts/{p['id']}/paid", json={"reference": "UTR77"}, headers=admin).json()
    assert req["approvalRequired"]
    res = client.post(f"/admin/approvals/requests/{req['request']['id']}/approve", headers=fin).json()
    assert res["status"] == "executed" and res["result"]["status"] == "paid"
    assert client.get("/admin/approvals/requests?status=pending", headers=fin).json()[0]["target"] == "makerchecker.settings"


def verified_kyc(uid="usr_riya"):
    """Payout requests need verified KYC (money/kyc.required)."""
    from app.payouts import CreatorKyc
    from app import crypto_store as C
    db = SessionLocal(); db.merge(CreatorKyc(creator_id=uid, legal_name="Test Creator", pan_enc=C.encrypt("ABCDE1234F"), vpa_enc=C.encrypt("test@upi"), status="verified")); db.commit(); db.close()


def test_requester_can_cancel_only_own_pending_request(client, admin):
    """Cancel: only the person who asked, only while pending; nothing moves; a cancelled request can't be approved."""
    on(client, admin)
    fin = finance_staff(client)
    rid = client.post("/admin/ledger/adjustments", json={"creatorId": "u4", "amount": 700, "reason": "goodwill", "idempotencyKey": "mc-cancel-01"}, headers=admin).json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/cancel", headers=fin).status_code == 404          # not the requester
    c = client.post(f"/admin/approvals/requests/{rid}/cancel", headers=admin).json()
    assert c["status"] == "rejected"
    assert client.post(f"/admin/approvals/requests/{rid}/cancel", headers=admin).status_code == 409        # already done
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=fin).status_code == 409
    db = SessionLocal(); assert db.query(L.LedgerEntry).filter_by(kind="adjustment").count() == 0; db.close()


def test_what_reaches_many_people_waits_only_when_asked_for(client, admin):
    """One person could send a notice to everybody. publicPosts (OFF) asks for a second one; a safety notice never waits."""
    on(client, admin); a = {"title": "Hello", "body": "All of you", "audience": "staff"}
    assert client.post("/admin/announcements", json=a, headers=admin).status_code == 200
    assert client.put("/admin/approvals/settings", json={"publicPosts": True}, headers=admin).status_code == 200
    n = len(client.get("/admin/announcements", headers=admin).json())
    r = client.post("/admin/announcements", json=a, headers=admin); assert r.status_code == 202
    assert client.post("/admin/announcements/gated", json={"title": "Danger", "body": "x", "priority": "security"}, headers=admin).status_code == 200
    db = SessionLocal(); db.get(M.User, "u6").role = "super_admin"; db.commit(); email = db.get(M.User, "u6").email; db.close()
    url = f"/admin/approvals/requests/{r.json()['request']['id']}/approve"; C = "/admin/approvals/content"
    assert client.get(C, headers=finance_staff(client)).json() == [] and [x["mine"] for x in client.get(C, headers=admin).json()] == [True] and [x["mine"] for x in client.get(C, headers=login(client, email)).json()] == [False]
    assert client.post(url, json={}, headers=finance_staff(client)).status_code == 403          # money staff don't decide about content
    assert client.post(url, json={}, headers=admin).status_code == 403                             # nobody approves their own
    assert client.post(url, json={}, headers=login(client, email)).json()["status"] == "executed"
    got = client.get("/admin/announcements", headers=admin).json(); assert len(got) == n + 2 and len({x["by"] for x in got if x["title"] == "Hello"}) == 1      # in the name of who asked


def test_weaker_checks_and_free_plan_days_wait(client, admin):
    on(client, admin); now = M.now_ms()
    with SessionLocal() as db: db.add(M.Subscription(id="sub_mc", user_id="u1", plan_id="pro", renews_at=now + 1000_000, order_id="ord_mc")); db.commit()
    put = lambda u, b: client.put(u, json=b, headers=admin).status_code       # noqa: E731
    assert put("/admin/kyc/settings", {"required": False}) == put("/admin/earn/settings", {"requireApproval": False}) == put("/admin/risk/settings", {"repeatRefunds30d": 9}) == 202
    assert put("/admin/kyc/settings", {"required": True}) == put("/admin/risk/settings", {"repeatRefunds30d": 2}) == put("/admin/earn/settings", {"gifts": False}) == 200      # stricter: at once
    r = client.post("/admin/subscriptions/sub_mc/action", json={"action": "extend", "days": 365, "reason": "a favour"}, headers=admin); assert r.status_code == 202
    with SessionLocal() as db: assert db.get(M.Subscription, "sub_mc").renews_at == now + 1000_000
    q = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", json={}, headers=finance_staff(client)).json(); assert q["status"] == "executed", q
    with SessionLocal() as db: assert db.get(M.Subscription, "sub_mc").renews_at > now + 364 * 86_400_000


def test_a_dispute_the_bank_decided_meanwhile_is_not_closed_by_an_old_request(client, admin):
    from app import disputes as D
    from sqlalchemy.orm.attributes import flag_modified
    on(client, admin); o = paid()
    with SessionLocal() as db: i = D.open_dispute(db, "razorpay", "mc_d1", o, 100, "", "t")["id"]; db.commit()
    r = client.post(f"/admin/money/disputes/{i}/resolve", json={"outcome": "lost", "note": "bank letter"}, headers=admin); assert r.status_code == 202
    with SessionLocal() as db: k = D._get(db, i); k.value = {**k.value, "outcome": "won"}; flag_modified(k, "value"); db.commit()
    q = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", json={}, headers=finance_staff(client)).json(); assert q["status"] == "failed"
    with SessionLocal() as db: assert D._get(db, i).value["status"] == "open"


def test_split_adjustments_count_together(client, admin):
    """LEDGER-10: small corrections to one creator within a day reach the limit together; the same request sent again counts once."""
    on(client, admin, adjustmentAbove=1000)
    def send(cid, amount, key):
        return client.post("/admin/ledger/adjustments", json={"creatorId": cid, "amount": amount, "reason": "goodwill", "idempotencyKey": key}, headers=admin)
    assert send("u4", 600, "mc-split-01").status_code == 200
    assert send("u4", 600, "mc-split-01").json()["duplicate"] is True      # the same one again: not counted twice
    r = send("u4", -500, "mc-split-02"); assert r.status_code == 202 and abs(r.json()["request"]["amount"]) == 500     # 600 + 500 is over 1000
    assert send("u4", 400, "mc-split-03").status_code == 200               # exactly 1000: still allowed
    assert send("u5", 600, "mc-split-04").status_code == 200               # somebody else has their own day
    def credit(amount, key): return client.post("/admin/service-credits/u4/adjust", json={"amount": amount, "reason": "goodwill", "key": key}, headers=admin)
    assert credit(700, "mc-cred-0001").status_code == 200 and credit(400, "mc-cred-0002").status_code == 202
