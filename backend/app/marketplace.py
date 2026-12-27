"""HGV2-29 (vlq #180) · Creator and promoter marketplace (owner decision 17): briefs, applications, deliverables,
payment on verified completion, disclosure label. Glow only — Hush stays ad-free.

Flow
  business posts a brief (needs a verified Adworks business) → creators apply with a pitch → business accepts up to
  `slots` → the creator publishes the deliverable as a normal public post that carries the disclosure (#ad or
  #paidpartnership, ASCI-style) and submits its id → the business checks it and marks it verified (or asks for a fix)
  → the business pays that creator's fee through a normal payment order (kind "brief", creator = the creator). Only the
  verified provider webhook marks it paid; the ledger then books the creator's share and our commission like any sale.
  Nothing is "paid" from the client, and no money is held for anyone before the work is verified.

  POST /briefs                       business: create (draft) · POST /briefs/{id}/open|close|cancel
  GET  /briefs                       creators: open briefs · GET /briefs/mine (business) · GET /briefs/{id}
  POST /briefs/{id}/apply {pitch}    creator (not teens, not the business owner) · POST /applications/{id}/withdraw
  POST /applications/{id}/accept|reject {note}     business
  POST /applications/{id}/deliver {postId}         creator: own public post with the disclosure tag
  POST /applications/{id}/verify|request_fix {note}  business
  POST /applications/{id}/pay {provider}           business → payment link; status "paid" only after the webhook
  GET  /me/applications              creator's applications
  GET  /admin/briefs, POST /admin/briefs/{id}/remove {reason}   moderation perm, audited"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, String, Integer, BigInteger, Text, UniqueConstraint, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from . import models_ads as A
from .security import audit, current_user
from .perms import perm

router = APIRouter()
from .config_resolver import BASE
BASE["features"].setdefault("partnerships", False)    # new offers and new applications; what was agreed goes on to its end with the switch off
BASE["features"].setdefault("briefProgress", False)    # UX gap 25: the business sees a ready check before a brief goes live, who hasn't answered, delivery progress, a removed brief's reason
from .feature_registry import META as _META
_META["briefProgress"] = ("glow", "vibeloop8", "normal", ["partnerships"])
def _on(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "partnerships"): raise HTTPException(404, "Not available")
ON = [Depends(_on)]
DISCLOSURE = ("ad", "paidpartnership")
DELIVERABLES = ("post", "photo", "reel", "carousel")
MAX_OPEN = 20


class Brief(Base):
    __tablename__ = "marketplace_briefs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("brf"))
    owner_id: Mapped[str] = mapped_column(String(40), index=True); advertiser_id: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(120)); body: Mapped[str] = mapped_column(Text, default="")
    deliverable: Mapped[str] = mapped_column(String(10), default="post"); fee: Mapped[int] = mapped_column(Integer)  # paise per creator
    slots: Mapped[int] = mapped_column(Integer, default=1); deadline: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(10), default="draft", index=True)  # draft|review|open|closed|cancelled|removed (review: brand_campaigns.py)
    langs: Mapped[list] = mapped_column(JSON, default=list, server_default="[]"); places: Mapped[list] = mapped_column(JSON, default=list, server_default="[]"); budget: Mapped[str] = mapped_column(String(12), default="", server_default="")
    note: Mapped[str] = mapped_column(String(300), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class Application(Base):
    __tablename__ = "marketplace_applications"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("bap"))
    brief_id: Mapped[str] = mapped_column(String(40), index=True); creator_id: Mapped[str] = mapped_column(String(40), index=True)
    pitch: Mapped[str] = mapped_column(String(1000), default="")
    status: Mapped[str] = mapped_column(String(10), default="applied", index=True)  # invited|applied|accepted|rejected|withdrawn|delivered|fix|verified|paid
    post_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); order_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str] = mapped_column(String(300), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    updated_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    invited: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false"); agreement: Mapped[dict | None] = mapped_column(JSON, nullable=True)      # brand_campaigns.freeze writes it once
    __table_args__ = (UniqueConstraint("brief_id", "creator_id", name="uq_marketplace_applications_once"),)


def bj(b: Brief, db: Session, viewer: M.User | None = None) -> dict:
    taken = db.scalar(select(func.count()).select_from(Application).where(Application.brief_id == b.id, Application.status.in_(("accepted", "delivered", "fix", "verified", "paid")))) or 0
    adv = db.get(A.Advertiser, b.advertiser_id)
    d = {"id": b.id, "title": b.title, "body": b.body, "deliverable": b.deliverable, "fee": b.fee, "slots": b.slots, "taken": taken, "deadline": b.deadline,
         "status": b.status, "business": adv.business_name if adv else None, "disclosure": "#ad or #paidpartnership on the post", "at": b.at}
    if viewer and viewer.id == b.owner_id:
        d["mine"] = True
        if _progress_on(db, viewer): d.update(owner_view(db, b, viewer))
    from . import brand_campaigns as X
    return {**d, **X.brief_more(db, b, viewer)} if viewer and X.on(db, viewer) else d

def _progress_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "briefProgress") is True

def ready_checks(db: Session, b: Brief, u: M.User) -> list[dict]:
    """What has to be right before a draft brief goes live, each {key, ok}: the last day is still ahead, the business is verified, its Glow Business
    settings allow creator partnerships, and it has room for one more open brief. Opening asks the same while the switch is on."""
    from .glow_business import allows
    from . import brand_campaigns as X
    adv = db.get(A.Advertiser, b.advertiser_id); most = X.settings(db)["maxOpen"] if X.on(db, u) else MAX_OPEN
    n = db.scalar(select(func.count()).select_from(Brief).where(Brief.owner_id == b.owner_id, Brief.status == "open")) or 0
    return [{"key": "deadline", "ok": b.deadline > M.now_ms()}, {"key": "verified", "ok": bool(adv and adv.status == "verified")},
            {"key": "allowed", "ok": bool(adv and allows(db, adv.id, "creatorPartnerships"))}, {"key": "room", "ok": n < most, "most": most}]

def owner_view(db: Session, b: Brief, u: M.User) -> dict:
    """For the business that wrote the brief: how many applications are in each state (all of them, also past the first cards), the ready check
    of a draft, and the reason staff gave when they removed it."""
    by = dict(db.execute(select(Application.status, func.count()).where(Application.brief_id == b.id).group_by(Application.status)).all())
    out: dict = {"progress": {k: int(by.get(k, 0)) for k in ("invited", "applied", "accepted", "delivered", "fix", "verified", "paid", "rejected", "withdrawn")}}
    if b.status == "draft": out["ready"] = ready_checks(db, b, u)
    if b.status == "removed" and b.note: out["why"] = b.note
    return out

def aj(x: Application, db: Session, viewer: M.User | None = None) -> dict:
    from . import brand_campaigns as X
    c = db.get(M.User, x.creator_id)
    return {"id": x.id, "briefId": x.brief_id, "creator": {"id": x.creator_id, "handle": c.handle if c else None, "name": c.name if c else None}, "pitch": x.pitch, "status": x.status,
            "postId": x.post_id, "orderId": x.order_id, "note": x.note, "at": x.at, "updatedAt": x.updated_at, **(X.app_more(db, x, viewer) if viewer and X.on(db, viewer) else {})}

def _brief(db: Session, bid: str, removed: bool = False) -> Brief:
    b = db.get(Brief, bid, with_for_update=True, populate_existing=True)
    if not b or (b.status == "removed" and not removed): raise HTTPException(404, "Brief not found")
    return b

def _mine(db: Session, u: M.User, bid: str) -> Brief:
    b = _brief(db, bid)
    if b.owner_id != u.id: raise HTTPException(404, "Brief not found")
    return b

def _app(db: Session, aid: str) -> tuple[Application, Brief]:
    """The brief's lock first, like everything that closes a brief. Work that was delivered goes on to its end when staff removed the brief."""
    x = db.get(Application, aid)
    if not x: raise HTTPException(404, "Application not found")
    b = _brief(db, x.brief_id, removed=True)
    return db.get(Application, aid, with_for_update=True, populate_existing=True), b

def _away(db: Session, u: M.User, other: str) -> bool:
    from .leaving import gone_for
    from .v2common import blocked_between
    return u.id != other and (gone_for(u, db.get(M.User, other)) or blocked_between(db, u.id, other))

def _set(x: Application, status: str, note: str = ""): x.status, x.note, x.updated_at = status, note.strip()[:300], M.now_ms()

def _notice(db: Session, uid: str, title: str, body: str = ""):
    db.add(M.Notice(user_id=uid, kind="business", title=title, body=body[:300]))      # no route: the app has no screen for these yet


class BriefIn(BaseModel):
    title: str = Field(min_length=5, max_length=120); body: str = Field(min_length=20, max_length=4000)
    deliverable: Literal[DELIVERABLES] = "post"  # type: ignore[valid-type]
    fee: int = Field(ge=0, le=1_000_000_000); slots: int = Field(default=1, ge=1, le=100); deadline: int
    langs: list[str] = Field(default_factory=list, max_length=10); places: list[str] = Field(default_factory=list, max_length=5); budget: str = Field("", max_length=12)      # used only with brandCampaigns

@router.post("/briefs", dependencies=ON)
def create(b: BriefIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    from . import money_limits as ML
    lo, hi = ML.get(db, "briefFeeMin"), ML.get(db, "briefFeeMax")
    if not lo <= b.fee <= hi: raise HTTPException(400, f"A brief's fee must be ₹{lo // 100:,} to ₹{hi // 100:,}")
    a = my_adv(db, u)
    # /briefs isn't under /business, so no role is asked here (biz_access). A brief commits the business to pay creators: owner only, like /boosts.
    if a.owner_id != u.id: raise HTTPException(403, "Only the owner of the business can post a brief")
    if a.status != "verified": raise HTTPException(403, "Verify your business first")
    from .glow_business import allows
    if not allows(db, a.id, "creatorPartnerships"): raise HTTPException(409, "Creator partnerships are turned off in your Glow Business settings")
    if b.deadline <= M.now_ms(): raise HTTPException(400, "The deadline must be in the future")
    x = Brief(owner_id=u.id, advertiser_id=a.id, title=b.title.strip(), body=b.body.strip(), deliverable=b.deliverable, fee=b.fee, slots=b.slots, deadline=b.deadline)
    from . import brand_campaigns as X
    if X.on(db, u):
        from .routes_meetings import check_words
        places = list(dict.fromkeys(" ".join(p.lower().split()) for p in b.places if p.strip()))
        if set(b.langs) - set(X.LANG_NAMES) or (b.budget and b.budget not in X.words(db)) or any(not 2 <= len(p) <= 40 or '"' in p or "\\" in p for p in places): raise HTTPException(400, "Unknown language, budget or place")
        check_words(x.title, x.body, *places); x.langs, x.places, x.budget = list(dict.fromkeys(b.langs)), places, b.budget
    db.add(x); db.flush(); audit(db, u.handle, "brief.create", f"{x.id} {b.fee}x{b.slots}"); db.commit(); return bj(x, db, u)

@router.get("/briefs", dependencies=ON)
def open_briefs(limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import Away, pre
    now, away = M.now_ms(), Away(db, u.id)
    return [bj(b, db, u) for b in pre(away, db.scalars(select(Brief).where(Brief.status == "open", Brief.deadline > now).order_by(Brief.at.desc()).limit(limit)), "owner_id") if b.owner_id not in away]

@router.get("/briefs/mine")
def my_briefs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import brand_campaigns as X
    out = []; few = X.on(db, u)      # the others: GET /briefs/{id}/people
    for b in db.scalars(select(Brief).where(Brief.owner_id == u.id).order_by(Brief.at.desc()).limit(200)):
        out.append({**bj(b, db, u), "applications": [aj(x, db, u) for x in db.scalars(select(Application).where(Application.brief_id == b.id).order_by(Application.at, Application.id).limit(X.CARDS if few else None))]})
    return out

@router.get("/briefs/{bid}")
def one(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b = _brief(db, bid)
    if (b.status != "open" or _away(db, u, b.owner_id)) and b.owner_id != u.id and not db.scalar(select(Application.id).where(Application.brief_id == bid, Application.creator_id == u.id)): raise HTTPException(404, "Brief not found")
    mine = db.scalar(select(Application).where(Application.brief_id == bid, Application.creator_id == u.id))
    return {**bj(b, db, u), "myApplication": aj(mine, db, u) if mine else None}

class ApplyIn(BaseModel): pitch: str = Field(min_length=20, max_length=1000)

@router.post("/briefs/{bid}/apply", dependencies=ON)
def apply(bid: str, b: ApplyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    br = _brief(db, bid)
    if br.status != "open" or br.deadline <= M.now_ms(): raise HTTPException(409, "This brief isn't taking applications")
    if br.owner_id == u.id: raise HTTPException(400, "That's your own brief")
    if _away(db, u, br.owner_id): raise HTTPException(404, "Brief not found")
    if u.suspended: raise HTTPException(403, "Paid partnerships aren't available on this account")
    from .adult import need_adult; need_adult(u, "Paid partnerships are for adults (18+)")
    if db.scalar(select(Application.id).where(Application.brief_id == bid, Application.creator_id == u.id)): raise HTTPException(409, "You already applied")
    x = Application(brief_id=bid, creator_id=u.id, pitch=b.pitch.strip()); db.add(x); db.flush()
    _notice(db, br.owner_id, f"New application: {br.title}", f"@{u.handle.lstrip('@')}")
    audit(db, u.handle, "brief.apply", f"{bid} {x.id}"); db.commit(); return aj(x, db, u)

@router.get("/me/applications")
def my_apps(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    out = []
    for x in db.scalars(select(Application).where(Application.creator_id == u.id).order_by(Application.updated_at.desc()).limit(200)):
        b = db.get(Brief, x.brief_id); out.append({**aj(x, db, u), "brief": bj(b, db, u) if b else None})
    return out

class NoteIn(BaseModel): note: str = Field(default="", max_length=300)

@router.post("/applications/{aid}/withdraw")
def withdraw(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    x, b = _app(db, aid)
    if x.creator_id != u.id: raise HTTPException(404, "Application not found")
    if x.status not in ("applied", "accepted"): raise HTTPException(409, f"Can't withdraw once {x.status}")
    was = x.status; _set(x, "withdrawn")
    if not _away(db, u, b.owner_id): _notice(db, b.owner_id, f"{'Pulled out' if was == 'accepted' else 'Application withdrawn'}: {b.title}", f"@{u.handle.lstrip('@')}" + (" · the place is free again" if was == "accepted" else ""))
    db.commit(); return aj(x, db, u)

def _check_post(db: Session, pid: str | None, creator_id: str):
    p = db.get(M.Post, pid or "")
    if not p or p.author_id != creator_id or p.hidden or p.publish_at is not None or p.audience != "public": raise HTTPException(400, "Deliver one of your own live public posts")
    tags = {str(t).lower().lstrip("#") for t in (p.tags or [])}
    words = {w.lower().lstrip("#").rstrip(".,!") for w in (p.text or "").split() if w.startswith("#")}
    if not (tags | words) & set(DISCLOSURE): raise HTTPException(400, "Add #ad or #paidpartnership to the post so people know it's paid")

class DeliverIn(BaseModel): postId: str = Field(max_length=40)

@router.post("/applications/{aid}/deliver")
def deliver(aid: str, b: DeliverIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    x, br = _app(db, aid)
    if x.creator_id != u.id: raise HTTPException(404, "Application not found")
    if x.status not in ("accepted", "fix"): raise HTTPException(409, f"Can't deliver a {x.status} application")
    _check_post(db, b.postId, u.id)
    x.post_id = b.postId; _set(x, "delivered"); _notice(db, br.owner_id, f"Work delivered: {br.title}", f"@{u.handle.lstrip('@')}")
    audit(db, u.handle, "brief.deliver", f"{x.id} {b.postId}"); db.commit(); return aj(x, db, u)

class PayIn(BaseModel): provider: Literal["razorpay", "cashfree"] = "razorpay"

@router.post("/applications/{aid}/pay")
def pay(aid: str, b: PayIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    x, br = _app(db, aid)
    if br.owner_id != u.id: raise HTTPException(404, "Application not found")
    if x.status != "verified": raise HTTPException(409, "Verify the work before paying")
    if x.order_id and (o := db.get(M.Order, x.order_id)) and o.status in ("creating", "unknown", "created", "paid"): raise HTTPException(409, "A payment is already open for this work")
    from .brand_campaigns import price      # the agreed amount, else the fee of the brief
    from .routes_money import create_order
    def link(o): x.order_id = o.id   # in the order's own transaction: a lost answer or a second tap can't open a second payment
    return create_order(db, u, kind="brief", ref_id=x.id, creator_id=x.creator_id, amount=price(x, br), currency="INR", provider=b.provider, description=f"Paid partnership: {br.title}"[:120], on_created=link)

@router.post("/applications/{aid}/{action}")
def decide(aid: str, action: Literal["accept", "reject", "verify", "request_fix"], b: NoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    x, br = _app(db, aid)
    if br.owner_id != u.id: raise HTTPException(404, "Application not found")
    if action == "accept":
        if x.status != "applied": raise HTTPException(409, f"Can't accept a {x.status} application")
        taken = db.scalar(select(func.count()).select_from(Application).where(Application.brief_id == br.id, Application.status.in_(("accepted", "delivered", "fix", "verified", "paid")))) or 0
        if taken >= br.slots: raise HTTPException(409, "All slots are filled")
        from .brand_campaigns import accepted_as_is; accepted_as_is(db, u, x, br)
        _set(x, "accepted", b.note); _notice(db, x.creator_id, f"You're in: {br.title}", "Publish the post with #ad or #paidpartnership, then submit it.")
    elif action == "reject":
        if x.status not in ("invited", "applied", "accepted"): raise HTTPException(409, f"Can't reject a {x.status} application")
        _set(x, "rejected", b.note); _notice(db, x.creator_id, f"Not selected: {br.title}", b.note)
    elif action == "verify":
        if x.status != "delivered": raise HTTPException(409, "Nothing delivered to verify")
        _check_post(db, x.post_id, x.creator_id)  # still live, public and disclosed at the moment of verification
        _set(x, "verified", b.note); _notice(db, x.creator_id, f"Work verified: {br.title}", "The business pays you next." if _pay_open(db, x.creator_id) else "Payments aren't open yet. Nothing has been paid so far.")
    else:
        if x.status != "delivered": raise HTTPException(409, "Nothing delivered")
        if len(b.note.strip()) < 5: raise HTTPException(400, "Say what needs fixing")
        _set(x, "fix", b.note); _notice(db, x.creator_id, f"Changes requested: {br.title}", b.note)
    audit(db, u.handle, f"brief.{action}", f"{x.id} {b.note}"[:300]); db.commit(); return aj(x, db, u)

def _pay_open(db: Session, uid: str) -> bool:
    from .routes_money import feature_on
    return feature_on(db, db.get(M.User, uid), "money")

def on_paid(db: Session, o: M.Order):
    """routes_money.mark_paid (verified webhook only): the application becomes paid; the ledger already booked the split."""
    x = db.get(Application, o.ref_id)
    if x and x.status == "verified":
        _set(x, "paid"); _notice(db, x.creator_id, "Payment received for your partnership", f"₹{o.amount / 100:g} (before our commission)")

def on_money_back(db: Session, o: M.Order):
    """The whole payment went back (refund or lost dispute): the work is checked but not paid, so the business can pay again and the creator isn't shown as paid."""
    x = db.get(Application, o.ref_id, with_for_update=True)
    if x and x.status == "paid" and x.order_id == o.id:
        _set(x, "verified"); _notice(db, x.creator_id, "The payment for your partnership was given back", "Your work stays marked as checked. It isn't paid now.")


# generic brief actions last, so /briefs/{id}/apply isn't swallowed by /briefs/{id}/{action}
@router.post("/briefs/{bid}/{action}")
def brief_action(bid: str, action: Literal["open", "close", "cancel"], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b = _mine(db, u, bid)
    if action == "open":
        from . import brand_campaigns as X
        _on(u, db)
        if b.status != "draft": raise HTTPException(409, f"Can't open a {b.status} brief")
        if (db.scalar(select(func.count()).select_from(Brief).where(Brief.owner_id == u.id, Brief.status == "open")) or 0) >= (most := X.settings(db)["maxOpen"] if X.on(db, u) else MAX_OPEN): raise HTTPException(409, f"At most {most} open briefs")
        if _progress_on(db, u) and (bad := next((c["key"] for c in ready_checks(db, b, u) if not c["ok"]), None)):
            raise HTTPException(409, {"deadline": "The last day has passed. Make a new offer with a later day", "verified": "Verify your business first",
                                      "allowed": "Creator partnerships are turned off in your Glow Business settings", "room": "You have as many open offers as allowed. Close one first"}[bad])
        b.status = "review" if X.on(db, u) and X.settings(db)["review"] else "open"
    elif action == "close":
        if b.status != "open": raise HTTPException(409, "Only open briefs close")
        b.status = "closed"
    else:
        if db.scalar(select(Application.id).where(Application.brief_id == b.id, Application.status.in_(("delivered", "fix", "verified"))).limit(1)):
            raise HTTPException(409, "Someone has delivered work — verify and pay it (or ask for a fix) before cancelling")
        b.status = "cancelled"
        for x in db.scalars(select(Application).where(Application.brief_id == b.id, Application.status.in_(("invited", "applied", "accepted")))):
            _set(x, "rejected", "Brief cancelled"); _notice(db, x.creator_id, f"Brief cancelled: {b.title}")
    audit(db, u.handle, f"brief.{action}", b.id); db.commit(); return bj(b, db, u)

# ---------------- admin ----------------
MOD = perm("campaigns")      # its own right (27 Dec): the Brand Manager has it; moderators keep it (perms.expand_actions)

@router.get("/admin/briefs")
def admin_list(status: str | None = None, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    q = select(Brief).order_by(Brief.at.desc()).limit(300)
    if status: q = q.where(Brief.status == status)
    return [bj(b, db) for b in db.scalars(q)]

class RemoveIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

def take_down(db: Session, br: Brief, reason: str):
    """Staff remove a brief, here or after a report. Who applied and who wrote it are told. Caller commits."""
    db.flush(); db.refresh(br, with_for_update=True)      # the brief first, like every step of its applications
    if br.status == "removed": return
    br.status, br.note = "removed", reason
    for x in db.scalars(select(Application).where(Application.brief_id == br.id, Application.status.in_(("invited", "applied", "accepted")))):
        _set(x, "rejected", "Brief removed by LoopVib"); _notice(db, x.creator_id, f"Brief removed: {br.title}")
    _notice(db, br.owner_id, f"Brief removed: {br.title}", reason)

@router.post("/admin/briefs/{bid}/remove")
def admin_remove(bid: str, b: RemoveIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    br = db.get(Brief, bid)
    if not br: raise HTTPException(404, "Brief not found")
    take_down(db, br, b.reason.strip())
    audit(db, a.handle, "brief.remove", f"{bid} {b.reason}"); db.commit(); return bj(br, db)
