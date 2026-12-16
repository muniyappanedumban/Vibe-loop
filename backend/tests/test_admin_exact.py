"""The admin search bar opens one account or order by its ID: OFF at first, whole IDs only, and never more than the person's own pages show."""
from app import models as M, short_id
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_shop_orders import buy, ok, put, shop  # noqa: F401
from tests.test_staff_security import staff

def find(c, h, q): return ok(c.get("/admin/exact", params={"q": q}, headers=h))["items"]

def test_by_id_for_whom_it_is(shop, monkeypatch):      # noqa: F811
    x = shop; c = x.c; put(x, x.rice, 1); o = buy(x); n = o["number"]
    assert c.get("/admin/exact", params={"q": n}, headers=x.admin).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "adminFindById", True)
    assert c.get("/admin/exact", params={"q": n}, headers=x.buyer).status_code == 403
    part = o["parts"][0]["id"]
    for q in (n, n.lower(), n.replace("-", ""), f" {n} "):
        one = find(c, x.admin, q); assert [(i["kind"], i["id"], i["desk"]) for i in one] == [("order", part, "orders")], q
    assert "Lake Street" not in str(one) and find(c, x.admin, n[:-1]) == []
    with SessionLocal() as db:
        r = db.get(M.User, "usr_riya"); r.state = "KA"; sid = short_id.assign(db, r); handle = r.handle; db.commit()
    for q in (sid, sid.lower(), handle, handle.lstrip("@").upper(), "usr_riya"): assert [(i["kind"], i["id"]) for i in find(c, x.admin, q)] == [("account", "usr_riya")], q
    assert find(c, x.admin, "nobody_here_x") == []
    h, uid = staff(c, "u5@demo.vibeloop.app", "support_agent")      # limited to another state: no account and no order from here
    with SessionLocal() as db: kv_put(db, "staff_scope", uid, {"zones": ["TN"]}); db.commit()
    assert find(c, h, sid) == [] and find(c, h, n) == []
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="find.by_id").count() >= 9
