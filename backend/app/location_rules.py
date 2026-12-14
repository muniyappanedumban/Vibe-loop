"""R185 location rules: one engine (feature_registry.apply) and one place model (geo_india). A rule narrows a feature for a
country, state, district, PIN (area) or radius. Precedence, top first: emergency global, country, state, district, area,
radius. The first level with a rule for the person's place decides: "on" lets it through, "off" takes it away. Rules only
narrow what is already on: holds, modes, rollouts and the registry still decide the rest, and protected keys are never touched.
An unknown place matches no rule. The person's place is self-declared or from the PIN, never GPS."""
import hashlib
import json
import math

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session

from . import makerchecker as MC
from .kvutil import kv_lock
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter()
STAFF = perm("config")
READ = perm("config.read")
ROW = ("featureWhere", "all")
LEVELS = ("country", "state", "district", "area")
MAX_RADIUS = 50


def load(db: Session, raw: dict | None = None) -> dict:
    """raw: the row's value as the cached config holds it (config_resolver._meta "where"); without it the row is read."""
    if raw is None: r = db.get(M.KV, ROW); raw = r.value if r else None
    v = raw or {}
    now = M.now_ms()      # L1533: an event that has ended is ignored at once (and dropped at the next change), so it clears itself
    events = [e for e in (v.get("events") or []) if isinstance(e, dict) and e.get("endsAt", 0) > now]
    return {"emergencyOff": v.get("emergencyOff") is True, "rules": v.get("rules") if isinstance(v.get("rules"), dict) else {}, "events": events}


def _text(rule: dict) -> str:
    parts = [f"{lvl} {c} {v}" for lvl in LEVELS for c, v in sorted((rule.get(lvl) or {}).items())]
    parts += [f"radius {c['lat']:.3f},{c['lng']:.3f} {c['km']:g}km {c['value']}" for c in rule.get("radius") or []]
    return "; ".join(parts) or "no rules"


def any_rules(ld: dict) -> bool: return bool(ld["rules"] or ld.get("events"))


def _ver(obj) -> str: return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _rule_ver(db: Session, key: str) -> str: return _ver(load(db)["rules"].get(key) or {})


def _feature_ver(db: Session, key: str) -> str:
    rule = load(db)["rules"].get(key) or {}; stops = (db.get(M.KV, ("featureWhere", "feature_stops")) or M.KV(value={})).value or {}
    return _ver({"in": (rule.get("country") or {}).get("IN"), "stopped": key in stops})


def pending_for(db: Session, targets: tuple, key: str | None = None) -> list:
    from sqlalchemy import select
    from . import makerchecker as _MC
    out = []
    for r in db.scalars(select(_MC.ApprovalRequest).where(_MC.ApprovalRequest.status == "pending", _MC.ApprovalRequest.target.in_(targets)).order_by(_MC.ApprovalRequest.at.desc())):
        k = (r.payload or {}).get("key")
        if key is None or k == key: out.append({"id": r.id, "target": r.target, "key": k, "off": (r.payload or {}).get("off"), "asked": r.requested_handle, "at": r.at, "summary": r.summary})
    return out


def _km(a: dict, b: dict) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(h)))


def decide(rule: dict | None, place: dict | None) -> tuple[bool, str] | None:
    """(allowed, level) for the first level that decides, or None when no rule applies to this place."""
    if not rule: return None
    p = place or {}
    codes = {"country": p.get("country") or "", "state": p.get("state") or "", "district": p.get("city") or "", "area": p.get("pin") or ""}
    for lvl in LEVELS:
        code = codes[lvl]
        v = (rule.get(lvl) or {}).get(code) if code else None
        if v in ("on", "off"): return v == "on", lvl
    if p.get("lat") is not None and p.get("lng") is not None:
        for c in rule.get("radius") or []:
            if _km(c, p) <= c["km"]: return c["value"] == "on", "radius"
    return None


def validate(db: Session, rule: dict) -> dict:
    from .geo_india import GeoDistrict, GeoPin, GeoState, ensure_seed
    ensure_seed(db)
    out: dict = {}
    for lvl in LEVELS:
        m = rule.get(lvl) or {}
        if not isinstance(m, dict): raise HTTPException(422, f"{lvl} must be an object of code to on or off")
        clean = {}
        for code, v in m.items():
            if v in (None, "clear"): continue
            if v not in ("on", "off"): raise HTTPException(422, f"{lvl} {code}: value must be on, off or clear")
            if lvl == "country" and code != "IN": raise HTTPException(422, "Only India (IN) is a country here")
            if lvl == "state" and not db.get(GeoState, str(code).upper()): raise HTTPException(422, f"Unknown state code {code}")
            if lvl == "district" and not db.get(GeoDistrict, str(code)): raise HTTPException(422, f"Unknown district id {code} (write STATE:district-slug)")
            if lvl == "area" and not db.get(GeoPin, str(code)): raise HTTPException(422, f"Unknown PIN {code}")
            clean[str(code).upper() if lvl in ("country", "state") else str(code)] = v
        out[lvl] = clean
    radius = rule.get("radius") or []
    if not isinstance(radius, list) or len(radius) > MAX_RADIUS: raise HTTPException(422, f"radius must be a list of up to {MAX_RADIUS} circles")
    cs = []
    for c in radius:
        try: lat, lng, km = float(c["lat"]), float(c["lng"]), float(c["km"])
        except (KeyError, TypeError, ValueError): raise HTTPException(422, "each radius needs lat, lng and km")
        if not (6 <= lat <= 38 and 68 <= lng <= 98): raise HTTPException(422, "radius centre must be inside India")
        if not (0 < km <= 500): raise HTTPException(422, "radius km must be above 0 and at most 500")
        if c.get("value") not in ("on", "off"): raise HTTPException(422, "radius value must be on or off")
        cs.append({"lat": lat, "lng": lng, "km": km, "value": c["value"]})
    out["radius"] = cs
    return out


def effective(db: Session, key: str, place: dict | None, uid: str | None = None) -> dict:
    from . import feature_registry as FR
    ld = load(db); rolls = FR.rollouts(db)
    ctx = {"place": place, "rules": ld["rules"], "emergencyOff": ld["emergencyOff"]}
    f, why = FR.apply({key: True}, {k: v for k, v in rolls.items() if k == key}, FR.holds(db), uid, FR.modes(db), {}, None, ctx)
    return {"key": key, "place": place or {}, "value": f.get(key, False), "decidedBy": why.get(key, "on")}


@router.get("/admin/features/where/{key}")
def get_rules(key: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .feature_registry import _key
    k = _key(key); return {"key": k, "rule": load(db)["rules"].get(k) or {}, "version": _rule_ver(db, k), "stopVersion": _feature_ver(db, k)}


@router.put("/admin/features/where/{key}")
def put_rules(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .feature_registry import NEVER_LIFTED, _key
    key = _key(key)
    if key in NEVER_LIFTED: raise HTTPException(400, "This feature is protected and cannot be limited by place")
    reason = str(b.get("reason") or "").strip()
    if len(reason) < 5: raise HTTPException(400, "Give a reason of at least 5 characters")
    rule = validate(db, b)
    base = _seen(b, _rule_ver(db, key))
    if (g := MC.gate(db, a, "policy", "location.rules", {"key": key, "rule": rule, "reason": reason, "base": base}, 0, f"location rules for {key}: {_text(rule)}", always=True)): return g
    apply_rules(db, key, rule, a, reason, base)
    return {"key": key, "rule": rule}


STALE = "the rule changed since this request; ask again"
CHANGED = "changed since you opened it; reload"


def _seen(body: dict, current: str) -> str:
    """The version the admin read, sent with the write. A write on an older read is refused; a write without one is refused."""
    v = body.get("version")
    if v is None: raise HTTPException(422, "reload and try again (version missing)")
    if v != current: raise HTTPException(409, CHANGED)
    return v


def apply_rules(db: Session, key: str, rule: dict, a, reason: str = "", base: str | None = None) -> None:
    row = kv_lock(db, ROW[0], ROW[1], {"emergencyOff": False, "rules": {}})
    v = dict(row.value or {}); rules = dict(v.get("rules") or {})
    if base is not None and base != _ver(rules.get(key) or {}): raise HTTPException(409, STALE)
    if any(rule.get(l) for l in LEVELS) or rule.get("radius"): rules[key] = rule
    else: rules.pop(key, None)
    row.value = {"emergencyOff": v.get("emergencyOff") is True, "rules": rules}
    audit(db, a.handle, "feature.where", f"{key}: {_text(rule)} ({reason})"[:300]); __import__('app.config_resolver', fromlist=['invalidate']).invalidate(db); db.commit()


@router.get("/admin/features/where-emergency")
def emergency_state(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    row = db.query(M.Audit).filter(M.Audit.action == "feature.emergency").order_by(M.Audit.id.desc()).first()
    off = load(db)["emergencyOff"]
    return {"emergencyOff": off, "by": row.actor if row else None, "at": row.at if row else None, "version": _ver({"off": off}),
            "pending": pending_for(db, ("location.emergency",))}


@router.get("/admin/features/where/{key}/pending")
def pending_rules(key: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .feature_registry import _key
    return {"key": _key(key), "pending": pending_for(db, ("location.rules", "location.feature_emergency"), _key(key))}


@router.put("/admin/features/where-emergency")
def put_emergency(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    off = b.get("off") is True
    reason = str(b.get("reason") or "").strip()
    if len(reason) < 5: raise HTTPException(400, "Give a reason of at least 5 characters")
    base = _seen(b, _ver({"off": load(db)["emergencyOff"]}))
    if (g := MC.gate(db, a, "policy", "location.emergency", {"off": off, "reason": reason, "base": base}, 0, f"emergency switch-off: {'on' if off else 'lifted'}", always=True)): return g
    set_emergency(db, {"off": off, "reason": reason, "base": base}, a)
    return {"emergencyOff": off}


def set_emergency(db: Session, p: dict, a) -> None:
    row = kv_lock(db, ROW[0], ROW[1], {"emergencyOff": False, "rules": {}})
    v = dict(row.value or {})
    if p.get("base") is not None and p["base"] != _ver({"off": v.get("emergencyOff") is True}): raise HTTPException(409, STALE)
    row.value = {"emergencyOff": p.get("off") is True, "rules": v.get("rules") or {}}
    audit(db, a.handle, "feature.emergency", f"off={p.get('off') is True} ({p.get('reason', '')})"[:300]); __import__('app.config_resolver', fromlist=['invalidate']).invalidate(db); db.commit()


def effective_view(key: str, state: str = "", district: str = "", pin: str = "", lat: float | None = None, lng: float | None = None,
                   uid: str = "", a: M.User = None, db: Session = None):
    from .feature_registry import _key
    place = {"country": "IN", "state": state.upper(), "city": district, "pin": pin, "lat": lat, "lng": lng}
    if uid:   # a per-person read: logged with who looked, whose, and which switch
        audit(db, a.handle, "feature.where.effective_read", f"{_key(key)} uid={uid}"[:300]); db.commit()
    return effective(db, _key(key), place, uid or None)


@router.get("/admin/features/where/{key}/effective")
def place_view(key: str, state: str = "", district: str = "", pin: str = "", lat: float | None = None, lng: float | None = None,
               a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """The decision for a place the admin types (state code, STATE:district id, PIN). No person is read here."""
    return effective_view(key, state, district, pin, lat, lng, "", a, db)


@router.get("/admin/features/where/{key}/people/{uid}/effective")
def person_view(key: str, uid: str, state: str = "", district: str = "", pin: str = "", a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """The decision for one person (logged as a private read): the place is the admin's typed place, or the person's own if left empty."""
    return effective_view(key, state, district, pin, None, None, uid, a, db)


@router.put("/admin/features/where/{key}/emergency")
def put_feature_emergency(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Stop or lift one feature India-wide. A stop remembers the India value that was there, and a lift puts that value back."""
    from .feature_registry import NEVER_LIFTED, _key
    key = _key(key)
    if key in NEVER_LIFTED: raise HTTPException(400, "This feature is protected and cannot be stopped by place")
    reason = str(b.get("reason") or "").strip()
    if len(reason) < 5: raise HTTPException(400, "Give a reason of at least 5 characters")
    off = b.get("off") is True
    base = _seen(b, _feature_ver(db, key))
    if (g := MC.gate(db, a, "policy", "location.feature_emergency", {"key": key, "off": off, "reason": reason, "base": base}, 0, f"{'stop' if off else 'lift'} {key} across India", always=True)): return g
    set_feature_emergency(db, {"key": key, "off": off, "reason": reason, "base": base}, a)
    return {"key": key, "off": off}


def set_feature_emergency(db: Session, p: dict, a) -> None:
    key, off = p["key"], p["off"] is True
    row = kv_lock(db, ROW[0], ROW[1], {"emergencyOff": False, "rules": {}})
    v = dict(row.value or {}); rules = dict(v.get("rules") or {})
    stops_row = kv_lock(db, "featureWhere", "feature_stops", {})
    stops = dict(stops_row.value or {})
    rule = dict(rules.get(key) or {}); country = dict(rule.get("country") or {})
    if p.get("base") is not None and p["base"] != _ver({"in": country.get("IN"), "stopped": key in stops}): raise HTTPException(409, STALE)
    if off:
        if key not in stops: stops[key] = country.get("IN")
        country["IN"] = "off"
    elif key in stops:
        prior = stops.pop(key)
        if prior is None: country.pop("IN", None)
        else: country["IN"] = prior
    else:
        return
    rule["country"] = country
    if any(rule.get(l) for l in LEVELS) or rule.get("radius"): rules[key] = rule
    else: rules.pop(key, None)
    row.value = {"emergencyOff": v.get("emergencyOff") is True, "rules": rules}
    stops_row.value = stops
    audit(db, a.handle, "feature.where_stop", f"{key} {'stopped' if off else 'lifted'} India-wide ({p.get('reason', '')})"[:300])
    from .config_resolver import invalidate
    invalidate(db); db.commit()


MC.LOOK["location.feature_emergency"] = "Location stop: is the feature stopped (or lifted) across India, as asked?"
MC.register("location.feature_emergency")(lambda db, p, ap: set_feature_emergency(db, p, ap))
MC.register("location.rules")(lambda db, p, ap: apply_rules(db, p["key"], p["rule"], ap, p.get("reason", "")))
MC.register("location.emergency")(lambda db, p, ap: set_emergency(db, p, ap))


# ---------------- L1533 safety events: a named stop for some places, with an end time; it switches features off there and clears itself
MAX_EVENT_DAYS = 30
# What an event never switches off, even under "*": what keeps people safe where something is happening, and their rights (reporting,
# blocking, SOS and emergency contacts, sign-in, data export, account delete). The lists that already guard these, plus names as a net.
_NEVER_OFF_NAMES = __import__("re").compile(r"safe|safety|report|block|emergenc|sos|export|erase|delete|passkey|password|login|signin|2fa|mfa|totp|consent|speakUp|duress|vault|recover|appeal", __import__("re").I)


def never_off(key: str) -> bool:
    from .feature_center import ESSENTIAL, QUIET
    from .feature_registry import NEVER_LIFTED, PROTECTED, PROTECTS
    from .settings_guard import PROTECT
    return (key in PROTECTED or key in NEVER_LIFTED or key in PROTECTS or key in QUIET or key in ESSENTIAL
            or f"features.{key}" in PROTECT or bool(_NEVER_OFF_NAMES.search(key)))


def _events_ver(db: Session) -> str: return _ver([e.get("id") for e in load(db)["events"]])


def _event_in(db: Session, b: dict) -> dict:
    name = str(b.get("name") or "").strip()
    if not 3 <= len(name) <= 80: raise HTTPException(422, "Name the event (3 to 80 characters)")
    ends = b.get("endsAt")
    if not isinstance(ends, int) or isinstance(ends, bool) or not M.now_ms() < ends <= M.now_ms() + MAX_EVENT_DAYS * 86_400_000:
        raise HTTPException(422, f"endsAt is a time in the next {MAX_EVENT_DAYS} days (ms)")
    keys = b.get("keys")
    from .feature_registry import NEVER_LIFTED, _key
    if keys == ["*"]: pass
    elif isinstance(keys, list) and 1 <= len(keys) <= 100: keys = [_key(k) for k in keys if isinstance(k, str)]
    else: raise HTTPException(422, 'keys is a list of features, or ["*"] for every one')
    if (no := sorted(k for k in keys if k != "*" and (k in NEVER_LIFTED or never_off(k)))):
        raise HTTPException(400, f"An event can't switch these off (safety, reporting, sign-in or people's rights): {', '.join(no)}")
    rule = validate(db, b.get("place") or {})
    for lvl in LEVELS:
        if any(x != "off" for x in (rule.get(lvl) or {}).values()): raise HTTPException(422, "An event only switches things off: every place is off")
    if any(c["value"] != "off" for c in rule.get("radius") or []): raise HTTPException(422, "An event only switches things off: every circle is off")
    if not any(rule.get(lvl) for lvl in LEVELS) and not rule.get("radius"): raise HTTPException(422, "Name at least one place")
    return {"id": f"ev_{hashlib.sha256(f'{name}{ends}{M.now_ms()}'.encode()).hexdigest()[:10]}", "name": name, "endsAt": ends, "keys": keys, "rule": rule}


@router.get("/admin/features/where-events")
def list_events(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    return {"events": load(db)["events"], "version": _events_ver(db), "pending": pending_for(db, ("location.event", "location.event_end"))}


@router.put("/admin/features/where-events")
def put_event(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    reason = str(b.get("reason") or "").strip()
    if len(reason) < 5: raise HTTPException(400, "Give a reason of at least 5 characters")
    ev = _event_in(db, b); base = _seen(b, _events_ver(db))
    if (g := MC.gate(db, a, "policy", "location.event", {"event": ev, "reason": reason, "base": base}, 0,
                     f"safety event {ev['name']} until {ev['endsAt']}: {_text(ev['rule'])}", always=True)): return g
    add_event(db, {"event": ev, "reason": reason, "base": base}, a)
    return {"event": ev}


def _events_row(db: Session, base: str | None):
    row = kv_lock(db, ROW[0], ROW[1], {"emergencyOff": False, "rules": {}})
    v = dict(row.value or {}); now = M.now_ms()
    live = [e for e in (v.get("events") or []) if isinstance(e, dict) and e.get("endsAt", 0) > now]
    if base is not None and base != _ver([e.get("id") for e in live]): raise HTTPException(409, STALE)
    return row, v, live


def add_event(db: Session, p: dict, a) -> None:
    row, v, live = _events_row(db, p.get("base"))
    row.value = {**v, "events": [*live, p["event"]]}
    audit(db, a.handle, "feature.where_event", f"{p['event']['name']} until {p['event']['endsAt']}: {_text(p['event']['rule'])} ({p.get('reason', '')})"[:300])
    from .config_resolver import invalidate
    invalidate(db); db.commit()


@router.delete("/admin/features/where-events/{eid}")
def end_event(eid: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    reason = str(b.get("reason") or "").strip()
    if len(reason) < 5: raise HTTPException(400, "Give a reason of at least 5 characters")
    if not any(e["id"] == eid for e in load(db)["events"]): raise HTTPException(404, "No running event with that id")
    base = _seen(b, _events_ver(db))
    if (g := MC.gate(db, a, "policy", "location.event_end", {"id": eid, "reason": reason, "base": base}, 0, f"end safety event {eid} early", always=True)): return g
    drop_event(db, {"id": eid, "reason": reason, "base": base}, a)
    return {"ended": eid}


def drop_event(db: Session, p: dict, a) -> None:
    row, v, live = _events_row(db, p.get("base"))
    row.value = {**v, "events": [e for e in live if e["id"] != p["id"]]}
    audit(db, a.handle, "feature.where_event_end", f"{p['id']} ({p.get('reason', '')})"[:300])
    from .config_resolver import invalidate
    invalidate(db); db.commit()


MC.LOOK["location.event"] = "Safety event: is it listed, with the places, features and end time asked for?"
MC.LOOK["location.event_end"] = "Safety event: is it gone from the running list?"
MC.register("location.event")(lambda db, p, ap: add_event(db, p, ap))
MC.register("location.event_end")(lambda db, p, ap: drop_event(db, p, ap))
