"""The store's own tools: kinds and questions, today, many photos, one sentence, a list, names, the kitchen. Every tool is OFF until its switch is on."""
import base64, io, zipfile
import pytest
from app import models as M, models_shop as S, shop_kinds_start as KS, shop_store_tools as T
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, k, left, ok, put, shop, x_add  # noqa: F401
from tests.test_v6 import u

NEW = (*T.PARTS, "shopRaji")
@pytest.fixture
def tools(shop, monkeypatch):
    for p in NEW: monkeypatch.setitem(BASE["features"], p, True)
    return shop
def upload(x):
    b = io.BytesIO(); jpg((200, 30, 30)).save(b, "JPEG"); return ok(x.c.post("/media", headers=x.seller, files={"file": ("a.jpg", b.getvalue(), "image/jpeg")}))["url"]
def jpg(rgb, shape=None):
    from PIL import Image, ImageDraw
    i = Image.new("RGB", (400, 300), (245, 245, 245)); d = ImageDraw.Draw(i); (d.ellipse if shape == "o" else d.rectangle)((80, 40, 320, 260), fill=rgb); b = io.BytesIO(); i.save(b, "JPEG"); return i

def test_off_is_refused(shop):
    x = shop; at = f"/shop/stores/{x.sid}"
    for m, p, b in (("post", "/photos/sort", {"urls": [x.pic]}), ("post", "/photos/look", {"url": x.pic}), ("post", "/products/read", {"text": "Batter 45 rupees"}), ("post", "/list/read", {"name": "a.csv", "data": "YQ=="}), ("get", "/names?words=Selvi", None), ("get", "/kitchen", None)):
        assert x.c.request(m, at + p, headers=x.seller, **({"json": b} if b else {})).status_code == 404, p
    assert ok(x.c.get(at + "/today", headers=x.seller))["tools"] == ["shopLinks", "shopOffers", "shopBranches", "shopCombos", "shopBulk"]      # none of the tools of this file

def test_only_the_store(tools):
    x = tools; at = f"/shop/stores/{x.sid}"
    for p in ("/today", "/kitchen", "/names?words=Selvi"): assert x.c.get(at + p, headers=x.buyer).status_code == 404
    with SessionLocal() as db: db.add(S.ShopStaff(store_id=x.sid, user_id="u1", role="stock")); db.commit()
    t = ok(x.c.get(at + "/today", headers=x.buyer)); assert "sold" not in t and "new" not in t and "low" in t and x.c.get(at + "/kitchen", headers=x.buyer).status_code == 404

def test_kinds_and_questions(client, riya, tools, monkeypatch):
    with SessionLocal() as db: n = KS.start(db); db.commit(); assert n == len(KS.KINDS) and KS.start(db) == 0 and all(db.get(S.ShopKind, i).gst_bps is None for i in KS.KINDS)
    ids = [s["id"] for s in ok(client.get("/shop/store-kinds", headers=riya))]; assert "street" in ids and "home_food" not in ids      # home food waits for its own switch
    from app.kvutil import kv_put
    monkeypatch.setitem(BASE["features"], "shopFood", True)
    with SessionLocal() as db: kv_put(db, "shop_area", "IN", {"shopFood": True}); db.commit()
    assert "home_food" in [s["id"] for s in ok(client.get("/shop/store-kinds", headers=riya))]
    a = ok(client.get("/shop/kinds/food.batter/asks", headers=riya)); assert a["needs"] == ["FSSAI"] and {"Best before", "Allergy"} <= {q["name"] for q in a["asks"] if q.get("must")}
    assert client.get("/shop/kinds/nothing/asks", headers=riya).status_code == 404 and {s["id"]: s for s in KS.STORES}["kitchen"]["papers"][0] == "FSSAI"
    assert all(k in KS.KINDS for s in KS.STORES for k in s["kinds"])

def test_today(tools):
    x = tools; ok(x.c.post(f"/shop/stores/{x.sid}/stock", headers=x.seller, json={"productId": x.rice, "kind": "in", "qty": 1, "key": k(), "lowAt": 5}))
    put(x, x.rice, 2); o = buy(x); t = ok(x.c.get(f"/shop/stores/{x.sid}/today", headers=x.seller)); assert (t["new"], t["toPack"], t["orders"]) == (1, 0, 1) and t["sold"] == o["parts"][0]["total"] and [(i["name"], i["left"]) for i in t["low"]] == [("Rice", 4)] and set(T.PARTS) <= set(t["tools"])
    do(x, o["parts"][0]["id"], "refuse", why="closed today"); t = ok(x.c.get(f"/shop/stores/{x.sid}/today", headers=x.seller)); assert (t["new"], t["sold"], t["low"]) == (0, 0, [])

def test_photos_become_products(tools):
    red, red2, blue, green = (T._mark(jpg(c, s)) for c, s in (((210, 30, 30), None), ((205, 34, 30), None), ((30, 40, 200), None), ((30, 160, 60), "o")))
    assert T.groups([red, red2, blue, green]) == [[0, 1], [2], [3]] and T.groups([red, None, red2]) == [[0, 2], [1]] and T.alike(red, red) == pytest.approx(1) and len(T.groups([red] * 12)) == 2
    x = tools; r = ok(x.c.post(f"/shop/stores/{x.sid}/photos/sort", headers=x.seller, json={"urls": [x.pic, x.pic]})); assert r == {"groups": [[x.pic]]}
    with SessionLocal() as db: db.add(S.ShopStaff(store_id=x.sid, user_id="u1", role="products")); db.commit()
    assert x.c.post(f"/shop/stores/{x.sid}/photos/sort", headers=x.buyer, json={"urls": [x.pic]}).status_code == 404      # somebody else's photo

def test_a_plain_background(tools):
    from PIL import Image
    c = Image.new("RGBA", (200, 100), (200, 20, 20, 255)); i = T.on_colour(c, T.BACK["yellow"]); assert i.size == (1200, 1200) and i.getpixel((5, 5)) == T.BACK["yellow"] and i.getpixel((600, 600)) == (200, 20, 20)
    x = tools; p = upload(x); r = ok(x.c.post(f"/shop/stores/{x.sid}/photos/look", headers=x.seller, json={"url": p, "back": "own", "bright": True})); assert r["url"] != p and ok(x.c.post(f"/shop/stores/{x.sid}/photos/look", headers=x.seller, json={"url": p, "back": "own"}))["url"] == p

def test_one_sentence():
    r = T.read("I sell idli batter, 1 litre for 45 rupees, MRP 50 rupees, 10 packets, no return"); assert r == {"name": "Idli batter", "price": 4500, "was": 5000, "unit": "1 litre", "stock": 10, "noReturn": True, "missing": []}
    assert T.read("Cotton sari ₹1,250.50") == {"name": "Cotton sari", "price": 125050, "missing": []} and T.read("ragi mix 1 kg")["missing"] == ["price"] and "was" not in T.read("Soap Rs 60 MRP Rs 50")
    assert T.read("Laddu 250 g at rs 120, stock 30")["stock"] == 30

def test_a_list(tools):
    from app.lead_billing import _xlsx
    x = tools; at = f"/shop/stores/{x.sid}/list/read"; send = lambda raw, name="a.csv": x.c.post(at, headers=x.seller, json={"name": name, "data": base64.b64encode(raw).decode()})
    r = ok(send("My shop list\nProduct name;MRP;Selling price;Qty;GST %\nRagi mix;₹130;120,00;31;5%\nBatter;50;45;ten;5\n;10;9;1;\n".encode())); assert [i["bad"] for i in r["rows"]] == [["Price: 120,00"], ["Stock: ten"], ["No name"]] and r["rows"][1]["price"] == 4500 and r["rows"][1]["gstBps"] == 500
    r = ok(send(_xlsx(["Item name", "Price", "Stock", "Barcode"], [["Ragi mix", "120", "31", "8901234567890"], ["Soap", "0", "", ""]], "S", numbers=True), "a.xlsx"))["rows"]; assert r[0] == {"name": "Ragi mix", "price": 12000, "stock": 31, "barcode": "8901234567890", "bad": []}
    many = ok(x.c.post(f"/shop/stores/{x.sid}/products/many", headers=x.seller, json={"key": k(), "items": [{a: b for a, b in r[0].items() if a != "bad"}]})); assert many["items"][0]["ok"]
    assert send(b"just words").status_code == 422 and send(b"PK\x03\x04 broken").status_code == 422
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f: f.writestr("xl/worksheets/sheet1.xml", '<!DOCTYPE a [<!ENTITY b "c">]><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>')
    assert send(z.getvalue()).status_code == 422

def test_names(tools):
    x = tools
    with SessionLocal() as db: db.add(S.ShopStore(owner_id="u2", name="Kaveri Foods", kind="food", state="open")); db.commit()
    r = {i["name"]: i["taken"] for i in ok(x.c.get(f"/shop/stores/{x.sid}/names?words=kaveri&kind=food", headers=x.seller))["ideas"]}; assert r["Kaveri Foods"] is True and r["Kaveri Kitchen"] is False and all("Kaveri" in n for n in r)

def test_the_kitchen(tools):
    x = tools; at = f"/shop/stores/{x.sid}/kitchen"; put(x, x.rice, 2); p = buy(x)["parts"][0]["id"]; assert ok(x.c.get(at, headers=x.seller))["items"] == []      # not accepted yet
    do(x, p, "accept"); i = ok(x.c.get(at, headers=x.seller))["items"][0]; assert (i["partId"], i["from"], i["lines"][0]["qty"]) == (p, None, 2)
    i = ok(x.c.post(at, headers=x.seller, json={"partId": p, "do": "start", "minutes": 10}))["items"][0]; assert i["from"] and i["minutes"] == 10
    assert ok(x.c.post(at, headers=x.seller, json={"partId": p, "do": "ready"}))["items"][0]["ready"] and x.c.post(at, headers=x.buyer, json={"partId": p, "do": "ready"}).status_code == 404
    do(x, p, "packed", media=[x.pic]); assert ok(x.c.get(at, headers=x.seller))["items"] == []
    with SessionLocal() as db: assert db.get(M.KV, (T.COOK, p)) is None
    m = {i["productId"]: i["finished"] for i in ok(x.c.put(at + "/finished", headers=x.seller, json={"productId": x.dal, "finished": True, "key": k()}))["menu"]}; assert m[x.dal] and not m[x.rice] and ok(x.c.get(f"/shop/products/{x.dal}", headers=x.buyer))["stock"] == 0
    assert x.c.put(at + "/finished", headers=x.seller, json={"productId": x.dal, "finished": False, "key": k()}).status_code == 422; ok(x.c.put(at + "/finished", headers=x.seller, json={"productId": x.dal, "finished": False, "qty": 7, "key": k()})); assert left(x, x.dal)["free"] == 7
    assert ok(x.c.put(at + "/busy", headers=x.seller, json={"minutes": 15}))["busyMin"] == 15
