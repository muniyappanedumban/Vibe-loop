"""Server-driven app config: public resolver + owner admin for layers, zones, slabs, languages."""
import jwt, json, hashlib, re
from typing import Literal
from fastapi.responses import Response
from fastapi import APIRouter, Depends, HTTPException, Header, Body, Request, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import WHY, require, audit, current_user
from . import config_resolver as R

router = APIRouter()
from . import media_presets as _MP  # noqa: E402
router.include_router(_MP.router)
from . import i18n_admin as _I18N  # noqa: E402  ADMIN-1 translations (PUT /keys declared before /{lang})
router.include_router(_I18N.router)
from .perms import perm
from . import settings_guard as SG  # noqa: E402
from . import config_approval as CA  # noqa: E402  settings changes that wait for a second person
STAFF = perm("config")
STAFF_ONLY = ("contentRules", "spam")      # R132 screen 63: nobody outside sees how strict the safety checks are (anyone can read /app-config, signed in or not)
def optional_user(db: Session, authorization: str) -> M.User | None:
    from .security import signed_in
    return signed_in(db, authorization)

def _has(routes, path: str, method: str, param: str | None = None) -> bool:
    for r in routes:
        if getattr(r, "path", None) == path and method in (getattr(r, "methods", None) or ()):   # first match is the one that answers
            return param is None or param in [p.alias for p in r.dependant.query_params]
        sub = getattr(getattr(r, "original_router", None), "routes", None) or getattr(r, "routes", None)
        if sub and _has(sub, path, method, param): return True
    return False

def capabilities(app) -> dict:
    """Read from the routes themselves, so a button can't be shown for a route this server doesn't have (and appears by itself once it does)."""
    if not hasattr(app.state, "capabilities"): app.state.capabilities = {
        "deactivate": _has(app.routes, "/me/deactivate", "POST"),
        "chatPeek": _has(app.routes, "/conv/{cid}/messages", "GET", "peek")}   # an older server ignores peek=1 and would mark the chat read
    return app.state.capabilities

@router.get("/app-config")
def app_config(req: Request, country: str | None = None, lang: str | None = None, authorization: str = Header(default=""), x_country: str | None = Header(default=None),
               if_none_match: str | None = Header(default=None), db: Session = Depends(get_db)):
    if country and (len(country) != 2 or not country.isalpha()): raise HTTPException(400, "country must be ISO2")
    if lang and (not 2 <= len(lang) <= 3 or not lang.isalpha()): raise HTTPException(400, "lang must be a 2–3 letter code")
    u = optional_user(db, authorization)
    hdr = x_country if x_country and len(x_country) == 2 and x_country.isalpha() else None
    c = country or ((u.profile or {}).get("country") if u else None) or hdr
    plat = (req.headers.get("x-platform") or "").lower()[:10] or None; ver = (req.headers.get("x-app-version") or "")[:12] or None
    cfg = R.resolve(db, u, country=c, lang=lang, client={"platform": plat, "version": ver} if plat or ver else None)
    from . import media_presets as MP  # ADMIN-5: per-zone, teen-aware presets
    from . import pay_methods as PMx  # ADMIN-4: enabled payment methods for the app
    from . import i18n_admin as I18Nx  # ADMIN-1: per-pack coverage / source / reviewed for the language picker
    cfg = {**cfg, "languages": {**(cfg.get("languages") or {}), "meta": I18Nx.all_meta(db)}}
    from . import promo_settings as PSx  # Promotion Centre: kill switch + format switches (contract §4)
    cfg = {**cfg, "promotions": PSx.public(db)}
    from . import catalog10k as CATx  # CAT10K: server-side on/off for the 10,000-entry catalogue
    cfg = {**cfg, "catalog": CATx.public(db)}
    from . import simple_places as SPx  # Simple LoopVib: the item on Home and the items under Tools, for this person
    cfg = {**cfg, "simple": SPx.public(db, cfg.get("features") or {})}
    from . import clear_sound as CSx  # Clear sound and picture: what this person may use, and the admin's range
    cfg = {**cfg, "sound": CSx.public(db, cfg.get("features") or {})}
    from . import media_player as MPx  # the media player everywhere: what this person may use, and the admin's limits
    cfg = {**cfg, "player": MPx.public(db, cfg.get("features") or {})}
    from . import call_extras as CEx  # messages, emoji, the caller's name and effects during a call, for this person
    cfg = {**cfg, "callExtras": CEx.public(db, cfg.get("features") or {})}
    from . import rji_label as RLx  # the assistant's name, version, line and "what is new", set by the admin; the one source for app, admin, help and landing
    cfg = {**cfg, "assistant": RLx.public(db, cfg.get("features") or {})}
    from .rji_extra import public as catch_up      # Catch me up: made on the phone; only its switch and limits come from here
    cfg = {**cfg, "catchMeUp": catch_up(db, cfg.get("features") or {})}
    from .plain_names import public as own_names      # LoopVib names and places (ownNames, OFF): the admin's words
    if (own := own_names(db, cfg.get("features") or {})): cfg = {**cfg, "ownNames": own}
    from .rji_ai import web_for      # RAJI on the web app: the admin's switch and this person's own
    cfg = {**cfg, "rajiWeb": web_for(db, u, cfg.get("features") or {})}
    from .section_age import closed      # an age for each section (sectionAge, OFF)
    if (shut := closed(db, u, cfg.get("features") or {})): cfg = {**cfg, "ageClosed": shut}
    from . import module_rules as MRx      # rules, names, icons and hours of modules and sections (moduleRules, OFF); a person's own off sections
    if (mr := MRx.public(db, u, cfg.get("features") or {})):
        cfg = {**cfg, "moduleRules": mr}
        if mr["off"]: cfg = {**cfg, "sections": MRx.sections_off(cfg.get("sections"), mr["off"])}
    from . import money_pauses as MPs      # Z2: which payments this person sees, and nothing else
    cfg = {**cfg, "pay": MPs.public(db, u)}
    if u and (cfg.get("features") or {}).get("myButtons") is True:      # the person's own hidden buttons on top of the admin's (button_rules)
        from . import button_rules as BRx
        if (own_b := BRx.mine(db, u.id)): cfg = {**cfg, "buttons": BRx.merged(cfg.get("buttons"), own_b)}
    cfg = {**cfg, "payments": {**(cfg.get("payments") or {}), "methods": PMx.public(db)}, "media": {**(cfg.get("media") or {}), "presets": MP.for_client(db, (cfg.get("resolvedFor") or {}).get("zone"), bool(u and (u.profile or {}).get("teen")))}}
    # Share links (#169): the public site's origin (SITE_URL, else this API's /_site). The app builds
    # {site}/p/<id> and {site}/@<handle> from it and never hardcodes a domain.
    from .public_site import cfg as site_cfg
    site = site_cfg(req)["base"]
    cfg = {**cfg, "links": {"site": site, "post": site + "/p/{id}", "profile": site + "/@{handle}"}}
    from .glow_discovery import mood_names
    from .vibemoji_art import hidden, pictures
    cfg = {**cfg, "moods": mood_names(db), "vibemojiHidden": hidden(db), "vibemojiPictures": pictures(db) if (cfg.get("features") or {}).get("vibemojiPictures") is True else {}}
    from .config import IS_PROD
    from .feature_registry import STAFF_ONLY as STAFF_AIDS      # not this module's STAFF_ONLY (config sections only staff see), which is used below
    from .perms import STAFF_ROLES
    staff = bool(u and (u.role in STAFF_ROLES or u.role == "owner"))
    if staff: cfg = {**cfg, "staff": True}       # a page that is off tells staff which switch it is; nobody else gets this field
    if IS_PROD and not staff:      # showNotReady, demoMode: staff and development aids, never shown to people in production (defaults unchanged)
        cfg = {**cfg, "features": {**(cfg.get("features") or {}), **dict.fromkeys(STAFF_AIDS, False)}}
    cfg = {**cfg, "capabilities": capabilities(req.app)}   # not editable in admin: what this server can really do
    cfg = {k: v for k, v in cfg.items() if k not in STAFF_ONLY}
    body = json.dumps(cfg, separators=(",", ":"), ensure_ascii=False).encode()
    etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
    hdr = {"ETag": etag, "Cache-Control": "private, no-cache", "Vary": "Authorization, X-Country, X-Platform, X-App-Version"}
    if if_none_match and etag in [x.strip() for x in if_none_match.split(",")]: return Response(status_code=304, headers=hdr)
    return Response(body, media_type="application/json", headers=hdr)

def bump(db: Session) -> int:
    R.invalidate(db)
    v = R.version(db) + 1; db.merge(M.KV(ns="config_meta", key="version", value={"v": v})); return v

@router.get("/admin/config/layers")
def get_layers(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): ls = R.layers(db); return {"version": R.version(db), "layers": ls, "tags": {k: SG.tag(v) for k, v in ls.items()}}

# EM-24-010 / EM-25-026: every layer change keeps a snapshot of the layer before it, so any change can be rolled back.
HIST_NS = "config_hist"; HIST_KEEP = 50

def _snapshot(db: Session, layer_key: str, before, after, a: M.User, v: int, action: str):
    db.merge(M.KV(ns=HIST_NS, key=f"{layer_key}:{v}", value={"layer": layer_key, "version": v, "action": action, "before": before, "after": after,
                                                          "by": a.handle, "at": M.now_ms()}))
    keys = sorted((r.key for r in db.scalars(select(M.KV).where(M.KV.ns == HIST_NS, M.KV.key.startswith(f"{layer_key}:", autoescape=True)))), key=lambda k: int(k.rsplit(":", 1)[1]))
    for k in keys[:-HIST_KEEP]: db.delete(db.get(M.KV, (HIST_NS, k)))

# Saved copies may be older than the rule that keeps a secret out of the settings, so they are hidden when read. The stored copy stays whole: a rollback uses it.
SECRET = re.compile(r"(secret|passw(or)?d|credential|(private|api|access|auth|server|secret|signing|encryption|master|refresh|bot|bearer)_?(key|token)|^token)s?$", re.I)
def hide_secrets(v):
    if isinstance(v, list): return [hide_secrets(x) for x in v]
    if not isinstance(v, dict): return v
    return {k: x if k == "strings" else "Hidden" if x and not isinstance(x, (bool, int, float)) and SECRET.search(k) else hide_secrets(x) for k, x in v.items()}      # strings = the app's own words

@router.get("/admin/config/{layer_key}/history")
def layer_history(layer_key: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == HIST_NS, M.KV.key.startswith(f"{layer_key}:", autoescape=True)))]
    return [{**x, "before": hide_secrets(x.get("before")), "after": hide_secrets(x.get("after"))} for x in sorted(rows, key=lambda x: -x["version"])]

@router.post("/admin/config/{layer_key}/rollback/{version}")
def rollback_layer(layer_key: str, version: int, a: M.User = Depends(STAFF), db: Session = Depends(get_db), was: str | None = Query(None, max_length=20)):
    """Put the layer back the way it was just before change `version` (validated like any other write; itself undoable)."""
    h = db.get(M.KV, (HIST_NS, f"{layer_key}:{version}"))
    if not h: raise HTTPException(404, "No such change for this layer")
    SG.hold_settings(db); target = h.value["before"]; cur = db.get(M.KV, ("config", layer_key), populate_existing=True); before = cur.value if cur else None
    SG.check(db, a, layer_key, before, target, was); _shop_ready(db, layer_key, before, target)
    if target is None and layer_key == "base": raise HTTPException(400, "The base layer can't be removed")
    if target is not None and (err := R.validate_layer(layer_key, target, R.layers(db))): raise HTTPException(400, f"Can't roll back: {err}")
    if (g := CA.gate(db, a, layer_key, before, target, f"back to before v{version}")): return g
    if target is None:
        if cur: db.delete(cur)
    else:
        db.merge(M.KV(ns="config", key=layer_key, value=target))
    v = bump(db); _snapshot(db, layer_key, before, target, a, v, f"rollback of v{version}")
    audit(db, a.handle, "config.layer_rollback", f"{layer_key} to before v{version} -> v{v}"); db.commit(); return {"ok": True, "version": v}

@router.put("/admin/config/{layer_key}")
def put_layer(layer_key: str, override: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db), was: str | None = Query(None, max_length=20), why: str | None = Query(None, max_length=300)):
    return save_layer(db, a, layer_key, override, was, why=(why or "").strip() or WHY.get())

def _shop_ready(db: Session, layer_key: str, before: dict | None, after: dict | None) -> None:
    """A part of the shop is turned on only when what it waits for is filled in (shop_opening.py)."""
    from .shop_opening import refuse
    refuse(db, layer_key, before, after)
    from .rji_pictures import may_turn_on
    may_turn_on(db, before, after)
    from .people3d import may_turn_on as workshop
    workshop(db, before, after)
    from . import join_fee
    join_fee.may_turn_on(db, before, after); join_fee.turned_off(db, layer_key, before, after)

def save_layer(db: Session, a: M.User, layer_key: str, override: dict, was: str | None = None, commit: bool = True, why: str = "", asked_by: str | None = None):
    """asked_by: an approved change of that person, who was checked when asking (config_approval). Returns the 202 answer instead while changes wait for a second person."""
    SG.hold_settings(db)
    if err := R.validate_layer(layer_key, override, R.layers(db)): raise HTTPException(400, err)
    if layer_key.startswith("user:"):        # R67: its own namespace; no global version bump, no cache flush
        uid = layer_key[5:]
        if not db.get(M.User, uid): raise HTTPException(404, "No such person")
        mine = db.get(M.KV, (R.USER_NS, uid), populate_existing=True); SG.check(db, a, layer_key, mine.value if mine else None, override, was); _shop_ready(db, layer_key, mine.value if mine else None, override)
        db.merge(M.KV(ns=R.USER_NS, key=uid, value=override)); audit(db, a.handle, "config.user_layer", f"{uid} {sorted(override)}"[:200])
        if commit: db.commit()
        return {"ok": True, "version": R.version(db)}
    if err := R.validate_theme_layer(layer_key, override, R.layers(db)): raise HTTPException(422, err)
    cur = db.get(M.KV, ("config", layer_key), populate_existing=True); before = cur.value if cur else None
    _shop_ready(db, layer_key, before, override)
    if not asked_by:
        SG.check(db, a, layer_key, before, override, was)
        if (g := CA.gate(db, a, layer_key, before, override, why)): return g
    elif layer_key.startswith("plan:"): SG.no_paywall(before, override)      # L1469: an approved change too (vibeloop4 FIX 1): "never" isn't a permission
    from .media_publish import files_in, goes_live
    old = set(files_in(before))
    for f in files_in(override):      # a layer is live when it is saved; files that were in it already were published then (or are old rows: saved again by staff)
        if f not in old: goes_live(db, f, asked_by or a.id, "A picture in the settings")
    db.merge(M.KV(ns="config", key=layer_key, value=override)); v = bump(db); _snapshot(db, layer_key, before, override, a, v, "put")
    audit(db, a.handle, "config.layer_put", (f"{layer_key} v{v} · reason: {why}" if why else f"{layer_key} v{v}")[:200])   # the reason a sensitive switch asks for (Admin Manager V2)
    if commit: db.commit()
    return {"ok": True, "version": v}

@router.delete("/admin/config/{layer_key}")
def del_layer(layer_key: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db), was: str | None = Query(None, max_length=20)):
    SG.hold_settings(db)
    if layer_key == "base": raise HTTPException(400, "The base layer can't be deleted")
    if layer_key.startswith("user:"):
        r = db.get(M.KV, (R.USER_NS, layer_key[5:]), populate_existing=True)
        if not r: raise HTTPException(404, "No such layer")
        SG.check(db, a, layer_key, r.value, None, was)
        db.delete(r); audit(db, a.handle, "config.user_layer_delete", layer_key[5:]); db.commit(); return {"ok": True, "version": R.version(db)}
    r = db.get(M.KV, ("config", layer_key), populate_existing=True)
    if not r: raise HTTPException(404, "No such layer")
    SG.check(db, a, layer_key, r.value, None, was)
    return CA.gate(db, a, layer_key, r.value, None, WHY.get()) or remove_layer(db, a, layer_key)

def remove_layer(db: Session, a: M.User, layer_key: str) -> dict:
    r = db.get(M.KV, ("config", layer_key))
    if not r: raise HTTPException(404, "No such layer")
    rest = {k: v for k, v in R.layers(db).items() if k != layer_key}
    if "base" in rest and (err := R.validate_layer("base", rest["base"], rest)): raise HTTPException(400, err)
    before = r.value; __import__("app.join_fee", fromlist=["x"]).turned_off(db, layer_key, before, None); db.delete(r); v = bump(db); _snapshot(db, layer_key, before, None, a, v, "delete"); audit(db, a.handle, "config.layer_delete", f"{layer_key} v{v}"); db.commit(); return {"ok": True, "version": v}

@router.get("/admin/config/preview")
def preview(country: str = "IN", slab: str | None = None, lang: str = "en", zone: str = Query("", max_length=60), platform: Literal["", "android", "ios", "web"] = "",
            version: str = Query("", max_length=12), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if zone and zone not in R.zones(db): raise HTTPException(404, "Unknown zone")
    return R.resolve(db, None, country=country[:2], lang=lang[:3], slab=slab[:30] if slab else None, zone=zone or None,
                     client={"platform": platform or None, "version": version or None} if platform or version else None)

@router.get("/admin/theme/presets")
def theme_presets(a: M.User = Depends(STAFF)):
    return {m: [{"key": k, "default": k == R.THEME_DEFAULT[m], **v} for k, v in ps.items()] for m, ps in R.THEME_PRESETS.items()}

@router.get("/admin/designs/looks")
def design_looks(a: M.User = Depends(STAFF)):
    """R110 (vibeloop1): what each app design looks like, light and dark, for the admin's read-only preview before switching it on.
    Reads the built-in looks only; changes nothing for anyone."""
    from . import designs as _D
    return {n: _D.LOOKS[n] for n in _D.NAMES}


router.include_router(CA.router)
from . import feature_schedule as _FS  # noqa: E402  EM-02-031 scheduled feature switches
router.include_router(_FS.router)
from . import planned_work as _PW  # noqa: E402  planned maintenance with a start and an end (plannedWork, OFF)
router.include_router(_PW.router)

@router.get("/admin/theme/campaigns")
def get_theme_campaigns(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return (R.kv(db, "appcfg", "themeCampaigns") or {}).get("items", [])

@router.put("/admin/theme/campaigns")
def put_theme_campaigns(items: list = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """EM-04-036 festival themes: [{key, name, startAt, endAt, zones?, enabled?, theme}] — each theme is validated and its
    contrast checked on top of every existing layer, exactly like a theme layer."""
    import re as _re
    if not isinstance(items, list) or len(items) > 30: raise HTTPException(400, "Up to 30 theme campaigns")
    keys = set(); ex = R.layers(db)
    for c in items:
        if not isinstance(c, dict) or set(c) - {"key", "name", "startAt", "endAt", "zones", "enabled", "theme"}: raise HTTPException(400, "Fields: key, name, startAt, endAt, zones, enabled, theme")
        if not _re.match(r"^[a-z0-9_-]{2,30}$", str(c.get("key", ""))) or c["key"] in keys: raise HTTPException(400, "Each campaign needs a unique key (a-z, 0-9, _ -)")
        keys.add(c["key"])
        if not isinstance(c.get("startAt"), int) or not isinstance(c.get("endAt"), int) or c["endAt"] <= c["startAt"]: raise HTTPException(400, f"{c['key']}: startAt < endAt (ms)")
        if c["endAt"] - c["startAt"] > 60 * 86_400_000: raise HTTPException(400, f"{c['key']}: a festival theme runs at most 60 days")
        if not isinstance(c.get("zones", []), list): raise HTTPException(400, f"{c['key']}: zones is a list")
        if err := R.validate_theme_layer(f"zone:campaign-{c['key']}"[:35], {"theme": c.get("theme")}, ex): raise HTTPException(422, f"{c['key']}: {err}")
    db.merge(M.KV(ns="appcfg", key="themeCampaigns", value={"items": items})); bump(db); audit(db, a.handle, "config.theme_campaigns", ",".join(keys)); db.commit()
    return items

def zones_tag(z: dict) -> str: return hashlib.sha256(json.dumps(list(z.items())).encode()).hexdigest()[:16]
@router.get("/admin/zones")
def get_zones(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return R.zones(db)
@router.get("/admin/zones/at")
def zone_at(lat: float, lng: float, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Which zone a point on the map falls in, and whether drawn areas are switched on. For the admin map only: no person is looked up."""
    from . import map_shapes as _MS
    if not _MS.in_india(lat, lng): raise HTTPException(400, "The point must be inside India")
    zs = R.zones(db); k = _MS.pick(zs, lat, lng)
    return {"zone": k, "name": (zs.get(k) or {}).get("name") if k else None, "on": _MS.is_on(R.layers(db))}
@router.get("/admin/zones/reach")
def zone_reach(zone: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """How many PIN codes with a known location lie inside a zone's drawn areas (a count; people are not counted or listed)."""
    from . import map_shapes as _MS
    from .geo_india import GeoPin
    z = R.zones(db).get(zone)
    if not z: raise HTTPException(404, "No such zone")
    shapes = [s_ for s_ in (z.get("shapes") or []) if _MS.validate(s_) is None]
    located = db.scalar(select(func.count()).select_from(GeoPin).where(GeoPin.lat.isnot(None))) or 0
    if not shapes or not located: return {"zone": zone, "pins": 0, "located": located, "on": _MS.is_on(R.layers(db))}
    lats = [p[0] for s_ in shapes for p in ([[s_["lat"] - s_["km"] / 100, 0], [s_["lat"] + s_["km"] / 100, 0]] if s_["type"] == "circle" else _MS.points_of(s_))]
    rows = db.execute(select(GeoPin.lat, GeoPin.lng).where(GeoPin.lat.between(min(lats), max(lats))).limit(200000)).all()
    n = sum(1 for la, ln in rows if ln is not None and any(_MS.contains(s_, la, ln) for s_ in shapes))
    return {"zone": zone, "pins": n, "located": located, "on": _MS.is_on(R.layers(db))}
def check_zones(z: dict) -> None:
    """The rules of a list of zones; 400 with the zone's name. Also asked before a try (zone_moves)."""
    import re as _re
    for k, v in z.items():
        if not isinstance(v, dict) or not isinstance(v.get("countries", []), list) or len(k) > 30: raise HTTPException(400, f"Zone {k} is invalid")
        if set(v.get("countries", [])) - {"IN", "*"}: raise HTTPException(400, f"Zone {k}: LoopVib is India-only — use states, districts or PIN codes, not other countries")
        # EM-11 hierarchy: level region|zone|city|town|local_area, parent zone, and states / districts / PIN codes it covers
        if v.get("level", "region") not in R.ZONE_LEVELS: raise HTTPException(400, f"Zone {k}: level is one of {', '.join(R.ZONE_LEVELS)}")
        if v.get("parent") and (v["parent"] not in z or v["parent"] == k): raise HTTPException(400, f"Zone {k}: parent must be another zone in this list")
        from . import map_shapes as _MS      # drawn map areas: circle, hexagon, polygon (features.mapZones)
        sh = v.get("shapes", [])
        if not isinstance(sh, list) or len(sh) > _MS.MAX_SHAPES: raise HTTPException(400, f"Zone {k}: at most {_MS.MAX_SHAPES} map areas")
        for s_ in sh:
            if (why := _MS.validate(s_)): raise HTTPException(400, f"Zone {k}: {why}")
        for f in ("states", "districts", "pins"):
            if not isinstance(v.get(f, []), list) or len(v.get(f, [])) > 5000: raise HTTPException(400, f"Zone {k}: {f} must be a list (≤ 5000)")
        if any(not _re.match(r"^[1-9][0-9]{5}$", str(p)) for p in v.get("pins", [])): raise HTTPException(400, f"Zone {k}: PIN codes are 6 digits")
        from .city_zone import check_zone; check_zone(k, v)      # on, services, vehicles, hours (vibeloop15, zoneRules)
    for k in z:  # no parent loops
        cur, seen = k, set()
        while cur and cur not in seen: seen.add(cur); cur = z[cur].get("parent")
        if cur: raise HTTPException(400, f"Zone {k}: parent chain loops")
@router.put("/admin/zones")
def put_zones(z: dict = Body(...), was: str | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    check_zones(z)
    from .kvutil import kv_lock
    kv_lock(db, "appcfg", "zones", {})
    if was and was != zones_tag(R.zones(db)): db.rollback(); raise HTTPException(409, "Somebody changed the zones since. Load them again")
    if (g := CA.gate(db, a, CA.ZONES, CA.zones_of(R.zones(db)), CA.zones_of(z))): return g
    keep_zones(db, a, z); db.commit(); return z
def keep_zones(db: Session, a: M.User, z: dict) -> None:
    """The one place that writes the zones: the list before is kept, every cache hears of it. The caller holds the lock and commits."""
    from sqlalchemy.orm.attributes import flag_modified
    old = R.zones(db)
    past = (R.kv(db, "appcfg", "zonesPast") or {}).get("items") or []
    if list(old.items()) != list(z.items()): db.merge(M.KV(ns="appcfg", key="zonesPast", value={"items": [{"at": M.now_ms(), "by": a.handle, "zones": old}, *past][:10]}))
    flag_modified(db.merge(M.KV(ns="appcfg", key="zones", value=z)), "value")      # the order counts: the same zones in another order are a change
    bump(db); audit(db, a.handle, "config.zones", ",".join(z))
@router.get("/admin/zones/history")
def zones_history(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The last 10 lists that were replaced, newest first. Put one back by saving it. `tag` names today's list: PUT /admin/zones?was=<tag> refuses when it was changed since."""
    from .zone_moves import moves_on
    return {"tag": zones_tag(R.zones(db)), "items": (R.kv(db, "appcfg", "zonesPast") or {}).get("items") or [], "moves": moves_on(db)}

@router.get("/admin/slabs")
def get_slabs(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return R.slabs(db)
@router.put("/admin/slabs")
def put_slabs(s: list = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not s or any(not isinstance(x, dict) or not isinstance(x.get("key"), str) or not isinstance(x.get("minFollowers", 0), int) for x in s): raise HTTPException(400, "Each slab needs key and minFollowers")
    from .legal_rules import check_price_keys; check_price_keys(db, [k for x in s for k in (x["key"], *x.keys())])
    if len({x["key"] for x in s}) == len(s) and (g := CA.gate(db, a, CA.SIZES, CA.by_key(R.slabs(db)), CA.by_key(s))): return g
    return keep_slabs(db, a, s)
def keep_slabs(db: Session, a: M.User, s: list) -> list:
    from .legal_rules import check_price_keys; check_price_keys(db, [k for x in s for k in (x["key"], *x.keys())])  # L1446
    db.merge(M.KV(ns="appcfg", key="slabs", value={"items": s})); bump(db); audit(db, a.handle, "config.slabs", ",".join(x["key"] for x in s)); db.commit(); return s

@router.get("/admin/languages")
def get_langs(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return R.languages(db)
@router.put("/admin/languages")
def put_langs(l: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    av = l.get("available")
    if not isinstance(av, list) or not av or any(not isinstance(x, str) or not 2 <= len(x) <= 3 for x in av) or l.get("default") not in av: raise HTTPException(400, "available must list codes and include default")
    v = {"available": ["en", *[x for x in dict.fromkeys(av) if x != "en"]], "default": l["default"], "chosen": True}      # English can't be taken off: it is the fallback
    db.merge(M.KV(ns="appcfg", key="languages", value=v)); bump(db); audit(db, a.handle, "config.languages", ",".join(av)); db.commit(); return R.languages(db)

from pydantic import BaseModel      # noqa: E402
class LangOn(BaseModel): on: bool

@router.put("/admin/languages/{code}")
def put_lang_on(code: str, b: LangOn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """One language ON or OFF (owner, 13 Dec). OFF: not offered in the app, and people who chose it read English. English can't be switched off."""
    if code not in R.ALL_LANGS: raise HTTPException(404, "Unknown language")
    if code == "en": raise HTTPException(400, "English is always on")
    db.get(M.KV, ("appcfg", "languages"), with_for_update=True)      # two admins switching two languages at once: neither change is lost
    was = R.languages(db); on = [c for c in R.ALL_LANGS if c != "en" and (b.on if c == code else c in was["available"])]
    v = {"available": ["en", *on], "default": was["default"] if was["default"] in on else "en", "chosen": True}
    db.merge(M.KV(ns="appcfg", key="languages", value=v)); bump(db); audit(db, a.handle, "config.language", f"{code} {'on' if b.on else 'off'}"); db.commit()
    return {**R.languages(db), "live": R.language_on(db, code)}


# ---------------- R67 part 1: effective value, drafts with a reason, the control tree ----------------
def _at(cfg: dict, path: str):
    cur = cfg
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur: return None, False
        cur = cur[part]
    return cur, True


def effective(db: Session, u: M.User, path: str, client: dict | None = None) -> dict:
    """The value this person gets for `path`, and what decided it: a layer key, or a hold / mode / schedule / rollout / release lock."""
    ls = R.layers(db); m = R._meta(db)
    p = u.profile or {}
    country = (p.get("country") or "IN").upper()[:2]; lang = (p.get("lang") or m["langs"].get("default", "en")).lower()[:3]
    if R.english_only(m["layers"]) or lang not in m["langs"]["available"]: lang = "en"      # R100: the inspector shows what is served (English while languagePacks is OFF)
    slab = R.slab_for(R.followers(db, u.id), m["slabs"]); zone = R.zone_for(country, m["zones"], u.state or "", str(p.get("district") or ""), str(p.get("pin") or ""))
    c = client or {}
    plat = c.get("platform") if c.get("platform") in ("android", "ios", "web") else ""
    cver = c.get("version") if isinstance(c.get("version"), str) and R.APPVER_RE.match(c["version"]) else ""
    c = {"platform": plat or None, "version": cver or None}; client = c if plat or cver else None
    ul = R.user_layer(db, u.id)
    ls = {**ls, **({f"user:{u.id}": ul} if ul else {})}
    ls = R.with_parents(ls, m["zones"], zone)
    spec = (R._expand(ls.get("base") or {}).get("features") or {}).get("rulePrecedence", R.BASE["features"].get("rulePrecedence")) is True
    keys = ["base", *R.scope_keys(ls, country, zone, slab, lang, u.role or "", (u.city or "").strip().lower().replace(" ", "-")[:40], plat, cver,
                                  state=(getattr(u, "state", "") or "").strip().lower().replace(" ", "-")[:40], spec=spec), f"user:{u.id}"]
    decided = "default"
    for k in keys:
        if k not in ls: continue
        v, has = _at(R._expand(ls[k]), path)
        if has and (not k.startswith("user:") or v is False): decided = k       # a person's layer only ever decides an OFF
    final, found = _at(R.resolve(db, u, client=client), path)
    layered, _ = _at(R.resolve_with({k: v for k, v in ls.items() if not k.startswith("user:")}, country, zone, slab, lang, m["ver"], m["langs"], None, u.role or "", (u.city or "").strip().lower().replace(" ", "-")[:40], c.get("platform") or "", c.get("version") or ""), path)
    if found and decided.startswith("user:"): pass
    elif found and final != layered: decided = "hold / mode / schedule / rollout / release lock"
    return {"path": path, "value": final if found else None, "decidedBy": decided, "layersAsked": [k for k in keys if k in ls]}


@router.get("/admin/config/effective")
def admin_effective(userId: str, path: str, platform: str | None = None, appVersion: str | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Staff only: what one person gets (R67). Viewing someone's effective config is audited."""
    t = db.get(M.User, userId[:40])
    if not t: raise HTTPException(404, "No such person")
    out = effective(db, t, path[:200], {"platform": platform, "version": appVersion} if platform or appVersion else None)
    audit(db, a.handle, "config.effective_view", f"{t.id} {path[:80]}"); db.commit(); return out


@router.get("/me/config/effective")
def my_effective(path: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A person sees only their OWN effective value, never anybody else's (and not other people's layers)."""
    out = effective(db, u, path[:200])
    return {"path": out["path"], "value": out["value"], "decidedBy": "you" if out["decidedBy"] == f"user:{u.id}" else ("app settings" if out["decidedBy"] != "default" else "default")}


@router.get("/admin/config/{layer_key}/draft")
def get_draft(layer_key: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("config_draft", layer_key)); return {"layer": layer_key, "draft": (r.value or {}).get("override") if r else None, "by": (r.value or {}).get("by") if r else None}


@router.put("/admin/config/{layer_key}/draft")
def put_draft(layer_key: str, override: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Saved, not live (R67): checked now, published later with a reason. Preview it with GET /admin/config/{layer}/draft/preview."""
    if err := R.validate_layer(layer_key, override, R.layers(db)): raise HTTPException(400, err)
    db.merge(M.KV(ns="config_draft", key=layer_key, value={"override": override, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "config.draft", layer_key); db.commit(); return {"ok": True}


@router.get("/admin/config/{layer_key}/draft/preview")
def preview_draft(layer_key: str, userId: str | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("config_draft", layer_key))
    if not r: raise HTTPException(404, "No draft")
    ls = {**R.layers(db), layer_key: r.value["override"]}; m = R._meta(db)
    t = db.get(M.User, userId) if userId else None
    return R.resolve_with(ls, "IN", "GLOBAL", "starter", m["langs"].get("default", "en"), m["ver"], m["langs"], None, (t.role if t else "") or "")


@router.post("/admin/config/{layer_key}/publish")
def publish_draft(layer_key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db), was: str | None = Query(None, max_length=20)):
    """The draft goes live with a reason (≥ 5 characters), audited with the version; the draft is cleared."""
    reason = str(b.get("reason") or "").strip()
    if len(reason) < 5: raise HTTPException(422, "Say why (at least 5 characters)")
    SG.hold_settings(db)
    r = db.get(M.KV, ("config_draft", layer_key))
    if not r: raise HTTPException(404, "No draft")
    out = save_layer(db, a, layer_key, r.value["override"], was, commit=False, why=reason)        # one commit for the layer, the cleared draft and the audit row
    if not isinstance(out, dict): return out      # it waits for a second person; the draft stays until then
    db.delete(r); audit(db, a.handle, "config.publish", f"{layer_key} v{out['version']}: {reason}"[:300]); db.commit()
    return out


@router.get("/admin/config/tree")
def control_tree(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Read-only (R67): module → feature → screen → component → action, from what the app already has (registry, sections, screens,
    blueprint). Nothing new is stored."""
    from . import feature_registry as FR
    reg = FR.registry(); cfg = R.resolve(db, None, narrow=False)
    mods: dict = {}
    for r in reg:
        mod = r.get("module") or "app"
        mods.setdefault(mod, {"module": mod, "on": (cfg.get("modules") or {}).get(mod, True), "features": []})["features"].append(
            {"key": r["key"], "on": bool((cfg.get("features") or {}).get(r["key"])), "dependsOn": r.get("dependsOn") or [], "sides": r.get("sides") or []})
    return {"modules": list(mods.values()), "screens": cfg.get("screens") or {}, "sections": cfg.get("sections") or {}}
