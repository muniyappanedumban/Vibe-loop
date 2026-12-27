"""Restaurant manager, Store and vendor manager, Driver manager (shop_roles.py, switch shopStaffRoles OFF): each opens its own desks and sees its own kind of store, in its own places."""
import pytest
from app import models as M, models_shop as S, shop_admin as SA, shop_roles as R
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.perms import PERMISSIONS
from tests.conftest import login
from tests.test_trust_safety import cfg

STORES = {"sst_food_tn": ("restaurant", "TN", "TN:dharmapuri"), "sst_shop_tn": ("grocery", "TN", "TN:dharmapuri"), "sst_food_ka": ("bakery", "KA", "KA:mysuru"), "sst_shop_ka": ("clothes", "KA", "KA:mysuru")}

@pytest.fixture
def desk(client, admin, monkeypatch):
    for f in ("shop", "shopDrivers", "shopHygiene", "shopReviews", R.FLAG): monkeypatch.setitem(BASE["features"], f, True)
    cfg(client, admin, {"security": {"granularRoles": True, "staffMfaRequired": False}}); cache.clear()
    client.get("/admin/shop/places", headers=admin)      # puts the list of states and districts there
    from app.geo_india import ensure_seed
    with SessionLocal() as db:
        ensure_seed(db)
        for sid, (kind, st, di) in STORES.items(): db.add(S.ShopStore(id=sid, owner_id="u4", name=sid, kind=kind, state="open", state_code=st, district=di))
        db.commit()
    class X: pass
    x = X(); x.c, x.admin = client, admin
    def give(role, states=(), code=200):
        r = client.put("/admin/shop/staff/u5", headers=admin, json={"role": role, "states": list(states), "districts": [], "reason": "works on this"}); assert r.status_code == code, r.text
        return login(client, "u5@demo.vibeloop.app") if code == 200 else None
    x.give = give; x.seen = lambda h: {r["id"] for r in client.get("/admin/shop/desks/sellers?tab=open", headers=h).json()["rows"]} & set(STORES)
    x.one = lambda h, s: client.get(f"/admin/shop/desks/sellers/{s}", headers=h).status_code
    return x

def test_the_rights_and_desks_are_real():
    assert all(p in PERMISSIONS for r in R.ROLES.values() for p in r.perms) and not set(R.ROLES) & set(SA.READY)
    for r in R.ROLES.values(): assert not (gone := r.desks - set(SA.DESKS)), gone; assert all(SA.DESKS[d].area in r.areas for d in r.desks), r.name
    assert BASE["features"][R.FLAG] is False

@pytest.mark.parametrize("role,mine", [("shop_restaurants", ("sst_food_tn", "sst_food_ka")), ("shop_vendors", ("sst_shop_tn", "sst_shop_ka"))])
def test_each_sees_its_own_kind_of_store(desk, role, mine):
    x = desk; h = x.give(role); assert x.seen(h) == set(mine) and x.seen(x.admin) == set(STORES)
    assert {s: x.one(h, s) for s in STORES} == {s: 200 if s in mine else 404 for s in STORES}
    for s in set(STORES) - set(mine):
        r = x.c.post(f"/admin/shop/desks/sellers/{s}", headers=h, json={"action": "pause", "reason": "not my store"}); assert r.status_code == 404, r.text
    h = x.give(role, ["TN"]); near = {s for s in mine if s.endswith("tn")}; assert x.seen(h) == near and all(x.one(h, s) == (200 if s in near else 404) for s in STORES)

def test_the_first_page_has_only_the_roles_desks(desk):
    x = desk
    for key, r in R.ROLES.items():
        h = x.give(key); d = x.c.get("/admin/shop", headers=h).json(); keys = {i["key"] for i in d["desks"]}
        assert keys and keys <= r.desks and not d["switches"] and not d["places"] and not d["roles"], key
        assert {t["desk"] for t in d["tiles"] if t.get("desk")} <= keys
        for other in set(SA.DESKS) - r.desks: assert x.c.get(f"/admin/shop/desks/{other}", headers=h).status_code in (403, 404), (key, other)

def test_a_driver_manager_has_no_store(desk):
    x = desk; h = x.give("shop_fleet"); assert all(x.one(h, s) == 403 for s in STORES) and x.c.get("/admin/shop/desks/drivers", headers=h).status_code == 200

def test_off_gives_nothing_new_and_widens_nothing(desk, monkeypatch):
    x = desk; h = x.give("shop_restaurants"); before = x.seen(h); keys = lambda: {r["key"] for r in x.c.get("/admin/shop/staff", headers=x.admin).json()["roles"]}      # noqa: E731
    assert keys() == set(SA.READY) | set(R.ROLES); monkeypatch.setitem(BASE["features"], R.FLAG, False); cache.clear()
    assert keys() == set(SA.READY) and x.seen(h) == before == {"sst_food_tn", "sst_food_ka"}; x.give("shop_vendors", code=400)
    with SessionLocal() as db: assert SA.where_of(db, db.get(M.User, "u5")).narrow is R.ROLES["shop_restaurants"]
    h = x.give("shop_manager"); assert x.seen(h) == set(STORES)      # the four roles from before: as before
