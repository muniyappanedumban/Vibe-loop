"""Desks "Our own apps" and "Other brands" (owner 16 Dec 14:15; switches ownApps and shopBrands, OFF).

Our own apps: what each of our other apps may do inside LoopVib, for everyone, a state, a city or one store. A new product of ours is a new row in App Family (Our apps), no new code.
    may_for(db, "<app>", "onway", u, store=None)                                   THE question of every page: this person, their place, plan and own rule
    may(db, "<app>", "shown", state="TN", district="TN:salem", store=None)      one line, here; the closest place wins, everything starts off
    link(db, "<app>", "buyer", "android")                                         {"url", "package"}: the app of that person's role; its row in App Family wins over the start value
  The app asks GET /own-apps (own_apps.py, switch ownApps), which asks may() here. One address, no second one.
  The lines in NEEDS wait for that app's server. joined(app, fn) says it is; nothing here calls it.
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
LINES = {"shown": "Shown in LoopVib", "opens": "Opens the app, or the page to install it", "inside": "Order or book inside LoopVib", "stores": "Stores get its orders in LoopVib", "drivers": "Delivery people get its jobs in LoopVib", "parcels": "Two-wheeler parcels",
         "together": "Order together in a chat", "onway": "I'm on my way", "video": "Food video to order", "raji": "RAJI helps", "event": "Event plan", "danger": "Help in danger", "bills": "In My bills"}
SAY = {"shown": "Its own section", "opens": "Or the right store page", "inside": "Status, map, share the way", "stores": "Orders and stock together", "drivers": "Takes one, the others wait", "parcels": "", "together": "Each adds food, one orders", "onway": "Ends on arrival",
       "video": "Opens the dish in the app", "raji": "Gets it ready, the person presses", "event": "Food, rides, who pays", "danger": "Trusted people, drivers close by who said yes", "bills": "PDF and Excel"}
FOOD = {"stores", "together", "video"}      # only for an app that has stores
JOINED: dict[str, Callable[[Session], bool]] = {}; NEEDS = ("inside", "stores", "drivers", "parcels", "together", "bills")
def joined(app: str, fn: Callable[[Session], bool]) -> None: JOINED[app] = fn
def _is_joined(db: Session, app: str) -> bool: return app not in OPEN_ONLY and app in JOINED and JOINED[app](db) is True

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
OPEN_ONLY = {"nxaride"}      # the owner, 16 Dec: LoopVib opens it, there is no joining step and no link
def has(app: str, line: str) -> bool: return line in LINES and (line not in FOOD or "store" in START.get(app, {})) and not (app in OPEN_ONLY and line in NEEDS)
def may(db: Session, app: str, line: str, state: str | None = None, district: str | None = None, store: str | None = None, plan: str | None = None, person: str | None = None) -> bool:
    v = _kv(db).get(app) or {}; at = v.get("at") or {}; said = [at[k][line] for k in ("IN", state, district, f"plan:{plan}" if plan else None, f"store:{store}" if store else None, f"user:{person}" if person else None) if k and line in (at.get(k) or {})]
    return has(app, line) and bool(said) and said[-1] is True and _hours(v) and (line == "shown" or may(db, app, "shown", state, district, store, plan, person)) and (line not in NEEDS or _is_joined(db, app))


def may_for(db: Session, app: str, line: str, u: M.User, store: S.ShopStore | None = None) -> bool:
    """The one question of every page: may this person (for this store) use this part of that app? Their place, plan and own rule count."""
    from .config_resolver import plan_of
    from .geo_india import where_of
    if store is not None: return may(db, app, line, store.state_code, store.district, store.id, plan_of(db, u) or "free", u.id)
    w = where_of(db, u); return may(db, app, line, w.get("state") or u.state or None, w.get("city") or None, None, plan_of(db, u) or "free", u.id)


# ---------------------------------------------------------------- the desk: our own apps
def _f(key, name, kind="text", must=False, note="", value=None, **kw) -> dict: return {"key": key, "name": name, "kind": kind, "must": must, "note": note, "value": value, **kw}
def _place_name(db: Session, k: str) -> str:
    if k == "IN": return "Everyone"
    if k.startswith("plan:"): return f"Plan: {k[5:]}"
    if k.startswith("user:"): x = db.get(M.User, k[5:]); return f"Person: {x.handle}" if x else f"Person: {k[5:]}"
    if k.startswith("store:"): s = db.get(S.ShopStore, k[6:]); return f"Store: {s.name if s else k[6:]}"
    return (SA._names(db, k) or {}).get("name", k)

def _link_word(db: Session, app: str) -> str: return "Opens the app only" if app in OPEN_ONLY else "Connected" if _is_joined(db, app) else "Not connected"
def _at(db: Session) -> dict[str, dict]: return {k: (v.get("at") or {}) for k, v in _kv(db).items() if isinstance(v, dict)}
def _now(at: dict, app: str, k: str, line: str):
    """On or off here; "As above" when this place says nothing itself; "Not for this app"."""
    if not has(app, line): return "Not for this app"
    x = (at.get(app, {}).get(k) or {}).get(line); return x if x is not None else False if k == "IN" else "As above"
WHO = [["everyone", "Everyone"], ["place", "A state or city"], ["plan", "A plan"], ["store", "One store"], ["person", "One person"]]
def _key(db: Session, who: str, which: str) -> str:
    which = which.strip()
    if who == "everyone" and not which: return "IN"
    if who == "place" and SA.KEY.match(which) and which != "IN" and not which.startswith("store:") and SA._names(db, which): return which
    if who == "store" and db.get(S.ShopStore, which): return f"store:{which}"
    if who == "plan" and re.fullmatch(r"[a-z0-9_-]{2,40}", which) and (which == "free" or db.get(M.Plan, which)): return f"plan:{which}"
    if who == "person" and (x := db.scalar(select(M.User).where(M.User.handle == "@" + which.lstrip("@").lower()))): return f"user:{x.id}"
    raise HTTPException(422, "We can't find that one")
def _life(db: Session, app: str | None = None, link_id: str | None = None) -> int | None:
    J = S.ShopOwnJob; a = db.scalar(select(func.max(J.updated_at)).where(J.link_id == link_id if link_id else J.app == app))
    if link_id: return a
    from .models_onetap import OneTapEvent as T
    return max([x for x in (a, db.scalar(select(func.max(T.at)).where(T.app == app))) if x], default=None)
TABS = [["", "Parts"], ["places", "Places"], ["people", "Stores and drivers"], ["link", "Is the link fine?"], ["apps", "The apps"]]

@SA.desk("own-apps", "Our own apps", area="config", group="Links", by_place=False, busy=lambda db: True)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    names = apps(db); at = _at(db); t = q.q.lower(); base = {"tabs": TABS, "next": None}
    if q.tab == "places":
        keys = sorted({k for v in at.values() for k in v if k != "IN" and not k.startswith("user:")}); show = [("shown", ""), ("together", ", order together"), ("drivers", ", one list for drivers")]
        rows = [(k, _place_name(db, k)) for k in ["IN", *keys]]; cols = [(x, l, n + w) for l, w in show for x, n in names.items() if has(x, l) and (l == "shown" or x in START)]
        return {**base, "note": "A city follows its state until you change it. To add a place, open a part and choose it there.", "head": ["Place", *(c[2] for c in cols)], "rows": [{"id": f"at:{k}", "cells": [n, *(_now(at, x, k, l) for x, l, _ in cols)]} for k, n in rows if t in n.lower()]}
    if q.tab == "people":
        L = S.ShopOwnLink; off = int(q.after) if q.after.isdigit() else 0; w = [M.User.handle.icontains(q.q, autoescape=True) | M.User.name.icontains(q.q, autoescape=True)] if q.q else []
        got = db.execute(select(L, M.User).join(M.User, M.User.id == L.user_id).where(L.state != "no", *w).order_by(L.at.desc(), L.id).offset(off).limit(q.limit + 1)).all()
        return {**base, "note": "Everyone who joined by hand. A join is never made by us, and no password is here.", "head": ["Who", "App", "For", "Joined", "Last sign of life", "Allowed"], "next": str(off + q.limit) if len(got) > q.limit else None,
                "rows": [{"id": f"who:{x.id}", "cells": [f"{u.name} {u.handle}", names.get(x.app, x.app), _roles(db, x), JOIN.get(x.state, "No"), {"at": n} if (n := _life(db, link_id=x.id) or x.joined_at) else "Not yet", _allowed(at, x)]} for x, u in got[:q.limit]]}
    if q.tab == "link":
        return {**base, "note": "Stopping the link changes nothing in those apps. Their own apps keep working, and their page in LoopVib still opens them.", "head": ["App", "Link", "Last message from it"],
                "rows": [{"id": f"link:{k}", "cells": [n, _link_word(db, k), {"at": y} if (y := _life(db, k)) else "Never"]} for k, n in names.items() if t in n.lower()]}
    if q.tab == "apps":
        return {**base, "note": "Their pages in the stores, and the hours. A new app of ours: add it under Our apps, and it appears here.", "head": ["App", "Open between", "Link"], "rows": [{"id": k, "cells": [n, f"{v['from']} to {v['till']}" if (v := _kv(db).get(k) or {}).get("from") else "All day", _link_word(db, k)]} for k, n in names.items() if t in n.lower()]}
    n = {l: len({k for v in at.values() for k, x in v.items() if k != "IN" and l in x}) for l in LINES}
    return {**base, "note": "Each part by app, and who gets it. A part that is off is not shown. Some parts need that app's link first.", "head": ["Part", "What", *names.values(), "Own values"],
            "rows": [{"id": f"part:{l}", "cells": [x, SAY[l], *(_now(at, k, "IN", l) for k in names), n[l] or ""]} for l, x in LINES.items() if t in f"{x} {SAY[l]}".lower()]}

JOIN = {"yes": "Yes", "asked": "Waiting"}
def _roles(db: Session, x) -> str:
    s = db.get(S.ShopStore, x.store_id) if x.store_id else None; return ", ".join([*({"buyer": "Buyer", "store": "Store", "driver": "Delivery person"}.get(r, r) for r in x.roles or []), *([s.name] if s else [])]) or "Not said yet"
def _allowed(at: dict, x) -> bool: return (at.get(x.app, {}).get(f"user:{x.user_id}") or {}).get("shown") is not False

@SA.one("own-apps")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    names = apps(db); at = _at(db); kind, _, x = rid.partition(":")
    if kind == "part" and x in LINES:
        mine = [k for k in names if has(k, x)]; keys = sorted({k for v in at.values() for k, y in v.items() if k != "IN" and x in y}); wait = [names[k] for k in mine if x in NEEDS and not _is_joined(db, k)]
        which = _f("which", "Which one", note="Empty for everyone. TN, TN:salem, a plan's code, a store's number or a person's name with @")
        return {"title": LINES[x], "tags": [f"Waits for the link: {', '.join(wait)}"] if wait else [], "place": {}, "facts": [[_place_name(db, k), "", ", ".join(f"{names[m]}: {w if isinstance(w := _now(at, m, k, x), str) else 'on' if w else 'off'}" for m in mine)] for k in ["IN", *keys]],
                "actions": [{"key": "part", "name": "Change", "fields": [_f("who", "For", "choice", True, choices=WHO, value="everyone"), which, *(_f(k, names[k], "switch", value=_now(at, k, "IN", x) is True) for k in mine)]},
                            *([{"key": "same", "name": "Take an own value away", "fields": [_f("at", "Which one", "choice", True, choices=[[k, _place_name(db, k)] for k in keys])]}] if keys else [])]}
    if kind == "at" and (x == "IN" or any(x in v for v in at.values())):
        return {"title": _place_name(db, x), "place": {}, "table": {"head": ["Part", *names.values()], "rows": [[n, *(_now(at, k, x, l) for k in names)] for l, n in LINES.items()]}, "actions": [] if x == "IN" else [{"key": "gone", "name": "Take this place away", "danger": True}]}
    if kind == "who" and (l := db.get(S.ShopOwnLink, x)) and l.state != "no" and (u := db.get(M.User, l.user_id)):
        ok = _allowed(at, l); return {"title": f"{u.name} {u.handle}", "tags": [JOIN.get(l.state, "No"), "Allowed" if ok else "Not allowed"], "place": {}, "facts": [["App", "", names.get(l.app, l.app)], ["For", "", _roles(db, l)], ["Joined", "", {"at": l.joined_at} if l.joined_at else "Not yet"], ["Last sign of life", "", {"at": n} if (n := _life(db, link_id=l.id)) else "Not yet"]],
                                  "actions": [{"key": "stop" if ok else "let", "name": "Don't allow in LoopVib" if ok else "Allow again", "danger": ok}]}
    if kind == "link" and x in names:
        ok = _is_joined(db, x); return {"title": names[x], "tags": [_link_word(db, x)], "place": {}, "facts": [["Last message from it", "", {"at": n} if (n := _life(db, x)) else "Never"], ["People who joined", "", db.scalar(select(func.count()).select_from(S.ShopOwnLink).where(S.ShopOwnLink.app == x, S.ShopOwnLink.state == "yes"))],
                                        ["Address, key and starting it", "", "Page “All keys”"]], "actions": [{"key": "cut", "name": "Stop the link now", "danger": True}] if ok else []}
    return _app(db, rid)

def _app(db: Session, rid: str) -> dict | None:
    n = apps(db).get(rid)
    if not n: return None
    v = _kv(db).get(rid) or {}; at = v.get("at") or {}; now = at.get("IN") or {}; ok = _is_joined(db, rid); lines = [l for l in LINES if has(rid, l) and (l not in NEEDS or ok)]; roles = [(r, w) for r, w in (("buyer", "Buyers"), ("store", "Stores"), ("driver", "Delivery people")) if r == "buyer" or START.get(rid, {}).get(r)]      # noqa: E741
    return {"title": n, "tags": [_link_word(db, rid) if ok or rid in OPEN_ONLY else "Not connected yet: the parts that need it wait"], "place": {}, "facts": [["Open between", "India time", f"{v['from']} to {v['till']}" if v.get("from") else "All day"], ["App Family", "Its name, picture and links for buyers", "Page “Our apps”"]],
            "table": {"head": ["For", "Android", "iPhone", "Website"], "rows": [[w, *((link(db, rid, r, p) or {}).get("url") or "Not set" for p in ("android", "ios", "web"))] for r, w in roles] + [[_place_name(db, k), ", ".join(f"{LINES[l]}: {'on' if x else 'off'}" for l, x in p.items()), "", ""] for k, p in at.items()]},      # noqa: E741
            "actions": [{"key": "lines", "name": "Lines for a place", "fields": [_f("place", "Where", note="Empty for everyone. TN, TN:salem or store: and its number"), *(_f(l, LINES[l], "switch", value=now.get(l) is True) for l in lines)]},      # noqa: E741
                        {"key": "hours", "name": "Open between", "fields": [_f("from", "From", "time", value=v.get("from")), _f("till", "To", "time", note="Both empty: all day", value=v.get("till"))]},
                        *([{"key": "clear", "name": "Take a place away", "fields": [_f("place", "Where", "choice", True, choices=[[k, _place_name(db, k)] for k in at if k != "IN"])]}] if len([k for k in at if k != "IN"]) else [])]}

def _do(db: Session, a: M.User, kind: str, x: str, action: str, v: dict) -> dict:
    if kind == "link":      # only off. Starting it is done in All keys, by whoever may change keys
        from .own_apps import CODE
        from .onetap_connect import PLUG
        from .routes_integrations import put_integrations
        put_integrations({PLUG[CODE[x]]: {"enabled": False}}, a, db); return {"said": "Stopped. Its own app keeps working"}
    r = kv_lock(db, NS, KEY); box = _kv(db); names = apps(db)
    def put(app: str, k: str, **on) -> None: m = dict(box.get(app) or {}); m["at"] = {**(m.get("at") or {}), k: {**((m.get("at") or {}).get(k) or {}), **on}}; box[app] = m
    def drop(k: str, line: str | None = None) -> None:
        for app, m in list(box.items()):
            p = dict(m.get("at") or {})
            if k in p: left = {l: y for l, y in p.pop(k).items() if line and l != line}; box[app] = {**m, "at": {**p, **({k: left} if left else {})}}
    if kind == "part" and action == "part":
        k = _key(db, str(v.get("who") or ""), str(v.get("which") or "")); on = {n: v[n] for n in names if n in v and has(n, x)}
        if not on or any(not isinstance(y, bool) for y in on.values()): raise HTTPException(422, "On or off")
        if x in NEEDS and (no := [names[n] for n, y in on.items() if y and not _is_joined(db, n)]): raise HTTPException(409, f"Not connected yet: {', '.join(no)}")
        for n, y in on.items(): put(n, k, **{x: y})
    elif kind == "part" and action == "same" and v.get("at") not in (None, "IN"): drop(str(v["at"]), x)
    elif kind == "at" and x != "IN": drop(x)
    elif kind == "who":
        l = db.get(S.ShopOwnLink, x); k = f"user:{l.user_id}"
        if action == "stop": put(l.app, k, shown=False)
        else:
            m = dict(box.get(l.app) or {}); p = dict(m.get("at") or {}); left = {y: z for y, z in (p.pop(k, None) or {}).items() if y != "shown"}; box[l.app] = {**m, "at": {**p, **({k: left} if left else {})}}
    else: raise HTTPException(404, "Not found")
    r.value = box; return {"said": "Saved"}

@SA.act("own-apps")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    kind, _, x = rid.partition(":")
    if x: return _do(db, a, kind, x, action, v)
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

@SA.desk("other-brands", "Other brands", area="marketing", group="Links", by_place=False, busy=lambda db: True)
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
    from .shop_partners import desk_part
    card = desk_part(db, b) if b.status == "active" else {"tags": [], "pictures": [], "facts": [], "actions": []}; n = _counts(db, [rid]).get(rid, {}); ps = list(db.scalars(select(P).where(P.brand_id == rid).order_by(P.updated_at.desc()).limit(20)))
    return {"title": b.name, "tags": ["On" if b.status == "active" else "Off", "Partner" if b.ownership == "partner" else "Advertiser", *card["tags"]], "pictures": card["pictures"], "place": {}, "facts": [["Opens", "", b.website or "Not set"], ["Seen", "", n.get("render", 0)], ["Tapped", "", n.get("click", 0)], *card["facts"]],
            "table": {"head": ["Promotion", "State", "From", "To"], "rows": [[p.title, p.status.replace("_", " "), {"at": p.start_at} if p.start_at else "At once", {"at": p.end_at} if p.end_at else "Until you stop it"] for p in ps]},
            "actions": [{"key": "change", "name": "Change", "fields": _brand_fields(b)}, {"key": "off" if b.status == "active" else "on", "name": "Turn off" if b.status == "active" else "Turn on"}, *card["actions"]]}

@SA.act("other-brands")
def brand_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    if not SA._may(db, a, "marketing", True): raise HTTPException(403, "Brands are for staff of marketing")
    if action in ("on", "off"):
        b = db.get(Brand, rid, with_for_update=True, populate_existing=True); b.status = "active" if action == "on" else "archived"; b.updated_at = M.now_ms(); return {"said": "On" if action == "on" else "Off: none of its promotions is shown"}
    if action in ("yes", "card", "look", "stop"):      # its card in the shop
        from .shop_partners import desk_do
        return desk_do(db, a, db.get(Brand, rid), action, reason, v)
    name, url = str(v.get("name") or "").strip(), str(v.get("website") or "").strip()
    if not 2 <= len(name) <= 120 or not re.fullmatch(r"https://[^\s<>\"']{4,290}", url): raise HTTPException(422, "A name, and a link that starts with https://")
    if action == "add": brand_create(BrandIn(name=name, ownership="partner", website=url), a, db); return {"said": "Added. Make its promotion in the Promotion Centre"}
    b = db.get(Brand, rid); brand_edit(rid, BrandIn(name=name, ownership=b.ownership, advertiserId=b.advertiser_id, website=url, logoUrl=b.logo_url, links=b.links or {}, verified=b.verified, notes=b.notes), a, db); return {"said": "Saved"}
