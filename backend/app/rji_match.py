"""RJI matched audience for the admin's OWN promotions (owner 12 Dec: "include mobile numbers"). features.rjiMatchedAudience OFF.

The SAFE, and only built, form of "target by mobile number". It never reveals a number, an identity or a location, and it is NOT the
surveillance switch that was refused. Hardened against using it to learn whether a given number is on VibeLoop (vibeloop1 + vibeloop5):
  * Only people who turned ON "find me by my number" (contact_match.findable, opt-in, default off), are 18+, and have not turned off
    personalised ads can match at all. Suspended people never match.
  * Numbers become the app's existing blind index (pii.bidx) and are matched to accounts. The uploaded numbers are NOT stored; only the
    matched account ids are kept, and they EXPIRE after EXPIRE_DAYS. The admin never gets identities back.
  * The matched count is shown only as a wide BAND (e.g. "100–150" or "fewer than 100"), never an exact number, so two uploads can't be
    compared to reveal one person.
  * A hard FLOOR (MIN_FLOOR) means a tiny audience is refused, with no count at all.
  * At most DAILY_CAP audiences per admin per day, and a new list that overlaps an earlier one by ≥ OVERLAP of the smaller set is refused
    (defeats "the same 100 plus one target").
  * A lawful-basis attestation is stored and audited. DPDP sign-off is the owner's + vibeloop1's; the switch ships OFF.
  * Serving reuses promotions.candidates (zone, teen, cap, skippable all still apply); the hook does nothing when the switch is off and
    only ever NARROWS reach.
  POST/GET/DELETE /admin/rji/audience/{pid}   (marketing perm; the promotion must be one the admin can manage)
"""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

BASE["features"].setdefault("rjiMatchedAudience", False); META["rjiMatchedAudience"] = ("core", "vibeloop-rji", "high", ["rji"])
router = APIRouter(tags=["rji"])
NS = "rji"
MIN_FLOOR = 100            # the smallest a matched audience may be: no singling-out, no "is this number on VibeLoop" probe
MAX_NUMBERS = 20_000
BAND = 50                  # counts are shown rounded to a band of this width, never exactly
DAILY_CAP = 3              # audiences one admin may attach per day
OVERLAP = 0.9             # refuse a new list that matches ≥ this share of an earlier one's smaller set
EXPIRE_DAYS = 30
DPDP_NOTE = ("Under India's DPDP Act you may upload a number only if its owner gave consent to hear from VibeLoop (e.g. on your order or sign-up form). "
            "Tick the attestation to confirm you hold that consent and can show it. Numbers are matched and discarded, never stored; only a range is shown.")

def _on(db: Session) -> bool:
    from .realtime import feature
    try: return feature(db, None, "rjiMatchedAudience") is True
    except Exception: return False      # serve-time fake Db with no .info: matched audience off, the promotion keeps its own targeting

def _need_on(db: Session) -> None:
    if not _on(db): raise HTTPException(404, "Matched audiences are off (switch rjiMatchedAudience)")

def _live(v: dict | None) -> bool:
    return bool(v) and int(v.get("expiresAt") or 0) > M.now_ms()

def audience_ok(db: Session, p, u: M.User) -> bool:
    """Serve-time (promotions.candidates): True (do nothing) when the switch is off or the promotion has no live audience, else membership."""
    if not _on(db): return True
    idx = db.get(M.KV, (NS, "audiences")); ids = (idx.value or {}).get("ids") if idx else None
    if not ids or p.id not in ids: return True
    row = db.get(M.KV, (NS, f"audience:{p.id}"))
    if not _live(row.value if row else None): return True      # none, or expired → the promotion falls back to its own targeting
    return u.id in set(row.value.get("userIds") or [])

def _band(n: int) -> str:
    lo = (n // BAND) * BAND; return f"{lo}–{lo + BAND}"

def _index(db: Session, pid: str, add: bool) -> None:
    row = kv_lock(db, NS, "audiences", {"ids": []}); ids = set(row.value.get("ids") or [])
    ids.add(pid) if add else ids.discard(pid); row.value = {"ids": sorted(ids)}

def _recent_sets(db: Session, admin_id: str) -> list[set]:
    since = M.now_ms() - EXPIRE_DAYS * 86_400_000; out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("audience:%"))):
        v = r.value or {}
        if v.get("by") == admin_id and int(v.get("at") or 0) > since:
            out.append(set(v.get("userIds") or []))
    return out

class AudienceIn(BaseModel):
    numbers: list[str] = Field(min_length=1, max_length=MAX_NUMBERS)
    consent: str = Field(min_length=15, max_length=400)
    attested: bool = False   # admin confirms every number's owner consented to hear from VibeLoop (DPDP)

def _promotion(db: Session, pid: str, a: M.User):
    from .promotions import _get, can_manage
    from .brands import Brand
    p = _get(db, pid); br = db.get(Brand, p.brand_id)
    if not can_manage(a, br): raise HTTPException(403, "Only this brand's assigned admins can set its audience")
    return p

def _match(db: Session, nums: set[str]) -> list[str]:
    """Only people who let others find them by number, are adults, and allow personalised ads (and aren't suspended)."""
    from .adult import is_known_adult
    from .contact_match import findable
    from .pii import phones_in
    from .ads_auction import personalized
    rows = db.scalars(select(M.User).where(phones_in(db, nums), M.User.suspended == False)).all()  # noqa: E712
    out = []
    for u in rows:
        if not findable(db, u.id) or not is_known_adult(u): continue
        if not personalized(u, db): continue   # the person's own personalised-ads choice (ads_auction.personalized; vibeloop8 at the fold: the old settings.social path did not exist)
        out.append(u.id)
    return sorted(out)

@router.post("/admin/rji/audience/{pid}")
def attach(pid: str, b: AudienceIn, db: Session = Depends(get_db), a: M.User = Depends(perm("marketing"))):
    _need_on(db); p = _promotion(db, pid, a)
    if not b.attested: raise HTTPException(422, "Confirm the consent attestation first: " + DPDP_NOTE)
    from .pii import norm_phone
    cap = kv_lock(db, NS, f"audiencecap:{a.id}:{_day()}", {"n": 0})
    if int(cap.value.get("n") or 0) >= DAILY_CAP: raise HTTPException(429, f"At most {DAILY_CAP} matched audiences a day.")
    nums = {n for n in (norm_phone(x) for x in b.numbers) if n and n.isdigit() and 6 <= len(n) <= 15}
    if not nums: raise HTTPException(422, "No usable phone numbers")
    cap.value = {"n": int(cap.value.get("n") or 0) + 1}; db.commit()   # every attempt that reaches matching counts, refused ones too: a floor/overlap refusal must not be a free probe of who is on VibeLoop
    ids = _match(db, nums)
    if len(ids) < MIN_FLOOR:
        raise HTTPException(422, f"Fewer than {MIN_FLOOR} of those numbers belong to people who allow being found by number and personalised ads. A matched audience needs at least {MIN_FLOOR} so it can never point at one person. Use State or district instead.")
    s = set(ids)
    for prev in _recent_sets(db, a.id):
        if prev and len(s & prev) / min(len(s), len(prev)) >= OVERLAP:
            raise HTTPException(409, "This list is almost the same as a recent one; near-duplicate uploads are refused.")
    now = M.now_ms()
    row = kv_lock(db, NS, f"audience:{p.id}", {})
    row.value = {"at": now, "expiresAt": now + EXPIRE_DAYS * 86_400_000, "by": a.id, "byHandle": a.handle, "floor": MIN_FLOOR, "consent": b.consent[:400], "attested": True, "band": _band(len(ids)), "userIds": ids}
    _index(db, p.id, True)
    audit(db, a.handle, "rji.audience.attach", f"{p.id} uploaded={len(nums)} matchedBand={_band(len(ids))} attested=1"); db.commit()
    return {"promotionId": p.id, "matched": _band(len(ids)), "expiresInDays": EXPIRE_DAYS,
            "note": "Shown as a range only; the numbers and who matched are never stored or shown. Only people who allow being found by number, are adults and allow personalised ads were counted. The promotion now reaches only them, and only if they also pass its other rules."}

@router.get("/admin/rji/audience/{pid}")
def get_one(pid: str, db: Session = Depends(get_db), a: M.User = Depends(perm("marketing"))):
    row = db.get(M.KV, (NS, f"audience:{pid}"))
    if not _live(row.value if row else None): return {"promotionId": pid, "has": False, "dpdpNote": DPDP_NOTE, "floor": MIN_FLOOR}
    v = row.value; return {"promotionId": pid, "has": True, "matched": v.get("band"), "floor": v.get("floor"), "consent": v.get("consent"), "attested": v.get("attested", False), "at": v.get("at"), "expiresAt": v.get("expiresAt"), "dpdpNote": DPDP_NOTE}

@router.delete("/admin/rji/audience/{pid}")
def remove(pid: str, db: Session = Depends(get_db), a: M.User = Depends(perm("marketing"))):
    if row := db.get(M.KV, (NS, f"audience:{pid}")): db.delete(row)
    _index(db, pid, False); audit(db, a.handle, "rji.audience.remove", pid); db.commit()
    return {"ok": True}

def _day() -> str: return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
