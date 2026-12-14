"""LoopVib for Enterprise, before real money: a payment notice that comes twice credits once, also at the same moment; two staff approving one price apply it once, and nobody approves their own."""
import hashlib, hmac, json
import pytest
from sqlalchemy import func, select
from app import models as M, models_ads as A
from app.db import SessionLocal
from app.enterprise_models import EntPrice
from app.makerchecker import ApprovalRequest
from app.routes_advertisers import wallet
from tests.conftest import login
from tests.test_enterprise import brand, on as _on      # noqa: F401
from tests.test_enterprise_budgets import co      # noqa: F401
from tests.test_enterprise_money import biz      # noqa: F401
from tests.test_ledger_hold_races import together
pytestmark = pytest.mark.usefixtures("dated"); on = _on


def notice(oid, n=1, key=b"whsec_ent"):
    """A signed "paid" event; n makes another event about the same payment."""
    body = json.dumps({"event": "payment_link.paid", "created_at": M.now_ms() // 1000, "n": n, "payload": {"payment_link": {"entity": {"reference_id": oid}}}}).encode()
    return {"content": body, "headers": {"X-Razorpay-Signature": hmac.new(key, body, hashlib.sha256).hexdigest()}}

def credits(oid):
    with SessionLocal() as db: return db.execute(select(func.count(), func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(A.AdWalletEntry.order_id == oid)).one()

@pytest.fixture
def opened(client, admin, riya, biz, monkeypatch):      # noqa: F811
    """A company payment of ₹1,000.01 for two brands, its page open at the test gateway."""
    from app import sandbox
    from app.providers import razorpay
    monkeypatch.setattr(sandbox, "enabled", lambda: True); monkeypatch.setattr(razorpay, "link_paid", lambda cfg, ref: 100_001)      # the gateway is asked; never over the network
    x, y = brand(biz, "Aa Foods"), brand(biz, "Bb Foods"); p = client.post("/ent/payments", json={"split": {x: 60_000, y: 40_001}, "idem": "pay-twice-1"}, headers=riya).json()
    o = client.post(f"/ent/payments/{p['id']}/pay", headers=riya); assert o.status_code == 200, o.text
    r = client.put("/admin/integrations", json={"razorpay": {"keyId": "k", "keySecret": "s", "webhookSecret": "whsec_ent"}}, headers=admin); assert r.status_code == 200, r.text
    with SessionLocal() as db: k = db.get(M.Order, o.json()["orderId"]); k.provider, k.provider_ref = "razorpay", "plink_ent"; before = wallet(db, biz); db.commit()
    return biz, p["id"], o.json()["orderId"], before

def test_the_same_notice_again_credits_nothing(client, riya, opened):
    cid, pid, oid, before = opened; send = lambda e: client.post("/webhooks/razorpay", **e); e = notice(oid)      # noqa: E731
    assert send(notice(oid, key=b"wrong")).status_code == 401 and credits(oid) == (0, 0)
    assert send(e).json()["status"] == "paid" and send(e).json()["duplicate"] is True and send(notice(oid, 2)).status_code == 200      # the same one, then another about the same payment
    assert credits(oid) == (1, 100_001)
    with SessionLocal() as db: assert wallet(db, cid) == before + 100_001
    assert next(i for i in client.get("/ent/payments", headers=riya).json()["items"] if i["id"] == pid)["status"] == "paid" and client.post(f"/ent/payments/{pid}/pay", headers=riya).status_code == 409

@pytest.mark.parametrize("same", [True, False])
def test_notices_at_the_same_moment_credit_once(client, opened, same):
    cid, _, oid, before = opened; es = [notice(oid, 1 if same else n) for n in range(6)]
    got = together(*[lambda e=e: client.post("/webhooks/razorpay", **e) for e in (es[:1] * 6 if same else es)])
    assert [g.status_code for g in got] == [200] * 6 and credits(oid) == (1, 100_001)
    with SessionLocal() as db: assert wallet(db, cid) == before + 100_001 and db.get(M.Order, oid).status == "paid"

def staff(client, *ids):
    with SessionLocal() as db:
        us = [db.get(M.User, i) for i in ids]
        for u in us: u.role = "finance_admin"
        mails = [u.email for u in us]; db.commit()
    return [login(client, m) for m in mails]

def test_two_staff_approving_one_price_apply_it_once(client, admin, biz):      # noqa: F811
    one, two = staff(client, "u5", "u3"); b = {"companyId": biz, "charge": "view", "model": {"type": "per_unit", "unit": 9000}, "on": True, "reason": "contract"}
    r = client.post("/admin/ent/prices", json=b, headers=admin); assert r.status_code == 202, r.text
    yes = lambda h, i: client.post(f"/admin/approvals/requests/{i}/approve", json={"note": "checked"}, headers=h); rid = r.json()["request"]["id"]      # noqa: E731
    assert yes(admin, rid).status_code == 403
    got = together(lambda: yes(one, rid), lambda: yes(two, rid), lambda: yes(admin, rid)); assert sorted(g.status_code for g in got[:2]) == [200, 409] and got[2].status_code in (403, 409), [g.text for g in got]
    with SessionLocal() as db:
        ps = list(db.scalars(select(EntPrice).where(EntPrice.company_id == biz))); assert len(ps) == 1 and ps[0].model["unit"] == 9000 and ps[0].by != ps[0].approved_by and ps[0].approved_by
        assert db.get(ApprovalRequest, rid).status == "executed"; pid = ps[0].id
    # a staff member who asks for a change can't approve it either; a colleague can, once
    r = client.put(f"/admin/ent/prices/{pid}", json={**b, "model": {"type": "per_unit", "unit": 5000}}, headers=one); assert r.status_code == 202, r.text
    rid = r.json()["request"]["id"]; assert yes(one, rid).status_code == 403
    with SessionLocal() as db: assert db.get(EntPrice, pid).model["unit"] == 9000
    assert yes(two, rid).json()["status"] == "executed" and yes(admin, rid).status_code == 409
    with SessionLocal() as db: assert db.get(EntPrice, pid).model["unit"] == 5000
