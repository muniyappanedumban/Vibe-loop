"""Finance staff can take back access to a store file; the buyer can't open it, find its link or pay for it again. Off by default."""
import pytest
from app import config_resolver as R, models as M, store_revoke as S
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login
from tests.test_store_access import _file

@pytest.fixture
def item(client, admin):
    client.put("/admin/money/settings", headers=admin, json={"money": True, "store": True})
    with SessionLocal() as db:
        p = M.Product(creator_id="usr_riya", title="LUT pack", price=9900, media_url=_file(), kind="digital"); db.add(p); db.flush()
        db.add(M.StoreClaim(user_id="u4", product_id=p.id, creator_id="usr_riya")); db.commit(); return p.id

def put(client, h, pid, v=True, uid="u4"): return client.put("/admin/store/access", headers=h, json={"productId": pid, "userId": uid, "revoked": v, "reason": "Passed the file on"}).status_code

def test_taken_back_and_given_back(client, riya, admin, item, monkeypatch):
    b = login(client, "u4@demo.vibeloop.app"); opens = lambda: client.get(f"/store/products/{item}/access", headers=b).status_code   # noqa: E731
    assert opens() == 200 and put(client, admin, item) == 404      # off by default
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "storeRevoke", True); cache.clear()
    assert put(client, riya, item) == 403 and put(client, admin, item, uid="usr_riya") == 400 and put(client, admin, item, uid="u1") == 409
    assert put(client, admin, item) == 200 and opens() == 403
    assert client.post("/store/orders", headers=b, json={"productId": item}).status_code == 403      # never paid for again
    assert item not in {p["id"] for p in client.get("/me/purchases", headers=b).json()}
    monkeypatch.setitem(R.BASE["features"], "storeRevoke", False); cache.clear()
    assert opens() == 403 and put(client, admin, item, False) == 200 and opens() == 200; cache.clear()

def test_a_paid_item_needs_a_second_person(client, admin, item, monkeypatch):
    from tests.test_makerchecker import finance_staff
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "storeRevoke", True); cache.clear()
    with SessionLocal() as db:
        db.query(M.StoreClaim).filter_by(user_id="u4", product_id=item).delete(); o = M.Order(id=M.nid("ord"), user_id="u4", kind="product", ref_id=item, creator_id="usr_riya", amount=9900, provider="razorpay", test_mode=False, status="paid")
        db.add(o); db.commit(); oid = o.id
    b = login(client, "u4@demo.vibeloop.app"); opens = lambda: client.get(f"/store/products/{item}/access", headers=b).status_code   # noqa: E731
    r = client.put("/admin/store/access", headers=admin, json={"productId": item, "userId": "u4", "revoked": True, "reason": "Passed the file on"}); q = r.json()["request"]
    assert r.status_code == 202 and opens() == 200 and oid in q["summary"] and "99.00" in q["summary"]
    assert client.post(f"/admin/approvals/requests/{q['id']}/approve", headers=admin, json={}).status_code == 403 and opens() == 200
    r = client.post(f"/admin/approvals/requests/{q['id']}/approve", headers=finance_staff(client), json={}); assert r.status_code == 200 and r.json()["status"] == "executed" and opens() == 403, r.text
    with SessionLocal() as db: assert "contact Support" in db.query(M.Notice).filter_by(user_id="u4", title="Access removed").order_by(M.Notice.at.desc()).first().body
    assert put(client, admin, item, False) == 200 and opens() == 200; cache.clear()
