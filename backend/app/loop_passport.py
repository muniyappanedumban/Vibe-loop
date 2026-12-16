"""LoopVib Passport (owner yes 16 Dec 2026, with the Vibe Store): one passport with pages for the profile, a store, and rides with parcels. features.loopPassport, OFF.
The Creator Passport (passport.py) and the Gaming Passport (competitions.py) stay as they are and become two more pages of it in the app.

  GET /me/loop-passport?page=&storeId=          the page, my choices and which pages I have
  PUT /me/loop-passport                         {design?, who?: {page: everyone|friends|me}, money?, trips?}
  GET /me/loop-passport/file?page=&format=&look=&storeId=&own=   png, pdf or xlsx. A shared copy never has money or trips unless the person added them; own=true is the person's own full copy
  GET /users/{id}/loop-passport?page=&storeId=  when that person shows this page to me

Every number is counted from finished orders, lifts and parcels at that moment; what isn't known is left out. Nothing is stored but the person's choices (users.settings).
It never looks like an official paper: no document number, and every copy says so. Never phone, e-mail, address, number plate or what somebody bought."""
import io
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_lift as L, models_shop as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_shop_drivers import ShopJob
from .security import current_user
from .shop_times import TIMES, rule

PART = "loopPassport"; BASE["features"].setdefault(PART, False); META.setdefault(PART, ("glow", "vibeloop4", "normal", []))
router = APIRouter(tags=["profile"]); Page = Literal["profile", "store", "rides"]; Who = Literal["everyone", "friends", "me"]
NOTE = "Made by LoopVib from finished orders and trips. Not an identity document."
TITLE = {"profile": "LoopVib Passport", "store": "Store Passport", "rides": "Ride and Parcel Passport"}
LEVELS = ("Bronze", "Silver", "Gold", "Platinum")
TIMES.update({f"pass{p}{n}": (d, 1, 1_000_000, "count", f"{n} from so many {w}", "Passport") for p, w, ds in (("Me", "orders and trips", (10, 25, 100)), ("Store", "delivered orders", (50, 150, 250)), ("Ride", "trips and parcels", (10, 25, 100))) for n, d in zip(LEVELS[1:], ds)})

class Choice(BaseModel):
    design: Literal["classic", "card", "bold"] | None = None; who: dict[Page, Who] | None = None; money: bool | None = None; trips: bool | None = None

def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return u is not None and feature(db, u, "loopPassport") is True
def choice(u: M.User) -> dict:
    v = (u.settings or {}).get(PART) or {}
    return {"design": v.get("design") or "classic", "who": {p: (v.get("who") or {}).get(p, "me") for p in TITLE}, "money": v.get("money") is True, "showTrips": v.get("trips") is True}      # nobody else sees it until the person says so

def level(db: Session, kind: str, n: int, store: S.ShopStore | None = None) -> dict:
    """The admin's steps, in order even when somebody typed them the wrong way round."""
    steps = [0, *sorted(rule(db, f"pass{kind}{x}", store) or 1 for x in LEVELS[1:])]; i = max(k for k, s in enumerate(steps) if n >= s); nxt = steps[i + 1] if i < 3 else None
    return {"name": LEVELS[i], "next": LEVELS[i + 1] if nxt else None, "left": nxt - n if nxt else 0, "percent": 100 if not nxt else (n - steps[i]) * 100 // (nxt - steps[i])}

def _sum(db: Session, *cols, where): return tuple(x or 0 for x in db.execute(select(*cols).where(*where)).one())
def _first(db: Session, col, where, nth: int = 1) -> int | None: return db.scalar(select(col).where(*where).order_by(col).offset(nth - 1).limit(1))
def _stamps(rows: list[tuple[str, str, int | None]]) -> list[dict]: return [{"key": k, "name": n, "at": at} for k, n, at in rows if at]

def _bought(uid: str): return (S.ShopOrderPart.order_id == S.ShopOrder.id, S.ShopOrder.buyer_id == uid, S.ShopOrderPart.state == "delivered")
def _lifts(uid: str, parcel: bool = False): return (L.LiftOrder.person_id == uid, L.LiftOrder.state == "done", L.LiftOrder.service == "parcel" if parcel else L.LiftOrder.service != "parcel")
def _sent(uid: str): return (ShopJob.sender_id == uid, ShopJob.work == "parcels", ShopJob.state == "delivered")

def counts(db: Session, uid: str) -> dict:
    O = L.LiftOrder; orders, spent = _sum(db, func.count(S.ShopOrderPart.id), func.sum(S.ShopOrderPart.total), where=_bought(uid)); lifts, km = _sum(db, func.count(O.id), func.sum(O.km), where=_lifts(uid)); p1, km1 = _sum(db, func.count(O.id), func.sum(O.km), where=_lifts(uid, True)); p2, = _sum(db, func.count(ShopJob.id), where=_sent(uid))
    gave, = _sum(db, func.count(O.id), where=(O.driver_id == uid, O.state == "done")); brought, = _sum(db, func.count(ShopJob.id), where=(ShopJob.driver_id == uid, ShopJob.state == "delivered"))
    places, = _sum(db, func.count(func.distinct(O.district)), where=(O.person_id == uid, O.state == "done", O.district.is_not(None)))
    return {"orders": orders, "spent": spent, "lifts": lifts, "parcels": p1 + p2, "km": km + km1, "gave": gave, "brought": brought, "places": places}

def _fact(key: str, name: str, value, money: bool = False) -> dict: return {"key": key, "name": name, "value": value, **({"money": True} if money else {})}

def build(db: Session, u: M.User, page: str, store: S.ShopStore | None = None, money: bool = False, trips: bool = False) -> dict:
    from .passport import card_link
    O = L.LiftOrder; out = {"page": page, "title": TITLE[page], "note": NOTE, "trips": []}; P = S.ShopOrderPart
    if page == "store":
        if not store: raise HTTPException(404, "Not found")
        done = (P.store_id == store.id, P.state == "delivered"); n, sold = _sum(db, func.count(P.id), func.sum(P.total), where=done); items, ss, sn = _sum(db, func.count(S.ShopItem.product_id), func.sum(S.ShopItem.stars_sum), func.sum(S.ShopItem.stars_n), where=(S.ShopItem.store_id == store.id, S.ShopItem.state == "live"))
        return {**out, "name": store.name, "sub": ", ".join(x for x in (store.town,) if x), "since": store.decided_at or store.at, "link": None, "storeId": store.id, "level": level(db, "Store", n, store),
                "facts": [_fact("delivered", "Orders delivered", n), _fact("products", "Products", items), *([_fact("stars", "Stars", f"{ss / sn:.1f}")] if sn else []), *([_fact("sold", "Sold", sold, True)] if money else [])],
                "stamps": _stamps([("open", "Open on LoopVib", store.decided_at), ("order1", "First order", _first(db, P.state_at, done)), ("order100", "100 orders", _first(db, P.state_at, done, 100)), ("order1000", "1,000 orders", _first(db, P.state_at, done, 1000))])}
    c = counts(db, u.id); lift, parcel, bought = _lifts(u.id), _lifts(u.id, True), _bought(u.id); p1 = [x for x in (_first(db, O.state_at, parcel), _first(db, ShopJob.over_at, _sent(u.id))) if x]
    trip1, par1 = ("lift1", "First lift", _first(db, O.state_at, lift)), ("parcel1", "First parcel", min(p1, default=None))
    base = {**out, "name": u.name, "sub": u.handle, "since": u.created_at, "link": card_link(db, u)}
    if page == "rides":
        rows = db.scalars(select(O).where(O.person_id == u.id, O.state == "done").order_by(O.state_at.desc()).limit(10)).all() if trips else []
        return {**base, "level": level(db, "Ride", c["lifts"] + c["parcels"] + c["gave"]), "facts": [_fact("lifts", "Lifts", c["lifts"]), _fact("parcels", "Parcels", c["parcels"]), _fact("km", "Kilometres", c["km"]), _fact("places", "Places", c["places"]), *([_fact("gave", "Lifts given", c["gave"])] if c["gave"] else []), *([_fact("brought", "Deliveries made", c["brought"])] if c["brought"] else [])],
                "stamps": _stamps([trip1, par1, ("lift10", "Ten lifts", _first(db, O.state_at, lift, 10)), ("gave1", "Shared the way", _first(db, O.state_at, (O.driver_id == u.id, O.state == "done")))]), "trips": [{"from": o.from_name, "to": o.to_name, "km": o.km, "at": o.state_at, "parcel": o.service == "parcel"} for o in rows]}
    from .competitions import passport as games
    from .profile_parts import shown_numbers
    from .realtime import feature
    posts = [_fact("posts", "Posts", db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == u.id, M.Post.hidden.is_(False), M.Post.publish_at.is_(None), M.Post.audience == "public")) or 0)] if shown_numbers(u) else []
    g = games(db, u.id)["competitions"] if feature(db, u, "gamingPassport") is True else {"won": 0}
    return {**base, "level": level(db, "Me", c["orders"] + c["lifts"] + c["parcels"]), "facts": [_fact("orders", "Orders", c["orders"]), _fact("lifts", "Lifts", c["lifts"]), _fact("parcels", "Parcels", c["parcels"]), *posts, *([_fact("won", "Games won", g["won"])] if g["won"] else []), *([_fact("spent", "Spent", c["spent"], True)] if money else [])],
            "stamps": _stamps([("join", "Joined LoopVib", u.created_at), ("order1", "First order", _first(db, S.ShopOrderPart.state_at, bought)), ("order10", "Ten orders", _first(db, S.ShopOrderPart.state_at, bought, 10)), trip1, par1])}

def stores_of(db: Session, uid: str) -> list[S.ShopStore]: return list(db.scalars(select(S.ShopStore).where(S.ShopStore.owner_id == uid, S.ShopStore.state != "closed", S.ShopStore.decided_at.is_not(None)).order_by(S.ShopStore.at)))
def _store(db: Session, uid: str, sid: str) -> S.ShopStore | None: xs = stores_of(db, uid); return next((s for s in xs if s.id == sid), None) if sid else next(iter(xs), None)

@router.get("/me/loop-passport")
def mine(page: Page = "profile", storeId: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    return {**build(db, u, page, _store(db, u.id, storeId) if page == "store" else None, True, True), **choice(u), "colours": LOOK, "stores": [{"id": s.id, "name": s.name} for s in stores_of(db, u.id)]}

@router.put("/me/loop-passport")
def choose(b: Choice, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    from .private_account import fresh_settings
    fresh_settings(db, u); s = dict(u.settings or {}); had = s.get(PART) or {}; new = {k: v for k, v in b.model_dump().items() if v is not None}
    if "who" in new: new["who"] = {**(had.get("who") or {}), **new["who"]}
    s[PART] = {**had, **new}; u.settings = s; db.commit(); return choice(u)

@router.get("/users/{uid}/loop-passport")
def theirs(uid: str, page: Page = "profile", storeId: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    from .leaving import blocked_between
    from .v2common import are_friends
    t = db.get(M.User, uid)
    if not on(db, u) or not t or t.suspended or gone_for(u, t) or not on(db, t) or t.id != u.id and blocked_between(db, u.id, t.id): raise HTTPException(404, "Not found")
    c = choice(t); who = c["who"][page]
    if t.id != u.id and not (who == "everyone" or who == "friends" and are_friends(db, u.id, t.id)): raise HTTPException(404, "Not found")
    return {**build(db, t, page, _store(db, t.id, storeId) if page == "store" else None, c["money"], c["showTrips"]), "design": c["design"], "colours": LOOK}

# ---------------------------------------------------------------- the copies
#        look: page, ink, soft, accent, second colour of the ground
LOOK = {"classic": {"light": ("#FBF7EC", "#13204F", "#6B6F85", "#8A6A1E", "#F3EBD3"), "dark": ("#0F1A4B", "#F6F0DD", "#B9BEDC", "#DFC07A", "#16246A"), "glass": ("#E6ECFA", "#13204F", "#56608A", "#5A55E0", "#F6E9F4")},
        "card": {"light": ("#FFFFFF", "#14161C", "#5B6070", "#5A55E0", "#EEF0FB"), "dark": ("#14161C", "#FFFFFF", "#B4B9C8", "#9C98FF", "#22263A"), "glass": ("#EAF1FF", "#14161C", "#55607A", "#1F5FD6", "#F2EBFF")},
        "bold": {"light": ("#5A55E0", "#FFFFFF", "#E2E1FF", "#FFD66B", "#C13CA8"), "dark": ("#231B5E", "#FFFFFF", "#CFCBF5", "#FFD66B", "#5B1D52"), "glass": ("#8F8BF2", "#14161C", "#2B2E55", "#14161C", "#E7A9DA")}}

def value(f: dict) -> str:
    from .paper_files import _rs
    return _rs(f["value"]) if f.get("money") else f"{f['value']:,}" if isinstance(f["value"], int) else str(f["value"])

def draw(d: dict, design: str, look: str) -> bytes:
    """1080 wide, drawn here with our own fonts: the same in the app's share, on paper and on the web."""
    from PIL import Image, ImageDraw
    from .paper_files import _font, _wrap
    from .shop_papers import day_of
    bg, ink, soft, acc, two = LOOK[design][look]; W, X = 1080, 80; im = Image.new("RGB", (W, 4200), bg); g = ImageDraw.Draw(im); y = 80
    h = lambda c: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    if design == "bold" or look == "glass":      # a soft change of colour from the top to the foot
        a, b = h(bg), h(two)
        for i in range(4200): k = min(1, i / 1900); g.line((0, i, W, i), fill=tuple(int(p + (q - p) * k) for p, q in zip(a, b)))
    if design == "card": g.rounded_rectangle((40, 40, W - 40, 420), 48, fill=two)
    def say(t: str, size: int, col: str, bold: bool = False, x: int = X, w: int = W - 2 * X, gap: int = 10) -> None:
        nonlocal y
        for line in _wrap(t, size, w): g.text((x, y), line, font=_font(line, size), fill=col, stroke_width=1 if bold else 0, stroke_fill=col); y += int(size * 1.4)
        y += gap
    say("LoopVib", 34, acc, True, gap=0); say(d["title"], 30, soft, gap=46 if design == "classic" else 20); say(d["name"], 76 if design == "bold" else 60, ink, True, gap=0); say(d["sub"], 32, soft, gap=0); say(f"Since {day_of(d['since'])}", 28, soft, gap=40)
    y = max(y, 460) if design == "card" else y; v = d["level"]; say(v["name"], 44, acc, True, gap=6); g.rounded_rectangle((X, y, W - X, y + 20), 10, outline=soft, width=2); g.rounded_rectangle((X, y, X + max(20, int((W - 2 * X) * v["percent"] / 100)), y + 20), 10, fill=acc); y += 34; say(f"{v['left']:,} more to {v['next']}" if v["next"] else "The highest level", 26, soft, gap=36)
    col, row, top = (W - 2 * X) // 2, 150, y
    for i, f in enumerate(d["facts"]):
        x, yy = X + (i % 2) * col, top + i // 2 * row
        if design == "card": g.rounded_rectangle((x, yy, x + col - 20, yy + row - 20), 24, fill=two)
        elif design == "classic": g.line((x, yy, x + col - 30, yy), fill=acc, width=2)
        t = value(f); g.text((x + 22, yy + 14), t, font=_font(t, 46), fill=ink, stroke_width=1, stroke_fill=ink); g.text((x + 22, yy + 78), f["name"], font=_font(f["name"], 26), fill=soft)
    y = top + (len(d["facts"]) + 1) // 2 * row + 20
    if d["stamps"]:
        say("Stamps", 34, ink, True, gap=14); top, pw = y, (W - 2 * X) // 3
        for i, s in enumerate(d["stamps"][:12]):
            x, yy = X + (i % 3) * pw, top + i // 3 * 170; g.rounded_rectangle((x, yy, x + pw - 20, yy + 150), 75 if design == "classic" else 20, outline=acc, width=4); y = yy + 30
            for line in [*_wrap(s["name"], 24, pw - 70)[:2], *([day_of(s["at"])] if s["at"] else [])]: f = _font(line, 24); g.text((x + (pw - 20 - f.getlength(line)) / 2, y), line, font=f, fill=ink); y += 34
        y = top + (min(len(d["stamps"]), 12) + 2) // 3 * 170 + 20
    if d["trips"]:
        say("Trips", 34, ink, True, gap=14)
        for t in d["trips"]: say(f"{t['from']} to {t['to']}, {t['km']} km, {day_of(t['at'])}", 26, ink, gap=4)
        y += 20
    if d.get("link"):
        from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
        q = QRCode(None, QRErrorCorrectLevel.M); q.addData(d["link"]); q.make(); n = q.getModuleCount(); k = 200 // n; g.rounded_rectangle((X, y, X + k * n + 40, y + k * n + 40), 16, fill="#FFFFFF")
        for r in range(n):
            for c in range(n):
                if q.isDark(r, c): g.rectangle((X + 20 + c * k, y + 20 + r * k, X + 19 + (c + 1) * k, y + 19 + (r + 1) * k), fill="#0E1838")
        e = y + k * n + 60; y += 30; say(d["link"].split("://")[-1], 26, soft, x=X + k * n + 70, w=W - 2 * X - k * n - 70); y = max(y, e)
    say(d["note"], 24, soft); b = io.BytesIO(); im.crop((0, 0, W, min(y + 50, 4200))).save(b, "PNG", optimize=True); return b.getvalue()

def rows(d: dict) -> list[list]:
    from .shop_papers import day_of, rupees
    return [["What", "Value", "Day"], ["Name", d["name"], ""], ["Since", "", day_of(d["since"])], ["Level", d["level"]["name"], ""], *([f["name"], rupees(f["value"]) if f.get("money") else str(f["value"]), ""] for f in d["facts"]), *([f"Stamp: {s['name']}", "", day_of(s["at"]) if s["at"] else ""] for s in d["stamps"]), *([f"{'Parcel' if t['parcel'] else 'Trip'}: {t['from']} to {t['to']}", f"{t['km']} km", day_of(t["at"])] for t in d["trips"]), [d["note"], "", ""]]

@router.get("/me/loop-passport/file")
def file(page: Page = "profile", format: Literal["png", "pdf", "xlsx"] = "png", look: Literal["light", "dark", "glass"] = "light", storeId: str = Query("", max_length=40), own: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    c = choice(u); d = build(db, u, page, _store(db, u.id, storeId) if page == "store" else None, own or c["money"], own or c["showTrips"]); head = lambda e: {"Content-Disposition": f'attachment; filename="loopvib-passport-{page}.{e}"', "Cache-Control": "private, no-store"}  # noqa: E731
    if format == "xlsx":
        from .csv_safe import as_asked, sheet
        return as_asked(Response("﻿" + sheet(rows(d)), media_type="text/csv; charset=utf-8", headers=head("csv")), "xlsx")
    png = draw(d, c["design"], look)
    if format == "png": return Response(png, media_type="image/png", headers=head("png"))
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas
    r = ImageReader(io.BytesIO(png)); w, h = r.getSize(); buf = io.BytesIO(); k = Canvas(buf, pagesize=(w / 2, h / 2)); k.setTitle(d["title"]); k.setSubject(NOTE); k.drawImage(r, 0, 0, w / 2, h / 2); k.save()
    return Response(buf.getvalue(), media_type="application/pdf", headers=head("pdf"))
