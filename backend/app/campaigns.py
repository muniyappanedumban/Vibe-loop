"""ADMIN-7 notification campaigns (marketing perm; four-eyes; audited).
draft → (another marketing staff member approves) → scheduled → sent by the background loop at send_at (or at once).
Segment: {countries?: [ISO2], states?: [code], includeTeens: bool (default false), audience?: "all"|"creators"}.
Staff and suspended accounts are never targeted. Delivery = in-app notice (kind "campaign", params.campaign=id) and,
if push is on, a push through push.queue (which honours each user's push prefs and quiet hours).
Throttle: one campaign per user per 24h (users who got one in the last day are skipped). Max audience 200k per send.
Stats: targeted, opened (notices read)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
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
    states: list[str] = Field(default_factory=list, max_length=60)
    includeTeens: bool = False
    audience: str = Field(default="all", pattern=r"^(all|creators)$")

class CampaignIn(BaseModel):
    title: str = Field(default="", max_length=120); body: str = Field(default="", max_length=500)   # may come from templateKey
    route: str | None = Field(default=None, pattern=r"^[A-Za-z]{2,40}$")
    segment: Segment = Field(default_factory=Segment); push: bool = False
    sendAt: int | None = Field(default=None, ge=0)
    translations: dict[str, dict[str, str]] = Field(default_factory=dict)   # §11: {lang: {title, body}} — en is title/body
    templateKey: str | None = Field(default=None, max_length=40)

# ---------- India-only §11 (vibeloop4): templates + per-language variants. kv "notify_templates" (key) and
# "campaign_i18n" (campaign id); each person gets their app language (profile.lang), else English. No machine translation.
LANGS = {"en", "hi", "ta", "te", "kn", "ml", "bn", "mr", "gu", "pa", "or", "as", "ur", "kok", "ne", "sa", "sd", "ks", "mni", "brx", "doi", "mai", "sat"}

def _clean_tr(tr: dict) -> dict:
    out = {}
    for lang, v in (tr or {}).items():
        lang = lang.lower()
        if lang not in LANGS: raise HTTPException(400, f"Unknown language: {lang}")
        t, b = (v.get("title") or "").strip(), (v.get("body") or "").strip()
        if not (3 <= len(t) <= 120 and 3 <= len(b) <= 500): raise HTTPException(400, f"{lang}: title 3–120 and body 3–500 characters")
        out[lang] = {"title": t, "body": b}
    return out

def variant(db: Session, c, uid: str, cache: dict) -> tuple[str, str]:
    tr = cache.setdefault(c.id, (db.get(M.KV, ("campaign_i18n", c.id)).value if db.get(M.KV, ("campaign_i18n", c.id)) else {}))
    if tr:
        u = db.get(M.User, uid); lang = ((u.profile or {}).get("lang") or "en").lower() if u else "en"
        if lang in tr: return tr[lang]["title"], tr[lang]["body"]
    return c.title, c.body


def audience(db: Session, seg: dict, now: int) -> list[str]:
    countries = {c.upper() for c in seg.get("countries") or []}; states = {s.upper() for s in seg.get("states") or []}
    recent = set(db.scalars(select(M.Notice.user_id).where(M.Notice.kind == "campaign", M.Notice.at >= now - DAY)).all())
    creators = set(db.scalars(select(M.Post.author_id).distinct()).all()) if seg.get("audience") == "creators" else None
    out = []
    for u in db.scalars(select(M.User).where(M.User.suspended == False, M.User.role.not_in(STAFF_ROLES))):  # noqa: E712
        p = u.profile or {}
        if p.get("teen") and not seg.get("includeTeens"): continue
        if countries and (p.get("country") or "").upper() not in countries: continue
        if states and (u.state or "").upper() not in states: continue
        if creators is not None and u.id not in creators: continue
        if u.id in recent: continue
        out.append(u.id)
        if len(out) >= MAX_AUDIENCE: break
    return out

def send(db: Session, c: Campaign) -> int:
    now = M.now_ms(); ids = audience(db, c.segment or {}, now)
    c.status = "sending"; db.flush()
    from . import push
    cache: dict = {}
    for uid in ids:
        title, body = variant(db, c, uid, cache)
        n = M.Notice(user_id=uid, kind="campaign", title=title, body=body, route=c.route, params={"campaign": c.id}); db.add(n)
        if c.push: push.queue(uid, "campaign", title, body, {"route": c.route, "campaign": c.id})
    c.status, c.sent_at, c.targeted = "sent", now, len(ids)
    audit(db, f"campaign:{c.approved_by}", "campaign.sent", f"{c.id} targeted {len(ids)}")
    return len(ids)

def send_due(db: Session) -> int:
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
    if b.templateKey:
        t = db.get(M.KV, ("notify_templates", b.templateKey))
        if not t: raise HTTPException(404, "No such template")
        b.title, b.body = b.title or t.value["title"], b.body or t.value["body"]
        b.translations = {**t.value.get("translations", {}), **b.translations}
    if len(b.title.strip()) < 3 or len(b.body.strip()) < 3: raise HTTPException(400, "Title and message need at least 3 characters (or pick a template)")
    tr = _clean_tr(b.translations)
    c = Campaign(title=b.title.strip(), body=b.body.strip(), route=b.route, segment=b.segment.model_dump(), push=b.push, send_at=b.sendAt,
                 created_by=a.id, created_handle=a.handle)
    db.add(c); db.flush()
    if tr: db.add(M.KV(ns="campaign_i18n", key=c.id, value=tr))
    audit(db, a.handle, "campaign.create", f"{c.id} {c.title} push={c.push} seg={c.segment} langs={','.join(tr) or 'en'}"); db.commit(); return cj(db, c, a)

@router.post("/admin/campaigns/{cid}/approve")
def approve(cid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    c = _get(db, cid)
    if c.status != "draft": raise HTTPException(409, f"Campaign is {c.status}")
    if c.created_by == a.id: raise HTTPException(403, "Another marketing staff member must approve your campaign")
    c.status, c.approved_by = "scheduled", a.handle
    audit(db, a.handle, "campaign.approve", f"{c.id} by {c.created_handle}")
    if not c.send_at or c.send_at <= M.now_ms(): send(db, c)
    db.commit(); return cj(db, c, a)

@router.post("/admin/campaigns/{cid}/cancel")
def cancel(cid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    c = _get(db, cid)
    if c.status not in ("draft", "scheduled"): raise HTTPException(409, f"Campaign is {c.status}")
    c.status = "cancelled"; audit(db, a.handle, "campaign.cancel", c.id); db.commit(); return cj(db, c, a)


class TemplateIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); body: str = Field(min_length=3, max_length=500)
    translations: dict[str, dict[str, str]] = Field(default_factory=dict)

@router.get("/admin/notify/templates")
def list_templates(a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    return {"items": [{"key": r.key, **r.value} for r in db.scalars(select(M.KV).where(M.KV.ns == "notify_templates"))]}

@router.put("/admin/notify/templates/{key}")
def put_template(key: str, b: TemplateIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    import re
    if not re.match(r"^[a-z0-9][a-z0-9_-]{1,39}$", key): raise HTTPException(400, "Template key: lowercase letters, digits, - and _")
    from .kvutil import kv_put
    kv_put(db, "notify_templates", key, {"title": b.title.strip(), "body": b.body.strip(), "translations": _clean_tr(b.translations), "by": a.handle, "at": M.now_ms()})
    audit(db, a.handle, "notify.template", key); db.commit(); return list_templates(a, db)
