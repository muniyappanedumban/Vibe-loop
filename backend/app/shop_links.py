"""Products of other stores (owner 16 Dec; shop page "Products from other stores"). features.shopLinks under `shop`, OFF.

An approved shop or creator pastes the address of a product, a whole shop or an app. Only stores the staff allowed are ever opened, and only over https at their public address:
  POST /shop/stores/{sid}/links/look      {url, what: product | shop | app}   what the store's page says about itself; nothing is saved
  POST /shop/stores/{sid}/links/pictures  {url}    the product's pictures into LoopVib, only where the staff wrote down that the store lets us use them
  POST /shop/stores/{sid}/links/ask       {url}    the store isn't on the list: staff is asked
  GET  /shop/stores/{sid}/links                    the links that need care first
  POST /shop/stores/{sid}/links/{pid}/check        look again now
For the other files of the shop:
  accept(db, u, store, url) -> (url, host)     before an address is kept on a product or a store (shop_items.url, shop_stores.site_url and app_url)
  opens(db, item) -> {"url", "host", "name"}   when a buyer opens it: asked again, because a store can be taken off the list
A page is read for its facts only when the staff wrote down that the store allows reading (read). Else the person types them, and we only look if the page is still there.
Each day: a page the store says is gone hides its product, and it comes back by itself when the page does; a changed price is taken over. A page that doesn't answer hides nothing.
Other stores' names are plain words here, never their logo. Nothing about a person is sent to them: no name, no cookie, no mark in the address."""
import io, json, logging, re, threading
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urljoin, urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import link_preview as LP, models as M, models_shop as S, shop_admin as SA, shop_checks as CK
from .db import get_db
from .kvutil import kv_lock, kv_ms, kv_put
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop"]); log = logging.getLogger(__name__)
HOSTS, CHECKS, HOUR, MOST_PICTURES = "shoplinkhost", "shoplinkcheck", 3_600_000, 4
RULES = {"stores": True, "creators": False, "hideGone": True, "everyH": 24}
GONE = "The store's page is gone"      # shop_items.reason while we hide it; a product the owner hid has another reason and stays hidden
IMAGES = ("image/jpeg", "image/png", "image/webp"); MAX_PICTURE = 5 * 1024 * 1024


# ---------------------------------------------------------------- which stores
def rules(db: Session) -> dict:
    r = db.get(M.KV, ("shop", "links")); v = r.value if r and isinstance(r.value, dict) else {}
    return {k: v[k] if type(v.get(k)) is type(d) and (k != "everyH" or 6 <= v[k] <= 168) else d for k, d in RULES.items()}

def _up(host: str) -> list[str]:
    """shop.woodline.example -> itself, woodline.example. Never a bare ending."""
    p = host.removeprefix("www.").split("."); return [".".join(p[i:]) for i in range(len(p) - 1)]

def entry(db: Session, host: str) -> dict | None:
    """The staff's line for this address or the nearest one above it. "Never" anywhere above wins."""
    have = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == HOSTS, M.KV.key.in_(_up(host))))}
    rows = [{**have[h], "host": h} for h in _up(host) if h in have]
    return next((r for r in rows if r.get("state") == "never"), rows[0] if rows else None)

def clean(url: str) -> tuple[str, str]:
    """(address, host): https, a real host name, no password, port, number address or short link; without the marks that follow people."""
    from .routes_worthit import clean_url
    url = (url or "").strip(); url, host = clean_url(url if "://" in url else "https://" + url)
    head, _, q = url.partition("?")
    keep = [x for x in q.split("&") if x and not (k := x.split("=", 1)[0].lower()).startswith("utm_") and k not in ("gclid", "fbclid", "igshid", "msclkid", "mc_eid")]
    return head + ("?" + "&".join(keep) if keep else ""), host

def allowed(db: Session, url: str) -> tuple[str, str, dict]:
    from .routes_post_kinds import clean_link
    url, host = clean(url); e = entry(db, host); clean_link(db, url)      # the blocked sites of the whole app too
    if e and e.get("state") == "never": raise HTTPException(403, {"code": "never", "message": "Products of this store can't be shown on LoopVib"})
    if not e or e.get("state") != "on": raise HTTPException(409, {"code": "ask", "message": "This store isn't on our list yet. Ask us to check it"})
    return url, host, e

def accept(db: Session, u: M.User, store: S.ShopStore, url: str) -> tuple[str, str]:
    _may(db, u, store); url, host, _ = allowed(db, url); return url, host

def opens(db: Session, i: S.ShopItem) -> dict:
    """404 when the store was taken off the list since."""
    try: url, host, e = allowed(db, i.url or "")
    except HTTPException: raise HTTPException(404, "This store can't be opened now")
    return {"url": url, "host": host, "name": e.get("name") or host}

def _may(db: Session, u: M.User, s: S.ShopStore) -> None:
    from .shop_base import need
    need(db, u, "shopLinks", s); r = rules(db)
    if not r["creators" if s.kind == "creator" else "stores"]: raise HTTPException(403, "Adding products by link isn't open for this kind of store")
    if s.state != "open" and s.state != "paused": raise HTTPException(409, "Your store is checked first. After that you can add products by link")


# ---------------------------------------------------------------- what the page says about itself
class _Page(HTMLParser):
    """The facts a page writes for other programs: schema.org Product (JSON-LD) and the og:/product: lines. The visible text isn't read."""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.meta: dict[str, str] = {}; self.images: list[str] = []; self.blocks: list[str] = []; self._in = False
    def handle_starttag(self, tag, attrs):
        a = {k.lower(): v or "" for k, v in attrs}
        if tag == "script": self._in = a.get("type", "").lower().startswith("application/ld+json"); self.blocks += [""] if self._in and len(self.blocks) < 20 else []
        elif tag == "meta" and (k := (a.get("property") or a.get("name") or "").lower()):
            if k in ("og:image", "og:image:secure_url") and len(self.images) < 20: self.images.append(a.get("content", ""))
            self.meta.setdefault(k, a.get("content", ""))
    def handle_endtag(self, tag):
        if tag == "script": self._in = False
    def handle_data(self, data):
        if self._in and self.blocks and len(self.blocks[-1]) < 200_000: self.blocks[-1] += data

def _paise(v, cur) -> int | None:
    """Rupees as a page writes them ("3,499.00") in paise. Another currency or a strange number: none."""
    if str(cur or "").upper() != "INR" or isinstance(v, bool): return None
    t = re.sub(r"[,\s₹]", "", str(v if v is not None else ""))
    if not re.fullmatch(r"\d{1,8}(\.\d{1,4})?", t): return None
    a, _, b = t.partition("."); n = int(a) * 100 + int((b + "00")[:2]); return n if 0 < n <= 2_000_000_000 else None

def _list(v) -> list: return v if isinstance(v, list) else [] if v is None else [v]
def _is(x, kind: str) -> bool: return isinstance(x, dict) and kind in [str(t).rsplit("/", 1)[-1] for t in _list(x.get("@type"))]

def facts(body: bytes, base: str, charset: str = "utf-8") -> dict:
    p = _Page()
    try: p.feed(body.decode(charset, "replace")); p.close()
    except Exception: pass      # noqa: BLE001  a broken page gives what was read until then
    def words(v, n): return LP._text(re.sub(r"<[^>]{0,400}>", " ", str(v)), n) if isinstance(v, (str, int, float)) else None
    got: list[dict] = []
    for b in p.blocks:
        try: todo = _list(json.loads(b))
        except (ValueError, RecursionError): continue
        for x in todo[:50]: got += [y for y in [x, *(_list(x.get("@graph")) if isinstance(x, dict) else [])] if _is(y, "Product") or _is(y, "ProductGroup")]
    d = got[0] if got else {}; m = p.meta; offer = next((o for o in _list(d.get("offers")) if isinstance(o, dict)), {}); brand = d.get("brand")
    spec = next((s for s in _list(offer.get("priceSpecification")) if isinstance(s, dict)), {})
    price = _paise(offer.get("price", offer.get("lowPrice", spec.get("price"))), offer.get("priceCurrency") or spec.get("priceCurrency")) or _paise(m.get("product:price:amount") or m.get("og:price:amount"), m.get("product:price:currency") or m.get("og:price:currency"))
    raw = [i.get("url") if isinstance(i, dict) else i for i in _list(d.get("image"))] + p.images; pics = []
    for i in raw:
        try: full = urljoin(base, i) if isinstance(i, str) and i else ""
        except ValueError: continue
        if full.startswith("https://") and len(full) <= 600 and full not in pics: pics.append(full)
    code = re.sub(r"\D", "", str(next((d[k] for k in ("gtin13", "gtin", "gtin8", "gtin14", "gtin12") if d.get(k)), "")))
    from .routes_worthit import clean_code
    try: code = clean_code(code) if code else ""
    except HTTPException: code = ""
    return {"name": words(d.get("name"), 120) or words(m.get("og:title"), 120), "about": words(d.get("description"), 600) or words(m.get("og:description"), 600), "price": price,
            "brand": words(brand.get("name") if isinstance(brand, dict) else brand, 60) or words(m.get("product:brand"), 60), "barcode": code or None, "pictures": pics[:MOST_PICTURES],
            "soldOut": str(offer.get("availability") or m.get("product:availability") or "").rsplit("/", 1)[-1].lower().replace(" ", "") in ("outofstock", "soldout", "discontinued", "oos")}

def _hop(db: Session, url: str) -> str:
    """Asked before every step of a redirect: still a store on the list."""
    return allowed(db, url)[0]

def read(db: Session, url: str, e: dict, pool=None) -> dict:
    """The facts, or {} where reading isn't allowed or nothing was found. Raises LP.Gone when the store says the page is gone."""
    r = LP.fetch(db, url, pool, check=_hop, raw=True, most=2 * LP.MAX_BYTES)
    if urlsplit(url).path.strip("/") and not urlsplit(r["url"]).path.strip("/"): raise HTTPException(422, "The link now opens the store's first page")      # moved or sold out for good: a person looks
    f = facts(r["body"], r["url"], LP._charset(r["type"])) if e.get("read") else {}
    return f if f.get("name") else {}


class LookIn(BaseModel): url: str = Field(min_length=4, max_length=500); what: Literal["product", "shop", "app"] = "product"
class UrlIn(BaseModel): url: str = Field(min_length=4, max_length=500)

def _store(db: Session, u: M.User, sid: str) -> S.ShopStore:
    from .shop_base import store_of
    s = store_of(db, u, sid, "products"); _may(db, u, s); return s

def _same(db: Session, s: S.ShopStore, url: str, f: dict) -> list[dict]:
    """The same product here already: this address in this store, or the same barcode anywhere."""
    I = S.ShopItem; hit = [(I.store_id == s.id) & (I.url == url), *([(I.barcode == f["barcode"]) & or_(I.state == "live", I.store_id == s.id)] if f.get("barcode") else [])]
    rows = db.execute(select(I, M.Product, S.ShopStore.name).join(M.Product, M.Product.id == I.product_id).join(S.ShopStore, S.ShopStore.id == I.store_id).where(or_(*hit)).limit(5)).all()
    return [{"id": i.product_id, "name": p.title, "store": n, "mine": i.store_id == s.id, "price": p.price or None} for i, p, n in rows]

@router.post("/shop/stores/{sid}/links/look")
def look(sid: str, b: LookIn, u: M.User = Depends(write_limit("shop_link")), db: Session = Depends(get_db)):
    s = _store(db, u, sid); url, host, e = allowed(db, b.url); why = None; f: dict = {}
    if b.what == "product":
        try: f = read(db, url, e)
        except LP.Gone: raise HTTPException(422, {"code": "gone", "message": "That page isn't there any more"})
        except HTTPException as x: why = x.detail if isinstance(x.detail, str) else "That page couldn't be read"
        if not f and not why: why = "This store gives no product list. Please type the details"
    pics = f.pop("pictures", [])
    return {"what": b.what, "url": url, "store": {"name": e.get("name") or host, "host": host}, "found": f or None, "pictures": len(pics), "mayUsePictures": bool(pics and e.get("pics")), "why": why, "same": _same(db, s, url, f) if b.what == "product" else []}


_fetching = threading.BoundedSemaphore(2)

def _picture(db: Session, u: M.User, url: str) -> str | None:
    """One picture through the same door as a person's own upload: size, format, safety check, no place or camera data."""
    from fastapi import UploadFile
    from .image_limits import MAX_PIXELS
    from .routes_media import upload
    from PIL import Image
    try:
        r = LP.fetch(db, url, types=IMAGES, most=MAX_PICTURE, raw=True)      # a picture often stands at another address of the store; the rules against inside addresses are the same
        if not r["full"]: return None
        with Image.open(io.BytesIO(r["body"])) as im:
            if im.size[0] * im.size[1] > min(MAX_PIXELS, 40_000_000) or min(im.size) < 200: return None
            im = im.convert("RGB"); im.thumbnail((1600, 1600)); out = io.BytesIO(); im.save(out, "JPEG", quality=88); out.seek(0)
        return upload(file=UploadFile(out, filename="product.jpg"), videoType=None, u=u, db=db)["url"]
    except HTTPException: return None
    except Exception as x: log.info("a product picture couldn't be used: %s", type(x).__name__); return None      # noqa: BLE001

@router.post("/shop/stores/{sid}/links/pictures")
def pictures(sid: str, b: UrlIn, u: M.User = Depends(write_limit("shop_link")), db: Session = Depends(get_db)):
    _store(db, u, sid); url, _, e = allowed(db, b.url)
    if not e.get("pics") or not e.get("read"): raise HTTPException(409, "Add your own pictures. This store hasn't allowed us to use theirs")
    if not _fetching.acquire(timeout=5): raise HTTPException(503, "Busy just now. Please try again in a moment")
    try: out = [x for x in (_picture(db, u, p) for p in read(db, url, e).get("pictures", [])) if x]
    finally: _fetching.release()
    if not out: raise HTTPException(422, "No picture could be used. Add your own")
    return {"pictures": out}

@router.post("/shop/stores/{sid}/links/ask")
def ask(sid: str, b: UrlIn, u: M.User = Depends(write_limit("shop_link")), db: Session = Depends(get_db)):
    s = _store(db, u, sid); _, host = clean(b.url); host = host.removeprefix("www.")
    if entry(db, host) is None: kv_put(db, HOSTS, host, {"state": "asked", "name": "", "read": False, "pics": False, "storeId": s.id, "at": M.now_ms()}); db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- looking again
def check(db: Session, pid: str, pool=None) -> dict:
    """One product's page. The answer is kept in KV; the product changes only for "gone", "back" and "price"."""
    i = db.get(S.ShopItem, pid); now = M.now_ms(); had = r.value if (r := db.get(M.KV, (CHECKS, pid))) else {}; f: dict = {}; price = None
    try:
        url, _, e = allowed(db, i.url or ""); f = read(db, url, e, pool); state = "ok"; price = f.get("price")
    except LP.Gone: state = "gone"
    except HTTPException as x: state = "off" if isinstance(x.detail, dict) else "silent"
    i = db.get(S.ShopItem, pid, with_for_update=True, populate_existing=True); p = db.get(M.Product, pid, with_for_update=True, populate_existing=True)      # the page was fetched with nothing held
    if not i or not p or not i.url: return {"state": "ok", "at": now}
    out = {"state": state, "at": now, "since": had.get("since", now) if had.get("state") == state else now}
    if state == "ok":
        i.url_seen_at = now
        if i.state == "hidden" and i.reason == GONE: i.state, i.reason = "live", ""; out["state"] = "back"
        if price and price != p.price and not i.combo:
            out.update(state="price", was=p.price or None, price=price); p.price = price; i.updated_at = now
            CK.jumped(db, db.get(S.ShopStore, i.store_id), pid, p.title, out["was"], price, True); db.add(S.ShopPrice(product_id=pid, variant_id="", price=price))
    elif state == "gone" and i.state == "live" and rules(db)["hideGone"]: i.state, i.reason = "hidden", GONE
    kv_put(db, CHECKS, pid, out); db.commit(); return out

def due(db: Session, most: int = 60) -> list[str]:
    """The ones waiting longest, at most two of a store in a round, so nobody's site gets many questions at once."""
    I = S.ShopItem; K = M.KV; old = M.now_ms() - rules(db)["everyH"] * HOUR; seen = kv_ms("at")
    rows = db.execute(select(I.product_id, I.source_host).outerjoin(K, (K.ns == CHECKS) & (K.key == I.product_id)).where(I.url.is_not(None), or_(I.state == "live", (I.state == "hidden") & (I.reason == GONE)), or_(K.key.is_(None), seen < old))
                      .order_by(seen.asc().nulls_first(), I.product_id).limit(most * 10)).all()
    out, n = [], {}
    for pid, host in rows:
        if n.get(host, 0) < 2 and len(out) < most: n[host] = n.get(host, 0) + 1; out.append(pid)
    return out

def sweep(db: Session) -> int:
    if not SA.live(db, "shopLinks"): return 0
    n = 0
    for pid in due(db):
        try: check(db, pid); n += 1
        except Exception: db.rollback(); log.exception("link check %s", pid)      # noqa: BLE001  one page never stops the others
    return n

def loop(stop) -> None:
    from .db import SessionLocal
    while not stop.wait(300):
        try:
            with SessionLocal() as db:
                from .shop_banners import sweep as banners
                from .shop_partners import sweep as partners
                banners(db); sweep(db); partners(db)
        except Exception: log.exception("shop links")      # noqa: BLE001

WORDS = {"gone": "Gone from the store", "back": "The page is back", "price": "The price changed", "silent": "The page did not open", "off": "This store can't be shown now", "ok": "Fine"}

def _line(i: S.ShopItem, p: M.Product, v: dict) -> dict:
    return {"id": i.product_id, "name": p.title, "picture": (i.pictures or [p.media_url])[0], "host": i.source_host, "url": i.url, "state": v.get("state") or "waiting", "says": WORDS.get(v.get("state"), "Not looked at yet"), "price": v.get("price"),
            "was": v.get("was"), "hidden": i.state == "hidden", "at": v.get("at")}

def _rows(db: Session, where, most: int) -> list[dict]:
    rows = db.execute(select(S.ShopItem, M.Product, M.KV).join(M.Product, M.Product.id == S.ShopItem.product_id).outerjoin(M.KV, (M.KV.ns == CHECKS) & (M.KV.key == S.ShopItem.product_id)).where(S.ShopItem.url.is_not(None), *where).order_by(S.ShopItem.at.desc()).limit(500)).all()
    order = {"gone": 0, "off": 1, "silent": 2, "price": 3, "back": 4}; out = [_line(i, p, k.value if k else {}) for i, p, k in rows]
    return sorted(out, key=lambda x: order.get(x["state"], 9))[:most]

@router.get("/shop/stores/{sid}/links")
def mine(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, u, sid); items = _rows(db, (S.ShopItem.store_id == s.id,), 200); care = {"gone", "off", "silent", "price"}
    return {"items": items, "care": sum(x["state"] in care for x in items), "everyH": rules(db)["everyH"]}

@router.post("/shop/stores/{sid}/links/{pid}/check")
def check_now(sid: str, pid: str, u: M.User = Depends(write_limit("shop_link")), db: Session = Depends(get_db)):
    s = _store(db, u, sid); i = db.get(S.ShopItem, pid)
    if not i or i.store_id != s.id or not i.url: raise HTTPException(404, "Not found")
    v = check(db, pid); return _line(db.get(S.ShopItem, pid), db.get(M.Product, pid), v)


# ---------------------------------------------------------------- the staff's desk
def _count(db: Session) -> dict[str, int]:
    from sqlalchemy import func
    return dict(db.execute(select(S.ShopItem.source_host, func.count()).where(S.ShopItem.url.is_not(None)).group_by(S.ShopItem.source_host)).all())

_ENDING = re.compile(r"(co|com|net|org|gen|firm|ind|gov|nic|ac|edu|res)\.[a-z]{2}|(myshopify|blogspot|wordpress|github|web|netlify|vercel|pages|onrender|wixsite|weebly)\.[a-z]{2,4}")
SAYS = {"on": "Allowed", "off": "Stopped", "never": "Never", "asked": "A store asked for it"}

@SA.desk("links", "Links", area="shop_stores", part="shopLinks", by_place=False, busy=lambda db: True)
def _desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == HOSTS).order_by(M.KV.key).limit(1000))}; n = _count(db); r = rules(db)
    if q.q and "." in q.q:      # a pasted address: its line, or a new one that can be allowed
        try: host = clean(q.q)[1].removeprefix("www.")
        except HTTPException: host = ""
        e = entry(db, host) if host else None; rows = {e["host"]: e} if e else {host: {"state": "new"}} if host else {}
    elif q.q: rows = {k: v for k, v in rows.items() if q.q.lower() in k or q.q.lower() in (v.get("name") or "").lower()}
    def many(h): return sum(c for x, c in n.items() if h in _up(x))
    return {"head": ["Store", "Address", "Now", "Reads the page", "Its pictures", "Products"], "note": "Paste a website, product or app link to allow a store.",
            "rows": [{"id": h, "cells": [v.get("name") or "", h, SAYS.get(v.get("state"), "Not on the list"), bool(v.get("read")), bool(v.get("pics")), many(h)], "on": v.get("state") == "on"} for h, v in sorted(rows.items(), key=lambda kv: (kv[1].get("state") != "asked", kv[0]))],
            "settings": [{"key": "stores", "name": "Approved shops may add links", "kind": "switch", "value": r["stores"]}, {"key": "creators", "name": "Approved creators may add links", "kind": "switch", "value": r["creators"]},
                         {"key": "hideGone", "name": "Hide a product when its page is gone", "kind": "switch", "value": r["hideGone"]}, {"key": "everyH", "name": "Hours between two looks at a page", "note": "6 to 168", "kind": "number", "value": r["everyH"]}]}

@SA.one("links")
def _one(db: Session, a: M.User, rid: str) -> dict | None:
    try: host = clean(rid)[1].removeprefix("www.")
    except HTTPException: return None
    if host != rid or _ENDING.fullmatch(host): return None      # an ending like co.in is thousands of stores
    v = r.value if (r := db.get(M.KV, (HOSTS, rid))) else {}; st = v.get("state"); n = _rows(db, (S.ShopItem.source_host.in_([x for x in _count(db) if rid in _up(x)]),), 50)
    acts = [*([{"key": "allow", "name": "Allow this store"}] if st != "on" else [{"key": "stop", "name": "Stop for now"}]), *([{"key": "never", "name": "Never allow"}] if st != "never" else []),
            *([{"key": "read_off" if v.get("read") else "read_on", "name": "Stop reading its pages" if v.get("read") else "The store lets us read its pages"}, {"key": "pics_off" if v.get("pics") else "pics_on", "name": "Stop using its pictures" if v.get("pics") else "The store lets us use its pictures"}] if st == "on" else [])]
    return {"title": v.get("name") or rid, "tags": [SAYS.get(st, "Not on the list")], "facts": [["Address", "", rid], ["Reads the page", "Only with the store's permission", "Yes" if v.get("read") else "No"], ["Uses its pictures", "Only with the store's permission", "Yes" if v.get("pics") else "No"]],
            "table": {"head": ["Product", "Last look", "When"], "rows": [{"id": x["id"], "cells": [x["name"], x["says"], {"at": x["at"]} if x["at"] else "Not yet"]} for x in n]}, "actions": acts}

@SA.act("links")
def _act(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    r = kv_lock(db, HOSTS, rid); v = {"state": "new", "name": "", "read": False, "pics": False, **(r.value or {})}; name = values.get("name")
    if isinstance(name, str) and name.strip(): v["name"] = " ".join(name.split())[:60]
    if action in ("allow", "stop", "never"): v["state"] = {"allow": "on", "stop": "off", "never": "never"}[action]
    else: k, _, to = action.partition("_"); v[k] = to == "on"
    r.value = {**v, "by": a.handle, "at": M.now_ms()}; return {"said": "Saved"}

@SA.save("links")
def _save(db: Session, a: M.User, values: dict) -> None:
    for k, v in values.items():
        if type(v) is not type(RULES[k]) or (k == "everyH" and not 6 <= v <= 168): raise HTTPException(400, "Use a number from 6 to 168" if k == "everyH" else "Use on or off")
    r = kv_lock(db, "shop", "links"); r.value = {**(r.value or {}), **values}
