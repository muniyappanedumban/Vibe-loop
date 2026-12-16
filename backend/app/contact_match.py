"""O3: find people you know by their phone number. features.contactMatch, OFF.

  GET/PUT /me/contacts/findable {on}      off until the person turns it on; it can always be turned off
  POST /me/contacts/match {phones: [...]} -> {items: [person]}
  DELETE /me/contacts/data                 turns it off and removes the stored keys

Only people who turned it on are found, and only they can look (features.contactLookOneWay, OFF: an admin may let others look too; being found
stays each person's own choice). Both are known adults with a confirmed Indian number.
Why the server keys the numbers and the device doesn't hash them: a hash made on the phone with no secret is the same for everybody, and
Indian mobile numbers are few enough to try every one, so anyone holding such a hash could recover the number. The phone can't hold a secret
that stays secret, so it sends normalised numbers over TLS in batches, the server keys them with HMAC-SHA256 (a server secret, rotatable, in
CONTACT_HMAC_KEYS, newest first) and matches only against the keys stored for people who turned it on. Uploaded numbers are not stored, not
logged and not put in an audit row; only the key of each registered person's own number is kept, and it is removed when they turn it off.
Without CONTACT_HMAC_KEYS the feature answers 503: nothing is matched with an unkeyed hash.
Rotation: prepend the new key. Registrations are made under the first key, and matching uses every key listed. The previous first key must stay
listed until the people registered under it have turned finding on again; only then may it be removed. Removing it earlier silently stops
their matches."""
import hashlib, hmac, os
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .adult import is_known_adult, need_adult
from .db import get_db
from .ratelimit import client_ip, enforce_daily
from .security import current_user

router = APIRouter(tags=["people"])
NS, HNS, UNS, MOST = "contact_find", "contact_hmac", "contact_hmac_uid", 5000      # MOST: the hard end; the admin's own limit is limits.contactNumbersLook

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "contactMatch"): raise HTTPException(503, "Finding people by phone number isn't available right now")

def _may_look(db: Session, u: M.User) -> None:
    """Who may look: a known adult with a confirmed number, who can be found too unless the admin has contactLookOneWay on. Who is found never changes: only people who turned it on."""
    from .realtime import feature
    if not u.phone_verified: raise HTTPException(403, "Confirm your phone number first")
    need_adult(u, "Finding people by phone number is for people aged 18 or more")
    if not findable(db, u.id) and feature(db, u, "contactLookOneWay") is not True: raise HTTPException(403, "Let people find you by your number first. It works both ways")

def _keys() -> list[bytes]:
    ks = [k.strip() for k in os.environ.get("CONTACT_HMAC_KEYS", "").split(",") if k.strip()]
    if not ks: raise HTTPException(503, "Finding people by phone number isn't set up on this server yet")
    return [k.encode() for k in ks]

def _macs(nums, keys) -> set[str]:
    return {hmac.new(k, n.encode(), hashlib.sha256).hexdigest() for n in nums for k in keys}

def _forget(db: Session, uid: str) -> None:
    if r := db.get(M.KV, (UNS, uid)):
        if (old := db.get(M.KV, (HNS, r.value))): db.delete(old)
        db.delete(r)

def findable_ids(db: Session, uids) -> set[str]:
    """One query for all candidates: who of these turned finding on."""
    ids = list(uids)
    return {k for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, M.KV.key.in_(ids))).all() if v is True} if ids else set()

def findable(db: Session, uid: str) -> bool:
    r = db.get(M.KV, (NS, uid)); return bool(r) and r.value is True

class OnIn(BaseModel): on: bool
class MatchIn(BaseModel): phones: list[str] = Field(min_length=1, max_length=MOST)

@router.get("/me/contacts/findable")
def get_findable(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return {"on": findable(db, u.id)}

@router.put("/me/contacts/findable")
def put_findable(b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.on:
        _on(db, u); need_adult(u, "Finding people by phone number is for people aged 18 or more")
        if not u.phone or not u.phone_verified: raise HTTPException(409, "Confirm your phone number first")
        from .auth_otp import normalize_phone
        mac = next(iter(_macs([normalize_phone(u.phone) or ""], _keys()[:1])))      # newest key only: a registration survives rotation
        _forget(db, u.id)
        db.merge(M.KV(ns=NS, key=u.id, value=True)); db.merge(M.KV(ns=HNS, key=mac, value=u.id)); db.merge(M.KV(ns=UNS, key=u.id, value=mac))
    else:
        if r := db.get(M.KV, (NS, u.id)): db.delete(r)
        _forget(db, u.id)
    db.commit(); return {"on": b.on}

@router.delete("/me/contacts/data")
def delete_data(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if r := db.get(M.KV, (NS, u.id)): db.delete(r)
    _forget(db, u.id); db.commit(); return {"ok": True}

@router.post("/me/contacts/match")
def match(b: MatchIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return found(db, u, b.phones, req, "contact_match")

def found(db: Session, u: M.User, phones: list[str], req: Request, count_as: str) -> dict:
    """Also for picking one person by number (chosen_posts), which has a daily count of its own."""
    from .auth_otp import normalize_phone
    from .leaving import away_sql, leaving
    from .routes_search2 import is_here, person_json
    _on(db, u)
    keys = _keys()
    _may_look(db, u)
    from .user_app import limit
    if len(phones) > (most := limit(db, "limits.contactNumbersLook", 500, 10, MOST, u)): raise HTTPException(400, f"One search takes up to {most} numbers")
    enforce_daily(count_as, u.id, cap=limit(db, "limits.contactLooksDay", 5, 1, 50, u) if count_as == "contact_match" else None); enforce_daily("contact_match_ip", client_ip(req))
    nums = {n for p in phones if len(p) <= 30 and (n := normalize_phone(p))} - {normalize_phone(u.phone or "")}
    if not nums: return {"items": []}
    hit = set(db.scalars(select(M.KV.value).where(M.KV.ns == HNS, M.KV.key.in_(_macs(nums, keys)))).all())
    if not hit: return {"items": []}
    rows = list(db.scalars(select(M.User).where(M.User.id.in_(hit), M.User.phone_verified == True, M.User.id != u.id, is_here(u), away_sql(M.User.id, u.id),  # noqa: E712
                                           M.User.id.in_(select(M.KV.key).where(M.KV.ns == NS))).order_by(M.User.handle)))
    ok = findable_ids(db, [x.id for x in rows])
    out = [x for x in rows if is_known_adult(x) and not leaving(x) and x.id in ok]; ids = [x.id for x in out]
    # what is already between the two, so the page doesn't offer it again
    mates = set(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id, M.Friend.friend_id.in_(ids))))
    asked = set(db.scalars(select(M.FriendRequest.to_id).where(M.FriendRequest.from_id == u.id, M.FriendRequest.status == "pending", M.FriendRequest.to_id.in_(ids))))
    follows = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow", M.Edge.target.in_(ids))))
    return {"items": [person_json(x) | {"friend": x.id in mates, "requested": x.id in asked, "following": x.id in follows} for x in out]}


@router.get("/me/contacts/search")
def search_people(q: str = Query("", min_length=3, max_length=40), req: Request = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Find people who turned finding on by name or @ID (min 3 letters). Switched off with contactMatch; ten at most a call."""
    from .leaving import away_sql, leaving
    from .routes_search2 import is_here, person_json
    _on(db, u)
    _may_look(db, u)
    enforce_daily("contact_search", u.id)
    esc = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").strip()
    pat = f"%{esc}%"
    rows = list(db.scalars(select(M.User).where(M.User.id != u.id, M.User.phone_verified == True, is_here(u), away_sql(M.User.id, u.id),  # noqa: E712
                                           M.User.id.in_(select(M.KV.key).where(M.KV.ns == NS)),
                                           func.lower(M.User.handle).like(pat.lower(), escape="\\") | func.lower(M.User.name).like(pat.lower(), escape="\\")).order_by(M.User.handle).limit(40)))
    ok = findable_ids(db, [x.id for x in rows])
    return {"items": [person_json(x) for x in rows if is_known_adult(x) and not leaving(x) and x.id in ok][:10]}
