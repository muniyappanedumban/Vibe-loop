"""Promotion Centre · announcement display rules + acknowledgement (owner spec §05, contract §1). Extends the existing
Megaphone announcements (main.py /admin/announcements) — same rows, extra rules alongside.

Staff. Ordinary announcements need the content permission. Anything with priority "security" — creating one, or changing,
downgrading or switching off one that already is — needs security.write instead (security messages bypass the kill switch
and people's preferences, so content staff can't make or silence them; security staff need no content permission):
  GET  /admin/announcements/rules         every announcement that has rules: text, rules, acks of the current version
  POST /admin/announcements/gated         new announcement shown only through its rules (no notice is sent to everyone,
                                          unlike the Megaphone broadcast) {title, body, …rules}
  PUT  /admin/announcements/{id}/rules    set or change the rules (and optionally title/body); every edit = new version,
                                          so people see it — and acknowledge it — again
  GET  /admin/announcements/{id}/acks     counts per version/action (accounts vs devices)
App (signed in):
  GET  /announcements/pending?trigger=&deviceId=
  POST /announcements/{id}/ack {version, deviceId, action: ack|dismiss|cta}   idempotent per (id, version, account, device)
  GET  /announcements/past                 features.pastAnnouncements (OFF): the ones this person saw (any version), and the ones meant for them now,
                                          newest first; a version they answered says when and how. Never another person's, never a kill-switched one they didn't see

Rules: triggers (launch|login|switch|home), priority (security > essential > official), requireAck, display (modal|banner),
once (account|device|always|quarter: again every 3 months, as the IT Rules ask for the reminder of the rules since 20 Feb 2026), segment (countries/states/districts/pins/includeTeens), strictZone, expiresAt, active.
Location: a country or state list only reaches people in it. People whose country/state we don't know still get it,
unless strictZone is on — then an unknown location is never shown (ZoneLock strict: no fallback).
While promotions are off or stopped (promo_settings.live) only priority "security" is shown.
Acks are recorded only for an active announcement the person could have been shown, and are rate limited, so the
counts can't be inflated by replaying requests or inventing device ids."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, select, func, UniqueConstraint
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, Session
from typing import Annotated
from .db import Base, get_db
from . import models as M
from .security import audit, current_user
from .perms import perm, user_perms
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter()
BASE["features"].setdefault("pastAnnouncements", False); META["pastAnnouncements"] = ("core", "vibeloop8", "normal", [])      # 26 Dec UX gap 10: past messages from LoopVib, in Settings and Help
STAFF = perm()  # any staff role; the permission that applies depends on the announcement's priority (see _need)
PRIO = {"security": 0, "essential": 1, "official": 2}
TRIGGERS = ("launch", "login", "switch", "home")
QUARTER = 90 * 86_400_000
MAX_ACK_ROWS = 30  # per (announcement, version, account): about ten devices × three actions
DEEP_LINK = r"^((?:loopvib|vibeloop)://open/[A-Za-z][A-Za-z0-9]*(\?[\w\-.%=&]*)?|https://[^\s]+)$"  # same rule as the app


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


from .india_types import INCountry as Country, INState as State   # R44 India only
class Seg(BaseModel):
    countries: list[Country] = Field(default_factory=list, max_length=50); states: list[State] = Field(default_factory=list, max_length=60); includeTeens: bool = True
    districts: list[Annotated[str, Field(min_length=2, max_length=90)]] = Field(default_factory=list, max_length=200)  # EM-11-014: "TN:coimbatore" or a name
    pins: list[Annotated[str, Field(pattern=r"^[1-9]\d{5}$")]] = Field(default_factory=list, max_length=500)           # EM-11-014: PIN codes
class Cta(BaseModel): label: str = Field(min_length=1, max_length=30); deepLink: str = Field(max_length=300, pattern=DEEP_LINK)
class RulesIn(BaseModel):
    active: bool = True; priority: str = Field(default="official", pattern="^(security|essential|official)$"); requireAck: bool = False
    display: str = Field(default="modal", pattern="^(modal|banner)$"); once: str = Field(default="account", pattern="^(account|device|always|quarter)$")
    triggers: list[str] = Field(default_factory=lambda: ["launch"], min_length=1, max_length=4); segment: Seg = Field(default_factory=Seg)
    strictZone: bool = False; media: str | None = Field(default=None, max_length=300, pattern=r"^(https://\S+|/media/[\w.-]+)$"); cta: Cta | None = None
    expiresAt: int | None = Field(default=None, ge=0)
class RulesEdit(RulesIn):
    title: str | None = Field(default=None, min_length=3, max_length=200); body: str | None = Field(default=None, min_length=1, max_length=5000)
class GatedIn(RulesIn):
    title: str = Field(min_length=3, max_length=200); body: str = Field(min_length=1, max_length=5000)

def rj(r: AnnouncementRule) -> dict:
    return {"announcementId": r.announcement_id, "version": r.version, "active": r.active, "priority": r.priority, "requireAck": r.require_ack, "display": r.display,
            "once": r.once, "triggers": r.triggers, "segment": r.segment, "strictZone": r.strict_zone, "media": r.media, "cta": r.cta, "expiresAt": r.expires_at, "by": r.by, "at": r.at}

def _need(db: Session, a: M.User, *any_of: str):
    if a.role != "owner" and not set(any_of) & user_perms(db, a): raise HTTPException(403, f"Requires permission: {' or '.join(any_of)}")

def _check(db: Session, a: M.User, b: RulesIn, existing: AnnouncementRule | None):
    """Permission for this write, then the rule checks."""
    if b.priority == "security" or (existing is not None and existing.priority == "security"): _need(db, a, "security.write")
    else: _need(db, a, "content.write")
    if any(t not in TRIGGERS for t in b.triggers): raise HTTPException(400, f"triggers: {', '.join(TRIGGERS)}")
    if b.display == "banner" and b.requireAck: raise HTTPException(400, "A banner can't require acknowledgement — use the modal display")
    from .safe_links import need
    if b.cta: need(db, b.cta.deepLink)

def _apply(db: Session, r: AnnouncementRule, b: RulesIn, a: M.User):
    r.version = (r.version or 0) + 1  # any edit = new version (acks of older versions don't hide it)
    r.active, r.priority, r.require_ack, r.display, r.once, r.triggers = b.active, b.priority, b.requireAck, b.display, b.once, sorted(set(b.triggers))
    r.segment = {"countries": sorted({c.upper() for c in b.segment.countries}), "states": sorted({s.upper() for s in b.segment.states}), "includeTeens": b.segment.includeTeens,
                 "districts": sorted({d.strip().lower() for d in b.segment.districts}), "pins": sorted(set(b.segment.pins))}
    r.strict_zone, r.media, r.cta, r.expires_at, r.by, r.at = b.strictZone, b.media, b.cta.model_dump() if b.cta else None, b.expiresAt, a.handle, M.now_ms()
    if r.active:
        from .media_publish import goes_live
        goes_live(db, r.media, a.id, "The announcement's picture")

@router.get("/admin/announcements/rules")
def list_rules(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, a, "content.read", "security.read")
    rows = db.execute(select(AnnouncementRule, M.Announcement).join(M.Announcement, M.Announcement.id == AnnouncementRule.announcement_id)
                      .order_by(AnnouncementRule.at.desc()).limit(500)).all()
    counts: dict = {}
    if rows:
        for aid, ver, act, accts, devs in db.execute(
                select(AnnouncementAck.announcement_id, AnnouncementAck.version, AnnouncementAck.action, func.count(func.distinct(AnnouncementAck.user_id)), func.count(func.distinct(AnnouncementAck.device_id)))
                .where(AnnouncementAck.announcement_id.in_([r.announcement_id for r, _ in rows])).group_by(AnnouncementAck.announcement_id, AnnouncementAck.version, AnnouncementAck.action)).all():
            counts.setdefault((aid, ver), {})[act] = {"accounts": accts, "devices": devs}
    return [{"id": an.id, "title": an.title, "body": an.body, "createdBy": an.by, "createdAt": an.at, "broadcast": an.audience != "rules",
             "rules": rj(r), "acks": counts.get((an.id, r.version), {})} for r, an in rows]

@router.post("/admin/announcements/gated")
def create_gated(b: GatedIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _check(db, a, b, None)
    if b.active and b.priority != "security":      # a safety notice never waits
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "publish", "announce.gated", {"b": b.model_dump(), "by": a.id}, 0, f"announcement people see on opening the app: {b.title}")): return g
    an = M.Announcement(title=b.title.strip(), body=b.body.strip(), audience="rules", by=a.handle); db.add(an); db.flush()
    r = AnnouncementRule(announcement_id=an.id, version=0); db.add(r); _apply(db, r, b, a)
    audit(db, a.handle, "announcement.gated", f"{an.id} {an.title} {b.priority} ack={b.requireAck} once={b.once}"[:300]); db.commit()
    return {"id": an.id, "title": an.title, "body": an.body, "rules": rj(r)}

@router.put("/admin/announcements/{aid}/rules")
def put_rules(aid: str, b: RulesEdit, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, a, "content.write", "security.write")  # before any lookup: staff without either learn nothing about ids
    an = db.get(M.Announcement, aid)
    if not an: raise HTTPException(404, "Announcement not found")
    r = db.get(AnnouncementRule, aid, with_for_update=True)
    _check(db, a, b, r)
    if b.active and b.priority != "security":
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "publish", "announce.rules", {"aid": aid, "seen": r.version if r else 0, "b": b.model_dump(), "by": a.id}, 0, f"change announcement: {b.title or an.title}")): return g
    if not r: r = AnnouncementRule(announcement_id=aid, version=0); db.add(r)
    if b.title is not None: an.title = b.title.strip()
    if b.body is not None: an.body = b.body.strip()
    _apply(db, r, b, a)
    audit(db, a.handle, "announcement.rules", f"{aid} v{r.version} {b.priority} active={b.active} ack={b.requireAck} once={b.once}"); db.commit(); return rj(r)

@router.get("/admin/announcements/{aid}/acks")
def acks(aid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, a, "content.read", "security.read")
    rows = db.execute(select(AnnouncementAck.version, AnnouncementAck.action, func.count(func.distinct(AnnouncementAck.user_id)), func.count(func.distinct(AnnouncementAck.device_id)))
                      .where(AnnouncementAck.announcement_id == aid).group_by(AnnouncementAck.version, AnnouncementAck.action)).all()
    return [{"version": v, "action": act, "accounts": accts, "devices": devs} for v, act, accts, devs in rows]

@router.get("/admin/announcements/{aid}/acks/people")
def ack_people(aid: str, version: int | None = Query(None, ge=1), action: str | None = Query(None, pattern="^(ack|dismiss|cta)$"),
               a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """UX 61: who acknowledged one version (the current one unless asked), newest first, at most 500. Names, so it also needs users.read;
    staff limited to some states see only people there. Audited."""
    _need(db, a, "content.read", "security.read"); _need(db, a, "users.read")
    r = db.get(AnnouncementRule, aid)
    if not r: raise HTTPException(404, "No announcement rules with this id")
    from .staff_security import staff_zones
    ver, first = version or r.version, func.min(AnnouncementAck.at)
    q = (select(M.User.handle, AnnouncementAck.action, first, func.count(func.distinct(AnnouncementAck.device_id))).join(M.User, M.User.id == AnnouncementAck.user_id)
         .where(AnnouncementAck.announcement_id == aid, AnnouncementAck.version == ver).group_by(M.User.id, M.User.handle, AnnouncementAck.action).order_by(first.desc()).limit(500))
    if action: q = q.where(AnnouncementAck.action == action)
    if (z := staff_zones(db, a)): q = q.where(M.User.state.in_(z))
    rows = db.execute(q).all()
    audit(db, a.handle, "announcement.ack_people", f"{aid} v{ver} {action or 'all'} {len(rows)}"); db.commit()
    return {"announcementId": aid, "version": ver, "current": r.version, "more": len(rows) == 500,
            "people": [{"handle": h, "action": act, "at": at, "devices": n} for h, act, at, n in rows]}

def _matches(r: AnnouncementRule, u: M.User) -> bool:
    """Audience check. A listed country/state must match when we know the person's; when we don't know it they are
    still included unless the rule is strict."""
    from .india_states import hit
    s = r.segment or {}; p = u.profile or {}
    if p.get("teen") and not s.get("includeTeens", True): return False
    for want, have, have_ok in (({c.upper() for c in s.get("countries") or []}, (p.get("country") or "").upper(), lambda h, w: h in w),
                                ({x.upper() for x in s.get("states") or []}, (u.state or "").upper(), hit)):
        if not want: continue
        if have:
            if not have_ok(have, want): return False
        elif r.strict_zone: return False
    dists, pins = set(s.get("districts") or []), set(s.get("pins") or [])   # EM-11-014: below state level, same unknown/strict rule
    d = str(p.get("district") or "").lower(); pin = str(p.get("pin") or "")
    if dists:
        if d:
            if not ({d, f"{(u.state or '').lower()}:{d}"} & dists): return False
        elif r.strict_zone: return False
    if pins:
        if pin:
            if pin not in pins: return False
        elif r.strict_zone: return False
    return True

def _eligible(r: AnnouncementRule, u: M.User, now: int) -> bool:
    """Active, not expired, and this person is in the audience (trigger, kill switch and once-rules are checked by the caller)."""
    return bool(r.active) and not (r.expires_at and r.expires_at <= now) and _matches(r, u)

@router.get("/announcements/pending")
def pending(trigger: str = Query(..., pattern="^(launch|login|switch|home)$"), deviceId: str = Query(..., min_length=8, max_length=64),
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    now = M.now_ms()
    rows = db.execute(select(AnnouncementRule, M.Announcement).join(M.Announcement, M.Announcement.id == AnnouncementRule.announcement_id)
                      .where(AnnouncementRule.active == True)).all()  # noqa: E712
    rows = [(r, an) for r, an in rows if trigger in (r.triggers or []) and _eligible(r, u, now)]
    if any(r.priority != "security" for r, _ in rows):  # the kill switch never blocks security messages
        from .promo_settings import live
        if not live(db): rows = [(r, an) for r, an in rows if r.priority == "security"]
    if not rows: return []
    mine = db.execute(select(AnnouncementAck.announcement_id, AnnouncementAck.version, AnnouncementAck.device_id, AnnouncementAck.action, AnnouncementAck.at)
                      .where(AnnouncementAck.user_id == u.id, AnnouncementAck.announcement_id.in_([r.announcement_id for r, _ in rows]))).all()
    out = []
    for r, an in rows:
        if r.once != "always":
            done = ("ack", "cta") if r.require_ack else ("ack", "dismiss", "cta")
            if any(aid == r.announcement_id and ver == r.version and act in done and (r.once != "device" or dev == deviceId) and not (r.once == "quarter" and at <= now - QUARTER) for aid, ver, dev, act, at in mine): continue
        out.append({"id": an.id, "version": r.version, "title": an.title, "body": an.body, "media": r.media, "cta": r.cta, "priority": r.priority,
                    "requireAck": r.require_ack, "display": r.display, "once": r.once, "expiresAt": r.expires_at})
    return sorted(out, key=lambda x: PRIO[x["priority"]])

PAST_MAX = 50

@router.get("/announcements/past")
def past(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What LoopVib told this person: every announcement they answered (seen, closed or opened), and the ones meant for them now. Newest first."""
    from .realtime import feature
    if not feature(db, u, "pastAnnouncements"): raise HTTPException(404, "Not available")
    now = M.now_ms(); mine: dict = {}
    for aid, ver, act, at in db.execute(select(AnnouncementAck.announcement_id, AnnouncementAck.version, AnnouncementAck.action, AnnouncementAck.at)
                                        .where(AnnouncementAck.user_id == u.id).order_by(AnnouncementAck.at.desc()).limit(500)).all():
        mine.setdefault(aid, {"version": ver, "action": act, "at": at})      # the newest answer of each
    live_ok = None
    rows = db.execute(select(AnnouncementRule, M.Announcement).join(M.Announcement, M.Announcement.id == AnnouncementRule.announcement_id)
                      .where((AnnouncementRule.announcement_id.in_(list(mine))) | (AnnouncementRule.active == True)).order_by(AnnouncementRule.at.desc()).limit(500)).all()  # noqa: E712
    out = []
    for r, an in rows:
        seen = mine.get(r.announcement_id)
        if not seen:
            if not _eligible(r, u, now): continue
            if r.priority != "security":      # not seen yet and promotions are stopped: not shown here either
                if live_ok is None:
                    from .promo_settings import live
                    live_ok = bool(live(db))
                if not live_ok: continue
        out.append({"id": an.id, "version": r.version, "title": an.title, "body": an.body, "priority": r.priority, "media": r.media, "cta": r.cta,
                    "at": r.at, "expired": bool(r.expires_at and r.expires_at <= now) or not r.active,
                    "seen": {"version": seen["version"], "action": seen["action"], "at": seen["at"], "older": seen["version"] < r.version} if seen else None})
    out.sort(key=lambda x: max(x["at"], (x["seen"] or {}).get("at") or 0), reverse=True)
    return {"items": out[:PAST_MAX]}

class AckIn(BaseModel):
    version: int = Field(ge=1); deviceId: str = Field(min_length=8, max_length=64); action: str = Field(pattern="^(ack|dismiss|cta)$")

@router.post("/announcements/{aid}/ack")
def ack(aid: str, b: AckIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    enforce_write("promo_event", u.id, client_ip(req))
    r = db.get(AnnouncementRule, aid)
    if not r: raise HTTPException(404, "Announcement not found")
    if b.version > r.version: raise HTTPException(400, "Unknown version")
    # Count it only when this person could really have been shown it, and cap what one account can add.
    if not _eligible(r, u, M.now_ms()): return {"ok": True, "counted": False}
    if r.once == "quarter":      # seen again: the same row, with the new time
        old = db.scalar(select(AnnouncementAck).where(AnnouncementAck.announcement_id == aid, AnnouncementAck.version == b.version, AnnouncementAck.user_id == u.id,
                                                      AnnouncementAck.device_id == b.deviceId, AnnouncementAck.action == b.action).with_for_update())
        if old: old.at = M.now_ms(); db.commit(); return {"ok": True, "counted": True}
    n = db.scalar(select(func.count()).select_from(AnnouncementAck).where(AnnouncementAck.announcement_id == aid, AnnouncementAck.version == b.version, AnnouncementAck.user_id == u.id)) or 0
    if n >= MAX_ACK_ROWS: return {"ok": True, "counted": False}
    db.add(AnnouncementAck(announcement_id=aid, version=b.version, user_id=u.id, device_id=b.deviceId, action=b.action))
    try: db.commit()
    except IntegrityError: db.rollback()  # already recorded
    return {"ok": True, "counted": True}



# ---------------------------------------------------------------- What's new (UX lane 1, vibeloop8; switch whatsNew, OFF)
# One screen in the app lists recent changes. Nothing new is written by staff: they pick Megaphone announcements (the same rows, made
# with the content permission) to also show there. The list of picked ids is one kv row; a deleted announcement simply drops out.
#   PUT /admin/announcements/{aid}/whats-new {on}   staff (content): list it on What's new, or take it off
#   GET /admin/announcements/whats-new              staff: the ids listed now, newest first
#   GET /whats-new?limit=                           signed in: the listed announcements whose audience reaches this person
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("whatsNew", False); _META["whatsNew"] = ("both", "vibeloop8", "normal", [])
WN_NS, WN_KEY, WN_MAX = "whats_new", "list", 100

def _wn_ids(db: Session) -> list[str]:
    r = db.get(M.KV, (WN_NS, WN_KEY)); v = (r.value or {}) if r else {}
    return [str(x) for x in (v.get("ids") or []) if isinstance(x, str)][:WN_MAX]

class WhatsNewIn(BaseModel): on: bool

@router.put("/admin/announcements/{aid}/whats-new")
def whats_new_pick(aid: str, b: WhatsNewIn, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    an = db.get(M.Announcement, aid)
    if not an: raise HTTPException(404, "Announcement not found")
    from .kvutil import kv_lock
    r = kv_lock(db, WN_NS, WN_KEY, {"ids": []}); ids = [x for x in (r.value or {}).get("ids") or [] if x != aid]
    r.value = {"ids": ([aid] + ids if b.on else ids)[:WN_MAX]}
    audit(db, a.handle, "announcement.whats_new", f"{aid} {'on' if b.on else 'off'}"); db.commit()
    return {"id": aid, "on": b.on}

@router.get("/admin/announcements/whats-new")
def whats_new_ids(a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    return {"ids": _wn_ids(db)}

@router.get("/whats-new")
def whats_new(limit: int = Query(20, ge=1, le=50), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "whatsNew"): raise HTTPException(404, "Not available")
    ids = _wn_ids(db)
    if not ids: return {"items": []}
    rows = {x.id: x for x in db.scalars(select(M.Announcement).where(M.Announcement.id.in_(ids)))}
    from .main import announcement_audience
    from .perms import STAFF_ROLES
    staff = u.role in STAFF_ROLES; reach: dict[str, bool] = {}
    def reaches(aud: str) -> bool:      # one small query per audience kind, not per announcement
        if staff: return True
        if aud not in reach: reach[aud] = aud in ("all", "creators", "fans") and db.scalar(select(M.User.id).where(M.User.id == u.id, announcement_audience(aud))) is not None
        return reach[aud]
    out = [{"id": x.id, "title": x.title, "body": x.body, "at": x.at} for i in ids if (x := rows.get(i)) and reaches(x.audience or "all")]
    return {"items": sorted(out, key=lambda x: -x["at"])[:limit]}


def _register():
    from . import makerchecker as MC
    def rules(db, p, ap):
        r = db.get(AnnouncementRule, p["aid"])
        if (r.version if r else 0) != p["seen"]: raise HTTPException(409, "It was changed meanwhile. Nothing was published")
        return put_rules(p["aid"], RulesEdit(**p["b"]), MC.asker(db, p, "content.write"), db)
    MC.register("announce.gated")(lambda db, p, ap: create_gated(GatedIn(**p["b"]), MC.asker(db, p, "content.write"), db)); MC.register("announce.rules")(rules)
_register()
