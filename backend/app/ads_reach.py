"""Ads reach extras (owner 19 Dec via vibeloop1, each OFF, admin-controlled):
  adsCustomerList  a business uploads SHA-256 hashes of its own customers' phones / e-mails (made on its own device; we never take raw ones),
                   with a tick that the customers agreed. We match them once against our known adults, keep only the matched ids, drop the
                   hashes at once and delete the list after the admin's keep days. The business sees a count, never who, and below the
                   admin's minimum it sees "fewer than N".
  adsSimilar       similar people: from a list of at least the admin's minimum size we keep only its common interests (a group, never a
                   person); the ad reaches adults with personalised ads on who share one, and not the list's own people.
  adsRetarget      people who opened the business's shop from its ads or watched its video ads, in the last N days (admin's maximum).
                   Only people with personalised ads on (opt-out respected); never in a Hush place.
  adsAvoidPlaces   places and topics a business never wants its ad next to; the feed sends the post just before the ad (near) and the slot reads its topic.
The website sales tag already exists: the pixel and the conversions API in routes_ad_measure.py (features.adsManager)."""
import hashlib
import re
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .realtime import feature
from .security import audit, current_user

for _n in ("adsCustomerList", "adsSimilar", "adsRetarget", "adsAvoidPlaces"):
    BASE["features"].setdefault(_n, False); META[_n] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-reach"])
NS, SET = "adsList", ("settings", "adsReach")
DEFAULTS = {"minList": 100, "minSeed": 100, "keepDays": 30, "retargetDays": 30, "maxHashes": 50000}
KEYS = ("reach", "safety")
HEX = re.compile(r"^[0-9a-f]{64}$")
DAY = 86_400_000


def cfg(db: Session) -> dict:
    r = db.get(M.KV, SET); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return {k: int(v.get(k, d)) for k, d in DEFAULTS.items()}

def _need(db: Session, u: M.User, key: str) -> None:
    if not feature(db, u, key): raise HTTPException(404, "Not available")

def _list(db: Session, lid: str, now: int | None = None) -> dict | None:
    r = db.get(M.KV, (NS, lid)); v = r.value if r is not None and isinstance(r.value, dict) else None
    if v and (now or M.now_ms()) >= v.get("expires", 0): db.delete(r); db.flush(); return None      # auto-delete
    return v

def _sha(s: str) -> str: return hashlib.sha256(s.encode()).hexdigest()


# ---------------- the business side ----------------
class ListIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    hashes: list[str] = Field(min_length=1)
    consent: bool

@router.post("/business/audience-lists")
def upload(b: ListIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    from .adult import is_known_adult
    from .routes_ad_measure import norm_phone
    _need(db, u, "adsCustomerList"); adv = my_adv(db, u); k = cfg(db)
    if not b.consent: raise HTTPException(400, "Tick that your customers agreed to hear from you")
    hs = {h.strip().lower() for h in b.hashes}
    if len(hs) > k["maxHashes"]: raise HTTPException(400, f"At most {k['maxHashes']} customers in one list")
    if not all(HEX.match(h) for h in hs): raise HTTPException(400, "Send SHA-256 hashes only, never phone numbers or e-mails")
    found = []
    for x in db.scalars(select(M.User).where(M.User.suspended == False)):      # noqa: E712
        if not is_known_adult(x): continue      # never a teen
        if (x.email and _sha(x.email.strip().lower()) in hs) or (getattr(x, "phone", None) and _sha(norm_phone(x.phone)) in hs): found.append(x.id)
    now = M.now_ms(); lid = "al_" + secrets.token_hex(8)
    db.add(M.KV(ns=NS, key=lid, value={"adv": adv.id, "name": b.name.strip(), "ids": found, "at": now, "expires": now + k["keepDays"] * DAY, "consent": True}))
    audit(db, u.handle, "ads.list", f"{lid}: {len(hs)} hashes, kept {len(found)} matches; hashes dropped"); db.commit()
    return _view({"name": b.name.strip(), "ids": found, "expires": now + k["keepDays"] * DAY}, lid, k)

def _view(v: dict, lid: str, k: dict) -> dict:
    n = len(v.get("ids") or [])
    return {"id": lid, "name": v.get("name"), "matched": n if n >= k["minList"] else None, "fewerThan": k["minList"] if n < k["minList"] else None, "deletesAt": v.get("expires")}

@router.get("/business/audience-lists")
def lists(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    _need(db, u, "adsCustomerList"); adv = my_adv(db, u); k = cfg(db); now = M.now_ms(); out = []
    for r in list(db.scalars(select(M.KV).where(M.KV.ns == NS))):
        if (r.value or {}).get("adv") == adv.id and (v := _list(db, r.key, now)): out.append(_view(v, r.key, k))
    db.commit(); return {"lists": out}

@router.delete("/business/audience-lists/{lid}")
def drop(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    adv = my_adv(db, u); r = db.get(M.KV, (NS, lid))
    if r is None or (r.value or {}).get("adv") != adv.id: raise HTTPException(404, "Not found")
    db.delete(r); db.commit(); return {"ok": True}


# ---------------- campaign targeting: checked when saved ----------------
def clean(db: Session | None, who: M.User | None, t: dict) -> None:
    from .ads_auction import PLACEMENTS
    from .routes_advertisers import my_adv
    for k in KEYS:
        if t.get(k) in (None, {}, []): t.pop(k, None)
    if not any(k in t for k in KEYS): return
    if db is None or who is None: raise HTTPException(400, "Audiences and safe places can't be used here")
    if "safety" in t:
        _need(db, who, "adsAvoidPlaces"); s = t["safety"]
        if not isinstance(s, dict) or set(s) - {"places", "topics"}: raise HTTPException(400, "safety: {places, topics}")
        if any(p not in PLACEMENTS for p in s.get("places") or []): raise HTTPException(400, "Pick places from the list")
        from .routes_onboarding import INTERESTS
        known = {i.lower() for i in INTERESTS}; topics = {str(x).strip().lower() for x in s.get("topics") or []}
        if topics - known: raise HTTPException(400, f"Pick topics from this list: {', '.join(INTERESTS)}")
        t["safety"] = {"places": sorted(set(s.get("places") or [])), "topics": sorted(topics)[:20]}
    if "reach" in t:
        r = t["reach"]; kind = r.get("kind") if isinstance(r, dict) else None; k = cfg(db)
        if kind == "list":
            _need(db, who, "adsCustomerList"); v = _list(db, str(r.get("list")))
            if not v or v.get("adv") != my_adv(db, who).id: raise HTTPException(400, "Pick one of your customer lists")
            t["reach"] = {"kind": "list", "list": str(r["list"])}
        elif kind == "similar":
            _need(db, who, "adsSimilar"); v = _list(db, str(r.get("list")))
            if not v or v.get("adv") != my_adv(db, who).id: raise HTTPException(400, "Pick one of your customer lists")
            ids = v.get("ids") or []
            if len(ids) < k["minSeed"]: raise HTTPException(400, f"Similar people need a list of at least {k['minSeed']} matched customers")
            from .interests import for_ads
            count: dict[str, int] = {}
            for x in db.scalars(select(M.User).where(M.User.id.in_(ids))):
                for i in for_ads(x): count[i] = count.get(i, 0) + 1
            common = sorted([i for i, n in count.items() if n * 5 >= len(ids)], key=lambda i: -count[i])[:5]      # shared by at least 1 in 5: a group, never a person
            if not common: raise HTTPException(400, "This list has nothing in common enough to find similar people")
            t["reach"] = {"kind": "similar", "list": str(r["list"]), "interests": common}
        elif kind == "retarget":
            _need(db, who, "adsRetarget"); how = sorted({x for x in (r.get("who") or []) if x in ("shop", "video")})
            days = int(r.get("days") or k["retargetDays"])
            if not how: raise HTTPException(400, "Pick shop visitors, video watchers or both")
            if not 1 <= days <= k["retargetDays"]: raise HTTPException(400, f"Between 1 and {k['retargetDays']} days")
            t["reach"] = {"kind": "retarget", "who": how, "days": days}
        else: raise HTTPException(400, "reach: list, similar or retarget")


# ---------------- at the slot ----------------
def allows(db: Session, u: M.User, c, place: str, now: int) -> bool:
    t = c.targeting or {}
    s = t.get("safety") or {}
    if place in (s.get("places") or []): return False
    if (topic := db.info.get("slot_topic")) and str(topic).lower() in (s.get("topics") or []): return False
    r = t.get("reach")
    if not r: return True
    from .ads_auction import HUSH_PLACEMENTS, personalized
    if place in HUSH_PLACEMENTS: return False      # audiences are never used in Hush
    if r["kind"] == "list":
        v = _list(db, r["list"], now); return bool(v and u.id in (v.get("ids") or []))
    if not personalized(u, db): return False      # similar people and retargeting: only with personalised ads on
    if r["kind"] == "similar":
        from .interests import for_ads
        v = _list(db, r["list"], now)
        return bool(v) and u.id not in (v.get("ids") or []) and bool(for_ads(u) & set(r.get("interests") or []))
    kinds = (["click"] if "shop" in r["who"] else []) + (["view", "complete"] if "video" in r["who"] else [])
    mine = select(A.Campaign.id).where(A.Campaign.advertiser_id == c.advertiser_id)
    return db.scalar(select(A.AdEvent.id).where(A.AdEvent.user_id == u.id, A.AdEvent.campaign_id.in_(mine), A.AdEvent.kind.in_(kinds),
                                                A.AdEvent.at >= now - int(r.get("days") or 30) * DAY).limit(1)) is not None


# ---------------- admin: the extra settings ----------------
class CfgIn(BaseModel):
    minList: int = Field(ge=20, le=100000); minSeed: int = Field(ge=50, le=100000); keepDays: int = Field(ge=1, le=180)
    retargetDays: int = Field(ge=1, le=90); maxHashes: int = Field(ge=100, le=1000000)

@router.get("/admin/ads-reach")
def admin_get(a=Depends(perm("config")), db: Session = Depends(get_db)): return cfg(db)

@router.put("/admin/ads-reach")
def admin_put(b: CfgIn, a=Depends(perm("config")), db: Session = Depends(get_db)):
    r = db.get(M.KV, SET)
    if r is None: db.add(M.KV(ns=SET[0], key=SET[1], value=b.model_dump()))
    else: r.value = b.model_dump()
    audit(db, a.handle, "ads.reach", str(b.model_dump())); db.commit(); return cfg(db)
