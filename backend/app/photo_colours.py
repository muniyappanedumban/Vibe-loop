"""Colours from a photo (features.photoColours, OFF; owner yes 26 Dec 2026). The phone finds the colours of a person's own photo (mobile/src/engines/palette.ts); the photo itself is never sent.
Here five colours and a pair come in, are checked against the lowest contrast our staff allow, and go where the person ticked: the app, the chats, their own message bubbles, their profile cover, their
own websites. What was there before is kept and comes back with one tap.
  GET /me/photo-colours · PUT /me/photo-colours {look, pair, places, sites} · DELETE /me/photo-colours
Staff: App settings (the places, the lowest contrast). Extends the colour studio (user_themes), the bubble colours (routes_hush_settings), the profile look (profile_theme) and the site looks (sites):
each of them asks here whether a value made from a photo may be worn, so switching this part off shows everybody their usual colours at once.
KV photolook {uid} {look, pair, places, sites, was, at}. A pair is written "photo:#112233-#445566"; an older app doesn't know it and shows the usual colours."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, near_base as N, user_themes as UT
from .config_resolver import contrast
from .db import get_db
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

KEY, NS = "photoColours", "photolook"
PLACES = ["app", "chats", "bubbles", "profile", "sites", "ads", "stories"]      # ads and stories: only offered on the phone, nothing is kept here
FORM = r"photo:#[0-9A-Fa-f]{6}-#[0-9A-Fa-f]{6}"
MODULE = {"app": "glow", "chats": "hush"}
router = APIRouter(tags=["appearance"])


def read_pair(v) -> tuple[str, str] | None:
    """The two colours of a look made from a photo. None for anything else, and for colours on which white words can't be read."""
    if not isinstance(v, str) or not re.fullmatch(FORM, v): return None
    a, b = v[6:13].upper(), v[14:21].upper(); return (a, b) if min(contrast(a, "#FFFFFF"), contrast(b, "#FFFFFF")) >= 4.45 else None

def places(db: Session, u: M.User | None) -> list[str]:
    from .user_app import setting
    v = setting(db, "defaults.engines.photoPlaces", u); return [p for p in PLACES if p in (v if isinstance(v, list) else PLACES)]

def may(db: Session, u: M.User | None, place: str | None = None) -> bool:
    from .realtime import feature
    return feature(db, u, KEY) is True and (place is None or place in places(db, u))

def pair_ok(db: Session, u: M.User, v, place: str) -> bool: return read_pair(v) is not None and may(db, u, place)

def lowest(db: Session, u: M.User) -> float:
    from .user_app import limit
    return limit(db, "limits.photoContrast", 45, 45, 70, u) / 10

def mine(db: Session, u: M.User, value: dict, studio: bool) -> dict:
    """Own colours to show (user_themes): those from the colour studio while it is on, those from a photo while this part is on for that place."""
    made = set(value.get("photo") or []); return {m: value[m] for p, m in MODULE.items() if value.get(m) and (may(db, u, p) if m in made else studio)}

def _here(db: Session, u: M.User) -> list[str]:
    from . import profile_theme as PT
    from .sites import may as sites_may
    return [p for p in places(db, u) if (p != "profile" or PT.on(db, u)) and (p != "sites" or sites_may(db, u))]

def _sites(db: Session, u: M.User) -> list[dict]:
    from . import sites as ST
    return [s for s in (ST._get(db, i) for i in ST._list(db, u.id)) if s]

def _j(db: Session, u: M.User) -> dict:
    v = N.get(db, NS, u.id) or {}; here = _here(db, u)
    return {"places": here, "sites": [{"id": s["id"], "title": s["title"], "worn": read_pair(s.get("look")) is not None} for s in _sites(db, u)] if "sites" in here else [], "lowest": lowest(db, u),
            "worn": {"look": v["look"], "pair": v["pair"], "places": v["places"], "sites": v["sites"], "at": v["at"]} if v.get("pair") else None}


class WearIn(BaseModel):
    model_config = {"extra": "forbid"}
    look: UT.Colors; pair: str = Field(max_length=24); places: list[Literal["app", "chats", "bubbles", "profile"]] = Field(default_factory=list, max_length=4); sites: list[str] = Field(default_factory=list, max_length=30)

@router.get("/me/photo-colours")
def look(u: M.User = Depends(current_user), db: Session = Depends(get_db)): N.need(db, u, KEY); return _j(db, u)

@router.put("/me/photo-colours")
def wear(b: WearIn, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    N.need(db, u, KEY); here = _here(db, u); pair = read_pair(b.pair); c, _ = UT.check(b.look.model_dump(), False); low = lowest(db, u) - 0.05
    if not pair or min(contrast(c["ink"], c["bg"]), contrast(c["ink"], c["surface"]), contrast(c["primary"], "#FFFFFF"), contrast(pair[0], "#FFFFFF"), contrast(pair[1], "#FFFFFF")) < low: raise HTTPException(400, "The words could not be read well on these colours. Choose another look")
    if set(b.places) - set(here) or b.sites and "sites" not in here: raise HTTPException(403, "Not available")
    if not b.places and not b.sites: raise HTTPException(400, "Choose where to use the colours")
    from .private_account import fresh, fresh_settings
    fresh(db, u); fresh_settings(db, u); r = kv_lock(db, NS, u.id, {}); v = dict(r.value or {}); was = dict(v.get("was") or {}); key = f"photo:{pair[0]}-{pair[1]}"; put = set(b.places)
    if put & set(MODULE):
        t = kv_lock(db, "usertheme", u.id, {}); now = dict(t.value or {}); made = set(now.get("photo") or [])
        for p, m in MODULE.items():
            if p not in put: continue
            if m not in made: was[p] = now.get(m)
            now[m] = c; made.add(m)
        t.value = {**now, "photo": sorted(made)}
    if "bubbles" in put:
        s = dict(u.settings or {}); hush = dict(s.get("hush") or {})
        if read_pair(hush.get("bubbleTheme")) is None: was["bubbles"] = hush.get("bubbleTheme")
        s["hush"] = {**hush, "bubbleTheme": key}; u.settings = s
    if "profile" in put:
        from .profile_theme import Theme
        th = {**Theme().model_dump(), **((u.profile or {}).get("theme") or {})}
        if read_pair(th.get("colour")) is None: was["profile"] = th.get("colour") or ""
        u.profile = {**(u.profile or {}), "theme": {**th, "colour": key}}
    if b.sites:
        from . import sites as ST
        old = dict(was.get("sites") or {})
        for i in dict.fromkeys(b.sites):
            site = ST.mine(db, u, i)
            if read_pair(site.get("look")) is None: old[i] = site.get("look") or "blue"
            site["look"] = key; ST._put(db, site)
        was["sites"] = old
    r.value = {"look": c, "pair": key, "places": sorted(put | set(v.get("places") or [])), "sites": sorted({*b.sites, *(v.get("sites") or [])}), "was": was, "at": M.now_ms()}; db.commit(); return _j(db, u)

@router.delete("/me/photo-colours")
def back(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Everything as it was. What the person changed by hand in the meantime stays. Works also while this part is off."""
    from .private_account import fresh, fresh_settings
    fresh(db, u); fresh_settings(db, u); r = db.get(M.KV, (NS, u.id)); was = dict((r.value if r else {}).get("was") or {}); t = db.get(M.KV, ("usertheme", u.id))
    if t and (t.value or {}).get("photo"):
        now = {k: x for k, x in t.value.items() if k != "photo"}
        for p, m in MODULE.items():
            if m not in t.value["photo"]: continue
            now.pop(m, None)
            if was.get(p): now[m] = was[p]
        t.value = now
    s = dict(u.settings or {}); hush = dict(s.get("hush") or {})
    if read_pair(hush.get("bubbleTheme")): hush.pop("bubbleTheme"); s["hush"] = {**hush, **({"bubbleTheme": was["bubbles"]} if was.get("bubbles") else {})}; u.settings = s
    th = dict((u.profile or {}).get("theme") or {})
    if read_pair(th.get("colour")): u.profile = {**(u.profile or {}), "theme": {**th, "colour": was.get("profile") or ""}}
    from . import sites as ST
    for x in _sites(db, u):
        if read_pair(x.get("look")): x["look"] = (was.get("sites") or {}).get(x["id"], "blue"); ST._put(db, x)
    if r: db.delete(r)
    db.commit(); return {"ok": True, "colors": mine(db, u, (t.value if t else {}) or {}, UT.studio_on(db, u))}
