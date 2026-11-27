"""Promotion Centre · unified promotion (owner spec §08 §10 §18 §19, contract §2 §3). One model for every admin-made
promotion: brand-labelled cards/banners/full-screen launch items and in-app messages (toasts, banners, popups). The older
/promos (From VibeLoop) and admin Boosts keep working; paid business ads stay in Adworks (auction) — not duplicated here.

Status machine (12): draft → in_review → (approved → scheduled | live) | changes_requested | rejected; live ⇄ paused;
scheduled/live/paused → on_hold (compliance) → back; any active → stopped (Instant Stop); live → completed (end passed);
completed/rejected/stopped → archived. Every edit is a new version and goes back to review; rollback restores a version.
Reviewer ≠ author. Every transition is audited and kept in promotion_versions.
Priority ladder: essential > official > internal > external > commercial, then `priority`, then fewer serves today.
ZoneLock: states/PINs include lists + exclude lists; strict = no location, no serve (never falls back to wider targeting).
Serving honours the kill switch, per-format switches, teen rules (no adultsOnly; no full-screen for teens), a per-user
daily frequency cap, and the owner's non-skippable caps. Never in Hush (in-app messages in Hush: non-commercial only).
Events: POST /promos/events (≤50 per batch, eventId dedupes) feed reach stats (accounts vs devices, per event type)."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, Text, select, func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit, current_user
from .perms import perm

router = APIRouter()
MKT = perm("marketing")
LADDER = {"essential": 0, "official": 1, "internal": 2, "external": 3, "commercial": 4}
SURFACES = ("home", "explore", "launch", "feed", "flicks", "blinks", "web")
CARD_FORMATS = ("image", "video", "carousel", "banner", "card", "text", "audio", "qr", "event", "fullscreen")
INAPP_FORMATS = ("toast_top", "toast_bottom", "banner", "card", "popup", "fullscreen")
STATES = ("draft", "in_review", "changes_requested", "approved", "scheduled", "live", "paused", "on_hold", "completed", "rejected", "stopped", "archived")
ACTIVE = ("scheduled", "live", "paused", "on_hold")
DEEP = r"^(vibeloop://open/[A-Za-z][A-Za-z0-9]*(\?[\w\-.%=&]*)?|https://[^\s]+)$"


class Promotion(Base):
    __tablename__ = "promotions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("prm"))
    brand_id: Mapped[str] = mapped_column(String(40), index=True); channel: Mapped[str] = mapped_column(String(8), default="card")  # card | inapp
    klass: Mapped[str] = mapped_column(String(12), default="official"); priority: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(120)); text: Mapped[str] = mapped_column(Text, default="")
    format: Mapped[str] = mapped_column(String(14)); media: Mapped[dict | None] = mapped_column(JSON, nullable=True); cta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    style: Mapped[dict] = mapped_column(JSON, default=dict)  # inapp: colors, icon, durationSec, dismissible
    surfaces: Mapped[list] = mapped_column(JSON, default=list); screens: Mapped[list] = mapped_column(JSON, default=list); modules: Mapped[list] = mapped_column(JSON, default=list)
    segment: Mapped[dict] = mapped_column(JSON, default=dict); zone: Mapped[dict] = mapped_column(JSON, default=dict)
    skippable: Mapped[bool] = mapped_column(Boolean, default=True); skip_after_sec: Mapped[int] = mapped_column(Integer, default=0); max_sec: Mapped[int] = mapped_column(Integer, default=0)
    per_user_daily: Mapped[int] = mapped_column(Integer, default=3)
    start_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); end_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(18), default="draft", index=True); version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(40)); created_handle: Mapped[str] = mapped_column(String(120))
    reviewer: Mapped[str | None] = mapped_column(String(120), nullable=True); reason: Mapped[str] = mapped_column(String(300), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); updated_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class PromotionVersion(Base):
    __tablename__ = "promotion_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    promotion_id: Mapped[str] = mapped_column(String(40), index=True); version: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(20)); snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    by: Mapped[str] = mapped_column(String(120)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class PromotionEvent(Base):
    __tablename__ = "promotion_events"
    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    promotion_id: Mapped[str] = mapped_column(String(40), index=True); version: Mapped[int] = mapped_column(Integer, default=1)
    user_id: Mapped[str] = mapped_column(String(40), index=True); device_id: Mapped[str] = mapped_column(String(64), default="")
    type: Mapped[str] = mapped_column(String(10)); kind: Mapped[str] = mapped_column(String(8), default="card")
    day: Mapped[str] = mapped_column(String(10), index=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


# ---------------- admin ----------------
class Media(BaseModel): url: str = Field(max_length=300, pattern=r"^(https://\S+|/media/[\w.-]+)$"); kind: str = Field(pattern="^(image|video|audio)$")
class Cta(BaseModel):
    label: str = Field(min_length=1, max_length=30); deepLink: str | None = Field(default=None, max_length=300, pattern=DEEP); url: str | None = Field(default=None, max_length=300, pattern=r"^https://\S+$")
class Seg(BaseModel):
    countries: list[str] = Field(default_factory=list, max_length=50); includeTeens: bool = True; adultsOnly: bool = False
class Zone(BaseModel):
    strict: bool = False; states: list[str] = Field(default_factory=list, max_length=60); pins: list[str] = Field(default_factory=list, max_length=2000)
    excludeStates: list[str] = Field(default_factory=list, max_length=60); excludePins: list[str] = Field(default_factory=list, max_length=2000)
class PromotionIn(BaseModel):
    brandId: str = Field(max_length=40); channel: str = Field(default="card", pattern="^(card|inapp)$")
    klass: str = Field(default="official", pattern="^(essential|official|internal|external|commercial)$"); priority: int = Field(default=0, ge=-100, le=1000)
    title: str = Field(min_length=1, max_length=120); text: str = Field(default="", max_length=1000); format: str = Field(max_length=14)
    media: Media | None = None; cta: Cta | None = None; style: dict = Field(default_factory=dict)
    surfaces: list[str] = Field(default_factory=list, max_length=7); screens: list[str] = Field(default_factory=list, max_length=30)
    modules: list[str] = Field(default_factory=lambda: ["glow"], max_length=2)
    segment: Seg = Field(default_factory=Seg); zone: Zone = Field(default_factory=Zone)
    skippable: bool = True; skipAfterSec: int = Field(default=0, ge=0, le=30); maxSec: int = Field(default=0, ge=0, le=60)
    perUserDaily: int = Field(default=3, ge=1, le=20); startAt: int | None = Field(default=None, ge=0); endAt: int | None = Field(default=None, ge=0)

def _validate(db: Session, b: PromotionIn):
    from .brands import Brand
    br = db.get(Brand, b.brandId)
    if not br or br.status != "active": raise HTTPException(400, "Pick an active brand")
    if b.channel == "card":
        if b.format not in CARD_FORMATS: raise HTTPException(400, f"format: {CARD_FORMATS}")
        if not b.surfaces or any(s not in SURFACES for s in b.surfaces): raise HTTPException(400, f"surfaces: {SURFACES}")
        if "hush" in b.modules: raise HTTPException(400, "Hush stays ad-free — promotions can't run there")
    else:
        if b.format not in INAPP_FORMATS: raise HTTPException(400, f"format: {INAPP_FORMATS}")
        if any(m not in ("glow", "hush") for m in b.modules): raise HTTPException(400, "modules: glow, hush")
        if "hush" in b.modules and b.klass in ("external", "commercial"): raise HTTPException(400, "Hush shows only non-commercial in-app messages")
    if b.klass == "commercial" and br.ownership == "own": raise HTTPException(400, "Own brands use official/internal, not commercial")
    if b.startAt and b.endAt and b.endAt <= b.startAt: raise HTTPException(400, "endAt must be after startAt")
    if not b.skippable:
        if b.maxSec < 1 or b.maxSec > 6: raise HTTPException(400, "Non-skippable promotions are 1–6 s (owner cap)")
    if b.zone.strict and not (b.zone.states or b.zone.pins): raise HTTPException(400, "Strict ZoneLock needs states or PINs")
    if any(len(p) != 6 or not p.isdigit() for p in b.zone.pins + b.zone.excludePins): raise HTTPException(400, "PINs are 6 digits")

def _apply(p: Promotion, b: PromotionIn):
    p.brand_id, p.channel, p.klass, p.priority, p.title, p.text, p.format = b.brandId, b.channel, b.klass, b.priority, b.title.strip(), b.text, b.format
    p.media = b.media.model_dump() if b.media else None; p.cta = b.cta.model_dump(exclude_none=True) if b.cta else None; p.style = b.style
    p.surfaces, p.screens, p.modules = sorted(set(b.surfaces)), b.screens, sorted(set(b.modules))
    p.segment = b.segment.model_dump(); p.zone = {**b.zone.model_dump(), "states": [s.upper() for s in b.zone.states], "excludeStates": [s.upper() for s in b.zone.excludeStates]}
    p.skippable, p.skip_after_sec, p.max_sec, p.per_user_daily, p.start_at, p.end_at = b.skippable, b.skipAfterSec, b.maxSec, b.perUserDaily, b.startAt, b.endAt
    p.updated_at = M.now_ms()

FIELDS = ("brand_id", "channel", "klass", "priority", "title", "text", "format", "media", "cta", "style", "surfaces", "screens", "modules", "segment", "zone",
          "skippable", "skip_after_sec", "max_sec", "per_user_daily", "start_at", "end_at")
def snap(p: Promotion) -> dict: return {f: getattr(p, f) for f in FIELDS}

def pj(p: Promotion) -> dict:
    return {"id": p.id, "brandId": p.brand_id, "channel": p.channel, "klass": p.klass, "priority": p.priority, "title": p.title, "text": p.text, "format": p.format,
            "media": p.media, "cta": p.cta, "style": p.style, "surfaces": p.surfaces, "screens": p.screens, "modules": p.modules, "segment": p.segment, "zone": p.zone,
            "skippable": p.skippable, "skipAfterSec": p.skip_after_sec, "maxSec": p.max_sec, "perUserDaily": p.per_user_daily, "startAt": p.start_at, "endAt": p.end_at,
            "status": effective(p), "version": p.version, "createdBy": p.created_handle, "reviewer": p.reviewer, "reason": p.reason, "at": p.at, "updatedAt": p.updated_at}

def effective(p: Promotion, now: int | None = None) -> str:
    now = now or M.now_ms()
    if p.status in ("live", "scheduled"):
        if p.end_at and p.end_at <= now: return "completed"
        return "live" if not p.start_at or p.start_at <= now else "scheduled"
    return p.status

def _log(db, p: Promotion, action: str, by: str):
    db.add(PromotionVersion(promotion_id=p.id, version=p.version, action=action, snapshot=snap(p), by=by)); audit(db, by, f"promotion.{action}", f"{p.id} v{p.version} {p.title}"[:300])

def _get(db, pid) -> Promotion:
    p = db.get(Promotion, pid, with_for_update=True)
    if not p: raise HTTPException(404, "Promotion not found")
    return p

@router.get("/admin/promotions")
def list_p(status: str | None = None, brandId: str | None = None, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    q = select(Promotion).order_by(Promotion.updated_at.desc()).limit(500)
    if brandId: q = q.where(Promotion.brand_id == brandId)
    rows = [pj(p) for p in db.scalars(q)]
    return [r for r in rows if not status or r["status"] == status]

@router.post("/admin/promotions")
def create(b: PromotionIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    _validate(db, b); p = Promotion(created_by=a.id, created_handle=a.handle); _apply(p, b); db.add(p); db.flush(); _log(db, p, "create", a.handle); db.commit(); return pj(p)

@router.put("/admin/promotions/{pid}")
def edit(pid: str, b: PromotionIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    p = _get(db, pid)
    if p.status in ("archived",): raise HTTPException(409, "Archived promotions can't be edited")
    _validate(db, b); _apply(p, b); p.version += 1
    if p.status not in ("draft", "changes_requested"): p.status = "in_review"  # an edit to anything approved goes back to review (not served meanwhile)
    p.reviewer, p.reason = None, ""; _log(db, p, "edit", a.handle); db.commit(); return pj(p)

class ActIn(BaseModel): reason: str = Field(default="", max_length=300); version: int | None = Field(default=None, ge=1)

TRANSITIONS = {  # action: (allowed from, to)
    "submit": (("draft", "changes_requested"), "in_review"),
    "approve": (("in_review",), "live"), "request_changes": (("in_review",), "changes_requested"), "reject": (("in_review",), "rejected"),
    "pause": (("live", "scheduled"), "paused"), "resume": (("paused",), "live"),
    "hold": (("live", "scheduled", "paused"), "on_hold"), "release": (("on_hold",), "live"),
    "stop": (("live", "scheduled", "paused", "on_hold", "in_review", "approved"), "stopped"),
    "archive": (("completed", "rejected", "stopped", "draft"), "archived"),
}

@router.post("/admin/promotions/{pid}/rollback")
def rollback(pid: str, b: ActIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    p = _get(db, pid)
    v = db.scalar(select(PromotionVersion).where(PromotionVersion.promotion_id == pid, PromotionVersion.version == (b.version or 0)).order_by(PromotionVersion.id.desc()))
    if not v: raise HTTPException(404, "Version not found")
    for f, x in v.snapshot.items(): setattr(p, f, x)
    p.version += 1; p.status = "in_review"; p.reviewer = None; p.updated_at = M.now_ms(); _log(db, p, f"rollback_to_v{b.version}"[:20], a.handle); db.commit(); return pj(p)

@router.post("/admin/promotions/{pid}/{action}")
def act(pid: str, action: str, b: ActIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    if action not in TRANSITIONS: raise HTTPException(404, "Unknown action")
    p = _get(db, pid); frm, to = TRANSITIONS[action]; cur = effective(p)
    if cur not in frm: raise HTTPException(409, f"Can't {action} a {cur} promotion")
    if action in ("approve", "request_changes", "reject"):
        last_editor = db.scalar(select(PromotionVersion.by).where(PromotionVersion.promotion_id == p.id, PromotionVersion.action.in_(("create", "edit"))).order_by(PromotionVersion.id.desc()))
        if last_editor == a.handle: raise HTTPException(403, "Another staff member must review what you created or edited")
        p.reviewer = a.handle
    if action in ("request_changes", "reject", "hold", "stop") and len(b.reason.strip()) < 3: raise HTTPException(400, "Give a reason")
    p.status, p.reason, p.updated_at = to, b.reason.strip()[:300], M.now_ms()
    _log(db, p, action, a.handle); db.commit(); return pj(p)

@router.get("/admin/promotions/{pid}/versions")
def versions(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    return [{"version": v.version, "action": v.action, "by": v.by, "at": v.at} for v in db.scalars(select(PromotionVersion).where(PromotionVersion.promotion_id == pid).order_by(PromotionVersion.id))]

@router.get("/admin/promotions/{pid}/reach")
def reach(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """Reach Verification (spec §16): per event type, distinct accounts vs devices — measured from app events."""
    rows = db.execute(select(PromotionEvent.type, func.count(), func.count(func.distinct(PromotionEvent.user_id)), func.count(func.distinct(PromotionEvent.device_id)))
                      .where(PromotionEvent.promotion_id == pid).group_by(PromotionEvent.type)).all()
    return {"promotionId": pid, "byType": {t: {"events": n, "accounts": acc, "devices": dev} for t, n, acc, dev in rows},
            "note": "serve = server chose it · render = the app drew it · view2s/complete = seen · ack/click = acted. All measured; nothing estimated."}


# ---------------- serving ----------------
def _today() -> str: return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")

def _zone_ok(z: dict, state: str, pin: str) -> bool:
    if state and state in (z.get("excludeStates") or []): return False
    if pin and pin in (z.get("excludePins") or []): return False
    inc_s, inc_p = z.get("states") or [], z.get("pins") or []
    if not (inc_s or inc_p): return True
    hit = (state and state in inc_s) or (pin and pin in inc_p)
    if z.get("strict"): return bool(hit)            # strict: must match, never falls back
    return bool(hit) or not (state or pin)          # loose: unknown location may see it

def candidates(db: Session, u: M.User, channel: str, state: str, pin: str, surface: str | None = None, screen: str | None = None, module: str = "glow"):
    from .promo_settings import settings as ps, live
    if not live(db): return []
    s = ps(db); now = M.now_ms(); prof = u.profile or {}; teen = bool(prof.get("teen")); day = _today()
    seen = dict(db.execute(select(PromotionEvent.promotion_id, func.count()).where(PromotionEvent.user_id == u.id, PromotionEvent.day == day, PromotionEvent.type == "serve")
                           .group_by(PromotionEvent.promotion_id)).all())
    nonskip_today = db.scalar(select(func.count()).select_from(PromotionEvent).where(PromotionEvent.user_id == u.id, PromotionEvent.day == day, PromotionEvent.type == "serve",
                                                                                   PromotionEvent.kind == "nonskip")) or 0
    out = []
    for p in db.scalars(select(Promotion).where(Promotion.channel == channel, Promotion.status.in_(("live", "scheduled")))):
        if effective(p, now) != "live" or not s["formats"].get(p.format, True): continue
        if channel == "card" and surface not in (p.surfaces or []): continue
        if channel == "inapp" and (module not in (p.modules or []) or (p.screens and screen not in p.screens)): continue
        seg = p.segment or {}
        if teen and (seg.get("adultsOnly") or not seg.get("includeTeens", True) or p.format == "fullscreen"): continue
        cs = {c.upper() for c in seg.get("countries") or []}
        if cs and (prof.get("country") or "").upper() not in cs: continue
        if not _zone_ok(p.zone or {}, state, pin): continue
        if seen.get(p.id, 0) >= p.per_user_daily: continue
        if not p.skippable and (not s["nonSkippable"] or p.max_sec > s["maxNonSkipSec"] or nonskip_today >= s["nonSkipDailyCap"]): continue
        out.append(p)
    return sorted(out, key=lambda p: (LADDER[p.klass], -p.priority, seen.get(p.id, 0), p.at))

def _serve_event(db, u, p, device):
    import uuid
    db.add(PromotionEvent(event_id="srv_" + uuid.uuid4().hex, promotion_id=p.id, version=p.version, user_id=u.id, device_id=device, type="serve",
                          kind="nonskip" if not p.skippable else p.channel, day=_today()))

@router.get("/promos/slot")
def slot(surface: str = Query(..., pattern="^(home|explore|launch|feed|flicks|blinks|web)$"), state: str = Query("", max_length=4), pin: str = Query("", pattern=r"^(\d{6})?$"),
         deviceId: str = Query("", max_length=64), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .brands import Brand
    c = candidates(db, u, "card", (state or u.state or "").upper(), pin, surface=surface)
    if not c: return {"item": None, "reason": "nothing eligible"}
    p = c[0]; br = db.get(Brand, p.brand_id); _serve_event(db, u, p, deviceId); db.commit()
    label = {"essential": "From VibeLoop", "official": "From VibeLoop", "internal": "From VibeLoop", "external": "Partner", "commercial": "Sponsored"}[p.klass]
    return {"item": {"id": p.id, "version": p.version, "brand": {"id": br.id, "name": br.name, "logo": br.logo_url, "verified": br.verified} if br else None,
                     "label": label, "labelText": f"{label} · {br.name}" if br and p.klass in ("external", "commercial") else label,
                     "format": p.format, "title": p.title, "text": p.text, "media": p.media, "cta": p.cta, "skippable": p.skippable,
                     "skipAfterSec": p.skip_after_sec, "maxSec": p.max_sec, "priority": p.klass}, "reason": "ladder"}

@router.get("/inapp/messages")
def inapp(screen: str = Query(..., max_length=60), module: str = Query("glow", pattern="^(glow|hush)$"), deviceId: str = Query("", max_length=64),
          u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = candidates(db, u, "inapp", (u.state or "").upper(), "", screen=screen, module=module)[:3]
    for p in c: _serve_event(db, u, p, deviceId)
    db.commit()
    st = lambda p: p.style or {}  # noqa: E731
    return [{"id": p.id, "version": p.version, "kind": p.format, "title": p.title, "text": p.text, "colors": st(p).get("colors"), "icon": st(p).get("icon"),
             "brandId": p.brand_id, "cta": p.cta, "durationSec": int(st(p).get("durationSec", 5)), "dismissible": bool(st(p).get("dismissible", True)), "priority": p.klass} for p in c]

class Ev(BaseModel):
    eventId: str = Field(min_length=8, max_length=64); promoId: str = Field(max_length=40); version: int = Field(default=1, ge=1)
    type: str = Field(pattern="^(serve|render|view2s|click|skip|hide|report|complete|close|dismiss)$"); at: int | None = None
    deviceId: str = Field(default="", max_length=64); kind: str = Field(default="card", pattern="^(card|inapp)$")
class EvIn(BaseModel): events: list[Ev] = Field(min_length=1, max_length=50)

@router.post("/promos/events")
def events(b: EvIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    known = set(db.scalars(select(Promotion.id).where(Promotion.id.in_({e.promoId for e in b.events}))))
    rows = [{"event_id": e.eventId, "promotion_id": e.promoId, "version": e.version, "user_id": u.id, "device_id": e.deviceId, "type": e.type, "kind": e.kind,
             "day": _today(), "at": M.now_ms()} for e in b.events if e.promoId in known and e.type != "serve"]  # serves are recorded by the server only
    if rows: db.execute(pg_insert(PromotionEvent).values(rows).on_conflict_do_nothing(index_elements=["event_id"])); db.commit()
    return {"accepted": len(rows), "ignored": len(b.events) - len(rows)}
