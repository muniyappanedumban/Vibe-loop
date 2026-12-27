"""R50 Smart Filters (owner, confirmed 2 Dec): text, time, location, mood, weather, date and festival overlays for the EXISTING photo and
video editor (the app renders them; this is the catalogue and its admin control). Everything is OFF until the admin switches it on.

Switches (base config layer, so every change is versioned, audited and can be put back through /admin/config/base history):
  features.smartFilters                       master
  features.sf<Type> for each TYPE             time, location, mood, weather, date, festival, smartText (one per collection type)
  features.sfAnimatedText, sfMultilingual, sfAutoTime, sfAutoLocation, sfWeatherInfo, sfCustomTemplates   (the spec's other ON/OFFs)
  defaults.{hush,glow}.smartFilters.<type>    per-mode (registered in user_app.SETTINGS): a collection shows in Hush / Glow only where that mode has it on (default: off)
Templates (KV ns "sfTemplate", one row per template; no migration): draft → published → disabled, each save versioned (last 20 kept),
any version restorable as a new draft. Plans: a template may name the plans that get it (empty = everyone). People: the admin may keep a
person away from smart filters (KV ns "sfUser"), with a reason; audited.
Privacy (owner + vibeloop1): no template carries a place or a time of its own. {city}, {district}, {state}, {time}, {date}, {weekday},
{weather} are placeholders the app fills on the phone, from what the person chose; never precise coordinates, never published by itself.
Weather text is decorative unless sfWeatherInfo is on AND a real weather source is connected (no paid API is used)."""
import copy, re, secrets, time
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .layers import Sticker, check as check_layers
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["smart-filters"])
STAFF = perm("config")
TYPES = ("smartText", "time", "location", "mood", "weather", "date", "festival")
TYPE_KEY = {t: "sf" + t[0].upper() + t[1:] for t in TYPES}          # time -> sfTime, smartText -> sfSmartText
EXTRA = ("sfAnimatedText", "sfMultilingual", "sfAutoTime", "sfAutoLocation", "sfWeatherInfo", "sfCustomTemplates")
MODES = ("hush", "glow")
LANGS = ("en", "hi", "ta", "te", "kn", "ml", "bn", "mr", "gu", "pa", "or", "as", "ur")
STATES = ("draft", "published", "disabled")
PLACEHOLDERS = {"city", "district", "state", "time", "date", "weekday", "month", "year", "weather", "name"}
STYLE_KEYS = {"font": str, "weight": int, "size": int, "color": str, "gradient": list, "shadow": dict, "outline": dict, "glow": dict,
              "bg": str, "bgAlpha": float, "align": str, "letterSpacing": float, "lineSpacing": float, "rotation": float,
              "position": dict, "animation": str, "durationMs": int, "opacity": float, "lens": str, "stickers": list, "clock": str, "hours": int}
ANIMATIONS = ("none", "fade", "pop", "slide", "typewriter", "pulse")      # the app maps each to its own motion, Reduce Motion respected
FONTS = ("NotoSans", "NotoSansTamil", "NotoSansDevanagari", "NotoSansTelugu")   # the fonts the app ships today (owner-approved, assets/fonts);
# Kannada, Malayalam, Bengali, Gujarati, Gurmukhi, Oriya, Nastaliq and display fonts are new downloads: added here only after the owner's yes.
NS, USERS = "sfTemplate", "sfUser"   # sfUser = staff's "keep this person away" record: a moderation record, kept on erase like other staff actions
KEEP = 20
COLOR = re.compile(r"^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$")
COORD = re.compile(r"-?\d{1,3}\.\d{3,}\s*[,;]\s*-?\d{1,3}\.\d{3,}")     # something that looks like lat,lng

from .config_resolver import BASE
BASE["features"].setdefault("smartFilters", False)
for _k in (*TYPE_KEY.values(), *EXTRA): BASE["features"].setdefault(_k, False)


def _now() -> int: return int(time.time() * 1000)


def _clean_text(s, field: str, n: int = 120) -> str:
    if not isinstance(s, str) or not s.strip() or len(s) > n: raise HTTPException(422, f"{field}: 1–{n} characters")
    if COORD.search(s): raise HTTPException(422, f"{field}: no coordinates in a template; use {{city}} and the person chooses")
    for p in re.findall(r"\{([a-zA-Z]+)\}", s):
        if p not in PLACEHOLDERS: raise HTTPException(422, f"{field}: unknown placeholder {{{p}}}")
    return s


def _style(st) -> dict:
    if st is None: return {}
    if not isinstance(st, dict) or len(str(st)) > 4000: raise HTTPException(422, "style: an object, at most 4000 characters")
    out = {}
    for k, v in st.items():
        t = STYLE_KEYS.get(k)
        if t is None: raise HTTPException(422, f"style.{k}: not a known style setting")
        if t is float and isinstance(v, int) and not isinstance(v, bool): v = float(v)
        if not isinstance(v, t) or isinstance(v, bool): raise HTTPException(422, f"style.{k}: wrong type")
        out[k] = v
    for k in ("color", "bg"):
        if k in out and not COLOR.match(out[k]): raise HTTPException(422, f"style.{k}: a colour like #RRGGBB")
    if "gradient" in out and (not 2 <= len(out["gradient"]) <= 4 or not all(isinstance(c, str) and COLOR.match(c) for c in out["gradient"])): raise HTTPException(422, "style.gradient: 2–4 colours")
    for k, lo, hi in (("size", 8, 200), ("weight", 100, 900), ("durationMs", 0, 60000), ("hours", 12, 24)):
        if k in out and not lo <= out[k] <= hi: raise HTTPException(422, f"style.{k}: {lo}–{hi}")
    if "animation" in out and out["animation"] not in ANIMATIONS: raise HTTPException(422, f"style.animation: one of {', '.join(ANIMATIONS)}")
    if "font" in out and out["font"] not in FONTS: raise HTTPException(422, "style.font: one of the fonts the app ships")
    if "position" in out:
        ps = out["position"]
        if set(ps) != {"x", "y"} or not all(isinstance(ps[k], (int, float)) and not isinstance(ps[k], bool) and 0 <= ps[k] <= 1 for k in ("x", "y")): raise HTTPException(422, "style.position: {x, y} each 0–1")
    for k in ("opacity", "bgAlpha"):
        if k in out and not 0 <= out[k] <= 1: raise HTTPException(422, f"style.{k}: 0–1")
    if "hours" in out and out["hours"] not in (12, 24): raise HTTPException(422, "style.hours: 12 or 24")
    return out


def _check(b: dict, partial: bool = False) -> dict:
    out = {}
    if not partial or "type" in b:
        if b.get("type") not in TYPES: raise HTTPException(422, f"type: one of {', '.join(TYPES)}")
        out["type"] = b["type"]
    if not partial or "name" in b: out["name"] = _clean_text(b.get("name"), "name", 60)
    if not partial or "category" in b: out["category"] = _clean_text(b.get("category"), "category", 40)
    if not partial or "text" in b:
        tx = b.get("text")
        if isinstance(tx, str): out["text"] = {"en": _clean_text(tx, "text")}
        elif isinstance(tx, dict) and tx and all(l in LANGS for l in tx): out["text"] = {l: _clean_text(v, f"text.{l}") for l, v in tx.items()}
        else: raise HTTPException(422, f"text: words, or {{language: words}} with languages {', '.join(LANGS)}")
    if "style" in b: out["style"] = _style(b.get("style"))
    if "plans" in b:
        pl = b.get("plans") or []
        if not isinstance(pl, list) or len(pl) > 20 or not all(isinstance(p, str) and 1 <= len(p) <= 40 for p in pl): raise HTTPException(422, "plans: up to 20 plan ids")
        out["plans"] = pl
    if "animated" in b:
        if not isinstance(b["animated"], bool): raise HTTPException(422, "animated: true or false")
        out["animated"] = b["animated"]
    return out


def _reason(b: dict) -> str:
    r = str(b.get("reason") or "").strip()
    if not 5 <= len(r) <= 300: raise HTTPException(422, "A reason (5–300 characters) is required")
    return r


def _row(db: Session, tid: str, lock: bool = False) -> M.KV:
    r = db.get(M.KV, (NS, tid), with_for_update=lock, populate_existing=lock)
    if not r: raise HTTPException(404, "Template not found")
    return r


def _save(db: Session, r: M.KV, doc: dict, a: M.User, what: str, reason: str = ""):
    hist = list(doc.pop("history", []) or [])
    snap = {k: copy.deepcopy(v) for k, v in doc.items() if k != "history"}
    hist.insert(0, {"version": doc["version"], "what": what, "by": a.handle, "at": _now(), "reason": reason, "doc": snap})
    doc["history"] = hist[:KEEP]
    r.value = doc
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(r, "value"); _bump(db)
    audit(db, a.handle, f"smartfilter.{what}", f"{doc['id']} v{doc['version']} {doc['state']} {reason}"[:300])


def out(doc: dict, staff: bool = True) -> dict:
    d = {k: v for k, v in doc.items() if k != "history" and (staff or k not in ("by", "plans"))}
    if staff: d["history"] = [{k: h[k] for k in ("version", "what", "by", "at", "reason")} for h in doc.get("history", [])]
    return d


# ---------------------------------------------------------------- admin
@router.get("/admin/smart-filters/templates")
def list_templates(type: str | None = None, state: str | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS))]
    rows = [d for d in rows if (not type or d.get("type") == type) and (not state or d.get("state") == state)]
    return {"items": [out(d) for d in sorted(rows, key=lambda d: (d.get("type"), d.get("category"), d.get("name")))][:2000],
            "types": list(TYPES), "langs": list(LANGS), "placeholders": sorted(PLACEHOLDERS), "styleKeys": sorted(STYLE_KEYS),
            "fonts": list(FONTS), "animations": list(ANIMATIONS)}


@router.post("/admin/smart-filters/templates")
def create(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    d = _check(b); tid = "sft_" + secrets.token_hex(6)
    doc = {"id": tid, **d, "style": d.get("style", {}), "plans": d.get("plans", []), "animated": d.get("animated", False), "state": "draft",
           "version": 1, "by": a.handle, "at": _now()}
    r = M.KV(ns=NS, key=tid, value={}); db.add(r); _save(db, r, doc, a, "create"); db.commit(); return out(r.value)


@router.put("/admin/smart-filters/templates/{tid}")
def edit(tid: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = _row(db, tid, lock=True); doc = copy.deepcopy(r.value)
    if b.get("version") != doc["version"]: raise HTTPException(409, "Someone changed this template; reload it first")
    doc.update(_check(b, partial=True)); doc["version"] += 1; doc["state"] = "draft"    # an edit goes back to draft: a second look before it is live
    doc["by"], doc["at"] = a.handle, _now(); _save(db, r, doc, a, "edit"); db.commit(); return out(r.value)


@router.post("/admin/smart-filters/templates/{tid}/{action}")
def act(tid: str, action: str, b: dict = Body(default={}), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if action not in ("publish", "disable", "restore"): raise HTTPException(404, "Unknown action")
    reason = _reason(b); r = _row(db, tid, lock=True); doc = copy.deepcopy(r.value)
    if action == "restore":
        v = b.get("version"); h = next((h for h in doc.get("history", []) if h["version"] == v and not isinstance(v, bool)), None)
        if not h: raise HTTPException(422, "version must name a kept version")
        keep = doc.get("history", []); doc = {**copy.deepcopy(h["doc"]), "history": keep, "state": "draft"}
    else: doc["state"] = "published" if action == "publish" else "disabled"
    doc["version"] = r.value["version"] + 1; doc["by"], doc["at"] = a.handle, _now()
    _save(db, r, doc, a, action, reason); db.commit(); return out(r.value)


@router.delete("/admin/smart-filters/templates/{tid}")
def remove(tid: str, b: dict = Body(default={}), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    reason = _reason(b); r = _row(db, tid, lock=True)
    audit(db, a.handle, "smartfilter.delete", f"{tid} {r.value.get('name')} ({reason})"[:300]); db.delete(r); _bump(db); db.commit(); return {"ok": True}


@router.put("/admin/smart-filters/users/{uid}")
def user_access(uid: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Keep one person away from smart filters (or let them back). Per person; with a reason; audited."""
    if not db.get(M.User, uid): raise HTTPException(404, "User not found")
    reason = _reason(b); blocked = b.get("blocked")
    if not isinstance(blocked, bool): raise HTTPException(422, "blocked: true or false")
    if blocked: db.merge(M.KV(ns=USERS, key=uid, value={"blocked": True, "reason": reason, "by": a.handle, "at": _now()}))
    elif (r := db.get(M.KV, (USERS, uid))): db.delete(r)
    audit(db, a.handle, "smartfilter.user", f"{uid} {'blocked' if blocked else 'allowed'} ({reason})"[:300]); db.commit()
    return {"uid": uid, "blocked": blocked}


# ---------------------------------------------------------------- the app
def _bump(db: Session):
    """Catalogue version: every save/delete moves it, so the cached published list is never stale past the change."""
    if not db.get(M.KV, ("sfMeta", "ver")):
        if db.bind.dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import insert as _ins
            db.execute(_ins(M.KV).values(ns="sfMeta", key="ver", value={"n": 0}).on_conflict_do_nothing())
        else: db.add(M.KV(ns="sfMeta", key="ver", value={"n": 0})); db.flush()
    r = db.get(M.KV, ("sfMeta", "ver"), with_for_update=True, populate_existing=True)   # two saves can't both write n+1 (vibeloop2)
    r.value = {"n": int((r.value or {}).get("n", 0)) + 1}


def _published(db: Session) -> list[dict]:
    """vibeloop2 R50 read (MED, scale): the app's list is read on every editor open, so the published templates are cached (60 s, keyed by the
    catalogue version) WITHOUT their history; only plans/type/animated are kept beside the public shape for the per-person filter."""
    from .cache import cache
    r = db.get(M.KV, ("sfMeta", "ver")); ver = int(((r.value if r else None) or {}).get("n", 0))
    def build():
        rows = db.scalars(select(M.KV.value).where(M.KV.ns == NS)).all()
        return [{"doc": out(d, staff=False), "plans": d.get("plans") or [], "type": d.get("type"), "animated": bool(d.get("animated"))}
                for d in rows if d.get("state") == "published"]
    return cache.get_or_set(f"sf:pub:{ver}", 60, build)


def _plans(db: Session, u: M.User) -> set[str]:
    return set(db.scalars(select(M.Subscription.plan_id).where(M.Subscription.user_id == u.id, M.Subscription.status == "active")))


@router.get("/smart-filters")
def catalogue(mode: str = Query("glow", pattern="^(hush|glow)$"), lang: str | None = Query(None, max_length=3),
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What this person's editor may offer now: published templates of the collections that are on (master, the collection, and this
    mode), for their plan, unless the admin keeps them away. Nothing here is personal: places, times and weather are filled on the phone."""
    from .realtime import feature
    from .user_app import setting
    # every name literal: the switch scan (test_switches_closed) reads each one
    sw = {"smartFilters": bool(feature(db, u, "smartFilters")), "sfAnimatedText": bool(feature(db, u, "sfAnimatedText")),
          "sfMultilingual": bool(feature(db, u, "sfMultilingual")), "sfAutoTime": bool(feature(db, u, "sfAutoTime")),
          "sfAutoLocation": bool(feature(db, u, "sfAutoLocation")), "sfWeatherInfo": bool(feature(db, u, "sfWeatherInfo")),
          "sfCustomTemplates": bool(feature(db, u, "sfCustomTemplates"))}
    kinds = {"smartText": feature(db, u, "sfSmartText"), "time": feature(db, u, "sfTime"), "location": feature(db, u, "sfLocation"),
             "mood": feature(db, u, "sfMood"), "weather": feature(db, u, "sfWeather"), "date": feature(db, u, "sfDate"), "festival": feature(db, u, "sfFestival")}
    on = {t for t in TYPES if sw["smartFilters"] and kinds[t] and setting(db, f"defaults.{mode}.smartFilters.{t}", u) is True}
    if not on or db.get(M.KV, (USERS, u.id)): return {"types": [], "templates": [], "switches": {**sw, "weatherInfo": False}}
    plans = _plans(db, u)
    items = [p["doc"] for p in _published(db) if p["type"] in on and (not p["plans"] or plans & set(p["plans"])) and (sw["sfAnimatedText"] or not p["animated"])]
    if not sw["sfMultilingual"]: items = [{**i, "text": {"en": (i.get("text") or {}).get("en") or next(iter((i.get("text") or {}).values()), "")}} for i in items]
    elif lang in LANGS: items = sorted(items, key=lambda i: lang not in (i.get("text") or {}))   # the person's language first
    return {"types": sorted(on), "templates": items[:2000],
            "switches": {**sw, "weatherInfo": False}}   # real weather only once a weather source is connected; none is (no paid API)


# ---------------------------------------------------------------- a person's own looks (features.sfCustomTemplates, 27 Dec): words and drawings they placed, kept under a name, only for them
OWN, OWN_MAX = "sfown", 12      # one KV row per person


class OwnLook(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=40); layers: list[Sticker] = Field(min_length=1, max_length=8)


def _own_on(db: Session, u: M.User):
    from .realtime import feature
    if feature(db, u, "smartFilters") is not True or feature(db, u, "sfCustomTemplates") is not True or db.get(M.KV, (USERS, u.id)): raise HTTPException(403, "Own looks aren't available")


def _own(db: Session, uid: str, lock: bool = False) -> list[dict]:
    r = db.get(M.KV, (OWN, uid), with_for_update=lock, populate_existing=lock); return list((r.value.get("items") if r else None) or [])


def _own_put(db: Session, uid: str, xs: list[dict]) -> dict:
    db.merge(M.KV(ns=OWN, key=uid, value={"items": xs})); db.commit(); return {"items": xs, "max": OWN_MAX}


@router.get("/smart-filters/mine")
def own_looks(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _own_on(db, u); return {"items": _own(db, u.id), "max": OWN_MAX}


@router.post("/smart-filters/mine")
def keep_look(b: OwnLook, u: M.User = Depends(write_limit("ownlook")), db: Session = Depends(get_db)):
    """Only words, drawings and a theme: no place, no photo, no file, so an old look can't bring back where somebody was."""
    _own_on(db, u); name = b.name.strip()
    if not name: raise HTTPException(422, "Give the look a name")
    if any(s.kind not in ("text", "art", "theme") or s.tag for s in b.layers): raise HTTPException(422, "A look keeps words, drawings and a theme, not places or pictures")
    ls = check_layers(b.layers, True); db.get(M.User, u.id, with_for_update=True); xs = _own(db, u.id, True)
    if any(x["name"].casefold() == name.casefold() for x in xs): raise HTTPException(409, "You have a look with this name")
    if len(xs) >= OWN_MAX: raise HTTPException(409, f"You can keep up to {OWN_MAX} looks. Remove one first.")
    return _own_put(db, u.id, [{"id": "ol_" + secrets.token_hex(5), "name": name, "layers": ls}, *xs])


@router.delete("/smart-filters/mine/{lid}")
def drop_look(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _own_on(db, u); db.get(M.User, u.id, with_for_update=True); xs = _own(db, u.id, True)
    if not any(x["id"] == lid for x in xs): raise HTTPException(404, "That look is gone")
    return _own_put(db, u.id, [x for x in xs if x["id"] != lid])
