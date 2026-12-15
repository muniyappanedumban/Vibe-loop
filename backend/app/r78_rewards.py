"""R78 (owner, 2 Dec; spec .coord/R78_GAMES_COMPETITION_SPEC_vibeloop6.md): admin control, the rewards engine and the winner-details store.
Competitions, tournaments and passports themselves are vibeloop2's server; game rules and anti-cheat are vibeloop6's. This module only:

Switches (all OFF): a master features.<key> AND, per mode, defaults.{hush,glow}.r78.<key> (user_app). Keys: KEYS below.
Rewards: an admin catalogue (badge, skin, coupon, gift, cash). A reward is given only to a VERIFIED winner record (staff, audited), once
  per winner and reward (idempotent), only while that reward type's switch is on, never to a suspended account.
  Cash (₹10–₹100) is refused unless features.rewardCash is on AND the owner has recorded the legal confirmation (India's 2025 online-gaming
  law: a lawyer must confirm first). Even then a cash grant is only RECORDED as "pending payout": no money moves here; paying it is a
  separate finance step on the existing payout rails.
Winner details (only when the person applies or claims, with consent): name, location, skills, profession may be shown on their
  passport; address and contact (phone / email) are encrypted (crypto_store), never public, readable only by staff with users.read,
  and every staff read is audited. The person can see, change and delete their own details at any time; account erasure removes them.
KV (no new tables): ("r78", "catalog"), ("r78", "legal"), ns r78winner "<uid>:<wid>", ns r78grant "<uid>:<wid>:<rid>", ns r78prof "<uid>"."""
import json, re, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["r78"])
KEYS = ("competitions", "gameRewards", "rewardBadge", "rewardSkin", "rewardCoupon", "rewardGift", "rewardCash",
        "gamingPassport", "proPassport", "internships", "assessments", "winnerDetails")
TYPE_KEY = {"badge": "rewardBadge", "skin": "rewardSkin", "coupon": "rewardCoupon", "gift": "rewardGift", "cash": "rewardCash"}
CASH_MIN, CASH_MAX = 1000, 10000          # paise: ₹10–₹100 (owner spec)
CONSENT_VERSION = "r78-1"
from .config_resolver import BASE
for _k in KEYS: BASE["features"].setdefault(_k, False)


def on(db: Session, u: M.User | None, key: str, mode: str = "glow") -> bool:
    """Master AND this mode's switch. Literal names so the switch scan reads each one (test_switches_closed)."""
    from .realtime import feature
    from .user_app import setting
    master = {"competitions": feature(db, u, "competitions"), "gameRewards": feature(db, u, "gameRewards"), "rewardBadge": feature(db, u, "rewardBadge"),
              "rewardSkin": feature(db, u, "rewardSkin"), "rewardCoupon": feature(db, u, "rewardCoupon"), "rewardGift": feature(db, u, "rewardGift"),
              "rewardCash": feature(db, u, "rewardCash"), "gamingPassport": feature(db, u, "gamingPassport"), "proPassport": feature(db, u, "proPassport"),
              "internships": feature(db, u, "internships"), "assessments": feature(db, u, "assessments"), "winnerDetails": feature(db, u, "winnerDetails")}.get(key)
    return master is True and setting(db, f"defaults.{mode}.r78.{key}", u) is True


def _kv(db, ns, key, default=None):
    r = db.get(M.KV, (ns, key)); return (r.value if r else None) if r else default


def _put(db, ns, key, value): db.merge(M.KV(ns=ns, key=key, value=value))


def legal_ok(db: Session) -> bool:
    v = _kv(db, "r78", "legal") or {}
    return v.get("cashConfirmed") is True and bool(v.get("by")) and bool(v.get("reference"))


# ---------------------------------------------------------------- admin: switches overview, catalogue, legal record
@router.get("/admin/r78/overview")
def overview(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .config_resolver import resolve
    f = resolve(db, None)["features"]; from .user_app import setting
    return {"keys": [{"key": k, "master": f.get(k) is True, "hush": setting(db, f"defaults.hush.r78.{k}") is True,
                      "glow": setting(db, f"defaults.glow.r78.{k}") is True} for k in KEYS],
            "cashLegal": _kv(db, "r78", "legal") or {"cashConfirmed": False}, "cashLimits": {"min": CASH_MIN, "max": CASH_MAX}}


class Reward(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9-]{3,40}$")
    type: Literal["badge", "skin", "coupon", "gift", "cash"]
    name: str = Field(min_length=2, max_length=80)
    detail: str = Field("", max_length=300)
    amount: int | None = Field(None, ge=CASH_MIN, le=CASH_MAX)      # cash only, paise
    stock: int | None = Field(None, ge=0, le=1_000_000)            # coupons / gifts: how many can be given
    active: bool = True


@router.get("/admin/r78/rewards")
def rewards(a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    return {"items": (_kv(db, "r78", "catalog") or {}).get("items", [])}


@router.put("/admin/r78/rewards/{rid}")
def put_reward(rid: str, b: Reward, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    if b.id != rid: raise HTTPException(400, "Id mismatch")
    if (b.type == "cash") != (b.amount is not None): raise HTTPException(400, "Cash rewards need an amount of ₹10–₹100; other rewards take none")
    items = [x for x in (_kv(db, "r78", "catalog") or {}).get("items", []) if x["id"] != rid]
    _put(db, "r78", "catalog", {"items": items + [b.model_dump()]})
    audit(db, a.handle, "r78.reward.put", f"{rid} {b.type} {b.name} active={b.active}"); db.commit()
    return b.model_dump()


class Legal(BaseModel):
    cashConfirmed: bool
    reference: str = Field(min_length=5, max_length=200)    # the lawyer's opinion: who, date, document id
    note: str = Field("", max_length=500)


from .routes_roles import owner_only


@router.put("/admin/r78/legal")
def put_legal(b: Legal, db: Session = Depends(get_db), u: M.User = Depends(owner_only)):
    if u.role != "owner": raise HTTPException(403, "Only the owner can record the legal check for cash rewards")
    v = {**b.model_dump(), "by": u.handle, "at": M.now_ms()}
    _put(db, "r78", "legal", v); audit(db, u.handle, "r78.legal", f"cashConfirmed={b.cashConfirmed} ref={b.reference[:80]}"); db.commit()
    return v


# ---------------------------------------------------------------- winners (verified by staff) and grants
class Winner(BaseModel):
    uid: str = Field(max_length=40)
    competition: str = Field(min_length=2, max_length=80)
    game: str = Field("", max_length=40)
    rank: int = Field(ge=1, le=10000)
    evidence: str = Field(min_length=5, max_length=300)    # the signed result / tournament id staff checked


@router.post("/admin/r78/winners")
def add_winner(b: Winner, a: M.User = Depends(perm("users.write")), db: Session = Depends(get_db)):
    t = db.get(M.User, b.uid)
    from .perms import is_staff
    if not t or is_staff(t) or t.suspended: raise HTTPException(404, "User not found")   # members only; staff can't be winners
    wid = "w" + secrets.token_hex(6)
    v = {**b.model_dump(), "id": wid, "verifiedBy": a.handle, "at": M.now_ms()}
    _put(db, "r78winner", f"{b.uid}:{wid}", v); audit(db, a.handle, "r78.winner", f"{b.uid} {wid} {b.competition} #{b.rank}"); db.commit()
    return v


@router.get("/admin/r78/winners")
def winners(a: M.User = Depends(perm("users")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == "r78winner").limit(2000)).all()   # bounded (vibeloop2 LOW); newest 500 shown
    return {"items": sorted((r.value for r in rows), key=lambda v: -v["at"])[:500]}


class Grant(BaseModel):
    winnerKey: str = Field(pattern=r"^[\w-]{1,40}:w[0-9a-f]{12}$")
    rewardId: str = Field(pattern=r"^[a-z0-9-]{3,40}$")


def _suspended(t: M.User) -> bool: return bool(getattr(t, "suspended", False))


@router.post("/admin/r78/grants")
def grant(b: Grant, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    w = _kv(db, "r78winner", b.winnerKey)
    if not w: raise HTTPException(404, "No verified winner record")
    t = db.get(M.User, w["uid"])
    if not t or _suspended(t): raise HTTPException(409, "This account can't receive rewards")
    if t.id == a.id: raise HTTPException(403, "You can't give a reward to yourself")
    r = next((x for x in (_kv(db, "r78", "catalog") or {}).get("items", []) if x["id"] == b.rewardId), None)
    if not r or not r.get("active"): raise HTTPException(404, "No such active reward")
    if not (on(db, t, "gameRewards") and on(db, t, TYPE_KEY[r["type"]])): raise HTTPException(403, f"{r['type'].capitalize()} rewards are switched off")
    if r["type"] == "cash":
        if not legal_ok(db): raise HTTPException(403, "Cash rewards stay off until the owner records the legal check")
        from .adult import is_known_adult
        if not is_known_adult(t): raise HTTPException(403, "Cash rewards are for adults only")
    key = f"{w['uid']}:{w['id']}:{r['id']}"
    from . import makerchecker as MC
    if not db.get(M.KV, ("r78grant", key)) and (g := MC.gate(db, a, "grant", "r78.grant", b.model_dump(), int(r.get("amount") or 0), f"reward {r['name']} to {t.handle}")): return g
    db.get(M.KV, ("r78winner", b.winnerKey), with_for_update=True, populate_existing=True)   # one grant at a time per winner (vibeloop2 MED)
    row = db.get(M.KV, ("r78grant", key), populate_existing=True)
    if row: return row.value                                                      # once per winner and reward
    if r.get("stock") is not None:
        cat = db.get(M.KV, ("r78", "catalog"), with_for_update=True, populate_existing=True); items = cat.value["items"]
        it = next(x for x in items if x["id"] == r["id"])
        if it["stock"] <= 0: raise HTTPException(409, "Out of stock")
        cat.value = {"items": [{**x, "stock": x["stock"] - 1} if x["id"] == r["id"] else x for x in items]}
    v = {"key": key, "uid": w["uid"], "winnerId": w["id"], "rewardId": r["id"], "type": r["type"], "name": r["name"], "amount": r.get("amount"),
         "status": "pending_payout" if r["type"] == "cash" else "granted", "by": a.handle, "at": M.now_ms()}
    _put(db, "r78grant", key, v); audit(db, a.handle, "r78.grant", f"{key} {r['type']} {r.get('amount') or ''}"); db.commit()
    return v


@router.get("/me/r78/rewards")
def my_rewards(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == "r78grant", M.KV.key.startswith(f"{u.id}:", autoescape=True))).all()
    return {"enabled": on(db, u, "gameRewards"), "items": [r.value for r in rows if r.value.get("uid") == u.id],
            "note": "Rewards are never guaranteed. Only verified winners who meet the published rules can receive one."}


# ---------------------------------------------------------------- winner details: consent, private fields, staff reads audited
PHONE = re.compile(r"^\+?[0-9 -]{8,16}$")


class Details(BaseModel):
    consent: Literal[True]                                     # the person ticked the consent text (CONSENT_VERSION)
    name: str = Field(min_length=2, max_length=80)
    location: str = Field("", max_length=80)
    skills: list[str] = Field(default_factory=list, max_length=20)
    profession: str = Field("", max_length=80)
    address: str = Field("", max_length=300)
    phone: str = Field("", max_length=16)
    email: str = Field("", max_length=120)


def may_share(db: Session, u: M.User) -> bool:
    """A verified winner (staff-made record) and a confirmed adult: nobody else gives an address or phone number, or applies for an internship."""
    from .adult import is_known_adult
    return is_known_adult(u) and db.scalar(select(M.KV.key).where(M.KV.ns == "r78winner", M.KV.key.startswith(f"{u.id}:", autoescape=True)).limit(1)) is not None


def _public(v: dict) -> dict: return {k: v.get(k) for k in ("name", "location", "skills", "profession", "consentAt", "consentVersion")}


@router.put("/me/r78/details")
def put_details(b: Details, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u, "winnerDetails"): raise HTTPException(403, "This isn't available right now")
    if not may_share(db, u): raise HTTPException(403, "Only for verified winners aged 18 or over")
    if b.phone and not PHONE.match(b.phone): raise HTTPException(400, "Phone number looks wrong")
    if b.email and not re.match(r"^[^@\s]{1,64}@[^@\s]{1,100}\.[a-z]{2,}$", b.email, re.I): raise HTTPException(400, "Email looks wrong")
    if any(len(s) > 40 or not s.strip() for s in b.skills): raise HTTPException(400, "Each skill is 1–40 characters")
    from .crypto_store import encrypt
    priv = {"address": b.address, "phone": b.phone, "email": b.email}
    v = {"name": b.name, "location": b.location, "skills": [s.strip() for s in b.skills], "profession": b.profession,
         "private": encrypt(json.dumps(priv)), "consentAt": M.now_ms(), "consentVersion": CONSENT_VERSION}
    _put(db, "r78prof", u.id, v); audit(db, u.handle, "r78.details.put", "own winner details (private fields encrypted)"); db.commit()
    return {**_public(v), **priv}


@router.get("/me/r78/details")
def my_details(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """`can`: the form is for this person now. What was saved stays readable and deletable either way."""
    v = _kv(db, "r78prof", u.id); can = on(db, u, "winnerDetails") and may_share(db, u)
    if not v: return {"saved": False, "can": can}
    from .crypto_store import decrypt
    return {"saved": True, "can": can, **_public(v), **json.loads(decrypt(v["private"]) or "{}")}


@router.delete("/me/r78/details")
def delete_details(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("r78prof", u.id))
    if r: db.delete(r); audit(db, u.handle, "r78.details.delete", "own winner details deleted")
    db.commit(); return {"deleted": bool(r)}


class ReasonIn(BaseModel): reason: str = Field(max_length=200)


@router.post("/admin/r78/details/{uid}")
def staff_details(uid: str, b: ReasonIn, a: M.User = Depends(perm("users.write")), db: Session = Depends(get_db)):
    """Staff only, with a reason (reward delivery or internship contact); every read is audited, the private part is returned once.
    POST: the reason is free text about a person and must never be in an address (access logs)."""
    reason = b.reason.strip()
    if len(reason) < 5: raise HTTPException(400, "Give a reason (5–200 characters)")
    v = _kv(db, "r78prof", uid)
    if not v: raise HTTPException(404, "No details saved")
    from .crypto_store import decrypt
    audit(db, a.handle, "r78.details.view", f"{uid} reason: {reason}"); db.commit()
    return {**_public(v), **json.loads(decrypt(v["private"]) or "{}")}


from . import makerchecker as _MC  # noqa: E402
_MC.register("r78.grant")(lambda db, p, ap: grant(Grant(**p), ap, db))
