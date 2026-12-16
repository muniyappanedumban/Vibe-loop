"""Print and Xerox at a nearby store (owner's yes, 16 Dec: shop page "Xerox and printing"). Table shop_prints (models_shop). Switch shopPrint under `shop`, both OFF. Nothing is paid here.
  GET  /shop/print/stores?q=|lat=&lng=       open stores that print, near a place
  GET/PUT /shop/stores/{id}/print            the store's price list (shop_stores.settings["print"]); what has no price is not offered
  POST /shop/stores/{id}/print/quote         what a job costs, worked out here, never sent by the app
  POST /shop/stores/{id}/prints {key, …}     the order; the same key again gives the same order
  GET  /shop/prints?side=mine|store&storeId= · GET /shop/prints/{id} · POST /shop/prints/{id}/{accept,refuse,printed,collect,cancel} {why?, code?}
  POST /shop/prints/{id}/open {n}            the store: a link to one file, for one opening in the next two minutes · GET /shop/print-file/{id}?t=&n=   that opening
asked → accepted · refused (store) · cancelled (customer) | accepted → printed · cancelled (store) | printed → collected (the customer's code).
The files: nobody but this store opens them, they never get a lasting link, each opening is written down, and they are deleted when the job is collected, refused or called off,
or limits.printKeepDays after they were sent. Pages and price stay. Switched OFF: no new jobs; the open ones finish."""
import hashlib, os, re, secrets, zlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S
from .config_resolver import BASE
from .crypto_store import decrypt, encrypt
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop"])
BASE["features"].setdefault("shop", False); META.setdefault("shop", ("core", "vibeloop-shop", "normal", []))
BASE["features"].setdefault("shopPrint", False); META.setdefault("shopPrint", ("core", "vibeloop-shop", "normal", ["shop"]))
DAY, OPEN_MS, MOST, TRIES = 86_400_000, 120_000, 1000, 5
PER_PAGE = ("a4Black", "a4Colour", "a3Black", "a3Colour", "photo", "scan"); EXTRA = ("spiral", "staple", "cover")      # per page, and per copy; paise
MOVES = {"asked": {"accepted": "store", "refused": "store", "cancelled": "customer"}, "accepted": {"printed": "store", "cancelled": "store"}, "printed": {"collected": "store"}}
OVER = ("refused", "cancelled", "collected")


# ---------- who, and is it on ----------
def part_on(db: Session, u: M.User | None, part: str, s: S.ShopStore | None = None) -> bool:
    """The master switch, the part, and the place (shop_admin.open_at, when that file is there)."""
    from .feature_center import may
    if not (may(db, u, "shop") and may(db, u, part)): return False
    try: from .shop_admin import open_at
    except ImportError: return True
    return s is None or open_at(db, part, s.state_code or None, s.district or None, s.id)


def store_role(db: Session, u: M.User, sid: str, roles: tuple[str, ...]) -> S.ShopStore:
    s = db.get(S.ShopStore, sid[:40])
    if s and s.state != "closed" and (s.owner_id == u.id or db.scalar(select(S.ShopStaff.role).where(S.ShopStaff.store_id == s.id, S.ShopStaff.user_id == u.id, S.ShopStaff.role.in_(roles)))): return s
    raise HTTPException(404, "Store not found")


def store_for(db: Session, u: M.User, sid: str, part: str) -> S.ShopStore:
    """An open store, for a customer."""
    from .leaving import gone_for
    from .v2common import blocked_between
    s = db.get(S.ShopStore, sid[:40]); o = db.get(M.User, s.owner_id) if s else None
    if not s or s.state != "open" or not o or o.suspended or not part_on(db, u, part, s) or (o.id != u.id and (blocked_between(db, u.id, o.id) or gone_for(u, o))): raise HTTPException(404, "Not available at this store")
    return s


def tell(db: Session, uid: str | None, title: str, body: str, route: str, rid: str):
    """Before the commit of what it is about; the push follows the person's own choices for shop orders."""
    from .business_notify import consented
    t = db.get(M.User, uid) if uid else None
    if t and not t.suspended and consented(t, "biz_order"): db.add(M.Notice(user_id=uid, module="social", kind="biz_order", title=title[:200], body=body[:200], route=route, params={"id": rid}))


def prices(s: S.ShopStore) -> dict:
    v = (s.settings or {}).get("print") or {}; p = v.get("prices") or {}
    return {"on": v.get("on") is True, "prices": {k: p.get(k) for k in (*PER_PAGE, *EXTRA)}}


def keep_days(db: Session) -> int:
    from .user_app import setting
    return max(1, min(int(setting(db, "limits.printKeepDays") or 7), 30))


# ---------- the store's list ----------
@router.get("/shop/stores/{sid}/print")
def offered(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    try: s = store_role(db, u, sid, ("manager", "orders")); mine = True
    except HTTPException: s = store_for(db, u, sid, "shopPrint"); mine = False
    p = prices(s)
    if not mine and not p["on"]: raise HTTPException(404, "Not available at this store")
    return {"store": {"id": s.id, "name": s.name}, "mine": mine, **p, "keepDays": keep_days(db)}


class PricesIn(BaseModel):
    on: bool
    prices: dict[Literal["a4Black", "a4Colour", "a3Black", "a3Colour", "photo", "scan", "spiral", "staple", "cover"], int | None]


@router.put("/shop/stores/{sid}/print")
def put_prices(sid: str, b: PricesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = store_role(db, u, sid, ("manager",))
    if b.on and not part_on(db, u, "shopPrint", s): raise HTTPException(404, "Not available")
    if any(v is not None and not 0 <= v <= 1_000_000 for v in b.prices.values()): raise HTTPException(400, "A price is between ₹0 and ₹10,000")
    if b.on and not any(b.prices.get(k) is not None for k in PER_PAGE): raise HTTPException(400, "Add the price of at least one kind of page")
    s = db.get(S.ShopStore, s.id, with_for_update=True, populate_existing=True); s.settings = {**(s.settings or {}), "print": {"on": b.on, "prices": {k: v for k, v in b.prices.items() if v is not None}}}
    audit(db, u.handle, "shop.print.prices", f"{s.id} {'on' if b.on else 'off'}"); db.commit(); return {"store": {"id": s.id, "name": s.name}, "mine": True, **prices(s), "keepDays": keep_days(db)}


@router.get("/shop/print/stores")
def stores(q: str = Query("", max_length=60), lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """By town, district or PIN, or within about 25 km of a place the person sent for this one question."""
    if not part_on(db, u, "shopPrint"): raise HTTPException(404, "Not available")
    t = q.strip().lower(); w = select(S.ShopStore).where(S.ShopStore.state == "open", S.ShopStore.owner_id != u.id, S.ShopStore.settings["print"]["on"].as_boolean().is_(True))
    if lat is not None and lng is not None: w = w.where(S.ShopStore.lat.between(lat - .23, lat + .23), S.ShopStore.lng.between(lng - .25, lng + .25))
    elif len(t) >= 2: w = w.where(or_(func.lower(S.ShopStore.town) == t, func.lower(S.ShopStore.district) == t, S.ShopStore.pin == t))
    else: return {"items": []}
    out = []
    for s in db.scalars(w.order_by(S.ShopStore.name).limit(100)):
        try: store_for(db, u, s.id, "shopPrint")
        except HTTPException: continue
        p = prices(s)["prices"]; out.append({"id": s.id, "name": s.name, "town": s.town, "from": min((p[k] for k in PER_PAGE if p[k] is not None), default=None)})
    return {"items": out}


def count_pages(data: bytes) -> int | None:
    """Pages of a PDF, or None when it can't be read (locked, damaged): then the person's own number counts and the shop checks it."""
    if not data.startswith(b"%PDF") or b"/Encrypt" in data: return None
    page = re.compile(rb"/Type\s*/Page(?![A-Za-z])"); n = len(page.findall(data))
    left = 20_000_000      # unpacked at most, so a small file can't fill the memory
    for m in re.finditer(rb"/ObjStm\b.{0,400}?stream\r?\n", data, re.S):      # newer PDFs pack their page list
        if left <= 0: return None
        try: out = zlib.decompressobj().decompress(data[m.end():], left)
        except zlib.error: continue
        left -= len(out); n += len(page.findall(out))
    return n or None


class FileIn(BaseModel):
    media: str | None = Field(default=None, max_length=80)      # none for copying and scanning: the paper is brought to the store
    pages: int = Field(default=1, ge=1, le=MOST); copies: int = Field(default=1, ge=1, le=200)
    colour: bool = False; sides: Literal["one", "both"] = "one"

class JobIn(BaseModel):
    job: Literal["print", "copy", "scan", "photo"] = "print"; files: list[FileIn] = Field(min_length=1, max_length=5)
    paper: Literal["a4", "a3"] = "a4"; binding: Literal["spiral", "staple"] | None = None; cover: bool = False; note: str = Field(default="", max_length=300)

class OrderIn(JobIn): key: str = Field(pattern=r"^[\w-]{8,60}$"); total: int | None = None      # what the person saw: another price since then is said first


def _file(db: Session, u: M.User, job: str, x: FileIn) -> tuple[M.MediaFile | None, int]:
    from . import routes_media as RM, storage
    from .media_publish import private_use
    if job in ("copy", "scan"):
        if x.media: raise HTTPException(400, "For this one you bring the paper to the store")
        return None, x.pages
    n = RM.NAME_RE.match(x.media[7:]) if (x.media or "").startswith("/media/") else None; f = db.get(M.MediaFile, n[1]) if n else None
    if not f or f.owner_id != u.id: raise HTTPException(400, "Add the file to print")
    if f.mime not in (("image/jpeg", "image/png") if job == "photo" else ("application/pdf", "image/jpeg", "image/png")): raise HTTPException(415, "Use a PDF, JPG or PNG. Save other files as PDF first")
    if f.scan_status == "blocked": raise HTTPException(400, "This file can't be used")
    if f.public or private_use(db, f): raise HTTPException(409, "Add the file again for this job")      # it is deleted afterwards: never one that is used somewhere else
    if f.mime != "application/pdf": return f, 1
    name = x.media[7:]; path = storage.inside(RM.MEDIA_DIR, name); data = None
    if path and os.path.isfile(path):
        with open(path, "rb") as h: data = h.read()
    elif storage.is_s3() and (got := storage.open_stream(name)): data = b"".join(got[0])
    pages = (count_pages(data) if data else None) or x.pages
    if pages > MOST: raise HTTPException(413, f"Up to {MOST} pages in one file")
    return f, pages


def work_out(p: dict, b: JobIn, pages: list[int]) -> dict:
    """The lines and the total, from the store's own prices. A part without a price is refused, never free by mistake."""
    def rate(k, what):
        if p.get(k) is None: raise HTTPException(409, f"This store doesn't offer {what}")
        return p[k]
    lines = []; word = {"print": "Printing", "copy": "Copying", "scan": "Scanning", "photo": "Photo print"}[b.job]
    for x, n in zip(b.files, pages):
        plain = b.job in ("photo", "scan"); kind = f"{b.paper.upper()} {'colour' if x.colour else 'black'}"
        each = rate(b.job if plain else f"{b.paper}{'Colour' if x.colour else 'Black'}", {"photo": "photo prints", "scan": "scanning"}.get(b.job, kind))
        lines.append({"title": word if plain else f"{word}, {kind}{', both sides' if x.sides == 'both' else ''}", "qty": n * x.copies, "price": each})
    sets = sum(x.copies for x in b.files)
    if b.job != "scan":
        if b.binding: lines.append({"title": {"spiral": "Spiral binding", "staple": "Stapled"}[b.binding], "qty": sets, "price": rate(b.binding, "this binding")})
        if b.cover: lines.append({"title": "Plastic cover", "qty": sets, "price": rate("cover", "a cover")})
    return {"pages": pages, "lines": lines, "total": sum(x["qty"] * x["price"] for x in lines)}


def _worked(db: Session, u: M.User, sid: str, b: JobIn):
    s = store_for(db, u, sid, "shopPrint"); p = prices(s)
    if not p["on"]: raise HTTPException(404, "Not available at this store")
    got = [_file(db, u, b.job, x) for x in b.files]; ids = [f.id for f, _ in got if f]
    if len(set(ids)) != len(ids): raise HTTPException(409, "This file is added twice. Choose more copies instead")
    return s, got, work_out(p["prices"], b, [n for _, n in got])


@router.post("/shop/stores/{sid}/print/quote")
def quote(sid: str, b: JobIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _worked(db, u, sid, b)[2]


def view(db: Session, r: S.ShopPrint, u: M.User, store: bool) -> dict:
    s = db.get(S.ShopStore, r.store_id); c = db.get(M.User, r.user_id) if store and r.user_id else None
    return {"id": r.id, "store": {"id": s.id, "name": s.name, "address": s.address}, "with": (c.name or c.handle) if c else None, "job": r.job, "state": r.state, "why": r.why, "at": r.at, "stateAt": r.state_at, "lines": r.lines, "total": r.total,
            "paper": r.paper, "binding": r.binding, "cover": r.cover, "note": r.note, "files": [{k: f.get(k) for k in ("name", "pages", "copies", "colour", "sides")} for f in r.files or []], "filesGone": r.gone_at, "opened": r.opened,
            "code": decrypt(r.code) if not store and r.state == "printed" and r.code else None,
            "moves": [k for k, who in MOVES.get(r.state, {}).items() if who == ("store" if store else "customer")], "canOpen": store and r.state in ("accepted", "printed") and bool(r.files) and r.job in ("print", "photo") and not r.gone_at}


@router.post("/shop/stores/{sid}/prints")
def order(sid: str, b: OrderIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .kvutil import kv_lock
    from .routes_meetings import check_words
    from .routes_trust import assert_not_restricted
    kv_lock(db, "shopprint_once", u.id, {})      # two taps at once: the second waits and finds the first one's job
    if old := db.scalar(select(S.ShopPrint).where(S.ShopPrint.user_id == u.id, S.ShopPrint.key == b.key)): db.commit(); return view(db, old, u, False)
    assert_not_restricted(u); s, got, w = _worked(db, u, sid, b); note = b.note.strip()
    if s.owner_id == u.id: raise HTTPException(400, "That's your own store")
    if note: check_words(loose=(note,))
    if b.total is not None and b.total != w["total"]: raise HTTPException(409, "The price changed. Please look again")
    used = {x.get("mediaId") for fs in db.scalars(select(S.ShopPrint.files).where(S.ShopPrint.user_id == u.id, S.ShopPrint.gone_at.is_(None))) for x in fs or []}
    if any(f and f.id in used for f, _ in got): raise HTTPException(409, "You already sent this file. See your print jobs")
    files = [{"mediaId": f.id if f else None, "url": x.media if f else None, "name": ((f.name if f else None) or "File")[:80], "pages": n, "copies": x.copies, "colour": x.colour, "sides": x.sides} for x, (f, n) in zip(b.files, got)]
    r = S.ShopPrint(store_id=s.id, user_id=u.id, key=b.key, job=b.job, files=files, lines=w["lines"], total=w["total"], paper=b.paper, binding=b.binding, cover=b.cover, note=note, code=encrypt(f"{secrets.randbelow(10**6):06d}"), state="asked")
    db.add(r); db.flush(); tell(db, s.owner_id, "New print job", f"{sum(n for _, n in got)} pages for {s.name}", "ShopPrints", r.id)
    audit(db, u.handle, "shop.print.order", r.id); db.commit(); return view(db, r, u, False)


@router.get("/shop/prints")
def jobs(side: Literal["mine", "store"] = "mine", storeId: str = Query("", max_length=40), before: int | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(S.ShopPrint).where(S.ShopPrint.store_id == store_role(db, u, storeId, ("manager", "orders")).id if side == "store" else S.ShopPrint.user_id == u.id)
    if before: q = q.where(S.ShopPrint.at < before)
    rows = db.scalars(q.order_by(S.ShopPrint.at.desc()).limit(31)).all(); return {"items": [view(db, r, u, side == "store") for r in rows[:30]], "more": len(rows) > 30}


def _mine(db: Session, u: M.User, pid: str, lock: bool = False) -> tuple[S.ShopPrint, bool]:
    r = db.get(S.ShopPrint, pid[:40], **({"with_for_update": True, "populate_existing": True} if lock else {}))
    if not r: raise HTTPException(404, "Print job not found")
    if r.user_id == u.id: return r, False
    try: store_role(db, u, r.store_id, ("manager", "orders"))
    except HTTPException: raise HTTPException(404, "Print job not found")
    return r, True


@router.get("/shop/prints/{pid}")
def one(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): r, store = _mine(db, u, pid); return view(db, r, u, store)


class MoveIn(BaseModel): why: str = Field(default="", max_length=300); code: str = Field(default="", max_length=12)

SAID = {"accepted": "{s} accepted your print job", "refused": "{s} can't do your print job", "cancelled": "{s} called off your print job", "printed": "Ready to collect at {s}", "collected": "Collected. Your files are deleted"}

@router.post("/shop/prints/{pid}/{step}")
def move(pid: str, step: Literal["accept", "refuse", "printed", "collect", "cancel", "open"], b: MoveIn | None = None, n: int = Query(0, ge=0, le=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if step == "open": return open_file(db, u, pid, n)
    from .routes_meetings import check_words
    b = b or MoveIn(); r, store = _mine(db, u, pid, lock=True); to = {"accept": "accepted", "refuse": "refused", "collect": "collected", "cancel": "cancelled"}.get(step, step); why = b.why.strip()
    if r.state == to: return view(db, r, u, store)      # tapped twice
    if MOVES.get(r.state, {}).get(to) != ("store" if store else "customer"): raise HTTPException(409, f"This print job is {r.state}")
    if store and to in ("refused", "cancelled") and len(why) < 3: raise HTTPException(400, "Write why. The customer sees it")
    if why: check_words(loose=(why,))
    if to == "collected" and r.user_id:
        tries = int((r.data or {}).get("tries") or 0)
        if tries >= TRIES: raise HTTPException(429, "Too many wrong codes. Ask the customer to open the job and write to LoopVib help")
        if not secrets.compare_digest(re.sub(r"\D", "", b.code).encode(), (decrypt(r.code) or "-").encode()):
            r.data = {**(r.data or {}), "tries": tries + 1}; db.commit(); raise HTTPException(400, "This code is not right")
    s = db.get(S.ShopStore, r.store_id); r.state, r.state_at, r.why = to, M.now_ms(), why or None
    if store: tell(db, r.user_id, SAID[to].format(s=s.name), why, "ShopPrints", r.id)
    else: tell(db, s.owner_id, "A print job was called off", s.name, "ShopPrints", r.id)
    audit(db, u.handle, f"shop.print.{to}", r.id); files = forget_files(db, r) if to in OVER else []; db.commit(); _delete(db, files)
    return view(db, r, u, store)


# ---------- the files ----------
def _sha(t: str) -> str: return hashlib.sha256(t.encode()).hexdigest()


def open_file(db: Session, u: M.User, pid: str, n: int) -> dict:
    r, store = _mine(db, u, pid, lock=True)
    if not store: raise HTTPException(403, "Only the store opens it here")
    if r.state not in ("accepted", "printed"): raise HTTPException(409, "Accept the job first" if r.state == "asked" else "These files are deleted")
    f = db.get(M.MediaFile, (r.files[n].get("mediaId") if n < len(r.files or []) else None) or "")
    if r.gone_at or not f: raise HTTPException(410, "This file is deleted")
    if f.scan_status != "clean": raise HTTPException(409, "This file is still being checked. Try again in a minute")
    t = secrets.token_urlsafe(24); r.ticket_hash = _sha(f"{n}:{t}"); r.ticket_until = M.now_ms() + OPEN_MS; r.opened = (r.opened or 0) + 1
    audit(db, u.handle, "shop.print.open", f"{r.id} {n}"); db.commit(); return {"url": f"/shop/print-file/{r.id}?n={n}&t={t}", "seconds": OPEN_MS // 1000}


@router.get("/shop/print-file/{pid}")
def file(pid: str, t: str = Query(min_length=20, max_length=60), n: int = Query(0, ge=0, le=4), db: Session = Depends(get_db)):
    """No sign-in: the browser opens it to print. The ticket was given to the store a moment ago and works once."""
    from .media_cases import _answer
    over = HTTPException(404, "This link is over. Open the file again in LoopVib"); r = db.get(S.ShopPrint, pid[:40], with_for_update=True, populate_existing=True)
    if not r or not r.ticket_hash or not secrets.compare_digest(r.ticket_hash, _sha(f"{n}:{t}")) or (r.ticket_until or 0) < M.now_ms() or r.gone_at or n >= len(r.files or []): raise over
    x = r.files[n]; f = db.get(M.MediaFile, x.get("mediaId") or "")
    if not f or f.scan_status != "clean": raise over
    r.ticket_hash = r.ticket_until = None; db.commit()
    res = _answer(f, x["url"][7:]); res.headers["Referrer-Policy"] = "no-referrer"
    if f.mime == "application/pdf": res.headers["Content-Disposition"] = 'inline; filename="print.pdf"'; del res.headers["Content-Security-Policy"]      # a sandboxed page can't show or print a PDF
    return res


def forget_files(db: Session, r: S.ShopPrint) -> list[tuple[str, str]]:
    """On the locked row; the caller commits, then calls _delete with what this gives back. Names and links go; pages and the price stay."""
    if r.gone_at: return []
    gone = [(f["mediaId"], r.user_id) for f in r.files or [] if f.get("mediaId")]
    r.files = [{k: f.get(k) for k in ("pages", "copies", "colour", "sides")} for f in r.files or []]; r.gone_at = M.now_ms(); r.ticket_hash = r.ticket_until = None; r.code = None
    return gone


def _delete(db: Session, files: list):
    from .speech import _drop
    for mid, owner in files:
        f = db.get(M.MediaFile, mid)
        if f and f.owner_id == owner and not f.public: _drop(db, f, None)


def sweep(db: Session) -> int:
    """Files sent longer ago than the days the admin set, whatever the state. Runs with the switch off too."""
    edge = M.now_ms() - keep_days(db) * DAY; n = 0
    for pid in db.scalars(select(S.ShopPrint.id).where(S.ShopPrint.gone_at.is_(None), S.ShopPrint.at < edge).limit(500)).all():
        r = db.get(S.ShopPrint, pid, with_for_update=True, populate_existing=True); gone = forget_files(db, r)
        if r.state in ("asked", "accepted"): r.state, r.state_at, r.why = "cancelled", M.now_ms(), "Nobody finished it in time"; tell(db, r.user_id, "Your print job ended", "Your files are deleted", "ShopPrints", r.id)
        db.commit(); _delete(db, gone); n += 1
    return n
