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
