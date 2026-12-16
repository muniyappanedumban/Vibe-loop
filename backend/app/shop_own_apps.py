"""Desks "Our own apps" and "Other brands" (owner 16 Dec 14:15; switches ownApps and shopBrands, OFF).

Our own apps: what each of our other apps may do inside LoopVib, for everyone, a state, a city or one store. A new product of ours is a new row in App Family (Our apps), no new code.
    may(db, "<app>", "shown", state="TN", district="TN:salem", store=None)      one line, here; the closest place wins, everything starts off
    link(db, "<app>", "buyer", "android")                                         {"url", "package"}: the app of that person's role; its row in App Family wins over the start value
  The app asks GET /own-apps (own_apps.py, switch ownApps), which asks may() here. One address, no second one.
  Lines 3 to 6 need that app's server. joined(app, fn) says it is; nothing here calls it.
Other brands: the partner brands of the Promotion Centre (brands.py). Only a link and a promotion; seen and tapped are the only numbers. No second list."""
import datetime as dt, json, pathlib, re
from typing import Callable
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA
from .brands import Brand, BrandIn, create as brand_create, edit as brand_edit
from .kvutil import kv_lock
from .promotions import Promotion, PromotionEvent

NS, KEY = "shop", "ownapps"
# The apps and their pages in both stores (looked up on 16 Dec), one row per role; the same rows are the starting rows of App Family.
ROWS = json.loads((pathlib.Path(__file__).parent / "data" / "own_apps.json").read_text()); START: dict[str, dict] = {}
for _r in ROWS:
    _x = START.setdefault(_r["app"], {}); _x[_r["role"]] = {"id": _r["id"], "name": _r["name"], "package": _r["android"], "android": f"https://play.google.com/store/apps/details?id={_r['android']}", "ios": f"https://apps.apple.com/in/app/{_r['slug']}/id{_r['ios']}"}
    if _r["role"] == "buyer": _x["name"] = _r["name"]
LINES = {"shown": "Shown in LoopVib", "opens": "Opens the app, or the page to install it", "inside": "Order or book inside LoopVib", "stores": "Stores get its orders in LoopVib", "drivers": "Delivery people get its jobs in LoopVib", "parcels": "Two-wheeler parcels"}
JOINED: dict[str, Callable[[Session], bool]] = {}; NEEDS = ("inside", "stores", "drivers", "parcels")
def joined(app: str, fn: Callable[[Session], bool]) -> None: JOINED[app] = fn
def _is_joined(db: Session, app: str) -> bool: return app in JOINED and JOINED[app](db) is True

def _kv(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY), populate_existing=True); return dict(r.value) if r and isinstance(r.value, dict) else {}
def apps(db: Session) -> dict[str, str]:
    from .routes_app_family import live
    more = {k: a["name"] for k, a in live(db)["apps"].items() if not a.get("selfApp") and (a.get("people") or "everyone") == "everyone" and k not in {r["id"] for r in ROWS} and not k.startswith("retired") and (a.get("product") or {}).get("ownership") == "platform"}
    return {**{k: v["name"] for k, v in START.items()}, **{k: n for k, n in more.items() if k not in START}}

def link(db: Session, app: str, role: str, platform: str) -> dict | None:
    """The app of this role; None when there is none on this kind of phone (the page then offers the website or nothing)."""
    from .routes_app_family import live
    mine = START.get(app, {}).get(role) or {}; fam = live(db)["apps"].get(mine.get("id") or (app if role == "buyer" else "")) or {}; x = fam.get(platform) or {}
    if fam and x.get("enabled") is False and x.get("url"): return None
    url = x.get("url") or mine.get(platform); return {"url": url, "package": ((fam.get("product") or {}).get("androidPackage") or mine.get("package")) if platform == "android" else None} if url else None

def _hours(v: dict) -> bool:
    n = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%H:%M"); a, b = v.get("from"), v.get("till")
    return not (a and b) or (a <= n < b if a < b else n >= a or n < b)
def may(db: Session, app: str, line: str, state: str | None = None, district: str | None = None, store: str | None = None) -> bool:
    v = _kv(db).get(app) or {}; at = v.get("at") or {}; said = [at[k][line] for k in ("IN", state, district, f"store:{store}" if store else None) if k and line in (at.get(k) or {})]
    return bool(said) and said[-1] is True and _hours(v) and (line == "shown" or may(db, app, "shown", state, district, store)) and (line not in NEEDS or _is_joined(db, app))


# ---------------------------------------------------------------- the desk: our own apps
def _f(key, name, kind="text", must=False, note="", value=None, **kw) -> dict: return {"key": key, "name": name, "kind": kind, "must": must, "note": note, "value": value, **kw}
def _place_name(db: Session, k: str) -> str:
    if k == "IN": return "Everyone"
    if k.startswith("store:"): s = db.get(S.ShopStore, k[6:]); return f"Store: {s.name if s else k[6:]}"
    return (SA._names(db, k) or {}).get("name", k)

@SA.desk("own-apps", "Our own apps", area="config", group="Switches", by_place=False)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    v = _kv(db); rows = [(k, n) for k, n in apps(db).items() if q.q.lower() in n.lower()]
    return {"note": "Each line can be on or off for a place. A new app of ours: add it under Our apps, and it appears here.", "head": ["App", *LINES.values(), "Own places"], "next": None,
            "rows": [{"id": k, "cells": [n, *(((v.get(k) or {}).get("at") or {}).get("IN", {}).get(l) is True for l in LINES), len([x for x in ((v.get(k) or {}).get("at") or {}) if x != "IN"]) or ""]} for k, n in rows]}      # noqa: E741

@SA.one("own-apps")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    n = apps(db).get(rid)
    if not n: return None
    v = _kv(db).get(rid) or {}; at = v.get("at") or {}; now = at.get("IN") or {}; ok = _is_joined(db, rid); lines = [l for l in LINES if l not in NEEDS or ok]; roles = [(r, w) for r, w in (("buyer", "Buyers"), ("store", "Stores"), ("driver", "Delivery people")) if r == "buyer" or START.get(rid, {}).get(r)]      # noqa: E741
    return {"title": n, "tags": ["Its server is joined" if ok else "Its server is not joined yet: the lines that need it wait"], "place": {}, "facts": [["Open between", "India time", f"{v['from']} to {v['till']}" if v.get("from") else "All day"], ["App Family", "Its name, picture and links for buyers", "Page “Our apps”"]],
            "table": {"head": ["For", "Android", "iPhone", "Website"], "rows": [[w, *((link(db, rid, r, p) or {}).get("url") or "Not set" for p in ("android", "ios", "web"))] for r, w in roles] + [[_place_name(db, k), ", ".join(f"{LINES[l]}: {'on' if x else 'off'}" for l, x in p.items()), "", ""] for k, p in at.items()]},      # noqa: E741
            "actions": [{"key": "lines", "name": "Lines for a place", "fields": [_f("place", "Where", note="Empty for everyone. TN, TN:salem or store: and its number"), *(_f(l, LINES[l], "switch", value=now.get(l) is True) for l in lines)]},      # noqa: E741
                        {"key": "hours", "name": "Open between", "fields": [_f("from", "From", "time", value=v.get("from")), _f("till", "To", "time", note="Both empty: all day", value=v.get("till"))]},
                        *([{"key": "clear", "name": "Take a place away", "fields": [_f("place", "Where", "choice", True, choices=[[k, _place_name(db, k)] for k in at if k != "IN"])]}] if len([k for k in at if k != "IN"]) else [])]}

@SA.act("own-apps")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, NS, KEY); box = _kv(db); mine = dict(box.get(rid) or {}); at = dict(mine.get("at") or {})
    if action == "hours":
        f, t = v.get("from") or None, v.get("till") or None
        if bool(f) != bool(t) or f and (f == t or any(not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(x)) for x in (f, t))): raise HTTPException(422, "Two different times, or both empty")
        mine |= {"from": f, "till": t}
    else:
        k = str(v.get("place") or "").strip() or "IN"
        if action == "clear":
            if k == "IN" or k not in at: raise HTTPException(404, "That place has no lines of its own")
            at.pop(k)
        else:
            if k != "IN" and not (db.get(S.ShopStore, k[6:]) if k.startswith("store:") else SA.KEY.match(k) and SA._names(db, k)): raise HTTPException(422, "We can't find that place")
            on = {l: v[l] for l in LINES if l in v}      # noqa: E741
            if not on or any(not isinstance(x, bool) for x in on.values()): raise HTTPException(422, "On or off")
            if any(x for l, x in on.items() if l in NEEDS) and not _is_joined(db, rid): raise HTTPException(409, "Its server is not joined yet")      # noqa: E741
            at[k] = {**(at.get(k) or {}), **on}
        mine["at"] = at
    r.value = {**box, rid: mine}; return {"said": "Saved"}


# ---------------------------------------------------------------- the desk: other brands
P, E = Promotion, PromotionEvent
def _counts(db: Session, ids: list[str]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for b, t, n in db.execute(select(P.brand_id, E.type, func.count()).join(E, E.promotion_id == P.id).where(P.brand_id.in_(ids), E.type.in_(("render", "click"))).group_by(P.brand_id, E.type)): out.setdefault(b, {})[t] = n
    try: from .shop_partners import counts      # the Brands page: the same two numbers of its links
    except ModuleNotFoundError: return out
    for b, c in counts(db, ids).items(): x = out.setdefault(b, {}); x["render"] = x.get("render", 0) + c["seen"]; x["click"] = x.get("click", 0) + c["taps"]
    return out
def _brand_fields(b: Brand | None = None) -> list[dict]: return [_f("name", "Brand", must=True, value=b.name if b else None), _f("website", "Link: their page, app page or website", must=True, note="https://", value=b.website if b else None)]

@SA.desk("other-brands", "Other brands", area="config", group="Links", by_place=False, busy=lambda db: True)
def brands(db: Session, a: M.User, q: SA.Ask) -> dict:
    if not SA._may(db, a, "marketing"): raise HTTPException(403, "Brands are for staff of marketing")
    off = int(q.after) if q.after.isdigit() else 0; w = [Brand.ownership != "own", *([Brand.name.icontains(q.q, autoescape=True)] if q.q else [])]; rows = list(db.scalars(select(Brand).where(*w).order_by(Brand.name, Brand.id).offset(off).limit(q.limit + 1))); n = _counts(db, [b.id for b in rows])
    live = dict(db.execute(select(P.brand_id, func.count()).where(P.brand_id.in_([b.id for b in rows]), P.status == "live").group_by(P.brand_id)).all())
    return {"note": "Only a link and a promotion, always marked as sponsored or partner. We count seen and tapped, nothing else. Days, places and how often: Promotion Centre.", "head": ["Brand", "Opens", "Promotions now", "Seen", "Tapped", "On"], "next": str(off + q.limit) if len(rows) > q.limit else None,
            "rows": ([] if q.q or off else [{"id": "new", "cells": ["Add a brand", "", "", "", "", ""]}]) + [{"id": b.id, "cells": [b.name, b.website or "Not set", live.get(b.id, 0), n.get(b.id, {}).get("render", 0), n.get(b.id, {}).get("click", 0), b.status == "active"]} for b in rows[:q.limit]]}

@SA.one("other-brands")
def brand(db: Session, a: M.User, rid: str) -> dict | None:
    if not SA._may(db, a, "marketing"): raise HTTPException(403, "Brands are for staff of marketing")
    if rid == "new": return {"title": "New brand", "place": {}, "actions": [{"key": "add", "name": "Add", "fields": _brand_fields()}]}
    b = db.get(Brand, rid)
    if not b or b.ownership == "own": return None
    n = _counts(db, [rid]).get(rid, {}); ps = list(db.scalars(select(P).where(P.brand_id == rid).order_by(P.updated_at.desc()).limit(20)))
    return {"title": b.name, "tags": ["On" if b.status == "active" else "Off", "Partner" if b.ownership == "partner" else "Advertiser"], "place": {}, "facts": [["Opens", "", b.website or "Not set"], ["Seen", "", n.get("render", 0)], ["Tapped", "", n.get("click", 0)]],
            "table": {"head": ["Promotion", "State", "From", "To"], "rows": [[p.title, p.status.replace("_", " "), {"at": p.start_at} if p.start_at else "At once", {"at": p.end_at} if p.end_at else "Until you stop it"] for p in ps]},
            "actions": [{"key": "change", "name": "Change", "fields": _brand_fields(b)}, {"key": "off" if b.status == "active" else "on", "name": "Turn off" if b.status == "active" else "Turn on"}]}

@SA.act("other-brands")
def brand_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    if not SA._may(db, a, "marketing", True): raise HTTPException(403, "Brands are for staff of marketing")
    if action in ("on", "off"):
        b = db.get(Brand, rid, with_for_update=True, populate_existing=True); b.status = "active" if action == "on" else "archived"; b.updated_at = M.now_ms(); return {"said": "On" if action == "on" else "Off: none of its promotions is shown"}
    name, url = str(v.get("name") or "").strip(), str(v.get("website") or "").strip()
    if not 2 <= len(name) <= 120 or not re.fullmatch(r"https://[^\s<>\"']{4,290}", url): raise HTTPException(422, "A name, and a link that starts with https://")
    if action == "add": brand_create(BrandIn(name=name, ownership="partner", website=url), a, db); return {"said": "Added. Make its promotion in the Promotion Centre"}
    b = db.get(Brand, rid); brand_edit(rid, BrandIn(name=name, ownership=b.ownership, advertiserId=b.advertiser_id, website=url, logoUrl=b.logo_url, links=b.links or {}, verified=b.verified, notes=b.notes), a, db); return {"said": "Saved"}
