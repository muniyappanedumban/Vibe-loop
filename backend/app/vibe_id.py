"""R167-01 VibeID (tab vibeloop7): one Glow identity card that gathers what already exists. Nothing is copied: the label is serial.author_json,
the short ID short_id.shown, interests interests.chosen_names, trust seals trust.seals_for (bg vibeloop2's rules, .coord/R167_VIBEID_TRUST_RULES).
features.vibeId (admin, strict OFF, the usual targeting) and the person's own off (feature_center.may: access_pref) on every route.
Glow only: never the Hush side, never both sides' seals together. Seals only for a known adult (rule 4); trust OFF = no seal, never "unverified".
Storage (KV, erased with the person, in the download): vibeid <uid> {show: {part: everyone|friends|nobody}};
vibeid_link <mac of the code> {owner, until}: a verify link is a random code kept only as its HMAC (label vibeid.link), expiring, never a user id."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["vibeId"])
KEY, NS, LINK, LINK_OF = "vibeId", "vibeid", "vibeid_link", "vibeid_link_of"
PARTS = ("shortId", "interests", "seals")
DEFAULT = {"shortId": "everyone", "interests": "friends", "seals": "everyone"}
LINK_MS = 24 * 3_600_000
Who = Literal["everyone", "friends", "nobody"]


def gate(db: Session, u: M.User | None) -> None:
    from .feature_center import may
    if not may(db, u, KEY): raise HTTPException(404, "Not available")


def show_of(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); v = (r.value or {}).get("show") if r and isinstance(r.value, dict) else None
    return {**DEFAULT, **{k: x for k, x in (v or {}).items() if k in PARTS and x in ("everyone", "friends", "nobody")}}


def _seals(db: Session, t: M.User) -> list[dict]:
    from .adult import is_known_adult
    from .trust import seals_for
    return [{"type": s["type"]} for s in seals_for(db, [t.id], "glow").get(t.id, [])] if is_known_adult(t) else []      # rule 4, rule 5: the type only


def card(db: Session, t: M.User, viewer: M.User) -> dict:
    from .interests import chosen_names
    from .serial import author_json
    from .short_id import shown
    from .leaving import gone_for
    from .v2common import are_friends
    if gone_for(viewer, t): raise HTTPException(404, "Not found")      # leaving, erased or suspended: no card (never hidden from oneself)
    own = t.id == viewer.id; show = show_of(db, t.id); friend = own or are_friends(db, viewer.id, t.id)
    ok = {k: own or show[k] == "everyone" or (show[k] == "friends" and friend) for k in PARTS}
    return {**author_json(t), "shortId": shown(t) if ok["shortId"] else None, "interests": sorted(chosen_names(db, t, "glow")) if ok["interests"] else [],
            "seals": _seals(db, t) if ok["seals"] else [], **({"show": show} if own else {})}


def _reachable(db: Session, viewer: M.User, uid: str) -> M.User:
    from .adult import may_meet
    from .leaving import blocked_between, gone_for
    t = db.get(M.User, uid)
    if t is None or gone_for(viewer, t) or (t.id != viewer.id and (blocked_between(db, viewer.id, t.id) or not may_meet(db, viewer, t))): raise HTTPException(404, "Not found")
    from .feature_center import may
    if not may(db, t, KEY): raise HTTPException(404, "Not found")      # their own off: no card of them either
    return t


@router.get("/me/vibe-id")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u); return card(db, u, u)


class ShowIn(BaseModel):
    shortId: Who | None = None; interests: Who | None = None; seals: Who | None = None


@router.put("/me/vibe-id")
def set_show(b: ShowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u)
    from .kvutil import kv_lock
    r = kv_lock(db, NS, u.id); v = dict(r.value or {}); v["show"] = {**show_of(db, u.id), **b.model_dump(exclude_none=True)}; r.value = v
    db.commit(); return card(db, u, u)


@router.get("/vibe-id/{uid}")
def theirs(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u); return card(db, _reachable(db, u, uid), u)


def _h(code: str) -> str:
    from .hmac_keys import mac
    return mac("vibeid.link", code.encode(), 40)


@router.post("/me/vibe-id/link")
def make_link(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A verify code for a QR: random, kept only as its HMAC, ends after a day. One at a time: a new one ends the last."""
    gate(db, u)
    from .adult import is_known_adult
    if not is_known_adult(u): raise HTTPException(403, "Verify links are for people with a confirmed age of 18 or more")
    from .kvutil import kv_lock
    ptr = kv_lock(db, LINK_OF, u.id)      # the pointer to the live code (as friend_codes): the old one goes by its key, no scan
    if (old := (ptr.value or {}).get("h")) and (r := db.get(M.KV, (LINK, old))): db.delete(r)
    code = secrets.token_urlsafe(18); until = M.now_ms() + LINK_MS; h = _h(code)
    db.add(M.KV(ns=LINK, key=h, value={"owner": u.id, "until": until})); ptr.value = {"h": h}; db.commit()
    return {"code": code, "until": until}


@router.get("/vibe-id/verify/{code}")
def verify(code: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Rule 11: the seal types chosen for Glow and the @handle; never a name, document, number or date of birth."""
    gate(db, u)
    r = db.get(M.KV, (LINK, _h(code[:64])))
    v = r.value if r and isinstance(r.value, dict) else {}
    if not v or int(v.get("until") or 0) <= M.now_ms(): raise HTTPException(404, "This code has ended")
    t = _reachable(db, u, v["owner"])
    from .leaving import gone_for
    if gone_for(u, t): raise HTTPException(404, "This code has ended")
    return {"handle": t.handle, "seals": _seals(db, t) if show_of(db, t.id)["seals"] != "nobody" else [], "until": v["until"]}
