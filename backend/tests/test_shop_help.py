"""RAJI in the shop: answers from our own records, the one help page, reading papers and slips. No model, nothing paid, nothing guessed."""
from datetime import date, datetime, timedelta
import pytest
from sqlalchemy import select, update
from app import models as M, models_shop as S, read_text, shop_base as B, shop_help as H, shop_reading as R
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, k, left, ok, photo, put, shop, x_add  # noqa: F401

@pytest.fixture
def raji(shop, monkeypatch):
    for p in ("shopRaji", "shopReviews", "shopCompare"): monkeypatch.setitem(BASE["features"], p, True)
    return shop
def ask(x, text, h=None, **b): return ok(x.c.post("/shop/help/ask", headers=h or x.buyer, json={"text": text, **b}))

def test_off_still_has_a_help_page(shop):
    x = shop; assert x.c.post("/shop/help/ask", headers=x.buyer, json={"text": "Where is my order"}).status_code == 404
    h = ok(x.c.get("/shop/help", headers=x.buyer)); assert h == {"order": None, "tickets": 0, "stores": [], "driver": False, "raji": False, "voice": False}
    assert [s["id"] for s in ok(x.c.get("/shop/help", headers=x.seller))["stores"]] == [x.sid]

def test_where_is_my_order(raji):
    x = raji; assert "no order" in ask(x, "Where is my order?")["say"]
    ok(put(x, x.rice, 1)); o = buy(x); p = o["parts"][0]["id"]; a = ask(x, "Where is my order?"); assert a["say"].startswith("Rice: Selvi Foods hasn't answered yet") and a["rows"][0]["to"] == "ShopOrder" and a["rows"][0]["params"] == {"id": o["id"]}
    assert "can still be cancelled" in ask(x, "cancel it")["say"] and ok(x.c.get("/shop/help", headers=x.buyer))["order"]["number"] == o["number"]
    do(x, p, "accept"); assert "getting it ready" in ask(x, f"track {o['number']}")["say"] and "None of your orders" in ask(x, "cancel")["say"]; assert "no order" in ask(x, "Where is my order?", x.other)["say"] and "no order" in ask(x, f"track {o['number']}", x.other)["say"]
    assert "once it has come" in ask(x, "the rice is spoilt")["say"]
    do(x, p, "packed", media=[photo(x.c, x.seller)]); do(x, p, "picked_up"); do(x, p, "delivered", code=ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["doorCode"])
    a = ask(x, "One rice is spoilt"); assert a["rows"][0]["to"] == "ShopProblem" and a["rows"][0]["params"] == {"id": o["id"], "part": p, "what": "spoilt"}

def test_finding(raji):
    assert H.wish("A cotton sari below 1,000 for Amma")["q"] == "cotton sari" and H.wish("A cotton sari below 1,000 for Amma")["max"] == 100_000 and H.wish("rice 500 rupees tomorrow")["days"] == 1 and H.wish("find a phone")["max"] is None
    x = raji; a = ask(x, "I need rice below 60 rupees"); assert [(r["title"], r.get("price")) for r in a["rows"]][0] == ("Rice", 5000) and a["rows"][0]["to"] == "ShopProduct" and ask(x, "rice below 10")["say"].startswith("I found nothing")
    assert "Closest" in ask(x, "I want golden rice")["say"]; assert ask(x, "how do I change my password")["rows"] == []

def test_out_of_stock(raji):
    x = raji; ok(put(x, x.rice, 5)); buy(x); a = ask(x, "is it back in stock?", productId=x.rice); assert a["say"].startswith("It is out of stock. Shall I tell you") and a["rows"][0]["params"] == {"id": x.rice}; assert "can be ordered" in ask(x, "is it in stock", productId=x.dal)["say"]

def test_the_store(raji):
    x = raji; assert x.c.post("/shop/help/ask", headers=x.buyer, json={"text": "good morning", "side": "store", "storeId": x.sid}).status_code == 404
    say = lambda t: ask(x, t, x.seller, side="store", storeId=x.sid); assert say("good morning")["say"] == "Nothing waits for you now."  # noqa: E731
    ok(x.c.post(f"/shop/stores/{x.sid}/stock", headers=x.seller, json={"productId": x.rice, "kind": "in", "qty": 10, "key": k()})); ok(put(x, x.rice, 8)); buy(x)
    assert "1 new order waits" in say("good morning")["say"] and "Rice will run out in about" not in say("stock")["say"] and "1 order, ₹400" in say("How was last week?")["say"]
    with SessionLocal() as db: db.add(S.ShopStaff(store_id=x.sid, user_id="u5", role="stock")); db.commit()
    assert "₹" not in ask(x, "How was last week?", x.other, side="store", storeId=x.sid)["say"]

def test_when_it_runs_out(raji):
    x = raji; day = {d: [["09:00", "21:00"]] for d in B.DAYS}; now = datetime(2026, 12, 16, 12, 0, tzinfo=B.IST)
    assert H.open_minutes(day, now - timedelta(7), now) == 7 * 720 and H.open_minutes({"tue": [["20:00", "02:00"]]}, now - timedelta(hours=14), now) == 240
    with SessionLocal() as db:
        s = db.get(S.ShopStore, x.sid); s.hours = day; r = db.scalar(select(S.ShopStock).where(S.ShopStock.product_id == x.rice)); r.on_hand = 8; sell = lambda n, key: db.add(S.ShopStockMove(stock_id=r.id, key=key, kind="sold", qty=-n, at=int((now - timedelta(1)).timestamp() * 1000)))  # noqa: E731
        sell(4, "a"); db.flush(); assert H.runs_out(db, s, now) == []      # four pieces are no speed
        sell(80, "b"); db.flush(); z = H.runs_out(db, s, now)[0]; assert z["days"] == 0 and H.clock(H._half(z["at"])) == "8:00 pm" and z["add"] == 24
        r.on_hand = 24; db.flush(); z = H.runs_out(db, s, now)[0]; assert z["at"] is None and z["days"] == 2; r.on_hand = 500; db.flush(); assert H.runs_out(db, s, now) == []; db.rollback()

def test_short_texts(raji):
    assert H.review_text(10, 2, ["crispy"] * 2) is None and H.review_text(14, 3, ["crispy and fresh", "Crispy!", "very crispy, good"]) == "3 buyers give it 4.7 of 5. Many of them write: crispy."
    x = raji; assert ok(x.c.get(f"/shop/products/{x.rice}/raji", headers=x.buyer)) == {"text": None}; t = ok(x.c.get(f"/shop/compare/raji?ids={x.rice},{x.dal}", headers=x.buyer))["text"]; assert "Rice from Selvi Foods costs the least, ₹30 less" in t

LIC = "Government of India FSSAI License under FSS Act 2006\nLicense Number: 12421 00400 1234\nKaveri Foods, 1 Gandhi Road, Bengaluru 560001\nValid up to: 14-03-2028\nIssued on 15/03/2025"
def test_a_paper(raji, monkeypatch):
    c = R.check("FSSAI", LIC.replace("12421 00400 1234", "12421004001234"), ["Kaveri Foods"], "560001", date(2026, 12, 16)); assert c["number"] == "12421004001234" and c["ends"] == "2028-03-14" and c["fits"] == {"name": True, "pin": True, "form": True, "time": True} and R.says("FSSAI", c) == []
    assert R.check("FSSAI", LIC, ["Kaveri Foods"], "560001")["number"] == "12421004001234"
    c = R.check("FSSAI", LIC, ["Selvi Weaves"], "636701", date(2029, 1, 1)); assert len(R.says("FSSAI", c)) == 3 and "ended" in " ".join(R.says("FSSAI", c)); assert "clear enough" in R.says("FSSAI", R.check("FSSAI", "??", ["A shop"], ""))[0]
    assert R.good("PAN", "ABCDE1234F") and not R.good("PAN", "ABC") and not R.good("GST", "29ABCDE1234F1A0") and not R.good("FSSAI", "92421004001234")
    for f in ("trust", "trustVault"): monkeypatch.setitem(BASE["features"], f, True)
    import io
    from PIL import Image
    f = io.BytesIO(); Image.new("RGB", (40, 40), "white").save(f, "PNG"); x = raji; fid = ok(x.c.post("/me/trust/files", headers=x.seller, files={"file": ("a.png", f.getvalue(), "image/png")}))["fileId"]
    at = f"/shop/stores/{x.sid}/papers/read"; b = {"what": "FSSAI", "file": fid}; monkeypatch.setattr(read_text, "words", lambda p: None); assert x.c.post(at, headers=x.seller, json=b).status_code == 503
    monkeypatch.setattr(read_text, "words", lambda p: LIC if isinstance(p, bytes) else 1 / 0); r = ok(x.c.post(at, headers=x.seller, json=b)); assert r["number"] and r["fits"]["name"] is False and "government" not in str(r["says"]).lower()
    assert x.c.post(at, headers=x.buyer, json=b).status_code == 404
    with SessionLocal() as db: r = db.get(M.KV, ("trust_blob", fid)); r.value = {**r.value, "uid": "u1"}; db.commit()
    assert x.c.post(at, headers=x.seller, json=b).status_code == 404      # somebody else's file

def test_a_slip(raji):
    n = lambda t: [(x["number"], x["follows"]) for x in R.slips(t)]  # noqa: E731
    assert n("Speed Post EA 123456789 IN\nReceipt No: 8800112233\nPh: 9876543210\nAmount Rs 4500000") == [("EA123456789IN", True), ("8800112233", False)]
    assert n("AWB No. 1234567890123") == [("1234567890123", True)] and n("UPI Ref 612345678901") == [("612345678901", False)] and n("7712345678") == [("7712345678", None)] and n("hello") == []
    assert "kept as proof" in R.slip_says(R.slips("Transaction ID 99887766554")) and "Which number" in R.slip_says(R.slips("AWB 11223344556\nAWB 11223344557"))
    x = raji; r = ok(x.c.post(f"/shop/stores/{x.sid}/slip/read", headers=x.seller, json={"text": "Your parcel EA123456789IN is booked"})); assert r["numbers"][0]["kind"] == "India Post article number" and x.c.post(f"/shop/stores/{x.sid}/slip/read", headers=x.buyer, json={"text": "EA123456789IN"}).status_code == 404

def test_the_reader(tmp_path, monkeypatch):
    """Without the program: None, never an error. With one: no shell, a small copy that only lives in memory."""
    from PIL import Image
    f = tmp_path / "a.jpg"; Image.new("RGB", (3000, 1000), "white").save(f); monkeypatch.setattr(read_text, "_have", None); monkeypatch.setattr(read_text, "program", lambda: None); assert read_text.words(str(f)) is None
    sh = tmp_path / "t.sh"; sh.write_text('#!/bin/sh\n[ "$1" = "--list-langs" ] && echo "eng tam osd" && exit 0\necho "$1 $3 $4"; head -c 4 | tail -c 3\n'); sh.chmod(0o755); monkeypatch.setattr(read_text, "_have", None); monkeypatch.setattr(read_text, "program", lambda: str(sh))
    assert read_text.words(str(f)) == "stdin -l eng+tam\nPNG"
    sh.write_text("#!/bin/sh\nexit 3\n"); assert read_text.words(str(f)) is None
