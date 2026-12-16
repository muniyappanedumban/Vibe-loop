"""Products of other stores: only allowed ones, never an inside address, gone pages hide; brand check; hints of false reviews."""
import io
import pytest
from PIL import Image
from sqlalchemy import delete, select
from app import link_preview as LP, models as M, models_shop as S, shop_brands as B, shop_links as L
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put

HOST = "woodline-test.com"; URL = f"https://shop.{HOST}/study-chair"; R = "checked for the test"
PAGE = b'''<html><head><title>x</title><meta property="og:image" content="/a.jpg"><script type="application/ld+json">{"@graph":[{"@type":"WebSite"},{"@type":["Product"],"name":"Study <b>chair</b>","brand":{"name":"Woodline"},
"gtin13":"8901030865275","image":["https://cdn.x.com/1.jpg"],"description":"Firm","offers":{"@type":"Offer","price":"3,499.00","priceCurrency":"INR","availability":"https://schema.org/InStock"}}]}</script></head></html>'''

class Pool:
    """Answers like a web site; keeps what was asked."""
    def __init__(self, **pages): self.pages, self.asked = pages, []
    def stream(self, method, url, headers=None, extensions=None):
        import contextlib
        self.asked.append((url, headers)); st, hd, body = self.pages.get("any") or (404, {}, b"")
        class Reply: status, headers = st, [(k.encode(), v.encode()) for k, v in hd.items()]; iter_stream = staticmethod(lambda: iter([body]))
        return contextlib.nullcontext(Reply)
    def close(self): pass

HTML = {"Content-Type": "text/html; charset=utf-8"}
def ids(client, *hs): return [client.get("/me", headers=h).json()["id"] for h in hs]
def on(mp, *keys):
    from app import config
    mp.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("shop", "shopLinks", "shopReviews", *keys): mp.setitem(BASE["features"], k, True)

@pytest.fixture
def shop(client, riya, monkeypatch):
    """Riya's open store with one live product of another store; the allowed list has that store."""
    on(monkeypatch); me = ids(client, riya)[0]
    with SessionLocal() as db:
        s = S.ShopStore(owner_id=me, name="Test Woodline corner", state="open", kind="home", state_code="TN"); p = M.Product(creator_id=me, title="Study chair", price=340000, kind="goods"); db.add_all([s, p]); db.flush()
        db.add(S.ShopItem(product_id=p.id, store_id=s.id, state="live", url=URL, source_host=f"shop.{HOST}", brand="Woodline", reason="")); kv_put(db, L.HOSTS, HOST, {"state": "on", "name": "Woodline Store", "read": True, "pics": False}); db.commit(); sid, pid = s.id, p.id
    yield sid, pid, me
    with SessionLocal() as db:
        for q in (delete(S.ShopCase).where(S.ShopCase.person_id == me), delete(S.ShopWalletLine).where(S.ShopWalletLine.owner_id == me), delete(S.ShopPrice).where(S.ShopPrice.product_id == pid), delete(M.Review).where(M.Review.target_id == pid),
                  delete(M.KV).where(M.KV.ns.in_((L.HOSTS, L.CHECKS, B.NS, B.SEEN))), delete(M.KV).where(M.KV.ns == "shop", M.KV.key.in_(("links", "mistakes"))), delete(S.ShopItem).where(S.ShopItem.product_id == pid)): db.execute(q)
        db.execute(delete(M.Product).where(M.Product.id == pid)); db.execute(delete(S.ShopStore).where(S.ShopStore.id == sid)); db.commit()

def site(mp, *answer):
    p = Pool(any=answer); real = LP.fetch; mp.setattr(LP, "fetch", lambda db, url, pool=None, **k: real(db, url, pool or p, **k)); return p


def test_closed_until_switched_on(client, riya, shop, monkeypatch):
    sid, pid, _ = shop; monkeypatch.setitem(BASE["features"], "shopLinks", False)
    for m, p, b in (("POST", "look", {"url": URL}), ("POST", "ask", {"url": URL}), ("POST", "pictures", {"url": URL}), ("GET", "", None), ("POST", f"{pid}/check", None)): assert client.request(m, f"/shop/stores/{sid}/links/{p}".rstrip("/"), json=b, headers=riya).status_code == 404, p
    with SessionLocal() as db: assert L.sweep(db) == 0

def test_only_the_stores_own_people(client, admin, shop):
    assert client.post(f"/shop/stores/{shop[0]}/links/look", json={"url": URL}, headers=admin).status_code == 404

def test_facts_of_a_page():
    f = L.facts(PAGE, URL); assert (f["name"], f["price"], f["brand"], f["barcode"], f["soldOut"]) == ("Study chair", 349900, "Woodline", "8901030865275", False) and f["pictures"] == ["https://cdn.x.com/1.jpg", f"https://shop.{HOST}/a.jpg"]
    for v, c, want in (("12.5", "INR", 1250), ("12", "USD", None), ("free", "INR", None), (None, "INR", None), ("-5", "INR", None), (True, "INR", None), ("0", "INR", None)): assert L._paise(v, c) == want, v
    assert L.facts(b'<script type="application/ld+json">{"@type":"Product","name":{"a":1},"offers":[[]],"image":[{"url":5}]}</script>' + b"[" * 5000, URL)["name"] is None

def test_look_reads_and_saves_nothing(client, riya, shop, monkeypatch):
    sid, pid, _ = shop; w = site(monkeypatch, 200, HTML, PAGE); r = client.post(f"/shop/stores/{sid}/links/look", json={"url": f"shop.{HOST}/study-chair?utm_source=x&id=4&fbclid=9"}, headers=riya); assert r.status_code == 200, r.text
    d = r.json(); assert d["found"]["price"] == 349900 and d["url"] == URL + "?id=4" and d["store"]["name"] == "Woodline Store" and d["mayUsePictures"] is False and d["pictures"] == 2
    sent = {k.lower() for _, h in w.asked for k, _ in h}; assert sent == {b"user-agent", b"accept"}
    assert client.post(f"/shop/stores/{sid}/links/look", json={"url": URL}, headers=riya).json()["same"][0]["id"] == pid
    assert client.post(f"/shop/stores/{sid}/links/pictures", json={"url": URL}, headers=riya).status_code == 409

@pytest.mark.parametrize("url", ["http://woodline-test.com/a", "https://127.0.0.1/a", "https://localhost/a", "https://woodline-test.com:8443/a", "https://u:p@woodline-test.com/a", "https://[::1]/a", "file:///etc/passwd", "javascript:alert(1)", "https://2130706433/a", "https://woodline-test.com.evil.io/a", "https://evil.io/woodline-test.com", "https://bit.ly/abc"])
def test_other_addresses_are_never_opened(client, riya, shop, monkeypatch, url):
    w = site(monkeypatch, 200, HTML, PAGE); r = client.post(f"/shop/stores/{shop[0]}/links/look", json={"url": url}, headers=riya); assert r.status_code in (400, 409) and w.asked == [], (url, r.text)

def test_a_redirect_to_another_site_stops(client, riya, shop, monkeypatch):
    for to in ("https://evil.io/x", "http://169.254.169.254/latest", "https://localhost/"):
        with monkeypatch.context() as mp:
            w = site(mp, 302, {"Location": to}, b""); r = client.post(f"/shop/stores/{shop[0]}/links/look", json={"url": URL}, headers=riya); assert len(w.asked) == 1 and r.status_code == 200 and r.json()["found"] is None, to

def test_the_list_of_stores(client, riya, admin, shop):
    sid, pid, _ = shop; desk = "/admin/shop/desks/links"; n = "new-store-test.in"
    assert client.post(f"/shop/stores/{sid}/links/look", json={"url": f"https://{n}/a"}, headers=riya).json()["detail"]["code"] == "ask" and client.post(f"/shop/stores/{sid}/links/ask", json={"url": f"https://www.{n}/a"}, headers=riya).status_code == 200
    assert client.get(desk, headers=admin).json()["rows"][0]["id"] == n and client.get(desk, headers=riya).status_code == 403
    assert client.post(f"{desk}/{n}", json={"action": "allow", "reason": R, "values": {"name": "New store"}}, headers=admin).status_code == 200
    with SessionLocal() as db: assert L.allowed(db, f"https://www.{n}/a")[2]["name"] == "New store"
    assert client.post(f"{desk}/{HOST}", json={"action": "never", "reason": R}, headers=admin).status_code == 200
    with SessionLocal() as db:
        with pytest.raises(Exception) as x: L.opens(db, db.get(S.ShopItem, pid))
        assert x.value.status_code == 404
    for bad in ("co.in", "com", "127.0.0.1", "www.a.com"): assert client.get(f"{desk}/{bad}", headers=admin).status_code == 404, bad
    assert client.put(desk, json={"values": {"everyH": 1}, "reason": R}, headers=admin).status_code == 400 and client.put(desk, json={"values": {"stores": False}, "reason": R}, headers=admin).status_code == 200
    assert client.post(f"/shop/stores/{sid}/links/look", json={"url": URL}, headers=riya).status_code == 403

def test_gone_back_price_and_silent(client, riya, shop, monkeypatch):
    sid, pid, _ = shop
    def go(*a):
        with monkeypatch.context() as mp: site(mp, *a); r = client.post(f"/shop/stores/{sid}/links/{pid}/check", headers=riya); assert r.status_code == 200, r.text; return r.json()
    def item(): 
        with SessionLocal() as db: return db.get(S.ShopItem, pid).state, db.get(M.Product, pid).price
    assert go(200, HTML, PAGE)["state"] == "price" and item() == ("live", 349900)
    assert go(503, HTML, b"")["state"] == "silent" and item()[0] == "live"
    assert go(404, HTML, b"")["hidden"] is True and item()[0] == "hidden" and client.get(f"/shop/stores/{sid}/links", headers=riya).json()["care"] == 1
    assert go(200, HTML, PAGE)["state"] == "back" and item()[0] == "live"
    with SessionLocal() as db: db.get(S.ShopItem, pid).state = "hidden"; db.commit()
    go(200, HTML, PAGE); assert item()[0] == "hidden"      # the owner hid it: it stays
    with SessionLocal() as db: assert pid not in L.due(db); db.get(S.ShopItem, pid).state = "live"; kv_put(db, L.CHECKS, pid, {"state": "ok", "at": 5}); db.commit(); assert pid in L.due(db)

def test_pictures_come_through_the_own_door(client, riya, shop, monkeypatch):
    sid, _, me = shop; f = io.BytesIO(); Image.new("RGB", (900, 700), (90, 40, 20)).save(f, "PNG"); real = LP.fetch
    with SessionLocal() as db: kv_put(db, L.HOSTS, HOST, {"state": "on", "name": "W", "read": True, "pics": True}); db.commit()
    pools = {True: Pool(any=(200, {"Content-Type": "image/png"}, f.getvalue())), False: Pool(any=(200, HTML, PAGE))}
    monkeypatch.setattr(LP, "fetch", lambda db, url, pool=None, **k: real(db, url, pools[url.endswith(".jpg")], **k))
    r = client.post(f"/shop/stores/{sid}/links/pictures", json={"url": URL}, headers=riya); assert r.status_code == 200 and len(r.json()["pictures"]) == 2, r.text
    with SessionLocal() as db: assert db.get(M.MediaFile, r.json()["pictures"][0].split("/")[-1].split(".")[0]).owner_id == me


def paper(client, h):
    f = io.BytesIO(); Image.new("RGB", (300, 300), (9, 90, 9)).save(f, "JPEG"); return client.post("/media", files={"file": ("a.jpg", f.getvalue(), "image/jpeg")}, headers=h).json()["url"].split("?")[0]

def test_brand_check(client, riya, admin, shop):
    sid, pid, _ = shop; at = f"/shop/stores/{sid}/brands"; mine, other = paper(client, riya), paper(client, admin)
    with SessionLocal() as db: assert (B.state(db, sid, "Woodline"), B.state(db, sid, " "), B.state(db, sid, "", "A chair")) == ("ask", "none", "none")
    assert client.post(at, json={"brand": "Woodline", "as": "own", "papers": [other]}, headers=riya).status_code == 400 and client.post(at, json={"brand": "Woodline", "as": "own", "papers": [mine]}, headers=riya).json()["state"] == "waiting"
    row = client.get("/admin/shop/desks/brands", headers=admin).json()["rows"][0]["id"]; url = f"/admin/shop/desks/brands/{row}"; assert len(client.get(url, headers=admin).json()["pictures"]) == 1
    assert client.post(url, json={"action": "yes", "reason": R}, headers=admin).status_code == 200
    with SessionLocal() as db: assert B.state(db, sid, "WOOD-line") == "yes" and B.state(db, "sst_other", "", "Woodline study chair") == "ask" and B.state(db, "sst_other", "", "Woodliner") == "none"
    assert client.post(url, json={"action": "no", "reason": R}, headers=admin).json()["said"].endswith("1 products wait again")
    with SessionLocal() as db: assert db.get(S.ShopItem, pid).state == "waiting"; B.erase(db, shop[2]); db.commit(); assert B.state(db, sid, "Woodline") == "ask"


def staff(n):
    """Two more people of the staff."""
    with SessionLocal() as db:
        out = []
        for i in range(n):
            x = db.scalar(select(M.User).where(M.User.handle == f"@shopstaff{i}")) or M.User(handle=f"@shopstaff{i}", name="Staff", role="owner", email=f"shopstaff{i}@test.local", password_hash="x"); db.add(x); db.flush(); out.append(x.id)
        db.commit(); return out

def test_false_reviews_are_only_pointed_out(client, riya, admin, shop):
    _, pid, me = shop; people = staff(3); text = "Best chair that I ever had in my whole life"
    with SessionLocal() as db:
        db.add_all([M.Review(type="product", author_id=x, target_id=pid, rating=5, text=text) for x in people] + [M.Review(type="product", author_id=me, target_id=pid, rating=5, text="Mine")]); db.commit(); s = B.signs(db); rs = {r.author_id: r.id for r in db.scalars(select(M.Review).where(M.Review.target_id == pid))}
        assert s[rs[me]] == ["Works for the store"] and all("same words" in " ".join(s[rs[p]]) for p in people)
        with pytest.raises(Exception) as x: B.may_review(db, db.get(M.User, me), pid)
        assert x.value.status_code == 403
    d = "/admin/shop/desks/false-reviews/"; assert client.post(d + rs[people[0]], json={"action": "keep", "reason": R}, headers=admin).status_code == 200 and client.post(d + rs[me], json={"action": "hide", "reason": R}, headers=admin).status_code == 200
    with SessionLocal() as db: assert set(B.signs(db)) == {rs[p] for p in people[1:]} and db.get(M.Review, rs[me]).status == "hidden"
