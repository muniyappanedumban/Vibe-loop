"""The store's own tools (owner's yes 16 Dec 2026, page "The shop", part "Selling"; release 23). The store, its products, stock and orders are routes_shop_store.py; here is what helps with them.

  GET  /shop/store-kinds                        what a person can open, and which steps and papers each needs
  GET  /shop/kinds/{id}/asks                    the questions for one kind of product (shop_kinds.asks; the starting list: shop_kinds_start.py)
  GET  /shop/stores/{id}/today                  one look: sold today, what waits, what is almost out
  POST /shop/stores/{id}/photos/sort {urls}     many photos -> groups, one for each product (shopPhotos). Compares colours and shapes; a hint, the person joins and splits
  POST /shop/stores/{id}/photos/look            one photo with a plain background or brighter (shopPhotos). The product's own colour is never changed
  POST /shop/stores/{id}/products/read {text}   "Idli batter 1 litre 45 rupees, 10 packets" -> the fields that are in the sentence (shopRaji). Nothing is added
  POST /shop/stores/{id}/list/read {name, data} an Excel or CSV list -> rows for /products/many (shopList). The file is not kept
  GET  /shop/stores/{id}/names?words=           ideas for a name made of the person's words, and whether a store has it (shopLogo)
  GET, POST /shop/stores/{id}/kitchen           the kitchen screen: what to cook now, started, ready, busy, finished for today (shopKitchen)
No model and no paid service. Each tool has its own switch, OFF, and follows the shop's rules for places and stores."""
import base64, binascii, csv, io, os, re, secrets, zipfile
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_cook as CK, shop_kinds_start as KS, shop_stock as K
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop-store-tools"]); I, ST, O, P, LN = S.ShopItem, S.ShopStore, S.ShopOrder, S.ShopOrderPart, S.ShopOrderLine
WRITE = write_limit("shop")
PARTS = {"shopPhotos": ("Products from many photos", "A store adds many photos at once, and the photos are sorted into products.", "Who sells"),
         "shopList": ("Products from a list", "A store brings in its products from Excel or CSV.", "Who sells"),
         "shopLogo": ("Name and logo", "A store finds a name and makes its own logo.", "Who sells"),
         "shopKitchen": ("Kitchen screen", "Kitchens see what to cook next and say when it is ready.", "Who sells")}
for _k, _v in PARTS.items(): SA.PARTS.setdefault(_k, _v); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop-shop", "normal", [SA.MASTER]))


# ---------------------------------------------------------------- kinds
def opened(db: Session) -> list[str]:
    """Kinds the law licenses (medicine) are closed until a person in admin opens them: KV shop/openKinds {ids}."""
    r = db.get(M.KV, ("shop", "openKinds")); return list((r.value or {}).get("ids") or []) if r else []

@router.get("/shop/store-kinds")
def store_kinds(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u); return [{k: v for k, v in s.items() if k not in ("part", "closed")} for s in KS.STORES if (not s.get("part") or B.on(db, u, s["part"])) and (not s.get("closed") or s["id"] in opened(db))]

@router.get("/shop/kinds/{kid}/asks")
def asks(kid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k = db.get(S.ShopKind, kid)
    if not k or not k.active: raise HTTPException(404, "Not found")
    return {"asks": KS.asks_of(db, kid), "needs": KS.needs_of(db, kid)}


# ---------------------------------------------------------------- what is left to set up after opening (vibeloop8 UX, shopSetupList OFF)
SA.PARTS.setdefault("shopSetupList", ("Store set-up list", "After opening, the owner sees what is still missing: photo and name, hours, delivery area, first products, payout details.", "Who sells"))
BASE["features"].setdefault("shopSetupList", False); META.setdefault("shopSetupList", ("core", "vibeloop8", "normal", [SA.MASTER]))
SA.PARTS.setdefault("shopSetupReview", ("Store set-up summary", "Before sending a new store, the last page has an Edit link next to every answer.", "Who sells"))
BASE["features"].setdefault("shopSetupReview", False); META.setdefault("shopSetupReview", ("core", "vibeloop8", "normal", [SA.MASTER]))

def setup_list(db: Session, s: S.ShopStore, u: M.User) -> list[dict]:
    """Each line from the store's own data. Delivery area only for a store with Quick; payout details only for the owner, whose own they are."""
    live = int(db.scalar(select(func.count()).select_from(I).where(I.store_id == s.id, I.state == "live")) or 0); every = int(db.scalar(select(func.count()).select_from(I).where(I.store_id == s.id)) or 0)
    from .shop_zones import area
    out = [{"key": "look", "done": bool(s.name and (s.logo or s.banner)), "to": "ShopStoreSettings"}, {"key": "hours", "done": any(bool(v) for v in (s.hours or {}).values()), "to": "ShopStoreSettings"}]
    if "quick" in (s.services or []): out.append({"key": "area", "done": s.self_delivery is not None and (s.quick_km is not None or bool((s.settings or {}).get("quickPins")) or area(db, s)["staff"]), "to": "ShopStoreSettings"})
    out.append({"key": "items", "done": live > 0, "waiting": every > live, "to": "ShopStoreProducts" if every else "ShopStoreAdd"})
    if s.owner_id == u.id:
        from .payouts import CreatorKyc
        y = db.get(CreatorKyc, u.id); out.append({"key": "payout", "done": bool(y and y.status == "verified"), "waiting": bool(y and y.status == "pending"), "again": bool(y and y.status == "rejected"), "to": "PayoutDetails"})
    return out

@router.get("/shop/stores/{sid}/setup")
def setup(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "manager")
    if not B.on(db, u, "shopSetupList", s): raise HTTPException(404, "Not available")
    xs = setup_list(db, s, u); return {"items": xs, "done": sum(x["done"] for x in xs), "of": len(xs)}

# ---------------------------------------------------------------- today
@router.get("/shop/stores/{sid}/today")
def today(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only what this person's work may see: money for the owner, the manager and the accounts."""
    from datetime import datetime
    s = B.store_of(db, u, sid); role = B.role_in(db, u, s); start = int(datetime.now(B.IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
    has = lambda *r: role in ("owner", "manager", *r); paid = O.pay_state.in_(("none", "paid", "back_part", "back_all")); out: dict = {"role": role}
    if has("orders", "help", "accounts"):
        n = dict(db.execute(select(P.state, func.count()).join(O, O.id == P.order_id).where(P.store_id == sid, paid, O.way != "outside", P.state.not_in(S.OVER)).group_by(P.state)).all())
        out |= {"new": n.get("placed", 0), "toPack": n.get("accepted", 0), "ready": n.get("packed", 0), "onTheWay": n.get("picked_up", 0), "cameBack": n.get("came_back", 0),
                "problems": db.scalar(select(func.count()).select_from(S.ShopProblem).join(P, P.id == S.ShopProblem.part_id).where(P.store_id == sid, S.ShopProblem.state.in_(("open", "staff"))))}
    if has("orders", "help"):
        from .shop_book_more import on_page
        out |= on_page(db, u, s)
    if has("accounts"):
        t = db.execute(select(func.count(), func.sum(P.total)).join(O, O.id == P.order_id).where(P.store_id == sid, paid, O.way != "outside", P.at >= start, P.state.not_in(("refused", "cancelled")))).one(); out |= {"orders": t[0], "sold": int(t[1] or 0)}
    if has("stock", "products", "orders"):
        T = S.ShopStock; w = (T.store_id == sid, T.low_at.isnot(None), T.on_hand - T.held <= T.low_at, I.state == "live")
        out["low"] = [{"productId": r.product_id, "variantId": r.variant_id or None, "name": t, "left": r.on_hand - r.held} for r, t in db.execute(select(T, M.Product.title).join(I, I.product_id == T.product_id).join(M.Product, M.Product.id == T.product_id).where(*w).order_by(T.on_hand - T.held, T.id).limit(5))]
    if has("products", "stock"): out["products"] = {k: v for k, v in db.execute(select(I.state, func.count()).where(I.store_id == sid).group_by(I.state))}
    out["tools"] = [k for k in (*PARTS, "shopRaji", "shopLinks", "shopOffers", "shopBranches", "shopWallet", "shopCombos", "shopBulk") if B.on(db, u, k, s)]
    from .shop_place import today as more
    return {**out, **more(db, u, s, role)}


# ---------------------------------------------------------------- photos
MOST = 60
class UrlsIn(BaseModel): urls: list[str] = Field(min_length=1, max_length=MOST)

def _mark(img) -> tuple[list[float], int]:
    """A photo's look in a few numbers: how much of each colour is in its middle, and where it gets lighter from left to right."""
    from PIL import ImageOps
    i = ImageOps.exif_transpose(img).convert("RGB"); w, h = i.size; mid = i.crop((w // 6, h // 6, w - w // 6, h - h // 6)).resize((32, 32)); c = [0.0] * 64
    for r, g, b in mid.getdata(): c[(r >> 6) * 16 + (g >> 6) * 4 + (b >> 6)] += 1 / 1024
    g = list(i.convert("L").resize((9, 8)).getdata()); bits = 0
    for y in range(8):
        for x in range(8): bits = bits * 2 + (g[y * 9 + x] > g[y * 9 + x + 1])
    return c, bits

def alike(a: tuple, b: tuple) -> float:
    """1 = the same photo, 0 = nothing in common."""
    return 0.75 * sum(min(x, y) for x, y in zip(a[0], b[0])) + 0.25 * (1 - min(32, (a[1] ^ b[1]).bit_count()) / 32)

def groups(marks: list) -> list[list[int]]:
    """Photos are taken product after product: each one goes to the group before it, or to an earlier one it looks much more like. Never guessed beyond that."""
    out: list[list[int]] = []
    for n, m in enumerate(marks):
        if m is None: out.append([n]); continue
        best = max(((max(alike(m, marks[i]) for i in g if marks[i] is not None) if any(marks[i] is not None for i in g) else 0) + (0.06 if k == len(out) - 1 else 0), -k) for k, g in enumerate(out)) if out else (0, 0)
        if best[0] >= 0.72 and len(out[-best[1]]) < 10: out[-best[1]].append(n)
        else: out.append([n])
    return out

@router.post("/shop/stores/{sid}/photos/sort")
def sort_photos(sid: str, b: UrlsIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from PIL import Image
    from . import image_limits, magic_edit as ME, render  # noqa: F401  image_limits: a picture that is too big is refused
    s = B.store_of(db, u, sid, "products"); B.need(db, u, "shopPhotos", s); urls = list(dict.fromkeys(b.urls)); marks = []
    for x in urls:
        if ME._own(db, u, x).kind != "image": raise HTTPException(400, "Choose photos")
        path = render.path_of(x)
        try:
            with Image.open(path) as i: i.draft("RGB", (320, 320)); marks.append(_mark(i))
        except Exception: marks.append(None)      # can't be read: its own group, the person decides
        finally: render.release(path)
    return {"groups": [[urls[i] for i in g] for g in groups(marks)]}

BACK = {"white": (255, 255, 255), "grey": (238, 240, 244), "yellow": (255, 205, 104), "blue": (214, 228, 255), "green": (216, 240, 222), "pink": (255, 222, 230)}
class LookIn(BaseModel):
    url: str = Field(max_length=200, pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$"); back: Literal["white", "grey", "yellow", "blue", "green", "pink", "own"] = "white"; bright: bool = False

def on_colour(cut, rgb: tuple[int, int, int], side: int = 1200):
    """The cut product in the middle of a plain square, as big as fits, with a soft shadow under it."""
    from PIL import Image, ImageDraw, ImageFilter
    c = cut.convert("RGBA"); k = side * 0.82 / max(c.size); c = c.resize((max(1, round(c.width * k)), max(1, round(c.height * k)))); out = Image.new("RGB", (side, side), rgb); x, y = (side - c.width) // 2, (side - c.height) // 2
    sh = Image.new("L", (side, side), 0); ImageDraw.Draw(sh).ellipse((x + c.width * 0.08, y + c.height - side * 0.03, x + c.width * 0.92, y + c.height + side * 0.03), fill=70); out.paste(tuple(int(v * 0.55) for v in rgb), mask=sh.filter(ImageFilter.GaussianBlur(side * 0.015)))
    out.paste(c, (x, y), c); return out

@router.post("/shop/stores/{sid}/photos/look")
def look(sid: str, b: LookIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    """A new picture; the first one stays. Brighter lifts the light of the whole photo and leaves the colours in their balance."""
    from PIL import Image, ImageEnhance, ImageOps
    from . import image_limits, magic_edit as ME, render, social_more as SM, storage  # noqa: F401
    s = B.store_of(db, u, sid, "products"); B.need(db, u, "shopPhotos", s); mf = ME._own(db, u, b.url)
    if mf.kind != "image": raise HTTPException(400, "Choose a photo")
    if b.back == "own" and not b.bright: return {"url": b.url}
    if not SM._cutting.acquire(timeout=10): raise HTTPException(503, "Busy just now. Please try again in a moment")
    path, tmp = None, os.path.join(render.media_dir(), f"shoplook-{secrets.token_hex(6)}.jpg"); cut = tmp + ".a.png"; own = tmp + ".b.png"
    try:
        path = render.path_of(b.url)
        if not path: raise HTTPException(404, "This photo isn't here any more")
        with Image.open(path) as i: img = ImageOps.exif_transpose(i).convert("RGB"); img.thumbnail((1600, 1600))
        if b.back != "own":
            img.save(own)
            if not SM.cut_out(own_array(own), cut, 1400, file=SM.cut_file(db, u)): raise HTTPException(422, "The product doesn't stand out in this photo. Take it on a plain table, or keep the photo as it is")
            with Image.open(cut) as c: img = on_colour(c, BACK[b.back])
        if b.bright: img = ImageEnhance.Brightness(img).enhance(1.12)
        img.save(tmp, "JPEG", quality=90)
    finally:
        SM._cutting.release(); render.release(path)
        for x in (cut, own):
            if os.path.isfile(x): os.unlink(x)
    _, url = render._new_media(db, u.id, tmp, "image", "image/jpeg", "jpg", mf); db.commit(); name = url.split("/")[-1]; storage.commit(os.path.join(render.media_dir(), name), name, "image/jpeg"); return {"url": url}

def own_array(path: str):
    import cv2
    return cv2.imread(path, cv2.IMREAD_COLOR)


# ---------------------------------------------------------------- one sentence
MONEY = r"(?:₹|\brs\.?|\binr)\s?(\d[\d,]{0,9}(?:\.\d{1,2})?)|\b(\d[\d,]{0,9}(?:\.\d{1,2})?)\s?(?:rupees?|/-)"
SIZE = re.compile(r"\b(\d+(?:\.\d+)?)\s?(kg|kgs|kilos?|g|gms?|grams?|ml|l|ltrs?|lit(?:er|re)s?|m|metres?|meters?|pieces?|pcs|packets?|packs?)\b", re.I)
WAS = re.compile(r"\b(?:mrp|printed price|was|instead of|before)\s*(?:is|of|:)?\s*(?:" + MONEY + r"|(\d[\d,]{0,9}))", re.I)
COUNT = re.compile(r"\b(?:stock|have) ?(?:(?:is|of|:) ?)?(\d{1,6})\b|\b(\d{1,6}) ?(?:in stock|left)\b|(?<=,) ?(\d{1,6}) ?(?:packets?|pieces?|pcs|boxes|bottles) ?(?=,|$)", re.I)      # pieces only where they stand alone: "..., 10 packets"
def paise(t: str) -> int: return round(float(t.replace(",", "")) * 100)

def read(text: str) -> dict:
    """The fields that stand in the sentence, and what is still missing. A number is copied, never worked out."""
    t = " ".join(text.split()); out: dict = {}
    def take(rx) -> str | None:
        nonlocal t
        m = re.search(rx, t, re.I) if isinstance(rx, str) else rx.search(t)
        if not m: return None
        t = (t[:m.start()] + " , " + t[m.end():]); return next((g for g in m.groups() if g), None)
    if v := take(WAS): out["was"] = paise(v)
    if v := take(MONEY): out["price"] = paise(v)
    if re.search(r"\bno returns?\b", t, re.I): out["noReturn"] = True; t = re.sub(r"\bno returns?\b", " , ", t, flags=re.I)
    t = " ".join(t.split())
    if c := COUNT.search(t): out["stock"] = int(next(g for g in c.groups() if g)); t = t[:c.start()] + " , " + t[c.end():]
    if m := SIZE.search(t): out["unit"] = " ".join(m[0].split()); t = t[:m.start()] + " , " + t[m.end():]
    t = " ".join(t.split())
    parts = [p for p in (re.sub(r"^(?:i (?:sell|have|make)|my|we (?:sell|make)|add) |\b(?:for|at|only|each|per|price|is)$", "", x.strip(" .-"), flags=re.I).strip(" .-") for x in t.split(",")) if len(p) > 1]
    if parts: out["name"] = parts[0][:1].upper() + parts[0][1:120]
    if parts[1:]: out["about"] = ". ".join(p[:1].upper() + p[1:] for p in parts[1:])[:600]
    if out.get("was") and out.get("price") and out["was"] < out["price"]: del out["was"]
    return {**out, "missing": [k for k in ("name", "price") if not out.get(k)]}

class ReadIn(BaseModel): text: str = Field(min_length=3, max_length=600)
@router.post("/shop/stores/{sid}/products/read")
def read_it(sid: str, b: ReadIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "products"); B.need(db, u, "shopRaji", s); out = read(b.text); words = set(re.findall(r"[a-z]{3,}", b.text.lower()))
    hit = sorted(((len(words & set(re.findall(r"[a-z]{3,}", k.name.lower()))), "." in k.id, k.id) for k in db.scalars(select(S.ShopKind).where(S.ShopKind.active.is_(True)))), reverse=True)
    if hit and hit[0][0] and (len(hit) < 2 or hit[0][:2] != hit[1][:2]): out["kindId"] = hit[0][2]      # only when one kind fits best
    return out


# ---------------------------------------------------------------- a list
COLUMNS = {"name": ("name", "product", "product name", "item", "item name", "title"), "price": ("price", "selling price", "sale price", "rate", "sp"), "was": ("mrp", "printed price", "old price"), "stock": ("stock", "qty", "quantity", "in stock", "pieces"),
           "unit": ("unit", "size", "pack", "weight"), "brand": ("brand",), "barcode": ("barcode", "ean", "upc"), "sku": ("sku", "code", "item code", "product code"), "hsn": ("hsn", "hsn code"), "about": ("about", "description", "details"), "gst": ("gst", "gst %", "tax", "tax %")}
ROWS, BIG = 200, 2_000_000

def _sheet(raw: bytes) -> list[list[str]]:
    """The first sheet of an .xlsx as plain words. Formulas, pictures and links in it are not used."""
    import xml.etree.ElementTree as ET
    N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    def part(z, name):
        i = z.getinfo(name)
        if i.file_size > 20_000_000: raise ValueError
        x = z.read(name)
        if b"<!DOCTYPE" in x or b"<!ENTITY" in x: raise ValueError
        return ET.fromstring(x)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist(); sh = ["".join(t.text or "" for t in si.iter(N + "t")) for si in part(z, "xl/sharedStrings.xml").iter(N + "si")] if "xl/sharedStrings.xml" in names else []
        first = sorted((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=lambda n: int(re.search(r"(\d+)\.xml", n)[1]))[0]; out = []
        for row in part(z, first).iter(N + "row"):
            cells: list[str] = []
            for c in row.iter(N + "c"):
                at = 0
                for ch in re.match(r"[A-Z]*", c.get("r") or "")[0]: at = at * 26 + ord(ch) - 64
                if at > 60: break
                while len(cells) < (at or len(cells) + 1) - 1: cells.append("")
                v = c.find(N + "v"); t = c.get("t"); cells.append("".join(x.text or "" for x in c.iter(N + "t")) if t == "inlineStr" else sh[int(v.text)] if t == "s" and v is not None else (v.text or "") if v is not None else "")
            out.append(cells)
            if len(out) > ROWS + 20: break
        return out

def _csv(raw: bytes) -> list[list[str]]:
    for enc in ("utf-8-sig", "utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252"):
        try: t = raw.decode(enc); break
        except UnicodeDecodeError: t = ""
    head = t[:2000]; sep = max(",;\t", key=head.count); return [r for _, r in zip(range(ROWS + 20), csv.reader(io.StringIO(t), delimiter=sep))]

def rows_of(table: list[list[str]]) -> dict:
    """The line with the names of the columns is found by its words. A row with something wrong says what, and stays on the page to be put right."""
    key = lambda x: next((k for k, w in COLUMNS.items() if " ".join(re.sub(r"[^a-z% ]", " ", str(x).lower()).split()) in w), None)
    top = next((i for i, r in enumerate(table[:10]) if "name" in (ks := [key(c) for c in r]) and len([k for k in ks if k]) >= 2), None)
    if top is None: raise HTTPException(422, "The list needs a line with the names of the columns, for example: Name, Price, Stock")
    cols = [key(c) for c in table[top]]; out = []
    for r in table[top + 1:]:
        v: dict = {}; bad = []
        for k, c in zip(cols, r):
            c = " ".join(str(c or "").split())
            if not k or not c or k in v: continue
            if k in ("price", "was"):
                m = re.fullmatch(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?|\d{1,3}(?:,\d{2,3})*,\d{3}(?:\.\d{1,2})?)\s*(?:/-)?", c, re.I)
                if m: v[k] = paise(m[1])
                else: bad.append(f"{'Price' if k == 'price' else 'MRP'}: {c[:20]}")
            elif k == "stock":
                if re.fullmatch(r"\d{1,6}(\.0+)?", c): v[k] = int(float(c))
                else: bad.append(f"Stock: {c[:20]}")
            elif k == "gst":
                m = re.fullmatch(r"(\d{1,2}(?:\.\d{1,2})?)\s*%?", c)
                if m: n = float(m[1]); v["gstBps"] = round((n * 100 if 0 < n < 1 and "%" not in c else n) * 100)      # Excel keeps 5% as 0.05
                else: bad.append(f"GST: {c[:20]}")
            elif k in ("barcode", "hsn"):
                c = re.sub(r"\.0+$", "", c)
                if c.isdigit() and len(c) <= (14 if k == "barcode" else 8): v[k] = c
                else: bad.append(f"{'Barcode' if k == 'barcode' else 'HSN'}: {c[:20]}")      # Excel writes long numbers as 8.9E+12: said, not guessed
            else: v[k] = c[:{"name": 120, "about": 4000, "unit": 30}.get(k, 60)]
        if not v and not bad: continue
        if not v.get("name"): bad.insert(0, "No name")
        if v.get("was") and v.get("price") and v["was"] < v["price"]: bad.append("The price is above the MRP")
        out.append({**v, "bad": bad})
    if not out: raise HTTPException(422, "There are no products in this list")
    return {"rows": out[:ROWS], "more": len(out) > ROWS, "columns": [k for k in cols if k]}

class ListIn(BaseModel): name: str = Field(max_length=200); data: str = Field(max_length=BIG * 4 // 3 + 8)
@router.post("/shop/stores/{sid}/list/read")
def read_list(sid: str, b: ListIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "products"); B.need(db, u, "shopList", s)
    try: raw = base64.b64decode(b.data.split(",")[-1], validate=True)
    except (binascii.Error, ValueError): raise HTTPException(422, "This file can't be read")
    if len(raw) > BIG: raise HTTPException(413, "The list is too big. Send at most 200 products at once")
    try: table = _sheet(raw) if raw[:2] == b"PK" else _csv(raw)
    except HTTPException: raise
    except Exception: raise HTTPException(422, "This file can't be read. Save it as Excel (.xlsx) or CSV")
    return rows_of(table)


# ---------------------------------------------------------------- a name
ENDS = {"food": ("Foods", "Kitchen", "Home Kitchen", "Tiffin"), "meals": ("Kitchen", "Tiffin", "Meals"), "grocery": ("Stores", "Fresh", "Mart"), "fashion": ("Weaves", "Collections", "Styles"), "craft": ("Handmade", "Crafts", "Studio"), "service": ("Services", "Care"), "": ("Stores", "House", "Corner", "Bazaar")}
@router.get("/shop/stores/{sid}/names")
def names(sid: str, words: str = Query(min_length=2, max_length=80), kind: str = Query("", max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The person's own words with the ends shops use. Says which names a store on LoopVib has already. Whether it is somebody's trade mark, we can't see: the page says so."""
    s = B.store_of(db, u, sid, "manager"); B.need(db, u, "shopLogo", s); w = [x[:1].upper() + x[1:] for x in re.findall(r"[^\W\d_][\w'’]*", words)][:3]
    if not w: raise HTTPException(422, "Write one or two words")
    from .rji_extra import allowed, config
    if not allowed(words, config(db)["notAllowed"]): raise HTTPException(422, "These words can't be used in a name")
    a = w[0]; ends = ENDS.get(kind.split(".")[0], ENDS[""]); town = (s.town or "").strip()
    ideas = list(dict.fromkeys([*(f"{' '.join(w)} {e}" for e in ends), *(f"{x} {a}" for x in ("Sri", "New") if len(w) == 1), *([f"{a} & {w[1]}"] if len(w) > 1 else []), *([f"{a} of {town}"] if town else []), f"The {a} {ends[0]}"]))[:9]
    have = {x.lower() for x in db.scalars(select(ST.name).where(func.lower(ST.name).in_([i.lower() for i in ideas]), ST.id != s.id, ST.state != "closed"))}
    return {"ideas": [{"name": i[:80], "taken": i.lower() in have} for i in ideas]}


# ---------------------------------------------------------------- the kitchen
COOK = "shopcook"      # KV (shopcook, part id) {from, minutes, ready}: no person in it; goes when the part ends
class CookIn(BaseModel): partId: str = Field(max_length=40); do: Literal["start", "ready", "undo"]; minutes: int | None = Field(None, ge=1, le=240)

def _kitchen(db: Session, u: M.User, s: S.ShopStore) -> dict:
    rows = db.execute(select(P, O).join(O, O.id == P.order_id).where(P.store_id == s.id, P.state == "accepted", O.pay_state.in_(("none", "paid", "back_part"))).order_by(P.state_at, P.id).limit(60)).all(); ids = [p.id for p, _ in rows]
    cook = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == COOK, M.KV.key.in_(ids)))} if ids else {}; lines: dict[str, list] = {}
    for l in db.scalars(select(LN).where(LN.part_id.in_(ids)).order_by(LN.id)) if ids else (): lines.setdefault(l.part_id, []).append({"name": l.name, "variant": l.variant or None, "qty": l.qty})
    items = [{"partId": p.id, "number": o.number, "at": p.state_at, "laterAt": o.later_at, "service": p.service, "lines": lines.get(p.id, []), "from": (c := cook.get(p.id) or {}).get("from"), "minutes": c.get("minutes"), "ready": c.get("ready"), "make": ((p.quote or {}).get("rules") or {}).get("make"), "first": bool(c.get("first"))} for p, o in rows]
    items.sort(key=lambda x: (2 if x["ready"] else -1 if x["first"] else 1 if x["laterAt"] and x["laterAt"] > M.now_ms() + 2 * B.HOUR else 0, x["laterAt"] or x["at"]))
    menu = [{"productId": i.product_id, "name": t, "finished": st is not None and st.on_hand - st.held <= 0} for i, t, st in db.execute(select(I, M.Product.title, S.ShopStock).join(M.Product, M.Product.id == I.product_id).outerjoin(S.ShopStock, (S.ShopStock.product_id == I.product_id) & (S.ShopStock.variant_id == "")).where(I.store_id == s.id, I.state == "live").order_by(M.Product.title).limit(60))]
    return {"items": items, "busyMin": int((s.settings or {}).get("busyMin") or 0), "menu": menu, "canFirst": B.on(db, u, CK.FIRST, s), "limits": {**{k: CK.own(s).get(k) for k in ("most", "bigFrom", "bigHours")}, "times": t, "big": g, "making": CK._making(db, s.id) if t else 0} if (t := B.on(db, u, CK.TIME, s)) | (g := B.on(db, u, CK.BIG, s)) else None}

def _cook_store(db: Session, u: M.User, sid: str) -> S.ShopStore: s = B.store_of(db, u, sid, ("orders", "products")); B.need(db, u, "shopKitchen", s); return s
@router.get("/shop/stores/{sid}/kitchen")
def kitchen(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _kitchen(db, u, _cook_store(db, u, sid))

@router.post("/shop/stores/{sid}/kitchen")
def cook(sid: str, b: CookIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Ready is for the kitchen's own screen; the order itself moves when it is packed and photographed, as every order does."""
    s = _cook_store(db, u, sid); p = db.get(P, b.partId); now = M.now_ms()
    if not p or p.store_id != s.id: raise HTTPException(404, "Not found")
    if p.state != "accepted": raise HTTPException(409, "This order is not in the kitchen any more")
    r = kv_lock(db, COOK, p.id, {}); v = dict(r.value or {}); keep = {k: v[k] for k in ("first", "late") if v.get(k)}
    if b.do == "start": v = {**keep, "from": v.get("from") or now, "minutes": b.minutes or v.get("minutes")}
    elif b.do == "ready": v = {**v, "from": v.get("from") or now, "ready": v.get("ready") or now}
    elif v.pop("ready", None) is None: v = keep
    r.value = v; db.flush(); out = _kitchen(db, u, s); db.commit(); return out

class FirstIn(BaseModel): partId: str = Field(max_length=40); first: bool
@router.post("/shop/stores/{sid}/kitchen/first")
def first(sid: str, b: FirstIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """This order before the others. Who did it is in the log, not on the screen."""
    s = _cook_store(db, u, sid); B.need(db, u, CK.FIRST, s); p = db.get(P, b.partId)
    if not p or p.store_id != s.id: raise HTTPException(404, "Not found")
    if p.state != "accepted": raise HTTPException(409, "This order is not in the kitchen any more")
    r = kv_lock(db, COOK, p.id, {}); v = {k: x for k, x in (r.value or {}).items() if k != "first"}; r.value = {**v, **({"first": M.now_ms()} if b.first else {})}
    audit(db, u.handle, "shop.kitchen.first" if b.first else "shop.kitchen.not_first", p.id); db.flush(); out = _kitchen(db, u, s); db.commit(); return out

class LimitsIn(BaseModel): most: int | None = Field(None, ge=1, le=100_000); bigFrom: int | None = Field(None, ge=2, le=100_000); bigHours: int | None = Field(None, ge=1, le=720)
@router.put("/shop/stores/{sid}/kitchen/limits")
def limits(sid: str, b: LimitsIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The store's own numbers; empty = the admin's, or none. For new orders only."""
    s = _cook_store(db, u, sid); t, g = B.on(db, u, CK.TIME, s), B.on(db, u, CK.BIG, s); d = b.model_dump(exclude_unset=True)
    if not (t or g) or ("most" in d and not t) or (d.keys() - {"most"} and not g): raise HTTPException(404, "Not available")
    s = db.get(ST, s.id, with_for_update=True, populate_existing=True); s.settings = {**(s.settings or {}), "kitchen": {k: v for k, v in {**CK.own(s), **d}.items() if v}}; db.flush(); out = _kitchen(db, u, s); db.commit(); return out

class BusyIn(BaseModel): minutes: Literal[0, 15, 30, 45, 60]
@router.put("/shop/stores/{sid}/kitchen/busy")
def busy(sid: str, b: BusyIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = db.get(ST, _cook_store(db, u, sid).id, with_for_update=True, populate_existing=True); s.settings = {**(s.settings or {}), "busyMin": b.minutes}; db.flush(); out = _kitchen(db, u, s); db.commit(); return out

class DoneIn(BaseModel): productId: str = Field(max_length=40); finished: bool; qty: int | None = Field(None, ge=1, le=100_000); key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,60}$")
@router.put("/shop/stores/{sid}/kitchen/finished")
def finished(sid: str, b: DoneIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """"The biryani is finished": nothing more can be bought of it; what was ordered stays ordered. Back on the menu needs a number."""
    s = _cook_store(db, u, sid); i = db.get(I, b.productId)
    if not i or i.store_id != s.id: raise HTTPException(404, "Product not found")
    if not b.finished and not b.qty: raise HTTPException(422, "How many can you make?")
    r = K.rows(db, [(i.product_id, "")]).get((i.product_id, "")); held = r.held if r else 0
    K.add(db, s, i.product_id, "", held if b.finished else held + b.qty, "fixed", b.key, u.id, "kitchen"); db.flush(); out = _kitchen(db, u, s); db.commit(); return out

def _over(db: Session, o, p, was, to) -> None:
    if to != "accepted" and (r := db.get(M.KV, (COOK, p.id))): db.delete(r)
from . import shop_orders as _OR  # noqa: E402
_OR.ON_MOVE.append(_over)
