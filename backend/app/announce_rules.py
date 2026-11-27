"""Promotion Centre · announcement display rules + acknowledgement (owner spec §05, contract §1). Extends the existing
Megaphone announcements (main.py /admin/announcements) — same rows, extra rules alongside.
  PUT  /admin/announcements/{id}/rules   content perm (priority "security" also needs security.write); every edit = new version
  GET  /admin/announcements/{id}/acks    counts per version/action (account vs device)
  GET  /announcements/pending?trigger=&deviceId=   signed-in users
  POST /announcements/{id}/ack {version, deviceId, action: ack|dismiss|cta}   idempotent per (id, version, account, device)
Rules: triggers (launch|login|switch|home), priority (security > essential > official), requireAck, display (modal|banner),
once (account|device|always), segment (countries/states/includeTeens, as notification campaigns), ZoneLock strict (no
location → not shown), expiresAt, active. The promotions kill switch hides everything except priority "security"."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, select, func, UniqueConstraint
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit, current_user
from .perms import perm, user_perms

router = APIRouter()
CONTENT = perm("content")
PRIO = {"security": 0, "essential": 1, "official": 2}


class AnnouncementRule(Base):
    __tablename__ = "announcement_rules"
    announcement_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, default=1); active: Mapped[bool] = mapped_column(Boolean, default=True)
    priority: Mapped[str] = mapped_column(String(10), default="official"); require_ack: Mapped[bool] = mapped_column(Boolean, default=False)
    display: Mapped[str] = mapped_column(String(10), default="modal"); once: Mapped[str] = mapped_column(String(10), default="account")
    triggers: Mapped[list] = mapped_column(JSON, default=list); segment: Mapped[dict] = mapped_column(JSON, default=dict)
    strict_zone: Mapped[bool] = mapped_column(Boolean, default=False); media: Mapped[str | None] = mapped_column(String(300), nullable=True)
    cta: Mapped[dict | None] = mapped_column(JSON, nullable=True); expires_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    by: Mapped[str] = mapped_column(String(120), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class AnnouncementAck(Base):
    __tablename__ = "announcement_acks"
    __table_args__ = (UniqueConstraint("announcement_id", "version", "user_id", "device_id", "action", name="uq_announcement_ack"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    announcement_id: Mapped[str] = mapped_column(String(40), index=True); version: Mapped[int] = mapped_column(Integer)
    user_id: Mapped[str] = mapped_column(String(40), index=True); device_id: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(10)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class Seg(BaseModel):
    countries: list[str] = Field(default_factory=list, max_length=50); states: list[str] = Field(default_factory=list, max_length=60); includeTeens: bool = True
class Cta(BaseModel): label: str = Field(min_length=1, max_length=30); deepLink: str = Field(max_length=300, pattern=r"^(vibeloop://open/[A-Za-z][A-Za-z0-9]*(\?[\w\-.%=&]*)?|https://[^\s]+)$")  # same rule as the app
class RulesIn(BaseModel):
    active: bool = True; priority: str = Field(default="official", pattern="^(security|essential|official)$"); requireAck: bool = False
    display: str = Field(default="modal", pattern="^(modal|banner)$"); once: str = Field(default="account", pattern="^(account|device|always)$")
    triggers: list[str] = Field(default_factory=lambda: ["launch"], min_length=1, max_length=4); segment: Seg = Field(default_factory=Seg)
    strictZone: bool = False; media: str | None = Field(default=None, max_length=300, pattern=r"^(https://|/media/).*$"); cta: Cta | None = None
    expiresAt: int | None = Field(default=None, ge=0)

def rj(r: AnnouncementRule) -> dict:
    return {"announcementId": r.announcement_id, "version": r.version, "active": r.active, "priority": r.priority, "requireAck": r.require_ack, "display": r.display,
            "once": r.once, "triggers": r.triggers, "segment": r.segment, "strictZone": r.strict_zone, "media": r.media, "cta": r.cta, "expiresAt": r.expires_at, "by": r.by, "at": r.at}

@router.put("/admin/announcements/{aid}/rules")
def put_rules(aid: str, b: RulesIn, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    if not db.get(M.Announcement, aid): raise HTTPException(404, "Announcement not found")
    if any(t not in ("launch", "login", "switch", "home") for t in b.triggers): raise HTTPException(400, "triggers: launch, login, switch, home")
    if b.priority == "security" and a.role != "owner" and "security.write" not in user_perms(db, a): raise HTTPException(403, "Security-priority broadcasts need security.write")
    r = db.get(AnnouncementRule, aid, with_for_update=True)
    if not r: r = AnnouncementRule(announcement_id=aid, version=0); db.add(r)
    r.version += 1  # any edit = new version (acks of older versions don't hide it)
    r.active, r.priority, r.require_ack, r.display, r.once, r.triggers = b.active, b.priority, b.requireAck, b.display, b.once, sorted(set(b.triggers))
    r.segment, r.strict_zone, r.media, r.cta, r.expires_at, r.by, r.at = b.segment.model_dump(), b.strictZone, b.media, b.cta.model_dump() if b.cta else None, b.expiresAt, a.handle, M.now_ms()
    audit(db, a.handle, "announcement.rules", f"{aid} v{r.version} {b.priority} ack={b.requireAck} once={b.once}"); db.commit(); return rj(r)

@router.get("/admin/announcements/{aid}/acks")
def acks(aid: str, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    rows = db.execute(select(AnnouncementAck.version, AnnouncementAck.action, func.count(func.distinct(AnnouncementAck.user_id)), func.count(func.distinct(AnnouncementAck.device_id)))
                      .where(AnnouncementAck.announcement_id == aid).group_by(AnnouncementAck.version, AnnouncementAck.action)).all()
    return [{"version": v, "action": act, "accounts": accts, "devices": devs} for v, act, accts, devs in rows]

def _matches(r: AnnouncementRule, u: M.User) -> bool:
    s = r.segment or {}; p = u.profile or {}
    if p.get("teen") and not s.get("includeTeens", True): return False
    cs = {c.upper() for c in s.get("countries") or []}; ss = {x.upper() for x in s.get("states") or []}
    if cs and (p.get("country") or "").upper() not in cs: return False
    if ss and (u.state or "").upper() not in ss: return False
    if r.strict_zone and (cs or ss) and not ((u.state or "") or p.get("country")): return False
    return True

@router.get("/announcements/pending")
def pending(trigger: str = Query(..., pattern="^(launch|login|switch|home)$"), deviceId: str = Query(..., min_length=8, max_length=64),
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .promo_settings import live
    now = M.now_ms(); promos_on = live(db); out = []
    rows = db.execute(select(AnnouncementRule, M.Announcement).join(M.Announcement, M.Announcement.id == AnnouncementRule.announcement_id)
                      .where(AnnouncementRule.active == True)).all()  # noqa: E712
    for r, an in rows:
        if trigger not in (r.triggers or []) or (r.expires_at and r.expires_at <= now): continue
        if not promos_on and r.priority != "security": continue  # kill switch never blocks security messages
        if not _matches(r, u): continue
        if r.once != "always":
            q = select(AnnouncementAck.id).where(AnnouncementAck.announcement_id == r.announcement_id, AnnouncementAck.version == r.version, AnnouncementAck.user_id == u.id,
                                                 AnnouncementAck.action.in_(("ack", "cta") if r.require_ack else ("ack", "dismiss", "cta")))
            if r.once == "device": q = q.where(AnnouncementAck.device_id == deviceId)
            if db.scalar(q.limit(1)): continue
        out.append({"id": an.id, "version": r.version, "title": an.title, "body": an.body, "media": r.media, "cta": r.cta, "priority": r.priority,
                    "requireAck": r.require_ack, "display": r.display, "once": r.once, "expiresAt": r.expires_at})
    return sorted(out, key=lambda x: PRIO[x["priority"]])

class AckIn(BaseModel):
    version: int = Field(ge=1); deviceId: str = Field(min_length=8, max_length=64); action: str = Field(pattern="^(ack|dismiss|cta)$")

@router.post("/announcements/{aid}/ack")
def ack(aid: str, b: AckIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(AnnouncementRule, aid)
    if not r: raise HTTPException(404, "Announcement not found")
    if b.version > r.version: raise HTTPException(400, "Unknown version")
    db.add(AnnouncementAck(announcement_id=aid, version=b.version, user_id=u.id, device_id=b.deviceId, action=b.action))
    try: db.commit()
    except IntegrityError: db.rollback()  # already recorded
    return {"ok": True}
