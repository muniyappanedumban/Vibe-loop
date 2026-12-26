"""Other brands in the shop (owner 16 Dec, 14:15): only a link and a promotion. features.shopBrands under `shop`, OFF.

A brand is a partner or external brand of the Promotion Centre (brands.py); a partner with a website is shown with that link as soon as it is
on (vibeloop2's desk "Other brands"); a card adds its kind, words, pictures, app pages, places and days. An advertiser's brand is shown only with a card. Never one of our own brands.
Nothing is installed, ordered or counted for the brand: we know how often its card was shown and tapped, as numbers for a day, never who.
  buyer   GET /shop/brands?q&kind&cursor        GET /shop/brands/{id}        POST /shop/brands/{id}/tap?platform=android|ios|web -> {url}        GET and PUT /shop/brands/me
  staff   GET /admin/shop-brands                all brands with their card, state, last look at each address, shown and tapped by day
          PUT /admin/shop-brands/{id}           the card (CardIn); it waits for a second person
          POST /admin/shop-brands/{id}/approve | stop | check
Each day every address is asked once if its page is still there. The site itself says "gone": the card leaves until the page is back. No answer hides nothing, staff sees it.
Nothing about a person goes to the brand: no name, no mark in the address."""
import datetime as dt, logging, threading, time
from collections import Counter
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import link_preview as LP, models as M, shop_admin as SA
from .brands import Brand
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop"]); log = logging.getLogger(__name__)
PART, NS, DAYS, MINE = "shopBrands", "shoppartner", "shoppartnerday", "shoppartnerme"
KINDS = {"food": "Food", "grocery": "Grocery", "fashion": "Clothes and shoes", "beauty": "Beauty", "home": "Home and kitchen", "phones": "Phones and electronics", "travel": "Travel", "books": "Books and learning", "sport": "Sport", "kids": "Children", "other": "More"}
PLACES, DAY, PAGE = ("android", "ios", "web"), 86_400_000, 20
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
Pic = Annotated[str, Field(max_length=300, pattern=r"^/media/[\w.-]+$")]


# ---------------------------------------------------------------- counting: shown and tapped, per day, no person
_n: Counter = Counter(); _lock = threading.Lock(); _last = 0.0

def _count(db: Session, what: str, ids: list[str], now: bool = False) -> None:
    """Kept in memory and written together at most twice a minute, so a busy page never waits for one row."""
    global _last
    day = dt.datetime.now(IST).date().isoformat()
    with _lock:
        _n.update((bid, day, what) for bid in ids)
        if not _n or (not now and time.monotonic() - _last < 30): return
        have = dict(_n); _n.clear(); _last = time.monotonic()
    try:
        for bid, d in sorted({(b, d) for b, d, _ in have}):
            r = kv_lock(db, DAYS, f"{bid}:{d}", {"seen": 0, "taps": 0}); v = dict(r.value); r.value = {k: int(v.get(k) or 0) + have.get((bid, d, k), 0) for k in ("seen", "taps")}
        db.commit()
    except Exception:
        db.rollback(); log.exception("brand counts")
        with _lock: _n.update(have)


# ---------------------------------------------------------------- which brands a person sees
def _cards(db: Session) -> list[tuple[Brand, dict]]:
    rows = db.execute(select(Brand, M.KV).outerjoin(M.KV, (M.KV.ns == NS) & (M.KV.key == Brand.id)).where(Brand.status == "active", Brand.ownership.in_(("partner", "external")))).all()
    return [(b, _of(b, r)) for b, r in rows]

def _of(b: Brand, r: M.KV | None) -> dict:
    """The card; without one, a partner's own website."""
    v = dict(r.value) if r and isinstance(r.value, dict) else {}
    return v if v.get("state") or b.ownership != "partner" or not b.website else {**v, "state": "on", "kind": "other", "links": {"web": b.website}}

def _links(v: dict) -> dict[str, str]:
    """The addresses whose page isn't gone."""
    return {k: u for k in PLACES if (u := (v.get("links") or {}).get(k)) and ((c := (v.get("checks") or {}).get(k) or {}).get("state") != "gone" or c.get("url") != u)}

def _runs(v: dict, state: str | None, now: int) -> bool:
    return bool(v.get("state") == "on" and _links(v) and (v.get("from") or 0) <= now and (not v.get("until") or now < v["until"]) and (not v.get("states") or (state or "").upper() in v["states"]))

def _me(db: Session, u: M.User) -> dict:
    r = db.get(M.KV, (MINE, u.id)); v = r.value if r and isinstance(r.value, dict) else {}
    return {"show": v.get("show") is not False, "pick": v.get("pick") is True, "hidden": [x for x in v.get("hidden") or [] if isinstance(x, str)][:200]}

def _card(b: Brand, v: dict) -> dict:
    u = _links(v); host = urlsplit(u.get("web") or next(iter(u.values()))).hostname or ""
    return {"id": b.id, "name": b.name, "what": v.get("what") or "", "picture": v.get("picture") or None, "label": "partner" if b.ownership == "partner" else "sponsored", "host": host.removeprefix("www.")}

def _mine(db: Session, u: M.User) -> list[tuple[Brand, dict]]:
    me = _me(db, u); now = M.now_ms()
    if not me["show"]: return []
    return sorted(((b, v) for b, v in _cards(db) if b.id not in me["hidden"] and _runs(v, u.state, now)), key=lambda x: (x[1].get("order", 100), x[0].name.lower()))

@router.get("/shop/brands")
def brands(q: str = Query("", max_length=60), kind: str = Query("", max_length=20), cursor: str = Query("", pattern=r"^\d{0,5}$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    SA.need(db, u, PART); rows = _mine(db, u); have = {v.get("kind") for _, v in rows}; t = q.strip().lower()
    if not kind and not t and _me(db, u)["pick"]:      # "Picked for me": the kinds this person tapped before come first; kept with their own choice only
        r = db.get(M.KV, (MINE, u.id)); like = (r.value or {}).get("kinds") or []; rows.sort(key=lambda x: x[1].get("kind") not in like)
    rows = [(b, v) for b, v in rows if (not kind or v.get("kind") == kind) and (not t or t in b.name.lower() or t in (v.get("what") or "").lower())]
    at = int(cursor or 0); page = rows[at:at + PAGE]; _count(db, "seen", [b.id for b, _ in page])
    return {"kinds": [{"id": k, "name": n} for k, n in KINDS.items() if k in have], "items": [_card(b, v) for b, v in page], "next": str(at + PAGE) if len(rows) > at + PAGE else None}

class MeIn(BaseModel): show: bool | None = None; pick: bool | None = None; hide: str | None = Field(None, max_length=40); unhide: str | None = Field(None, max_length=40)

def _me_out(db: Session, u: M.User) -> dict:
    v = _me(db, u); names = dict(db.execute(select(Brand.id, Brand.name).where(Brand.id.in_(v["hidden"]))).all()) if v["hidden"] else {}
    return {**v, "hidden": [{"id": x, "name": names[x]} for x in v["hidden"] if x in names]}

@router.get("/shop/brands/me")      # before {bid}
def get_me(u: M.User = Depends(current_user), db: Session = Depends(get_db)): SA.need(db, u, PART); return _me_out(db, u)

@router.put("/shop/brands/me")
def put_me(b: MeIn, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    SA.need(db, u, PART); r = kv_lock(db, MINE, u.id); v = {**_me(db, u), "kinds": (r.value or {}).get("kinds") or []}
    if b.show is not None: v["show"] = b.show
    if b.pick is not None: v["pick"] = b.pick; v["kinds"] = v["kinds"] if b.pick else []      # switched off: what we kept for it goes
    if b.hide and b.hide not in v["hidden"] and db.get(Brand, b.hide): v["hidden"] = [*v["hidden"], b.hide][-200:]
    if b.unhide: v["hidden"] = [x for x in v["hidden"] if x != b.unhide]
    r.value = v; db.commit(); return _me_out(db, u)

def _one(db: Session, u: M.User, bid: str) -> tuple[Brand, dict]:
    SA.need(db, u, PART); b = db.get(Brand, bid); r = db.get(M.KV, (NS, bid))
    if not b or b.status != "active" or b.ownership == "own" or not _runs(v := _of(b, r), u.state, M.now_ms()): raise HTTPException(404, "This brand isn't here now")
    return b, v

@router.get("/shop/brands/{bid}")
def brand(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b, v = _one(db, u, bid); out = {**_card(b, v), "about": v.get("about") or "", "pictures": v.get("pictures") or [], "until": v.get("until") or None}; _count(db, "seen", [bid]); return out

@router.post("/shop/brands/{bid}/tap")
def tap(bid: str, platform: Literal["android", "ios", "web"] = "web", u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    """The address for this phone: its store page, else the website."""
    b, v = _one(db, u, bid); have = _links(v); url = have.get(platform) or have.get("web")
    if not url: raise HTTPException(409, "This brand has nothing for this phone yet")
    _safe(db, url)      # a site can be blocked after it was typed in
    if _me(db, u)["pick"]:
        r = kv_lock(db, MINE, u.id); k = v.get("kind"); r.value = {**(r.value or {}), "kinds": [k, *[x for x in (r.value or {}).get("kinds") or [] if x != k]][:5]}; db.commit()
    _count(db, "taps", [bid]); return {"url": url}


# ---------------------------------------------------------------- is the page still there
def _safe(db: Session, url: str) -> str:
    """https, a public name, no short link and no site that is blocked in LoopVib."""
    from .routes_post_kinds import clean_link
    from .shop_links import clean
    url, _ = clean(url); clean_link(db, url); return url

def check(db: Session, bid: str, pool=None) -> dict:
    b = db.get(Brand, bid); links = dict(_of(b, db.get(M.KV, (NS, bid))).get("links") or {}) if b else {}; out = {}
    for k, url in links.items():
        if not url: continue
        try: LP.fetch(db, url, pool, check=_safe, raw=True, most=65_536); st = "ok"
        except LP.Gone: st = "gone"
        except HTTPException: st = "silent"
        out[k] = {"state": st, "at": M.now_ms(), "url": url}      # an address changed meanwhile waits for its own look
    r = kv_lock(db, NS, bid, {}); r.value = {**r.value, "checks": out, "lookedAt": M.now_ms()}; db.commit(); return out

def sweep(db: Session, pool=None) -> int:
    if not SA.live(db, PART): return 0
    _count(db, "seen", [], now=True); old = M.now_ms() - DAY; n = 0
    for bid in [b.id for b, v in sorted(_cards(db), key=lambda x: x[1].get("lookedAt") or 0) if v.get("state") == "on" and (v.get("lookedAt") or 0) < old][:20]:
        try: check(db, bid, pool); n += 1
        except Exception: db.rollback(); log.exception("brand check %s", bid)      # noqa: BLE001  one brand never stops the others
    return n


# ---------------------------------------------------------------- staff
class CardIn(BaseModel):
    kind: str = Field(max_length=20); what: str = Field(min_length=2, max_length=80); about: str = Field("", max_length=600); picture: Pic | None = None; pictures: list[Pic] = Field(default_factory=list, max_length=6)
    android: str = Field("", max_length=500); ios: str = Field("", max_length=500); web: str = Field("", max_length=500)
    states: list[str] = Field(default_factory=list, max_length=40); start: int | None = Field(None, ge=0); until: int | None = Field(None, ge=0); order: int = Field(100, ge=0, le=999); reason: str = Field(min_length=5, max_length=300)
class WhyIn(BaseModel): reason: str = Field(min_length=5, max_length=300); version: int | None = None      # "version" of the row staff looked at; needed for approve

def _row(b: Brand, v: dict, days: dict) -> dict:
    d = days.get(b.id) or {}
    return {"id": b.id, "name": b.name, "label": "partner" if b.ownership == "partner" else "sponsored", "state": v.get("state") or "none", "version": v.get("at"), "card": {k: v.get(k) for k in ("kind", "what", "about", "picture", "pictures", "links", "states", "from", "until", "order")} if v else None,
            "checks": v.get("checks") or {}, "by": v.get("by"), "seen": sum(x["seen"] for x in d.values()), "taps": sum(x["taps"] for x in d.values()), "days": [{"day": k, **d[k]} for k in sorted(d)]}

def counts(db: Session, ids: list[str]) -> dict[str, dict[str, int]]:
    """Shown and tapped in the shop, all days together (for the desk "Other brands")."""
    out = {i: {"seen": 0, "taps": 0} for i in ids}
    for r in db.scalars(select(M.KV).where(M.KV.ns == DAYS, or_(*(M.KV.key.like(f"{i}:%") for i in ids)))) if ids else ():
        for k in ("seen", "taps"): out[r.key.partition(":")[0]][k] += r.value.get(k, 0)
    return out

@router.get("/admin/shop-brands")
def staff(days: int = Query(30, ge=1, le=90), a: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)):
    _count(db, "seen", [], now=True); start = (dt.datetime.now(IST).date() - dt.timedelta(days=days - 1)).isoformat(); n: dict[str, dict] = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == DAYS)):
        bid, _, d = r.key.partition(":")
        if d >= start: n.setdefault(bid, {})[d] = {"seen": r.value.get("seen", 0), "taps": r.value.get("taps", 0)}
    cards = {r.key: r for r in db.scalars(select(M.KV).where(M.KV.ns == NS))}
    rows = db.scalars(select(Brand).where(Brand.status == "active", Brand.ownership.in_(("partner", "external"))).order_by(Brand.name).limit(1000)).all()
    return {"on": SA.live(db, PART), "kinds": [{"id": k, "name": x} for k, x in KINDS.items()], "items": [_row(b, _of(b, cards.get(b.id)), n) for b in rows], "me": a.handle, "note": "We know how often a card was shown and tapped. What people do at the brand is not known to us."}

def _theirs(db: Session, a: M.User, bid: str) -> Brand:
    from .promotions import can_manage
    b = db.get(Brand, bid)
    if not b or b.status != "active": raise HTTPException(404, "Brand not found")
    if b.ownership == "own": raise HTTPException(400, "Our own apps are in App Family")
    if not can_manage(a, b): raise HTTPException(403, "Only this brand's assigned admins can change it")
    return b

@router.put("/admin/shop-brands/{bid}")
def put(bid: str, x: CardIn, a: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    b = _theirs(db, a, bid); v = _write(db, a, b, x); audit(db, a.handle, "shop.brand.card", f"{bid} {b.name}: {x.reason}"); db.commit(); return _row(b, v, {})

def _write(db: Session, a: M.User, b: Brand, x: CardIn) -> dict:
    """The card, for the address above and for the desk. It waits for a second person."""
    from .geo_india import STATES
    from .routes_app_family import store_kind
    if x.kind not in KINDS: raise HTTPException(400, "Choose a kind from the list")
    links = {k: _safe(db, u) if (u := getattr(x, k).strip()) else "" for k in PLACES}
    if not any(links.values()): raise HTTPException(400, "Add at least one address")
    if links["android"] and store_kind(links["android"]) != "play_store": raise HTTPException(400, "For Android use the app's app store page for Android")
    if links["ios"] and store_kind(links["ios"]) != "app_store": raise HTTPException(400, "For iPhone use the app's app store page for iPhone")
    if bad := [s for s in x.states if s.upper() not in {c for c, *_ in STATES}]: raise HTTPException(400, f"Unknown state: {bad[0][:20]}")
    if x.until and x.until <= (x.start or 0): raise HTTPException(400, "The end is before the start")
    for url in filter(None, [x.picture, *x.pictures]):
        mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
        if not mf or mf.kind != "image" or mf.view_once or (not mf.public and mf.owner_id != a.id): raise HTTPException(400, "Use a picture you uploaded")
    from .routes_app_family import _publish
    for url in filter(None, [x.picture, *x.pictures]): _publish(db, url, a.id)
    r = kv_lock(db, NS, b.id, {})
    r.value = {"kind": x.kind, "what": x.what.strip(), "about": x.about.strip(), "picture": x.picture, "pictures": x.pictures, "links": links, "states": [s.upper() for s in x.states], "from": x.start, "until": x.until, "order": x.order, "state": "waiting", "by": a.handle, "byId": a.id, "at": M.now_ms(), "checks": {}, "lookedAt": 0}
    return r.value

@router.post("/admin/shop-brands/{bid}/{action}")
def do(bid: str, action: Literal["approve", "stop", "check"], x: WhyIn, a: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    b = _theirs(db, a, bid)
    if action == "check":
        from .ratelimit import enforce_write
        if not _of(b, db.get(M.KV, (NS, bid))).get("links"): raise HTTPException(404, "This brand has no link yet")
        enforce_write("report", a.id, ""); check(db, bid); return _row(b, _of(b, db.get(M.KV, (NS, bid))), {})
    v = _decide(db, a, b, action, x.version); audit(db, a.handle, f"shop.brand.{action}", f"{bid} {b.name}: {x.reason}"); db.commit(); return _row(b, v, {})

def _decide(db: Session, a: M.User, b: Brand, action: str, version: int | None) -> dict:
    r = kv_lock(db, NS, b.id, {}); v = _of(b, r)
    if not v.get("state"): db.rollback(); raise HTTPException(404, "This brand has no card yet")
    if action == "approve":
        from .routes_app_family import second_person
        if v["state"] == "on": raise HTTPException(409, "It is on already")
        if v.get("byId") == a.id and second_person(db): raise HTTPException(403, "Another staff member must approve your change")
        if version != v.get("at"): raise HTTPException(409, "It changed. Look again, then decide")
    r.value = {**v, "state": "on" if action == "approve" else "stopped", "decidedBy": a.handle}; return r.value


# ---------------------------------------------------------------- on the desk "Other brands" (shop_own_apps.py)
STATE = {"on": "Card: on", "waiting": "Card: waits for a yes", "stopped": "Card: stopped", "none": "No card in the shop"}
def _date(ms: int | None) -> str | None: return dt.datetime.fromtimestamp(ms / 1000, IST).strftime("%Y-%m-%d") if ms else None
def _ms(day: object, end: bool = False) -> int | None:
    if not day: return None
    try: return int((dt.datetime.fromisoformat(str(day)[:10]).replace(tzinfo=IST) + dt.timedelta(days=1 if end else 0)).timestamp() * 1000) - (1 if end else 0)
    except ValueError: raise HTTPException(422, "Choose a day")

def desk_part(db: Session, b: Brand) -> dict:
    """What the desk shows of the card, and what can be done with it."""
    v = _of(b, db.get(M.KV, (NS, b.id))); st = v.get("state") or "none"; links = v.get("links") or {}; ch = v.get("checks") or {}; pics = v.get("pictures") or []; own = v.get("kind") and v.get("by")
    f = lambda key, name, value=None, kind="text", must=False, note="", **k: {"key": key, "name": name, "kind": kind, "must": must, "note": note, "value": value, **k}      # noqa: E731
    fields = [f("kind", "Kind", v.get("kind") if own else None, "choice", True, choices=[[k, n] for k, n in KINDS.items()]), f("what", "What they sell, in a few words", v.get("what"), must=True), f("web", "Website", links.get("web") or b.website, note="One address is enough: website or app page"),
              f("android", "Their app store page for Android", links.get("android")), f("ios", "Their app store page for iPhone", links.get("ios")), f("about", "More about them", v.get("about")), f("picture", "Picture", v.get("picture"), "paper", note="One you may use"),
              *(f(f"pic{i + 1}", f"One more picture, {i + 1}", pics[i] if i < len(pics) else None, "paper") for i in range(3)), f("states", "Only in these states", ", ".join(v.get("states") or []) or None, note="Like TN, KA. Empty: all India"),
              f("from", "From", _date(v.get("from")), "date"), f("until", "Last day", _date(v.get("until")), "date"), f("order", "Place in the list", v.get("order"), "number", note="A smaller number stands higher")]
    said = lambda k: (ch.get(k) or {}).get("state") if (ch.get(k) or {}).get("url") == links[k] else None      # noqa: E731
    return {"tags": [STATE[st]], "pictures": [x for x in (v.get("picture"), *pics) if x], "facts": [["Kind", "", KINDS.get(v.get("kind"), "Not set")], ["What", "", v.get("what") or "Not set"], *([n, {"gone": "The page is gone: not shown", "ok": "The page answers"}.get(said(k), "Not looked at yet"), links[k]] for k, n in (("web", "Website"), ("android", "Android app"), ("ios", "iPhone app")) if links.get(k)),
                      ["Where", "", ", ".join(v.get("states") or []) or "All India"], ["Days", "", f"{_date(v.get('from')) or 'At once'} to {_date(v.get('until')) or 'until you stop it'}"], ["Written by", "", v.get("by") or ""]] if v else [],
            "actions": [*([{"key": "yes", "name": "Yes, show this card", "seen": str(v.get("at"))}] if st in ("waiting", "stopped") and v.get("at") else []), {"key": "card", "name": "Change the card" if own else "Write the card", "fields": fields}, *([{"key": "look", "name": "Look at its pages now"}] if links else []), *([{"key": "stop", "name": "Stop the card", "danger": True}] if st in ("on", "waiting") else [])]}

def desk_do(db: Session, a: M.User, b: Brand, action: str, reason: str, x: dict) -> dict:
    """The desk writes the history and commits."""
    b = _theirs(db, a, b.id); t = lambda k: str(x.get(k) or "").strip()      # noqa: E731
    if action == "yes": _decide(db, a, b, "approve", int(t("seen")) if t("seen").isdigit() else None); return {"said": "The card is in the shop"}
    if action == "stop": _decide(db, a, b, "stop", None); return {"said": "Stopped: the card is gone from the shop"}
    if action == "look":
        from .ratelimit import enforce_write
        enforce_write("report", a.id, ""); check(db, b.id); return {"said": "Looked. Open it again to see what we found"}
    had = _of(b, db.get(M.KV, (NS, b.id))).get("pictures") or []
    try: c = CardIn(kind=t("kind"), what=t("what"), about=t("about"), picture=t("picture") or None, pictures=[p for p in (*(t(f"pic{i}") for i in (1, 2, 3)), *had[3:]) if p], android=t("android"), ios=t("ios"), web=t("web"), states=[s for s in t("states").replace(";", ",").replace(" ", ",").split(",") if s], start=_ms(x.get("from")), until=_ms(x.get("until"), True), order=100 if x.get("order") is None else int(x["order"]), reason=reason)
    except ValueError: raise HTTPException(422, "Look at the fields again: a kind, a few words (2 to 80), an address, and pictures you uploaded")
    _write(db, a, b, c); return {"said": "Saved. It waits for the yes of a second person"}
