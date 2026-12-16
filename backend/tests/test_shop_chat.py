"""The chat of a shop order and the bill as a picture and Excel (shopOrderChat OFF; shop_chat.py, paper_files.py)."""
import io
from app import models as M, shop_chat as X
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_groups import closed
from tests.test_shop_drivers import go, people      # noqa: F401
from tests.test_shop_order_times import both, mine, order, packed, part      # noqa: F401
from tests.test_shop_orders import do, ok, shop      # noqa: F401

def lines(x, h, cid): return [m["text"] for m in ok(x.c.get(f"/conv/{cid}/messages", headers=h))["items"] if m["kind"] == "system"]

def test_the_chat_tells_every_step_and_closes(both, monkeypatch):      # noqa: F811
    x = both; off = order(x); do(x, off["parts"][0]["id"], "accept")
    with SessionLocal() as db: assert X.chat(db, off["parts"][0]["id"]) is None      # off: no chat
    monkeypatch.setitem(BASE["features"], "shopOrderChat", True); o, num, p, j = packed(x); cid = X.chat_id(p)
    a = next(c for c in ok(x.c.get("/conv", headers=x.buyer)) if c["id"] == cid); b = next(c for c in ok(x.c.get("/conv", headers=x.seller)) if c["id"] == cid)
    assert num in a["title"] and a["shopOrder"] == {"order": o, "part": p, "store": None} and b["shopOrder"]["store"] == x.sid
    t = ok(x.c.post(f"/shop-jobs/{j}/take", headers=x.d)); assert x.c.get(f"/conv/{cid}/messages", headers=x.d).status_code in (403, 404)      # the delivery person isn't in it
    go(x.c, x.d, j, "picked", code=part(x, p)["handCode"]); go(x.c, x.d, j, "at_door"); go(x.c, x.d, j, "delivered", code=mine(x, o)["doorCode"], cashPaise=t["cashPaise"])
    with SessionLocal() as db:
        c = X.chat(db, p); said = [m.text for m in db.query(M.ChatMsg).filter_by(conv_id=cid, kind="system").order_by(M.ChatMsg.at)]; g = c.state["_g"]
        assert len(said) == 6 and said[-1] == X.SAY["delivered"] and any("goes to the store" in s for s in said) and not closed(c) and g["endsAt"] > M.now_ms() + 71 * X.HOUR

def test_the_bill_in_three_forms(both):      # noqa: F811
    import zipfile
    from PIL import Image
    x = both; o, num, p, j = packed(x); get = lambda path, h, f: x.c.get(f"{path}?format={f}", headers=h)
    for path, h in ((f"/shop/orders/{o}/bill", x.buyer), (f"/shop/stores/{x.sid}/orders/{p}/bill", x.seller)):
        r = get(path, h, "png"); im = Image.open(io.BytesIO(r.content)); assert r.headers["content-type"] == "image/png" and im.width == 1080 and im.height > 400 and r.headers["cache-control"] == "no-store"
        assert get(path, h, "pdf").content[:4] == b"%PDF"; z = zipfile.ZipFile(io.BytesIO(get(path, h, "xlsx").content)); assert any(b">Total<" in z.read(n) for n in z.namelist())
        assert get(path, x.d, "png").status_code == 404
    r = x.c.get("/me/driver/day/file?format=png", headers=x.d); assert r.status_code == 200 and r.content[:4] == b"\x89PNG"
    assert x.c.get(f"/shop/stores/{x.sid}/reports/to_stores?day=2026-12-16&format=png", headers=x.seller).content[:4] == b"\x89PNG"

def test_raji_says_what_delivery_costs_and_where_the_bill_is(both, monkeypatch):      # noqa: F811
    from tests.test_shop_orders import put
    x = both; o, num, p, j = packed(x); say = lambda t: ok(x.c.post("/shop/help/ask", headers=x.buyer, json={"text": t}))      # noqa: E731
    monkeypatch.setitem(BASE["features"], "shopRaji", True)
    r = say("where is my bill"); assert r["rows"][0]["to"] == "ShopBill" and r["rows"][0]["sub"] == num
    assert put(x, x.rice, 1).status_code == 200; r = say("what is the delivery charge"); assert r["rows"][0]["to"] == "ShopCart" and "delivery" in r["say"]
