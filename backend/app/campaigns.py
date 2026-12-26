"""ADMIN-7 notification campaigns (marketing perm; four-eyes; audited).
draft → (another marketing staff member approves) → scheduled → sent by the background loop at send_at (or at once).
Segment: {countries?: [ISO2], states?: [code], includeTeens: bool (default false), audience?: "all"|"creators"}.
Staff and suspended accounts are never targeted. Delivery = in-app notice (kind "campaign", params.campaign=id) and,
if push is on, a push through push.queue (which honours each user's push prefs and quiet hours).
Consent: only accounts that currently agree to marketing (ENT-11 consent record, current version) are targeted.
Throttle: one campaign per user per 24h (users who got one in the last day are skipped). Max audience: admin setting.
Sending goes in batches (send): scheduled → sending → sent; it can be cancelled halfway, and who has it by then keeps it.
Stats: targeted, opened (notices read)."""
import logging, re, time
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, bindparam, delete, select, func, literal_column, text
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, SessionLocal, get_db
from .kvutil import kv_lock
from . import models as M
from .security import audit
from .perms import perm, STAFF_ROLES

router = APIRouter()
MKT = perm("marketing")
DAY = 86_400_000
MAX_AUDIENCE = 200_000
TRIES = 10               # for a batch that fails
PAGE = 2000              # accounts looked at in one batch
PLACE = "campaignPlace"  # kv: how far a campaign being sent has come
log = logging.getLogger("vibeloop.campaigns")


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
    audience: str = Field(default="all", pattern=r"^(all|creators|buyers|stores|drivers)$")

class CampaignIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); body: str = Field(min_length=3, max_length=500)
    route: str | None = Field(default=None, pattern=r"^[A-Za-z]{2,40}$")
    segment: Segment = Field(default_factory=Segment); push: bool = False
    sendAt: int | None = Field(default=None, ge=0)


from .india_states import hit

def some(db: Session, seg: dict, now: int, after: str = "") -> tuple[list[str], str | None]:
    """Looks at the next PAGE accounts by id: who of them gets it, and where to go on (None: that was the last)."""
    countries = {c.upper() for c in seg.get("countries") or []}; states = {s.upper() for s in seg.get("states") or []}
    dists = {d.strip().lower() for d in seg.get("districts") or []}; pins = {str(x).strip() for x in seg.get("pins") or []}
    rows = db.execute(select(M.User.id, M.User.state, M.User.profile).where(M.User.id > after, M.User.suspended == False, M.User.role.not_in(STAFF_ROLES)).order_by(M.User.id).limit(PAGE)).all()  # noqa: E712
    out = []
    for uid, state, p in rows:
        p = p or {}
        if p.get("teen") and not seg.get("includeTeens"): continue
        if countries and (p.get("country") or "").upper() not in countries: continue
        if states and not hit(state, states): continue
        if dists and not ({str(p.get("district") or "").lower(), f"{(state or '').lower()}:{str(p.get('district') or '').lower()}"} & dists): continue
        if pins and str(p.get("pin") or "") not in pins: continue
        out.append(uid)
    if out and seg.get("audience") == "creators":
        made = set(db.scalars(select(M.Post.author_id).where(M.Post.author_id.in_(out)).distinct())); out = [x for x in out if x in made]
    if out and seg.get("audience") in ("buyers", "stores", "drivers"):
        from .make_send import people_ids; who = people_ids(db, seg["audience"], out); out = [x for x in out if x in who]
    if out:
        from .consents import marketing_ok
        had = set(db.scalars(select(M.Notice.user_id).where(M.Notice.user_id.in_(out), M.Notice.kind == "campaign", M.Notice.at >= now - DAY)))
        ok = marketing_ok(db, set(out)) - had; out = [x for x in out if x in ok]      # marketing consent (DPDP): nobody who hasn't agreed
    return out, rows[-1][0] if len(rows) == PAGE else None

def most(db: Session) -> int:
    from .user_app import setting as _st
    return int(_st(db, "limits.campaignMaxAudience") or MAX_AUDIENCE)   # R96: admin value

def audience(db: Session, seg: dict, now: int, seconds: float | None = None) -> list[str]:
    """Everybody a campaign would reach. With `seconds`: as far as it gets in that time (the list is then cut off, see preview)."""
    out, after, cap, end = [], "", most(db), time.monotonic() + (seconds or 1e9)
    while after is not None and len(out) < cap and time.monotonic() < end:
        ids, after = some(db, seg, now, after); out += ids
    return Audience(out[:cap], after is not None and len(out) < cap)

class Audience(list):
    def __init__(self, ids, more): super().__init__(ids); self.more = more

def send(db: Session, c: Campaign) -> int:
    """One batch, saved together with its place in the list: after a restart it goes on there and nobody gets it twice. The caller holds the campaign's row and commits."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('campaigns'))"))      # one batch at a time, whichever campaign: the next one sees who has just got one today
    now = M.now_ms(); place = kv_lock(db, PLACE, c.id, {"after": ""}); cap = most(db)
    ids, after = some(db, c.segment or {}, now, place.value["after"]); ids = ids[:max(0, cap - (c.targeted or 0))]
    for uid in ids: db.add(M.Notice(user_id=uid, kind="campaign", title=c.title, body=c.body, route=c.route, params={**((c.segment or {}).get("open") or {}), "campaign": c.id, "push": bool(c.push)}))      # the notice itself becomes the ONE push, after commit and only with params.push (push.queue_notice)
    c.targeted = (c.targeted or 0) + len(ids)
    if after is not None and c.targeted < cap: c.status = "sending"; place.value = {"after": after}
    else:
        c.status, c.sent_at = "sent", now; db.delete(place)
        audit(db, f"campaign:{c.approved_by}", "campaign.sent", f"{c.id} targeted {c.targeted}")
    return len(ids)

def _due(): return (Campaign.status == "sending") | ((Campaign.status == "scheduled") & ((Campaign.send_at == None) | (Campaign.send_at <= M.now_ms())))  # noqa: E711

def _failed(db: Session, cid: str) -> None:
    """Tried again, TRIES times; then it ends, with the reason where staff see it."""
    c = db.get(Campaign, cid, with_for_update=True, populate_existing=True); place = kv_lock(db, PLACE, cid, {"after": ""}); n = place.value.get("tries", 0) + 1
    if c.status not in ("scheduled", "sending"): db.rollback(); return      # cancelled meanwhile
    if n < TRIES: place.value = {**place.value, "tries": n}
    else: c.status, c.note = "cancelled", f"Stopped: sending failed {n} times. {c.targeted or 0} people had it by then."; db.delete(place); audit(db, "system", "campaign.failed", cid)
    db.commit()

def send_due(db: Session) -> int:
    """One batch of each campaign that is due. How many there were."""
    from .reach_stop import stopped
    n = 0
    for cid in db.scalars(select(Campaign.id).where(_due()).order_by(Campaign.at)).all():
        if stopped(db): break  # Reach emergency stop holds scheduled sends, also one that is halfway
        c = db.scalar(select(Campaign).where(Campaign.id == cid, _due()).with_for_update(skip_locked=True).execution_options(populate_existing=True))
        if not c: db.rollback(); continue
        try: send(db, c); db.commit(); n += 1
        except Exception: db.rollback(); log.exception("campaign %s: a batch failed", cid); _failed(db, cid)      # the others go on
    return n

def loop(stop, every_sec: int = 20):
    from . import push
    more = 0
    while not stop.wait(1 if more else every_sec):
        if push.POOL._work_queue.qsize() > 200: continue      # messages and calls use the same queue: they don't wait behind a campaign
        try:
            with SessionLocal() as db:
                from . import make_send
                make_send.send_due(db); make_send.empty_bin(db); more = send_due(db)
        except Exception: more = 0; log.exception("campaign send failed")

def _of(cid: str):
    """Written out, not as values: only then Postgres uses the index ix_notices_campaign."""
    return literal_column("notices.kind = 'campaign'"), literal_column("notices.params ->> 'campaign'") == bindparam("camp", cid, unique=True)

def cj(db: Session, c: Campaign, a: M.User | None = None) -> dict:
    opened = db.scalar(select(func.count()).select_from(M.Notice).where(*_of(c.id), M.Notice.read == True)) if c.status == "sent" else 0  # noqa: E712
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
    x = audience(db, b.model_dump(), M.now_ms(), seconds=5); return {"audience": len(x), "orMore": x.more}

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
    if c.status not in ("draft", "scheduled", "sending"): raise HTTPException(409, f"Campaign is {c.status}")
    c.status = "cancelled"; db.execute(delete(M.KV).where(M.KV.ns == PLACE, M.KV.key == c.id)); audit(db, a.handle, "campaign.cancel", c.id); db.commit(); return cj(db, c, a)


@router.get("/admin/campaigns/{cid}/delivery")
def delivery(cid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """EM-16: what really happened per channel, counts only. In-app: notices made and opened. Push, per device: accepted (the push service took it),
    confirmed (its receipt said delivered), failed and skipped, each with reasons. Nothing here says that a person saw it."""
    from .push import campaign_kind
    c = db.get(Campaign, cid)
    if not c: raise HTTPException(404, "Campaign not found")
    mine = _of(c.id)
    out = {"campaignId": c.id, "status": c.status, "targeted": c.targeted, "push": None,
           "inApp": {"created": db.scalar(select(func.count()).select_from(M.Notice).where(*mine)) or 0,
                     "opened": db.scalar(select(func.count()).select_from(M.Notice).where(*mine, M.Notice.read == True)) or 0}}  # noqa: E712
    if c.push:
        rows = db.execute(select(M.PushSend.status, M.PushSend.error, func.count()).where(M.PushSend.kind == campaign_kind(c.id)).group_by(M.PushSend.status, M.PushSend.error)).all()
        by = lambda *st: sum(n for s, _, n in rows if s in st)  # noqa: E731
        why = lambda st: {(e or "unknown"): n for s, e, n in rows if s == st}  # noqa: E731
        from .push_report import why as words
        plain: dict = {}
        for s, e, n in rows:
            if s not in ("sent", "delivered"): w = words(s, e or ""); plain[w] = plain.get(w, 0) + n
        people = select(M.Notice.user_id).where(*mine)
        out["push"] = {"peopleWithDevice": db.scalar(select(func.count(func.distinct(M.PushToken.user_id))).where(M.PushToken.user_id.in_(people))) or 0,
                       "devices": db.scalar(select(func.count()).select_from(M.PushToken).where(M.PushToken.user_id.in_(people))) or 0,
                       "accepted": by("sent", "delivered"), "confirmedDelivered": by("delivered"), "failed": by("failed"), "failureReasons": why("failed"),
                       "skipped": by("skipped"), "skipReasons": why("skipped"), "heldBack": by("capped", "sandboxed"), "reasons": [{"why": w, "count": n} for w, n in sorted(plain.items(), key=lambda i: -i[1])]}
    return out
