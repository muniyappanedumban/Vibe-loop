"""Looking after what is in the shop (S9.24 to S9.32): copies, corrected words, what comes first, and a report that takes a product out without deleting it."""
from sqlalchemy import select
from app import models as M, models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import k, ok, shop, x_add      # noqa: F401

def act(x, desk, rid, action, code=200, **values): return ok(x.c.post(f"/admin/shop/desks/{desk}/{rid}", headers=x.admin, json={"action": action, "reason": "for the test", "values": values}), code)
def tab(x, t): return [r["id"] for r in ok(x.c.get(f"/admin/shop/desks/products?tab={t}", headers=x.admin))["rows"]]
def found(x, q): return [i["id"] for i in ok(x.c.get(f"/shop/search?q={q}", headers=x.buyer))["items"]]

def test_the_same_product_twice(shop):
    x = shop; a, b = x_add(x, "Ghee", 60000), x_add(x, " ghee", 60000); x_add(x, "Ghee", 90000)
    assert set(tab(x, "twice")) == {a, b}; act(x, "products", x.rice, "copy", 409); act(x, "products", b, "copy")
    assert tab(x, "twice") == [] and b not in found(x, "ghee") and a in found(x, "ghee")
    assert ok(x.c.patch(f"/shop/stores/{x.sid}/products/{b}", headers=x.seller, json={"price": 70000, "state": "live"}))["state"] == "live"      # the store may say it is another one

def test_staff_put_words_right(shop):
    x = shop; act(x, "products", x.rice, "words", name="Ponni rice", about="One kilogram"); assert found(x, "ponni") == [x.rice]
    act(x, "products", x.rice, "words", 422, name="Ponni rice"); act(x, "products", x.rice, "words", 422, price=1); act(x, "products", x.rice, "words", 422, out="1")      # nothing new; never the price; the last picture stays
    with SessionLocal() as db: i = db.get(S.ShopItem, x.rice); i.pictures = [x.pic, x.pic + "?2"]; db.commit()
    act(x, "products", x.rice, "words", out="1")
    with SessionLocal() as db: assert db.get(S.ShopItem, x.rice).pictures == [x.pic + "?2"] and db.get(M.Product, x.rice).price == 5000

def test_what_buyers_see_first(shop, monkeypatch):
    monkeypatch.setitem(BASE["features"], "shopPicks", True); x = shop; home = lambda: ok(x.c.get("/shop/home", headers=x.buyer))      # noqa: E731
    for p in (x.rice, x.dal): act(x, "products", p, "first")
    assert [i["id"] for i in home()["chosen"]] == [x.rice, x.dal]; act(x, "chosen", x.dal, "up"); assert [i["id"] for i in home()["chosen"]] == [x.dal, x.rice]
    act(x, "products", x.dal, "block"); assert [i["id"] for i in home()["chosen"]] == [x.rice]      # what isn't in the shop isn't shown
    act(x, "chosen", x.dal, "out"); act(x, "chosen", x.rice, "up", 409)
    monkeypatch.setitem(BASE["features"], "shopPicks", False); assert "chosen" not in home()
    n = x_add(x, "Newest", 100)
    with SessionLocal() as db: db.get(S.ShopItem, x.rice).sold = 9; db.commit()
    assert found(x, "")[0] == x.rice; ok(x.c.put("/admin/shop/desks/chosen", headers=x.admin, json={"values": {"sort": "new"}, "reason": "for the test"})); assert found(x, "")[0] == n
    assert x.c.put("/admin/shop/desks/chosen", headers=x.admin, json={"values": {"sort": "paid"}, "reason": "for the test"}).status_code == 422

def test_a_report_takes_it_out_and_never_deletes(shop):
    x = shop; ok(x.c.post(f"/shop/products/{x.rice}/report", headers=x.buyer, json={"why": "fake"})); assert tab(x, "told") == [x.rice]
    assert "Open reports" in [f[0] for f in ok(x.c.get(f"/admin/shop/desks/products/{x.rice}", headers=x.admin))["facts"]]
    with SessionLocal() as db: rid = db.scalar(select(M.Report.id).where(M.Report.target == f"product:{x.rice}"))
    r = x.c.patch(f"/admin/reports/{rid}", headers=x.admin, json={"status": "removed", "reasonCode": "spam", "note": "for the test"}); assert r.status_code == 200, r.text
    with SessionLocal() as db: i, p = db.get(S.ShopItem, x.rice), db.get(M.Product, x.rice); assert p is not None and not p.active and i.state == "blocked"
    assert x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"state": "live"}).status_code == 409
    assert x.c.patch(f"/admin/store/products/{x.rice}", headers=x.admin, json={"active": True}).status_code == 409
    from app import removed_content as RC
    with SessionLocal() as db:
        uid = db.get(M.Product, x.rice).creator_id; it = RC.items(db, uid)[-1]; assert "Rice" in it["label"] and RC.undo(db, uid, it["id"]); db.commit()      # an appeal that succeeds
        assert db.get(S.ShopItem, x.rice).state == "live" and db.get(M.Product, x.rice).active

def test_the_search_of_the_panel_finds_stores_and_products(shop):
    from app.kvutil import kv_put
    x = shop; ask = lambda q, h=x.admin: [(r["desk"], r["id"]) for r in ok(x.c.get("/admin/search", params={"q": q}, headers=h))["shop"]]      # noqa: E731
    assert ask("selvi foods")[0] == ("sellers", x.sid) and ("products", x.rice) in ask("rice") and ask(x.dal) == [("products", x.dal)] and ask("r") == [] and ask("100%") == []
    with SessionLocal() as db: p = db.get(M.User, "u5"); was = p.role; p.role = "custom"; kv_put(db, "custom_role", "def:lookers", {"label": "Lookers", "perms": ["users.read"], "groups": []}); kv_put(db, "custom_role", "user:u5", {"name": "lookers"}); db.commit()
    try:
        assert ask("rice", x.other) == []      # may look at people, not at stores
        with SessionLocal() as db: kv_put(db, "custom_role", "def:lookers", {"label": "Lookers", "perms": ["users.read", "shop_stores.read"], "groups": []}); db.commit()
        assert ("products", x.rice) in ask("rice", x.other)
        with SessionLocal() as db: kv_put(db, "staff_scope", "u5", {"zones": ["AS"]}); db.commit()
        assert ask("rice", x.other) == []      # another state's staff
    finally:
        with SessionLocal() as db:
            db.get(M.User, "u5").role = was
            for k in (("custom_role", "def:lookers"), ("custom_role", "user:u5"), ("staff_scope", "u5")):
                if r := db.get(M.KV, k): db.delete(r)
            db.commit()
