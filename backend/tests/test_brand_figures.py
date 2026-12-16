"""The figures of our own apps (features.brandFigures, OFF): typed or loaded, each number with a name, each app with its own people."""
import pytest
from sqlalchemy import delete
from app import brand_figures as X, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_brand_campaigns import at_once, ok
P = "/admin/brand-figures"

@pytest.fixture()
def t(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "brandFigures", True)
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns.in_((X.NS, X.PEOPLE)))); db.commit()
    class D: c, a = client, admin
    D.one, D.two = list(X.ours())[:2]; return D
def put(x, code=200, h=None, brand=None, month="2026-11", **v): return ok(x.c.put(P, headers=h or x.a, json={"brand": brand or x.one, "month": month, "values": v, "reason": "from the app's report"}), code)

def test_off(client, admin): assert BASE["features"]["brandFigures"] is False; ok(client.get(P, headers=admin), 404)
def test_typing(t):
    x = t; assert put(x, sales=500, orders=3)["changed"] == ["sales", "orders"]; assert put(x, sales=500, orders=4)["changed"] == ["orders"]; put(x, 400, sales=-1); put(x, 400, secret=1); put(x, 400, month="2999-01", sales=1); put(x, 404, brand=X.OURS, sales=1)
    v = ok(x.c.get(f"{P}?brand={x.one}", headers=x.a))["items"][0]["values"]; assert v["orders"]["n"] == 4 and v["orders"]["by"] and v["orders"]["at"]; put(x, orders=None); put(x, month="2026-10", sales=7)
    with SessionLocal() as db: assert X.sums(db, "2026-10", "2026-11") == {x.one: {"sales": 507}} and X.sums(db, "2026-11", "2026-11") == {x.one: {"sales": 500}}
def test_a_file_is_all_or_nothing(t):
    x = t
    def load(text, check=False, code=200): return ok(x.c.post(f"{P}/load", headers=x.a, json={"brand": x.one, "csv": text, "check": check, "reason": "file"}), code)
    for bad in ("month,sales\n2026-10,5\n2026-10,6", 'month,sales\n2026-10,5\n2026-11,"1,200.50"', "month,sales\n2026-10,5,6", "month,other\n2026-10,5", "month,sales\nsoon,5"): load(bad, code=400)
    assert load("month,sales,orders\n2026-10,5,\n2026-11,6,2", True)["written"] is False
    with SessionLocal() as db: assert X.sums(db, "2026-01", "2026-12") == {}
    assert load("month,sales,orders\n2026-10,5,\n2026-11,6,2")["months"] == {"2026-10": ["sales"], "2026-11": ["sales", "orders"]}
def test_each_app_has_its_own_people(t):
    x = t; h = login(x.c, "u4@demo.vibeloop.app"); me = ok(x.c.get("/me", headers=h)); ok(x.c.get(P, headers=h), 403)
    with SessionLocal() as db: u = db.get(M.User, me["id"]); was, u.role = u.role, "super_admin"; db.commit()
    try:
        put(x, 404, h=h, sales=1); ok(x.c.put(f"{P}/people", headers=x.a, json={"brand": x.one, "handles": [me["handle"]], "reason": "manager"})); put(x, h=h, sales=1); put(x, 404, h=h, brand=x.two, sales=1); assert list(ok(x.c.get(P, headers=h))["brands"]) == [x.one]
        ok(x.c.put(f"{P}/people", headers=h, json={"brand": x.one, "handles": [], "reason": "mine"}), 403)
    finally:
        with SessionLocal() as db: db.get(M.User, me["id"]).role = was; db.commit()
def test_two_at_once_lose_nothing(t):
    x = t; r = at_once(*[lambda k=k: x.c.put(P, headers=x.a, json={"brand": x.one, "month": "2026-11", "values": {k: 1}, "reason": "at once"}) for k in ("sales", "refunds", "costs", "orders")]); assert [i.status_code for i in r] == [200] * 4
    with SessionLocal() as db: assert len(X.sums(db, "2026-11", "2026-11")[x.one]) == 4
