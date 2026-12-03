import hashlib, hmac, json
from app.db import SessionLocal
from app import models as M
from app import ledger as L
from app.routes_money import mark_paid
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date

DAY = 86_400_000


def money_on(c, admin, **extra):
    r = c.put("/admin/money/settings", json={"money": True, "tips": True, "store": True, "subscriptions": True, "platformFees": True, "feePercent": 8.0, **extra}, headers=admin)
    assert r.status_code == 200, r.text

def _order(kind="tip", amount=10000, creator="u4", test_mode=False):
    db = SessionLocal(); o = M.Order(id=M.nid("ord"), user_id="usr_riya", kind=kind, ref_id="x", creator_id=creator, amount=amount, provider="razorpay", test_mode=test_mode)
    db.add(o); db.commit(); oid = o.id; db.close(); return oid

def _pay(oid):
    db = SessionLocal(); o = mark_paid(db, oid, "razorpay"); db.commit(); r = (o.status, o.fee); db.close(); return r

def _entries(oid):
    db = SessionLocal(); rows = [(e.account, e.kind, e.gross, e.commission, e.net, e.status) for e in db.query(L.LedgerEntry).filter_by(order_id=oid).order_by(L.LedgerEntry.at, L.LedgerEntry.account)]; db.close(); return rows


def test_fallback_to_fee_percent_keeps_old_behaviour(client, admin):
    money_on(client, admin)
    oid = _order(amount=49900)
    assert _pay(oid) == ("paid", round(49900 * 0.08))
    ents = {e[0]: e for e in _entries(oid)}
    assert ents["creator"][4] == 49900 - 3992 and ents["platform"][4] == 3992 and ents["creator"][5] == "pending"
    assert _pay(oid)[0] == "paid" and len(_entries(oid)) == 2  # idempotent


def test_rules_precedence_and_versioning(client, admin, riya):
    money_on(client, admin)
    assert client.post("/admin/commission/rules", json={"scope": "global", "creatorSharePct": 70}, headers=riya).status_code == 403
    client.post("/admin/commission/rules", json={"scope": "global", "creatorSharePct": 70}, headers=admin)
    made = client.post("/admin/commission/defaults", headers=admin).json()
    assert {r["product"]: r["creatorSharePct"] for r in made} == {"tip": 90, "membership": 85, "gift": 80, "digital": 90}
    assert client.post("/admin/commission/defaults", headers=admin).json() == []  # not duplicated
    p = lambda **q: client.get("/admin/commission/preview", params={"amount": 10000, **q}, headers=admin).json()  # noqa: E731
    assert p(product="tip")["commission"] == 1000 and p(product="subscription")["commission"] == 3000  # product rule, then global
    c = client.post("/admin/commission/rules", json={"scope": "creator", "subjectId": "u4", "product": "tip", "creatorSharePct": 95}, headers=admin).json()
    assert p(product="tip", creatorId="u4")["commission"] == 500 and p(product="tip", creatorId="u5")["commission"] == 1000
    # changing a rate versions it: old rule ends, new one supersedes it
    c2 = client.post("/admin/commission/rules", json={"scope": "creator", "subjectId": "u4", "product": "tip", "creatorSharePct": 92}, headers=admin).json()
    assert c2["supersedes"] == c["id"] and p(product="tip", creatorId="u4")["commission"] == 800
    hist = client.get("/admin/commission/rules?subjectId=u4", headers=admin).json()
    assert len(hist) == 2 and sum(r["active"] for r in hist) == 1
    # campaign rule beats everything; temporary rate expires
    client.post("/admin/commission/rules", json={"scope": "campaign", "subjectId": "cmp1", "product": "any", "creatorSharePct": 100}, headers=admin)
    assert p(product="tip", creatorId="u4", campaignId="cmp1")["commission"] == 0
    assert client.post("/admin/commission/rules", json={"scope": "creator", "creatorSharePct": 50}, headers=admin).status_code == 400
    assert client.post("/admin/commission/rules", json={"scope": "global", "creatorSharePct": 50, "effectiveFrom": 1000}, headers=admin).status_code == 400
    assert client.post(f"/admin/commission/rules/{c2['id']}/end", headers=admin).json()["active"] is False
    assert p(product="tip", creatorId="u4")["commission"] == 1000


def test_paid_order_uses_rule_and_refund_reverses(client, admin):
    money_on(client, admin)
    client.post("/admin/commission/defaults", headers=admin)
    oid = _order(amount=10000)
    assert _pay(oid) == ("paid", 1000)
    r = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 4000}, headers=admin).json()
    client.put(f"/admin/money/refunds/{r['id']}", json={"status": "processed", "providerRef": "rf1"}, headers=admin)
    ents = _entries(oid)
    refunds = [e for e in ents if e[1] == "refund"]
    assert sorted((e[0], e[4]) for e in refunds) == [("creator", -3600), ("platform", -400)]
    bal = client.get("/admin/ledger/creators/u4", headers=admin).json()
    assert bal["pending"] == 9000 and bal["available"] == -3600 and bal["commission"] == 1000 - 400


def test_hold_window_release_and_payout_hold(client, admin):
    money_on(client, admin, holdDays=0)
    oid = _order(amount=10000)
    _pay(oid)
    u4 = login(client, "u4@demo.vibeloop.app")
    me = client.get("/me/earnings", headers=u4).json()
    assert me["available"] == 9200 and me["pending"] == 0 and me["holdDays"] == 0
    assert client.post("/admin/ledger/holds", json={"creatorId": "u4", "hold": True}, headers=admin).status_code == 400  # reason needed
    h = client.post("/admin/ledger/holds", json={"creatorId": "u4", "hold": True, "reason": "fraud review"}, headers=admin).json()
    assert h["held"] == 9200 and h["available"] == 0 and h["onHold"]
    assert client.get("/me/earnings", headers=u4).json()["canRequestPayout"] is False
    oid2 = _order(amount=1000); _pay(oid2)
    assert client.get("/admin/ledger/creators/u4", headers=admin).json()["held"] == 9200 + 920
    u = client.post("/admin/ledger/holds", json={"creatorId": "u4", "hold": False}, headers=admin).json()
    assert u["available"] == 10120 and u["held"] == 0


def test_adjustment_idempotent_and_my_ledger(client, admin, riya):
    money_on(client, admin)
    body = {"creatorId": "u4", "amount": 500, "reason": "goodwill credit", "idempotencyKey": "adj-0001-u4"}
    e1 = client.post("/admin/ledger/adjustments", json=body, headers=admin).json()
    e2 = client.post("/admin/ledger/adjustments", json=body, headers=admin).json()
    assert e1["id"] == e2["id"] and e2["duplicate"] is True
    assert client.post("/admin/ledger/adjustments", json=body, headers=riya).status_code == 403
    u4 = login(client, "u4@demo.vibeloop.app")
    mine = client.get("/me/earnings/ledger", headers=u4).json()["items"]
    assert mine[0]["kind"] == "adjustment" and mine[0]["net"] == 500 and "account" not in mine[0]
    assert client.get("/me/earnings/ledger", headers=riya).json()["items"] == []


def test_platform_sales_and_summary(client, admin):
    money_on(client, admin, holdDays=0)
    sub = _order(kind="subscription", creator=None, amount=9900); _pay(sub)
    tip = _order(amount=10000); _pay(tip)
    test = _order(amount=5000, test_mode=True); _pay(test)
    s = client.get("/admin/ledger/summary", headers=admin).json()
    assert s["platformRevenue"]["subscription"] == 9900 and s["platformRevenue"]["tip"] == 800
    assert s["creatorLiabilities"]["available"] == 9200  # the test-mode order is excluded
    page = client.get("/admin/ledger?account=platform&limit=1", headers=admin).json()
    assert len(page["items"]) == 1 and page["next"]

def test_cancelling_a_planned_rate_leaves_no_gap(client, admin):
    from app import ledger as L, models as M
    from app.db import SessionLocal
    money_on(client, admin); T = M.now_ms() + 86_400_000
    put = lambda pct, **k: client.post("/admin/commission/rules", headers=admin, json={"scope": "creator", "subjectId": "u6", "product": "tip", "creatorSharePct": pct, **k}).json()  # noqa: E731
    def share(at):
        with SessionLocal() as db: return L.split(db, 10000, "tip", "u6", None, at)["creatorShareBps"] / 100
    now, later, last = put(91), put(80, effectiveFrom=T), put(70, effectiveFrom=2 * T - M.now_ms())
    assert now["id"] and share(T + 5) == 80
    end = lambda r: client.post(f"/admin/commission/rules/{r['id']}/end", headers=admin).status_code  # noqa: E731
    assert end(later) == 200 and share(T + 5) == 91      # the first rate goes on until the next planned one
    assert end(last) == 200 and share(T + 30 * 86_400_000) == 91
