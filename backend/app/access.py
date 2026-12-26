"""R136 item 1: who may use a feature, as ONE resolver inside the R135 §6 entitlement system (entitlements.py). features.access_v2 is OFF
(missing or off = today's behaviour). While ON, entitlements.has() follows the rules too.

access(db, user, feature, mode) walks five layers in a fixed order and stops at the first that decides:
  1 legal / security   suspended account; an adult-only feature for someone not known to be an adult. Admin can't switch these off.
  2 global switch      the feature's switch (features.<key> when it is a switch, else entitlements.master_on).
  3 admin grant/deny   access_grants rows for this person: the most specific subject wins (user/account > creator/employee/advertiser > zone >
                       group); at the same level a deny beats an allow. model free → allowed; partial → allowed with parts; paid → layer 4 decides;
                       denied → refused.
  4 entitlement        entitlements.has() (a plan, the admin's free list, a seat, a one-time grant).
  5 the person's own   pref off → not used. A preference can only narrow, never widen.
Grants are table rows (access_grants), never edited: a change is a new row, an end is revoked_at. Every admin write needs a reason and is audited."""
from typing import Annotated, Literal
import re
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Index, JSON, String, select, or_
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .config_resolver import BASE
from .db import Base, get_db
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["access"])
BASE["features"].setdefault("accountCard", False); META["accountCard"] = ("core", "vibeloop8", "normal", ["access_v2"])
ADM = perm("config")
SUBJECTS = ("user", "account", "creator", "employee", "advertiser", "zone", "group")
LEVEL = {"user": 1, "account": 1, "creator": 2, "employee": 2, "advertiser": 2, "zone": 3, "group": 4}   # 1 = most specific
ADULT_ONLY = {"exclusive_access", "game_rewards", "memberships", "earn", "live", "trust"}               # legal layer: known adults only
NS_PREF = "access_pref"


class AccessGrant(Base):
    __tablename__ = "access_grants"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("ag"))
    subject: Mapped[str] = mapped_column(String(12)); subject_id: Mapped[str] = mapped_column(String(60))
    feature: Mapped[str] = mapped_column(String(60)); mode: Mapped[str] = mapped_column(String(5), default="both")
    model: Mapped[str] = mapped_column(String(8)); parts: Mapped[list | None] = mapped_column(JSON, nullable=True)
    start_at: Mapped[int] = mapped_column(BigInteger); end_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    renew: Mapped[str] = mapped_column(String(20), default="none"); price_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reason: Mapped[str] = mapped_column(String(300)); by_admin: Mapped[str] = mapped_column(String(40))
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); revoked_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (Index("ix_access_grants_subject", "subject", "subject_id", "feature"),)


def _subjects(db: Session, u: M.User) -> list[tuple[str, str]]:
    from .kv_once import once
    return once(db, ("subjects", u.id), lambda: _who(db, u))

def _who(db: Session, u: M.User) -> list[tuple[str, str]]:
    from .perms import STAFF_ROLES
    out = [("user", u.id), ("account", u.id)]
    if u.role == "creator": out.append(("creator", u.id))
    if u.role in STAFF_ROLES: out.append(("employee", u.id))
    try:
        from . import models_ads as A
        if db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == u.id).limit(1)): out.append(("advertiser", u.id))
    except Exception: pass
    if (u.state or ""): out.append(("zone", f"IN-{u.state}".upper()))
    gk = db.get(M.KV, ("access_groups", u.id))      # groups the admin put this person in (kv, not the person's own settings)
    for g in (((gk.value if gk else None) or {}).get("groups") or [])[:20]: out.append(("group", str(g)[:60]))
    return out


def _switch(db: Session, u: M.User, feature: str, mode: str) -> bool:
    from .config_resolver import BASE
    from .entitlements import master_on
    if feature in BASE["features"]:
        from .realtime import feature as f
        from .feature_registry import PAIRED
        return f(db, u, feature, mode if mode in ("glow", "hush") and feature in PAIRED else None) is True      # most switches have no Glow and Hush half: asked with one, they always read OFF
    if feature.startswith("addons."):
        from .feature_center import may
        return may(db, u, feature, mode)
    return master_on(db, u, feature)


def _price(db: Session, u: M.User, g: AccessGrant) -> dict:
    """The price book's own price for this person (paise, GST included). amount is None when the line isn't on sale: the app then offers nothing to buy."""
    from .price_book import PriceItem, rule_for, _where
    i = db.get(PriceItem, g.price_code); amount = None
    if i and i.active: r = rule_for(db, i.code, _where(db, u)); amount = r["price"] if r else i.price
    return {"code": g.price_code, "amount": amount, "currency": "INR", "period": "once" if g.renew == "none" else None}      # the price book has no period for renewing lines yet: never guessed


def _theirs(db: Session, u: M.User):
    """The rules that can be about this person: by their kinds, and every rule for a group another part keeps (people_groups, "kind:id"), which still has to be asked."""
    return or_(*[(AccessGrant.subject == s) & (AccessGrant.subject_id == i) for s, i in _subjects(db, u)], (AccessGrant.subject == "group") & AccessGrant.subject_id.contains(":"))

def _in(db: Session, uid: str, rows: list) -> list:
    """Without the rules for a group this person isn't in now. No such rule: nothing is read."""
    from .people_groups import any_of
    keys = {r.subject_id for r in rows if r.subject == "group" and ":" in r.subject_id}
    if not keys: return rows
    have = any_of(db, uid, keys); return [r for r in rows if r.subject_id not in keys or r.subject_id in have]


def ruling(db: Session, u: M.User, feature: str, mode: str = "glow") -> AccessGrant | None:
    """Layer 3: the admin's rule that counts for this person. The most specific wins; at the same level a refusal does, then the newest."""
    now = M.now_ms()
    rows = db.scalars(select(AccessGrant).where(AccessGrant.feature == feature, AccessGrant.revoked_at.is_(None), AccessGrant.start_at <= now,
                                                or_(AccessGrant.end_at.is_(None), AccessGrant.end_at > now), AccessGrant.mode.in_((mode, "both")), _theirs(db, u))).all(); rows = _in(db, u.id, list(rows))
    from .access_uses import left_only; rows = left_only(db, u.id, feature, rows)      # a gift that is used up says nothing any more
    if not rows: return None
    best = min(LEVEL[r.subject] for r in rows); top = [r for r in rows if LEVEL[r.subject] == best]
    return next((r for r in top if r.model == "denied"), None) or max(top, key=lambda r: r.at)


def own_pref(db: Session, u: M.User, feature: str, mode: str = "glow") -> bool | None:
    return (((db.get(M.KV, (NS_PREF, u.id)) or M.KV(value={})).value or {}).get(feature) or {}).get(mode)


def touched(db: Session, u: M.User) -> set[str]:
    """The features a rule or the person's own choice says something about: the only ones worth asking one by one."""
    from .entitlements import keys
    rows = db.execute(select(AccessGrant.feature, AccessGrant.subject, AccessGrant.subject_id).where(AccessGrant.revoked_at.is_(None), _theirs(db, u)).distinct()).all()
    return {r.feature for r in _in(db, u.id, list(rows))} | (set((db.get(M.KV, (NS_PREF, u.id)) or M.KV(value={})).value or {}) & set(keys()))


def access(db: Session, u: M.User | None, feature: str, mode: str = "glow") -> dict:
    out = lambda allowed, layer, why, **k: {"feature": feature, "allowed": allowed, "layer": layer, "why": why, "model": k.get("model"),
                                           "parts": k.get("parts"), "price": k.get("price"), "endsAt": k.get("endsAt"), "pref": k.get("pref"), **({"left": k["left"]} if k.get("left") is not None else {})}
    if not u: return out(False, 1, "legal")
    from .adult import is_known_adult
    if u.suspended or (u.settings or {}).get("deletedAt") or (feature in ADULT_ONLY and not is_known_adult(u)): return out(False, 1, "legal")
    if not _switch(db, u, feature, mode): return out(False, 2, "switch_off")
    pref = own_pref(db, u, feature, mode); decided = ruling(db, u, feature, mode)
    if decided and decided.model == "denied": return out(False, 3, "denied", model="denied", endsAt=decided.end_at)
    from .entitlements import has, keys
    from .feature_center import ids
    if decided and decided.model in ("free", "partial"):
        res = dict(allowed=True, layer=3, why="granted", model=decided.model, parts=decided.parts, endsAt=decided.end_at)
    elif has(db, u, feature, rules=False):      # the rules were asked above
        res = dict(allowed=True, layer=4, why="plan", model="paid", parts=None, endsAt=None)
    elif not decided and feature not in keys() and feature in ids(): res = dict(allowed=True, layer=4, why="ok", model=None, parts=None, endsAt=None)      # nobody sells it: its switch and its rule (feature_center) decided above
    else:
        price = _price(db, u, decided) if decided and decided.price_code else None
        return out(False, 4, "not_entitled", model="paid" if decided else None, price=price, pref=pref)
    if pref is False: return out(False, 5, "pref_off", model=res["model"], parts=res["parts"], endsAt=res["endsAt"], pref=False)
    from .access_uses import COUNTED, left
    n = left(db, u.id, decided.id) if res["why"] == "granted" and feature in COUNTED else None
    return out(res["allowed"], res["layer"], res["why"], model=res["model"], parts=res["parts"], endsAt=res["endsAt"], pref=pref, left=n)


def kept(db: Session, u: M.User, feature: str, mode: str) -> dict | None:
    """Switched off for everybody, but this person was given it or paid for it: nothing of theirs is deleted, and they read until when it is theirs."""
    from .entitlements import NS
    if (r := ruling(db, u, feature, mode)) and r.model in ("free", "partial"): return {"until": r.end_at}
    if r and r.model == "denied": return None
    g = ((db.get(M.KV, (NS, u.id)) or M.KV(value={})).value or {}).get(feature) or {}
    if g and (g.get("until") is None or g["until"] > M.now_ms()): return {"until": g.get("until")}
    from .routes_subs import FEATURE_KEYS, has_feature
    return {"until": None} if feature in FEATURE_KEYS and has_feature(db, u, feature) else None


def may_give(db: Session, a: M.User, feature: str, model: str, req: Request):
    """Giving away what plans are sold for is a money decision: it needs finance too, with the same identity check. Asked by every way to give a feature."""
    from .entitlements import keys
    from .perms import money_step_up, user_perms
    from .settings_guard import money_switches
    if model not in ("free", "partial") or (feature not in keys() and feature.split(".")[-1] not in money_switches()): return
    if a.role != "owner" and "finance.write" not in user_perms(db, a): raise HTTPException(403, "This is a paid feature. Changing who has it requires permission: finance.write")
    money_step_up(db, a, req)


def _on(db: Session, u: M.User | None):
    from .realtime import feature
    if not feature(db, u, "access_v2"): raise HTTPException(404, "Not found")


@router.get("/me/access")
def my_access(mode: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .entitlements import keys
    items = [access(db, u, f, mode) for f in sorted(set(keys()) | touched(db, u))]
    from .realtime import feature
    if not feature(db, u, "accountCard"): return {"mode": mode, "items": items}
    from .people_groups import KINDS, mine
    for i in items:
        if i["why"] == "switch_off" and (k := kept(db, u, i["feature"], mode)): i.update(kept=True, endsAt=k["until"])
    return {"mode": mode, "items": items, "groups": [{"key": g, "name": KINDS[g.split(":")[0]][0]} for g in mine(db, u.id) if not g.startswith("list:")]}      # "list": our team's own names, not for the person


class PrefIn(BaseModel): mode: Literal["glow", "hush"]; on: bool

@router.put("/me/access/{feature}")
def set_pref(feature: str, b: PrefIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The person's own on/off: stored, but only ever narrows (layer 5)."""
    _on(db, u)
    if len(feature) > 60: raise HTTPException(400, "Unknown feature")
    r = db.get(M.KV, (NS_PREF, u.id), with_for_update=True); v = dict((r.value if r else None) or {})
    v[feature] = {**(v.get(feature) or {}), b.mode: b.on}
    if r: r.value = v
    else: db.add(M.KV(ns=NS_PREF, key=u.id, value=v))
    db.commit(); return access(db, u, feature, b.mode)


GROUP = r"^[a-z0-9][a-z0-9_-]{1,39}$"

def not_own(db: Session, a: M.User, subject: str, sid: str):
    if sid == a.id: raise HTTPException(403, "Somebody else has to grant you access")
    from .people_groups import in_group
    if subject == "group" and (in_group(db, a.id, sid) if ":" in sid else ("group", sid) in _subjects(db, a)): raise HTTPException(403, "You are in this group: somebody else has to decide for it")

class GrantIn(BaseModel):
    subject: Literal["user", "account", "creator", "employee", "advertiser", "zone", "group"]; subjectId: str = Field(min_length=1, max_length=60)
    feature: str = Field(min_length=2, max_length=60); mode: Literal["glow", "hush", "both"] = "both"
    model: Literal["free", "paid", "partial", "denied"]; parts: list[str] | None = Field(default=None, max_length=20)
    startAt: int | None = None; endAt: int | None = None; renew: Literal["none", "auto_with_consent"] = "none"
    priceCode: str | None = Field(default=None, max_length=80); reason: str = Field(min_length=5, max_length=300)
    uses: int | None = Field(default=None, ge=1, le=1000)      # access_uses: how many times each person may use it; none = as often as they like


@router.post("/admin/access/grants")
def add_grant(b: GrantIn, req: Request, a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    _on(db, a)
    now = M.now_ms(); start = b.startAt or now
    if b.endAt is not None and b.endAt <= start: raise HTTPException(400, "The end must be after the start")
    if b.model == "partial" and not b.parts: raise HTTPException(400, "A partial grant names its parts")
    from .access_uses import CAPS, COUNTED
    if b.uses and (b.model != "free" or b.feature not in COUNTED): raise HTTPException(400, "A number of times works only for a free gift of: " + ", ".join(COUNTED.values()))
    if b.model == "paid" and not b.priceCode: raise HTTPException(400, "A paid grant names its price (price book code)")
    if b.subject == "group":
        from .people_groups import valid
        if not (valid(b.subjectId) if ":" in b.subjectId else re.fullmatch(GROUP, b.subjectId)): raise HTTPException(400, "A group's name has small letters, numbers, - and _ (2 to 40), for example doctors")      # people can't be in any other
    not_own(db, a, b.subject, b.subjectId)
    may_give(db, a, b.feature, "free" if b.model == "denied" else b.model, req)      # a refusal can take away what somebody pays for
    g = AccessGrant(subject=b.subject, subject_id=b.subjectId, feature=b.feature, mode=b.mode, model=b.model, parts=b.parts, start_at=start,
                    end_at=b.endAt, renew=b.renew, price_code=b.priceCode, reason=b.reason.strip(), by_admin=a.id)
    db.add(g); db.flush()
    if b.uses: db.add(M.KV(ns=CAPS, key=g.id, value={"max": b.uses}))
    audit(db, a.handle, "access.grant", f"{b.subject}:{b.subjectId} {b.feature} {b.mode} {b.model}{f' {b.uses} times' if b.uses else ''} {b.reason[:120]}"); db.commit()
    from .feature_center import forget; forget(b.subjectId)      # a group or zone follows within half a minute
    return {**_gj(g), "uses": b.uses}


def _gjs(db: Session, rows) -> list[dict]:
    from .access_uses import COUNTED, caps
    rows = list(rows); c = caps(db, [g.id for g in rows if g.feature in COUNTED]); return [{**_gj(g), "uses": c.get(g.id)} for g in rows]

def _gj(g: AccessGrant) -> dict:
    return {"id": g.id, "subject": g.subject, "subjectId": g.subject_id, "feature": g.feature, "mode": g.mode, "model": g.model, "parts": g.parts,
            "startAt": g.start_at, "endAt": g.end_at, "renew": g.renew, "priceCode": g.price_code, "reason": g.reason, "at": g.at, "revokedAt": g.revoked_at}


@router.get("/admin/access/grants")
def list_grants(subjectId: str | None = Query(default=None, max_length=60), feature: str | None = Query(default=None, max_length=60),
                a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    _on(db, a)
    q = select(AccessGrant).order_by(AccessGrant.at.desc()).limit(500)
    if subjectId: q = q.where(AccessGrant.subject_id == subjectId)
    if feature: q = q.where(AccessGrant.feature == feature)
    return {"items": _gjs(db, db.scalars(q))}


class EndIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

@router.delete("/admin/access/grants/{gid}")
def end_grant(gid: str, req: Request, b: EndIn | None = None, reason: str | None = Query(default=None, min_length=5, max_length=300), a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    _on(db, a); reason = b.reason if b else reason      # in the body, so that it isn't in the address and the logs; the address still works
    if not reason: raise HTTPException(422, "Give a reason")
    g = db.get(AccessGrant, gid, with_for_update=True)
    if not g or g.revoked_at: raise HTTPException(404, "Grant not found")
    not_own(db, a, g.subject, g.subject_id); may_give(db, a, g.feature, "free", req)      # without this rule, another, free one may count
    g.revoked_at = M.now_ms(); audit(db, a.handle, "access.revoke", f"{gid} {reason[:200]}"); db.commit()
    from .feature_center import forget; forget(g.subject_id); return _gj(g)


@router.get("/admin/access/card/{feature}")
def card(feature: str, a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    """One feature on one card: on or off, for whom, from, until, how many, and whether it is asked for first. Only a look: each thing is kept and changed where it always was."""
    _on(db, a)
    from . import access_requests as AR, feature_center as FC, feature_schedule as FS
    from .entitlements import keys
    from .realtime import feature as on
    if feature not in FC.ids() and feature not in keys(): raise HTTPException(404, "Feature not found")
    rule = FC.rules_of(db).get(feature); rule = rule if isinstance(rule, dict) else {}; now = M.now_ms()
    rows = db.scalars(select(AccessGrant).where(AccessGrant.feature == feature, AccessGrant.revoked_at.is_(None), or_(AccessGrant.end_at.is_(None), AccessGrant.end_at > now)).order_by(AccessGrant.at.desc()).limit(100)).all()
    return {**FC.about(feature, rule), "on": on(db, None, feature) is True if feature in BASE["features"] else None, "alwaysOn": FC.essential(feature), "limits": rule.get("limits") or {}, "rule": bool(rule),
            "times": [{k: s.get(k) for k in ("on", "startAt", "endAt", "zones")} for s in FS.items(db) if s.get("feature") == feature and (s.get("endAt") or 2**62) > now],
            "asked": AR.policy(db, feature).model_dump(), "grants": _gjs(db, rows)}


@router.get("/admin/access/explain")
def explain(user: str = Query(max_length=40), feature: str = Query(max_length=60), mode: Literal["glow", "hush"] = "glow",
            a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    _on(db, a)
    u = db.get(M.User, user)
    if not u: raise HTTPException(404, "Account not found")
    audit(db, a.handle, "access.explain", f"{user} {feature} {mode}"); db.commit()
    return {**access(db, u, feature, mode), "order": ["1 legal/security", "2 global switch", "3 admin grant/deny", "4 entitlement", "5 own preference"]}


class GroupsIn(BaseModel):
    groups: list[Annotated[str, Field(pattern=GROUP)]] = Field(max_length=20); was: list[str] = Field(max_length=20)
    reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/access/people/{uid}/groups")
def groups_of(uid: str, a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    _on(db, a)
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "Account not found")
    r = db.get(M.KV, ("access_groups", uid)); return {"userId": uid, "handle": u.handle, "groups": ((r.value if r else None) or {}).get("groups") or []}

@router.put("/admin/access/people/{uid}/groups")
def set_groups(uid: str, b: GroupsIn, req: Request, a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    """R132 screen 57: the people a group's rules are for (a profession whose papers staff have seen, a team). Joining a group gives what the group has,
    so it asks the same permission as giving those features one by one."""
    _on(db, a)
    if uid == a.id: raise HTTPException(403, "Somebody else has to change your own groups")
    if not db.get(M.User, uid): raise HTTPException(404, "Account not found")
    from .kvutil import kv_lock
    r = kv_lock(db, "access_groups", uid); was = (r.value or {}).get("groups") or []; now = sorted(set(b.groups))
    if sorted(was) != sorted(b.was): raise HTTPException(409, "Somebody changed these groups meanwhile. Look at them again.")
    t = M.now_ms(); touched = set(was) ^ set(now)      # leaving counts too: it can end a refusal
    for f in db.scalars(select(AccessGrant.feature).distinct().where(AccessGrant.subject == "group", AccessGrant.subject_id.in_(touched), AccessGrant.revoked_at.is_(None),
                                                                                     or_(AccessGrant.end_at.is_(None), AccessGrant.end_at > t))).all():
        may_give(db, a, f, "free", req)      # whatever the rule says: coming or going can make another, free one count
    r.value = {"groups": now, "at": t, "by": a.id}
    audit(db, a.handle, "access.groups", f"{uid} {','.join(was) or '-'} -> {','.join(now) or '-'} {b.reason.strip()[:120]}"); db.commit(); return groups_of(uid, a, db)


class NumberIn(BaseModel):
    mobile: str = Field(min_length=8, max_length=16)


@router.post("/admin/access/lookup")      # POST: a number in an address ends up in server logs
def lookup(b: NumberIn, a: M.User = Depends(perm("support.write")), db: Session = Depends(get_db)):
    """Finds the account a number belongs to, with what is verified. A mobile number is never an identity on its own."""
    _on(db, a)
    from .ratelimit import limiter
    if (ra := limiter.hit(f"access_lookup:{a.id}", 30, 3600)): raise HTTPException(429, {"message": "Too many lookups", "retryAfter": ra})   # vibeloop5 LOW: no enumeration
    from .pii import bidx, phone_is; cond = phone_is(db, b.mobile)
    u = db.scalar(select(M.User).where(cond).limit(1))
    tag = (bidx("phone", b.mobile) or "")[:16]
    audit(db, a.handle, "access.lookup", f"mobile #{tag}"); db.commit()      # traceable without keeping the number
    if not u: return {"found": False}
    from .phone_accounts import others
    return {"found": True, "userId": u.id, "handle": u.handle, "phoneVerified": bool(getattr(u, "phone_verified", False)), "accounts": 1 + len(others(db, u)),
            "note": "A mobile number is not proof of identity; check the account's own verification."}
