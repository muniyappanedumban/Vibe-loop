"""HGV2-09 QR tokens: scoped, expiring, revocable invitation codes behind a QR or link (V2 §04).

A token is random (128 bits), shown once to its creator and stored only as a SHA-256 hash, so a database leak exposes
no usable code and the QR holds no personal data. Each token has a kind (what scanning does), a target, an expiry,
an optional use limit (1 = single use) and can be revoked or rotated. Uses are counted with one conditional UPDATE,
so two scans at once can never exceed the limit.

Targets today: Hoods (`town`) with kind `join` (adds the member, still subject to bans and house rules) or `request`
(files a join request for the moderators). Group chats, lead forms, meetings and file access plug in here as their
modules land (HGV2-08, -13, -21, -16); the token service does not change. Admin switch: features.qrTokens (off by default)."""
import hashlib, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, ForeignKey, Index, select, update
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .models import now_ms, nid
from .security import current_user, audit
from .ratelimit import write_limit

router = APIRouter()
HOUR = 3_600_000
MAX_TTL_H = 24 * 90


class QrToken(Base):
    __tablename__ = "qr_tokens"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("qr"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    kind: Mapped[str] = mapped_column(String(12))            # join | request
    target_kind: Mapped[str] = mapped_column(String(12))     # town
    target_id: Mapped[str] = mapped_column(String(40))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[int] = mapped_column(BigInteger)
    max_uses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uses: Mapped[int] = mapped_column(Integer, default=0)
    revoked_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_qr_tokens_target", "target_kind", "target_id"),)


def _hash(tok: str) -> str: return hashlib.sha256(tok.encode()).hexdigest()

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "qrTokens"): raise HTTPException(403, "QR invites are turned off")

def _town_manager(db: Session, tid: str, u: M.User) -> M.Town:
    t = db.get(M.Town, tid)
    if not t or t.suspended: raise HTTPException(404, "Hood not found")
    mem = db.get(M.TownMember, (t.id, u.id))
    if not mem or mem.role not in ("owner", "admin"): raise HTTPException(403, "Only the Hood owner or an admin can manage its QR codes")
    return t

def _group_manager(db: Session, cid: str, u: M.User) -> M.Conv:
    """HGV2-10: Hush groups (#158) — owner/admins manage the group's QR codes."""
    from .routes_groups import role
    c = db.get(M.Conv, cid)
    if not c or not c.group: raise HTTPException(404, "Group not found")
    if role(c, u.id) not in ("owner", "admin"): raise HTTPException(403, "Only group admins can manage its QR codes")
    return c

def _manager(db: Session, kind: str, tid: str, u: M.User):
    return _group_manager(db, tid, u) if kind == "group" else _town_manager(db, tid, u)

def _json(x: QrToken, now: int | None = None) -> dict:
    now = now or now_ms()
    state = "revoked" if x.revoked_at else "expired" if x.expires_at <= now else "used_up" if x.max_uses is not None and x.uses >= x.max_uses else "active"
    return {"id": x.id, "kind": x.kind, "targetKind": x.target_kind, "targetId": x.target_id, "expiresAt": x.expires_at,
            "maxUses": x.max_uses, "uses": x.uses, "state": state, "createdAt": x.at}


class QrIn(BaseModel):
    kind: Literal["join", "request"]
    targetKind: Literal["town", "group"] = "town"
    targetId: str = Field(max_length=40)
    ttlHours: int = Field(default=168, ge=1, le=MAX_TTL_H)
    maxUses: int | None = Field(default=None, ge=1, le=100_000)

@router.post("/qr")
def create(b: QrIn, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    _on(db, u); _manager(db, b.targetKind, b.targetId, u)
    tok = secrets.token_urlsafe(16)
    x = QrToken(token_hash=_hash(tok), kind=b.kind, target_kind=b.targetKind, target_id=b.targetId, created_by=u.id,
                expires_at=now_ms() + b.ttlHours * HOUR, max_uses=b.maxUses)
    db.add(x); db.flush(); audit(db, u.handle, "qr.create", f"{x.id} {b.kind} {b.targetKind}:{b.targetId}"); db.commit()
    return {**_json(x), "token": tok, "link": f"vibeloop://qr/{tok}"}   # the token is shown once; only its hash is kept

@router.get("/qr")
def list_tokens(targetKind: Literal["town", "group"] = "town", targetId: str = Query(max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _manager(db, targetKind, targetId, u); now = now_ms()
    rows = db.scalars(select(QrToken).where(QrToken.target_kind == targetKind, QrToken.target_id == targetId).order_by(QrToken.at.desc()).limit(200))
    return [_json(x, now) for x in rows]

def _mine(db: Session, qid: str, u: M.User) -> QrToken:
    x = db.get(QrToken, qid)
    if not x: raise HTTPException(404, "QR code not found")
    _manager(db, x.target_kind, x.target_id, u); return x

@router.post("/qr/{qid}/revoke")
def revoke(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); x = _mine(db, qid, u)
    if not x.revoked_at: x.revoked_at = now_ms(); audit(db, u.handle, "qr.revoke", x.id); db.commit()
    return _json(x)

@router.post("/qr/{qid}/rotate")
def rotate(qid: str, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    """Revoke this code and issue a new one with the same settings and remaining lifetime."""
    _on(db, u); x = _mine(db, qid, u); now = now_ms()
    if not x.revoked_at: x.revoked_at = now
    tok = secrets.token_urlsafe(16)
    y = QrToken(token_hash=_hash(tok), kind=x.kind, target_kind=x.target_kind, target_id=x.target_id, created_by=u.id,
                expires_at=max(x.expires_at, now + HOUR), max_uses=x.max_uses)
    db.add(y); db.flush(); audit(db, u.handle, "qr.rotate", f"{x.id} -> {y.id}"); db.commit()
    return {**_json(y), "token": tok, "link": f"vibeloop://qr/{tok}"}

def _live(db: Session, tok: str) -> QrToken:
    x = db.scalar(select(QrToken).where(QrToken.token_hash == _hash(tok))) if 10 <= len(tok) <= 64 else None
    if not x: raise HTTPException(404, "This QR code isn't valid")
    j = _json(x)
    if j["state"] != "active": raise HTTPException(410, {"revoked": "This QR code was turned off", "expired": "This QR code has expired",
                                                         "used_up": "This QR code has been used up"}[j["state"]])
    return x

@router.get("/qr/scan/{tok}")
def preview(tok: str, u: M.User = Depends(write_limit("ping")), db: Session = Depends(get_db)):
    """What scanning will do, before the person agrees. Shows the Hood's public facts only."""
    _on(db, u); x = _live(db, tok)
    if x.target_kind == "group":
        c = db.get(M.Conv, x.target_id)
        if not c or not c.group or not c.members: raise HTTPException(410, "This group is no longer available")
        from .routes_groups import settings, need_parent
        need_parent(db, c, u.id)   # an outsider learns nothing about a room
        return {"kind": x.kind, "target": {"kind": "group", "id": c.id, "name": c.title, "members": len(c.members), "purpose": settings(c)["purpose"]},
                "alreadyMember": u.id in c.members, "expiresAt": x.expires_at}
    t = db.get(M.Town, x.target_id)
    if not t or t.suspended: raise HTTPException(410, "This Hood is no longer available")
    member = db.get(M.TownMember, (t.id, u.id)) is not None
    return {"kind": x.kind, "target": {"kind": "town", "id": t.id, "name": t.name, "rules": bool(t.rules)}, "alreadyMember": member,
            "expiresAt": x.expires_at}

class UseIn(BaseModel): acceptRules: bool = False; note: str | None = Field(default=None, max_length=200)

@router.post("/qr/scan/{tok}")
def use(tok: str, b: UseIn | None = None, u: M.User = Depends(write_limit("ping")), db: Session = Depends(get_db)):
    _on(db, u); b = b or UseIn(); x = _live(db, tok)
    if x.target_kind == "group": return _use_group(db, x, u, b)
    t = db.get(M.Town, x.target_id)
    if not t or t.suspended: raise HTTPException(410, "This Hood is no longer available")
    if db.get(M.TownMember, (t.id, u.id)): raise HTTPException(409, "Already a member")
    if db.get(M.TownBan, (t.id, u.id)): raise HTTPException(403, "You've been removed from this Hood by its moderators")
    if x.kind == "join" and t.rules and not b.acceptRules: raise HTTPException(428, "Accept the Hood rules to join")
    # count the use atomically: never more than max_uses, even with concurrent scans
    cond = [QrToken.id == x.id, QrToken.revoked_at.is_(None), QrToken.expires_at > now_ms()]
    if x.max_uses is not None: cond.append(QrToken.uses < QrToken.max_uses)
    if db.execute(update(QrToken).where(*cond).values(uses=QrToken.uses + 1)).rowcount != 1: raise HTTPException(410, "This QR code has been used up")
    if x.kind == "join":
        db.add(M.TownMember(town_id=t.id, user_id=u.id, role="member")); res = {"joined": True}
    else:
        if not db.get(M.TownJoinRequest, (t.id, u.id)): db.add(M.TownJoinRequest(town_id=t.id, user_id=u.id, note=(b.note or "")[:200]))
        res = {"requested": True}
    audit(db, u.handle, f"qr.{x.kind}", f"{x.id} town:{t.id}"); db.commit()
    return {**res, "target": {"kind": "town", "id": t.id, "name": t.name}}


def _count_use(db: Session, x: QrToken):
    cond = [QrToken.id == x.id, QrToken.revoked_at.is_(None), QrToken.expires_at > now_ms()]
    if x.max_uses is not None: cond.append(QrToken.uses < QrToken.max_uses)
    if db.execute(update(QrToken).where(*cond).values(uses=QrToken.uses + 1)).rowcount != 1: raise HTTPException(410, "This QR code has been used up")

def _use_group(db: Session, x: QrToken, u: M.User, b: UseIn) -> dict:
    """join: the admin who made the code already approved, so the person is added (blocks with any member still refuse);
    request: lands in the group's request list for admins (GET/POST /conv/{cid}/requests)."""
    from .routes_groups import settings, save, changed, need_parent
    from .v2common import blocked_between
    c = db.get(M.Conv, x.target_id)
    if not c or not c.group or not c.members: raise HTTPException(410, "This group is no longer available")
    if u.id in c.members: raise HTTPException(409, "Already a member")
    need_parent(db, c, u.id)
    if any(blocked_between(db, u.id, m) for m in c.members): raise HTTPException(403, "You can't join this group")
    from .public_groups import banned
    if banned(db, c.id, u.id): raise HTTPException(403, "You can't join this group")      # a ban holds against a QR code too (join and request)
    from .user_app import setting as ua_setting
    if len(c.members) + 1 > ua_setting(db, "limits.maxGroupSize", u): raise HTTPException(409, "This group is full")
    _count_use(db, x)
    tgt = {"kind": "group", "id": c.id, "name": c.title}
    from .join_alerts import came; came(db, c, u)
    if x.kind == "join":
        st = {k: dict(v) for k, v in (c.state or {}).items()}; st[u.id] = {}; c.state = st; c.members = [*c.members, u.id]
        audit(db, u.handle, "qr.join", f"{x.id} group:{c.id}"); changed(db, c, u, f"{u.name} joined with a QR code")
        return {"joined": True, "target": tgt}
    g = {**((c.state or {}).get("_g") or {}), **settings(c)}
    reqs = [r for r in (g.get("requests") or []) if r.get("uid") != u.id] + [{"uid": u.id, "note": (b.note or "")[:200], "at": now_ms()}]
    g["requests"] = reqs[-200:]; save(c, g); audit(db, u.handle, "qr.request", f"{x.id} group:{c.id}"); db.commit()
    return {"requested": True, "target": tgt}
