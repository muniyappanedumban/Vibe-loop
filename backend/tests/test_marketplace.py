"""HGV2-29: brief → apply → accept → deliver (disclosed public post) → verify → pay (webhook only) → ledger split."""
from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from tests.conftest import login
from tests.test_adworks import on, business, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business, ads and hiring are for adults (Mac line); the seed's people have no date of birth


def brief(client, h, **kw):
    body = {"title": "Chai launch reel", "body": "Show our new masala chai in a 30 second reel, honest review.", "fee": 50000, "slots": 1,
            "deadline": M.now_ms() + 7 * 86_400_000, **kw}
    r = client.post("/briefs", headers=h, json=body); assert r.status_code == 200, r.text; return r.json()


def test_full_flow_and_ledger(client, admin, riya):
    on(client, admin); business(client, admin, riya)
    client.put("/admin/money/settings", json={"money": True, "platformFees": True, "feePercent": 10, "holdDays": 0}, headers=admin)
    b = brief(client, riya)
    c = login(client, "u4@demo.vibeloop.app"); c2 = login(client, "u5@demo.vibeloop.app")
    assert client.post(f"/briefs/{b['id']}/apply", headers=c, json={"pitch": "I review chai every week for my followers"}).status_code == 409  # draft
    client.post(f"/briefs/{b['id']}/open", headers=riya)
    assert b["id"] in [x["id"] for x in client.get("/briefs", headers=c).json()]
    assert client.post(f"/briefs/{b['id']}/apply", headers=riya, json={"pitch": "x" * 30}).status_code == 400  # own brief
    a = client.post(f"/briefs/{b['id']}/apply", headers=c, json={"pitch": "I review chai every week for my followers"}).json()
    a2 = client.post(f"/briefs/{b['id']}/apply", headers=c2, json={"pitch": "Tea lover with a big local audience here"}).json()
    assert client.post(f"/applications/{a['id']}/accept", headers=c, json={}).status_code == 404  # not the business
    client.post(f"/applications/{a['id']}/accept", headers=riya, json={})
    assert client.post(f"/applications/{a2['id']}/accept", headers=riya, json={}).status_code == 409  # slots full
    assert client.post(f"/applications/{a['id']}/pay", headers=riya, json={}).status_code == 409    # nothing verified
    plain = client.post("/posts", headers=c, json={"kind": "thought", "text": "Loving this chai"}).json()["id"]
    assert "#ad" in client.post(f"/applications/{a['id']}/deliver", headers=c, json={"postId": plain}).json()["detail"]
    good = client.post("/posts", headers=c, json={"kind": "thought", "text": "Loving this chai #ad"}).json()["id"]
    assert client.post(f"/applications/{a['id']}/deliver", headers=c, json={"postId": good}).json()["status"] == "delivered"
    assert client.post(f"/applications/{a['id']}/verify", headers=riya, json={}).json()["status"] == "verified"
    o = client.post(f"/applications/{a['id']}/pay", headers=riya, json={}).json()
    assert client.post(f"/applications/{a['id']}/pay", headers=riya, json={}).status_code == 409
    assert client.get("/me/applications", headers=c).json()[0]["status"] == "verified"  # not paid until the webhook
    with SessionLocal() as db: mark_paid(db, o["orderId"], "razorpay"); db.commit()
    assert client.get("/me/applications", headers=c).json()[0]["status"] == "paid"
    from app import ledger as L
    with SessionLocal() as db:
        e = db.query(L.LedgerEntry).filter_by(order_id=o["orderId"], account="creator").one()
        assert e.creator_id == "u4" and e.gross == 50000 and e.net + e.commission == 50000 and e.kind == "partnership"


def test_teens_cancel_and_admin_remove(client, admin, riya):
    on(client, admin); business(client, admin, riya)
    b = brief(client, riya); client.post(f"/briefs/{b['id']}/open", headers=riya)
    with SessionLocal() as db:
        t = db.get(M.User, "u6"); t.profile = {**(t.profile or {}), "teen": True}; db.commit()
    teen = login(client, "u6@demo.vibeloop.app")
    assert client.post(f"/briefs/{b['id']}/apply", headers=teen, json={"pitch": "I would love to do this one please"}).status_code == 403
    c = login(client, "u4@demo.vibeloop.app")
    a = client.post(f"/briefs/{b['id']}/apply", headers=c, json={"pitch": "I review chai every week for my followers"}).json()
    assert client.post(f"/admin/briefs/{b['id']}/remove", headers=riya, json={"reason": "spam brief"}).status_code == 403
    assert client.post(f"/admin/briefs/{b['id']}/remove", headers=admin, json={"reason": "misleading offer"}).json()["status"] == "removed"
    assert client.get("/me/applications", headers=c).json()[0]["status"] == "rejected"
    assert b["id"] not in [x["id"] for x in client.get("/briefs", headers=c).json()]
