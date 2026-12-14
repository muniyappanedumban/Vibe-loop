"""L281 invite attribution (features.inviteAttribution, OFF): "who brought whom", for counting only.
Each person has one invite code to share (a link {site}/signup?i=CODE). Someone new may say, within 7 days of making the account, which
code brought them, once. The inviter sees only HOW MANY joined through their code, never who: an invite is not a way to find people.
The number is counted once a day and shown rounded down to 5 ("fewer than 5", 5, 10, ...): a code sent to one person must not tell
whether, or when, that person joined or took it back (bg vibeloop4's read).
The new person can take it back at any time (the next day's count leaves them out). No rewards, money or ranks hang on it: those would be the owner's call.
  GET  /me/invite              {code, link, joined, fewerThan5}  (a code is made on first use)      POST /me/invite/new   a new code; the old one stops
  POST /me/invited-by {code}   once, within 7 days of sign-up                           DELETE /me/invited-by  take it back
  GET  /me/invited-by          {said: bool, at}  (never who)
Codes can't be tried one after another (20 in 10 minutes per person, 100 per address). Lookup is by a keyed hash (hmac_keys)."""
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_user

BASE["features"].setdefault("inviteAttribution", False); META["inviteAttribution"] = ("core", "vibeloop2", "privacy", [])
router = APIRouter(tags=["invites"])
NS, MINE, BY = "invite_code", "invite_of", "invited_by"      # code hash -> {owner}; person -> {code, h, day, n}; new person -> {by, at}
ALPHABET, LEN, WINDOW = "23456789ABCDEFGHJKMNPQRSTVWXYZ", 8, 7 * 86_400_000
NOPE = "This invite code isn't valid"


def _h(code: str) -> str:
    from .hmac_keys import mac
    return mac("invitecode", code.encode(), 40)
def _clean(code: str) -> str: return "".join(c for c in (code or "").upper() if c in ALPHABET)[:LEN]


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "inviteAttribution"): raise HTTPException(404, "Not available")


def _new_code(db: Session, u: M.User) -> M.KV:
    if (p := db.get(M.KV, (MINE, u.id))):
        if (k := db.get(M.KV, (NS, (p.value or {}).get("h", "")))): db.delete(k)
        db.delete(p); db.flush()
    code = "".join(secrets.choice(ALPHABET) for _ in range(LEN))
    db.add(M.KV(ns=NS, key=_h(code), value={"owner": u.id}))
    p = M.KV(ns=MINE, key=u.id, value={"code": code, "h": _h(code), "at": M.now_ms()}); db.add(p)
    return p


def _joined(db: Session, p: M.KV) -> int:
    """How many said this person's invite brought them, counted from the rows themselves (an erased or withdrawn person drops out),
    taken at the first read of each India day and kept for that day (the rounding to 5 is what hides small numbers)."""
    import datetime
    from sqlalchemy import select, func
    today = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).date().isoformat()
    v = p.value or {}
    if v.get("day") != today:
        n = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == BY, M.KV.value["by"].as_string() == p.key)) or 0
        p.value = {**v, "day": today, "n": int(n)}; db.commit()
    return int((p.value or {}).get("n") or 0)


def _out(db: Session, req: Request, p: M.KV) -> dict:
    from .public_site import cfg as site_cfg
    v = p.value or {}; n = _joined(db, p)
    return {"code": v["code"], "link": f"{site_cfg(req)['base']}/signup?i={v['code']}", "joined": n // 5 * 5, "fewerThan5": n < 5}


@router.get("/me/invite")
def mine(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = db.get(M.KV, (MINE, u.id))
    if not p: p = _new_code(db, u); audit(db, u.handle, "invite.code"); db.commit()
    return _out(db, req, p)


@router.post("/me/invite/new")
def renew(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    old = db.get(M.KV, (MINE, u.id)); kept = {k: (old.value or {}).get(k) for k in ("day", "n")} if old else {}
    p = _new_code(db, u); p.value = {**(p.value or {}), **{k: v for k, v in kept.items() if v is not None}}      # the day's count stays
    audit(db, u.handle, "invite.code_new"); db.commit()
    return _out(db, req, p)


class UseIn(BaseModel): code: str = Field(min_length=4, max_length=20)


@router.post("/me/invited-by")
def say(b: UseIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One answer for every reason it doesn't count, so nobody learns which codes exist."""
    _on(db, u)
    from .ratelimit import limiter, _deny, client_ip
    if retry := limiter.hit(f"invitecode:{u.id}", 20, 600): _deny(retry)
    if retry := limiter.hit(f"invitecode-ip:{client_ip(req)}", 100, 600): _deny(retry)
    if db.get(M.KV, (BY, u.id)): raise HTTPException(409, "You already said who invited you")
    if M.now_ms() - (u.created_at or 0) > WINDOW: raise HTTPException(409, "This can only be said in the first 7 days")
    k = db.get(M.KV, (NS, _h(_clean(b.code)))) if len(_clean(b.code)) == LEN else None
    owner = db.get(M.User, (k.value or {}).get("owner") or "") if k else None
    from .leaving import gone_for
    if not owner or owner.id == u.id or gone_for(None, owner) or owner.created_at >= u.created_at: raise HTTPException(404, NOPE)   # an account can't be brought by a newer one
    db.add(M.KV(ns=BY, key=u.id, value={"by": owner.id, "at": M.now_ms()}))
    audit(db, u.handle, "invite.said"); db.commit()      # the inviter isn't named in the log line either
    return {"ok": True}


@router.get("/me/invited-by")
def said(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, (BY, u.id))
    return {"said": bool(r), "at": (r.value or {}).get("at") if r else None, "canSay": not r and M.now_ms() - (u.created_at or 0) <= WINDOW}


@router.delete("/me/invited-by")
def unsay(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always possible, also with the switch off: what one said about oneself can be taken back."""
    if (r := db.get(M.KV, (BY, u.id))):
        db.delete(r); audit(db, u.handle, "invite.unsaid"); db.commit()
    return {"ok": True}
