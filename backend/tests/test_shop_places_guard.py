"""Staff who look after one state see and change nothing of another (C2, 27 Dec): the dispatch desk, hubs, a store's sums and what drivers earned. Staff for all of India: as before.
The last test holds every /admin/shop door to a place check, or to a line here that says why it needs none."""
import inspect, pytest
from app import models as M, models_shop as S, shop_admin as SA
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.main import app
from app.models_shop_drivers import ShopJob
from tests.conftest import login
from tests.test_shop_drivers import driver, job, people      # noqa: F401  (fixture)
from tests.test_trust_safety import cfg

RIGHTS = ["shop_drivers.read", "shop_drivers.write", "config.read", "finance.read"]

@pytest.fixture
def two(client, admin, people, monkeypatch):      # noqa: F811
    """One store and its job in Tamil Nadu, one in Karnataka; u5 is staff of the state asked for ("" = all of India)."""
    for f in ("dispatchPlus", "shopRuleDesk", "shop"): monkeypatch.setitem(BASE["features"], f, True)
    cfg(client, admin, {"security": {"granularRoles": True, "staffMfaRequired": False}}); cache.clear()
    with SessionLocal() as db:
        for x in db.query(M.User).all(): x.state = "TN"      # the buyer's state is right for both jobs: only the store's place tells them apart
        for sid, st, di in (("sst_tn", "TN", "TN:dharmapuri"), ("sst_ka", "KA", "KA:mysuru")):
            db.add(S.ShopStore(id=sid, owner_id="u4", name=f"Main {st}", kind="grocery", state="open", state_code=st, district=di)); db.flush()
            db.add(S.ShopStore(id=sid + "_h", owner_id="u4", parent_id=sid, name=f"Hub {st}", kind="grocery", state="open", state_code=st, district=di, settings={"hub": True}))
        db.commit()
    (h, d1), (h2, d2), (_, buyer), _ = people; driver(d1); driver(d2)
    for x in (h, h2): client.post("/me/driver/online", headers=x, json={"on": True})
    class X: pass
    x = X(); x.c, x.admin, x.d1, x.d2 = client, admin, d1, d2
    x.tn, x.tn2, x.ka, x.ka2 = (job(r, buyer_id=buyer, store_id=s) for r, s in (("p_tn", "sst_tn"), ("p_tn2", "sst_tn"), ("p_ka", "sst_ka"), ("p_ka2", "sst_ka")))
    def staff(zone):
        with SessionLocal() as db:
            u = db.get(M.User, "u5"); u.role = "custom"; kv_put(db, "custom_role", "def:place_test", {"label": "T", "perms": RIGHTS, "groups": []}); kv_put(db, "custom_role", "user:u5", {"name": "place_test"})
            kv_put(db, "staff_scope", "u5", {"zones": [zone] if zone else [], "districts": []}); db.commit()
        return login(client, "u5@demo.vibeloop.app")
    x.staff = staff; return x

def state(j):
    with SessionLocal() as db: r = db.get(ShopJob, j); return r.state, r.driver_id

def test_the_dispatch_desk(two):
    x = two; at = "/admin/shop/dispatch"; everything = {x.tn, x.tn2, x.ka, x.ka2}; seen = lambda h: x.c.get(at, headers=h).json()      # noqa: E731
    assert {r["id"] for r in seen(x.admin)["rows"]} == everything == {r["id"] for r in seen(x.staff(""))["rows"]}
    h = x.staff("TN"); d = seen(h); assert {r["id"] for r in d["rows"]} == {x.tn, x.tn2} and x.ka not in str(d) and "sst_ka" not in str(d)
    b = {"driverId": x.d1, "reason": "nearest one"}
    assert x.c.post(f"{at}/{x.ka}/assign", headers=h, json=b).status_code == 404 and x.c.post(f"{at}/batch", headers=h, json={**b, "jobIds": [x.ka, x.ka2]}).status_code == 404
    assert x.c.post(f"{at}/batch", headers=h, json={**b, "jobIds": [x.tn, x.ka]}).status_code == 404 and all(state(j) == ("open", None) for j in everything)
    assert x.c.post(f"{at}/{x.ka}/assign", headers=x.admin, json=b).status_code == 200
    assert x.c.post(f"{at}/{x.ka}/reassign", headers=h, json={"reason": "somebody else"}).status_code == 404 and state(x.ka) == ("taken", x.d1)
    r = x.c.post(f"{at}/{x.tn}/assign", headers=h, json={**b, "driverId": x.d2}); assert r.status_code == 200, r.text      # their own place works

def test_a_job_without_a_store_is_placed_by_its_pin(two):
    from app.geo_india import GeoPin
    x = two; j = job("p_pin", store_id=None, from_pin="570001")
    with SessionLocal() as db: db.merge(GeoPin(pin="570001", state_code="KA", district_id="KA:mysuru")); db.commit()
    ids = lambda z: {r["id"] for r in x.c.get("/admin/shop/dispatch", headers=x.staff(z)).json()["rows"]}      # noqa: E731
    assert j not in ids("TN") and j in ids("KA") and j in ids("")

def test_hubs(two):
    ids = lambda h: {r["id"] for r in two.c.get("/admin/shop/hubs", headers=h).json()["items"]}      # noqa: E731
    assert ids(two.staff("TN")) == {"sst_tn_h"} and ids(two.staff("")) == ids(two.admin) == {"sst_tn_h", "sst_ka_h"}

def test_a_stores_sums(two):
    get = lambda h, s: two.c.get(f"/admin/shop/stores/{s}/reconcile", headers=h).status_code      # noqa: E731
    h = two.staff("TN"); assert (get(h, "sst_tn"), get(h, "sst_ka"), get(h, "nothing")) == (200, 404, 404)
    h = two.staff(""); assert get(h, "sst_ka") == get(two.admin, "sst_ka") == 200

def test_what_drivers_earned(two):
    get = lambda h: two.c.get("/admin/shop/driver-earnings", headers=h).status_code      # noqa: E731
    assert get(two.staff("TN")) == 403 and get(two.staff("")) == get(two.admin) == 200      # one list for all of India, with no place in its rows

# No place in them: settings for everyone, or lists of names.
FREE = {"/admin/shop/parts": "names of the parts and whether each is on", "/admin/shop/staff": "who of our staff has which role (right: roles)", "/admin/shop/staff/{uid}": "the owner gives a role",
        "/admin/shop/fee-rules/clashes": "fee rules for everyone", "/admin/shop/fee-rules/try": "a fee rule on a made-up order", "/admin/shop/starter-list": "a list of products for new stores",
        "/admin/shop/loyalty": "the rule of the points", "/admin/shop/order-try": "what can be chosen in the trial calculator and the names of new fees that wait; no store is shown (the trial itself asks where_of)", "/admin/shop/rewards": "more rules for the points, for everyone", "/admin/shop/parcel-rules": "the rules for parcels"}
CHECKS = ("where_of(", "_find(", "_here(", "_lock(")

def doors(routes):
    for r in routes:
        if type(r).__name__ == "_IncludedRouter": yield from doors(r.original_router.routes)
        elif getattr(r, "path", "").startswith("/admin/shop/") or getattr(r, "path", "") == "/admin/shop": yield r

def test_every_door_asks_for_the_place():
    rs = list(doors(app.routes)); assert len(rs) > 20
    bad = sorted({r.path for r in rs if r.path not in FREE and not any(c in inspect.getsource(r.endpoint) for c in CHECKS)}); assert not bad, f"ask shop_admin.where_of, or say in FREE why not: {bad}"
    assert set(FREE) <= {r.path for r in rs}
