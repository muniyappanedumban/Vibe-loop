"""ADMIN-7 notification campaigns (marketing perm; four-eyes; audited).
draft → (another marketing staff member approves) → scheduled → sent by the background loop at send_at (or at once).
Segment: {countries?: [ISO2], states?: [code], includeTeens: bool (default false), audience?: "all"|"creators"}.
Staff and suspended accounts are never targeted. Delivery = in-app notice (kind "campaign", params.campaign=id) and,
if push is on, a push through push.queue (which honours each user's push prefs and quiet hours).
Consent: only accounts that currently agree to marketing (ENT-11 consent record, current version) are targeted.
Throttle: one campaign per user per 24h (users who got one in the last day are skipped). Max audience 200k per send.
Stats: targeted, opened (notices read)."""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit
from .perms import perm, STAFF_ROLES

router = APIRouter()
MKT = perm("marketing")
DAY = 86_400_000
MAX_AUDIENCE = 200_000


class Campaign(Base):
    __tablename__ = "notify_campaigns"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("cmp"))
    title: Mapped[str] = mapped_column(String(120)); body: Mapped[str] = mapped_column(String(500))
    route: Mapped[str | None] = mapped_column(String(40), nullable=True)
    segment: Mapped[dict] = mapped_column(JSON, default=dict); push: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(12), default="draft", index=True)  # draft|scheduled|sending|sent|cancelled
    send_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_by: Mapped[str] = mapped_column(String(40)); created_handle: Mapped[str] = mapped_column(String(120))
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True); sent_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    targeted: Mapped[int] = mapped_column(Integer, default=0); note: Mapped[str] = mapped_column(String(300), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class Segment(BaseModel):
    countries: list[str] = Field(default_factory=list, max_length=50)
    states: list[__import__('app.india_types', fromlist=['INState']).INState] = Field(default_factory=list, max_length=60)
    districts: list[str] = Field(default_factory=list, max_length=200)   # EM-11-016: "TN:coimbatore" or a district name
    pins: list[str] = Field(default_factory=list, max_length=500)        # EM-11-016: 6-digit PIN codes

    @field_validator("pins")
    @classmethod
    def _pins(cls, v):
        if any(not re.fullmatch(r"[1-9]\d{5}", str(x).strip()) for x in v): raise ValueError("PIN codes are 6 digits")
        return [str(x).strip() for x in v]
    includeTeens: bool = False
    audience: str = Field(default="all", pattern=r"^(all|creators)$")

class CampaignIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); body: str = Field(min_length=3, max_length=500)
    route: str | None = Field(default=None, pattern=r"^[A-Za-z]{2,40}$")
    segment: Segment = Field(default_factory=Segment); push: bool = False
    sendAt: int | None = Field(default=None, ge=0)


from .india_states import hit

def audience(db: Session, seg: dict, now: int) -> list[str]:
    countries = {c.upper() for c in seg.get("countries") or []}; states = {s.upper() for s in seg.get("states") or []}
    dists = {d.strip().lower() for d in seg.get("districts") or []}; pins = {str(x).strip() for x in seg.get("pins") or []}
    recent = set(db.scalars(select(M.Notice.user_id).where(M.Notice.kind == "campaign", M.Notice.at >= now - DAY)).all())
    creators = set(db.scalars(select(M.Post.author_id).distinct()).all()) if seg.get("audience") == "creators" else None
    out = []
    for u in db.scalars(select(M.User).where(M.User.suspended == False, M.User.role.not_in(STAFF_ROLES))):  # noqa: E712
        p = u.profile or {}
        if p.get("teen") and not seg.get("includeTeens"): continue
        if countries and (p.get("country") or "").upper() not in countries: continue
        if states and not hit(u.state, states): continue
        if dists and not ({str(p.get("district") or "").lower(), f"{(u.state or '').lower()}:{str(p.get('district') or '').lower()}"} & dists): continue
        if pins and str(p.get("pin") or "") not in pins: continue
        if creators is not None and u.id not in creators: continue
        if u.id in recent: continue
        out.append(u.id)
    from .consents import marketing_ok
    ok = marketing_ok(db, set(out))
    from .user_app import setting as _st
    return [x for x in out if x in ok][:int(_st(db, "limits.campaignMaxAudience") or MAX_AUDIENCE)]   # R96: admin value  # marketing consent (DPDP): nobody who hasn't agreed

def send(db: Session, c: Campaign) -> int:
    now = M.now_ms(); ids = audience(db, c.segment or {}, now)
    c.status = "sending"; db.flush()
    from . import push
    for uid in ids:
        n = M.Notice(user_id=uid, kind="campaign", title=c.title, body=c.body, route=c.route, params={"campaign": c.id}); db.add(n)
        if c.push: push.queue(uid, "campaign", c.title, c.body, {"route": c.route, "campaign": c.id})
    c.status, c.sent_at, c.targeted = "sent", now, len(ids)
    audit(db, f"campaign:{c.approved_by}", "campaign.sent", f"{c.id} targeted {len(ids)}")
    return len(ids)

def send_due(db: Session) -> int:
    from .reach_stop import stopped
    if stopped(db): return 0  # Reach emergency stop holds scheduled sends
    n = 0
    for c in db.scalars(select(Campaign).where(Campaign.status == "scheduled", (Campaign.send_at == None) | (Campaign.send_at <= M.now_ms())).with_for_update(skip_locked=True)).all():  # noqa: E711
        send(db, c); n += 1
    db.commit(); return n

def cj(db: Session, c: Campaign, a: M.User | None = None) -> dict:
    opened = db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.kind == "campaign", M.Notice.read == True, M.Notice.params["campaign"].as_string() == c.id)) if c.status == "sent" else 0  # noqa: E712
    return {"id": c.id, "title": c.title, "body": c.body, "route": c.route, "segment": c.segment, "push": c.push, "status": c.status, "sendAt": c.send_at,
            "createdBy": c.created_handle, "approvedBy": c.approved_by, "sentAt": c.sent_at, "targeted": c.targeted, "opened": opened or 0, "note": c.note, "at": c.at,
            **({"mine": c.created_by == a.id} if a else {})}

def _get(db, cid) -> Campaign:
    c = db.get(Campaign, cid, with_for_update=True)
    if not c: raise HTTPException(404, "Campaign not found")
    return c

@router.get("/admin/campaigns")
def list_c(status: str | None = None, limit: int = Query(100, ge=1, le=500), a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    q = select(Campaign).order_by(Campaign.at.desc()).limit(limit)
    if status: q = q.where(Campaign.status == status)
    return [cj(db, c, a) for c in db.scalars(q)]

@router.post("/admin/campaigns/preview")
def preview(b: Segment, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    return {"audience": len(audience(db, b.model_dump(), M.now_ms()))}

@router.post("/admin/campaigns")
def create(b: CampaignIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    c = Campaign(title=b.title.strip(), body=b.body.strip(), route=b.route, segment=b.segment.model_dump(), push=b.push, send_at=b.sendAt,
                 created_by=a.id, created_handle=a.handle)
    db.add(c); db.flush(); audit(db, a.handle, "campaign.create", f"{c.id} {c.title} push={c.push} seg={c.segment}"); db.commit(); return cj(db, c, a)

@router.post("/admin/campaigns/{cid}/approve")
def approve(cid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    c = _get(db, cid)
    if c.status != "draft": raise HTTPException(409, f"Campaign is {c.status}")
    if c.created_by == a.id: raise HTTPException(403, "Another marketing staff member must approve your campaign")
    c.status, c.approved_by = "scheduled", a.handle
    audit(db, a.handle, "campaign.approve", f"{c.id} by {c.created_handle}")
    from .reach_stop import stopped
    if (not c.send_at or c.send_at <= M.now_ms()) and not stopped(db): send(db, c)  # held during a Reach stop; sends on resume
    db.commit(); return cj(db, c, a)

@router.post("/admin/campaigns/{cid}/cancel")
def cancel(cid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    c = _get(db, cid)
    if c.status not in ("draft", "scheduled"): raise HTTPException(409, f"Campaign is {c.status}")
    c.status = "cancelled"; audit(db, a.handle, "campaign.cancel", c.id); db.commit(); return cj(db, c, a)


@router.get("/admin/campaigns/{cid}/delivery")
def delivery(cid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """EM-16-045/047/048/060/063: what really happened per channel — never 'delivered to every device'.
    In-app: notices created / opened. Push: eligible people (with a device), provider-accepted, confirmed delivered
    (provider receipt), failed (with reasons) and skipped (with reasons: no device, push off, quiet hours, …)."""
    c = db.get(Campaign, cid)
    if not c: raise HTTPException(404, "Campaign not found")
    notices = select(M.Notice.user_id).where(M.Notice.kind == "campaign", M.Notice.params["campaign"].as_string() == c.id)
    in_app = db.scalar(select(func.count()).select_from(notices.subquery())) or 0
    opened = db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.kind == "campaign", M.Notice.params["campaign"].as_string() == c.id, M.Notice.read == True)) or 0  # noqa: E712
    out = {"campaignId": c.id, "status": c.status, "targeted": c.targeted, "inApp": {"created": in_app, "opened": opened}, "push": None}
    if c.push:
        k = f"c:{c.id}"[:20]
        eligible = db.scalar(select(func.count(func.distinct(M.PushToken.user_id))).where(M.PushToken.user_id.in_(notices))) or 0
        devices = db.scalar(select(func.count()).select_from(M.PushToken).where(M.PushToken.user_id.in_(notices))) or 0
        rows = db.execute(select(M.PushSend.status, M.PushSend.error, func.count()).where(M.PushSend.kind == k).group_by(M.PushSend.status, M.PushSend.error)).all()
        by = lambda st: sum(n for s, _, n in rows if s == st)  # noqa: E731
        reasons = lambda st: {(e or "unknown"): n for s, e, n in rows if s == st}  # noqa: E731
        out["push"] = {"peopleWithDevice": eligible, "devices": devices, "accepted": by("sent") + by("delivered"), "confirmedDelivered": by("delivered"),
                       "failed": by("failed"), "failureReasons": reasons("failed"), "skipped": by("skipped"), "skipReasons": reasons("skipped"),
                       "note": "Accepted = the push service took it; confirmed = its receipt said delivered. Neither proves the person saw it; uninstalled apps show up as DeviceNotRegistered failures."}
    return out
