"""Verification badges with several types (owner request 28 Nov, vlq #348). Admin-controlled, paid review optional.

Types (admin can relabel and switch each on/off; all OFF by default): creator, business, professional,
organisation, public_figure. Each has its own review SKU in the price book (badges.<type>_badge_review, PROPOSED,
no amount yet). The ₹49 company verification review (#292) is separate and unchanged.
  GET  /badges/types                         enabled types (label, needs payment?)
  POST /me/badges/{type}/apply {note, orderId?} 18+; one open request per type; needs a PAID order containing the
                                              type's SKU when that SKU is live (one payment = one review)
  POST /me/badges/{type}/withdraw            before review → refund_unreviewed (never after a decision)
  GET  /me/badges                            my requests + awarded badges
  Admin (perm "users"): GET /admin/badges/types, PUT /admin/badges/types/{type}, GET /admin/badges/requests,
  POST /admin/badges/requests/{type}/{uid} {decision: approve|reject|unable, reason}
  POST /admin/badges/{type}/{uid}/revoke {reason}   removes an awarded badge (audited, user notified, appealable via Speak Up)
Rules: payment never buys approval (approve/reject are staff decisions; "unable" refunds); verified tick only from
an approved request (users.badge stays the public 'verified' flag; the typed badge is in profile.badges)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm

router = APIRouter()
TYPES = {"creator": "Creator", "business": "Business", "professional": "Professional", "organisation": "Organisation", "public_figure": "Public figure"}
STAFF = perm("users")

def sku(t: str) -> str:
    from .price_book import code_of
    return code_of("badges", f"{TYPES[t]} badge review")

def _kv(db, ns, key, default):
    r = db.get(M.KV, (ns, key)); return dict(r.value) if r else default

def _request(db: Session, k: str) -> dict:
    """Read under its lock: withdrawing and deciding take turns, so a review is never both approved and refunded."""
    r = db.get(M.KV, ("badgeReq", k), with_for_update=True, populate_existing=True); return dict(r.value) if r else {}

def types(db: Session) -> dict:
    cfg = _kv(db, "badgeTypes", "all", {})
    return {t: {"label": (cfg.get(t) or {}).get("label") or lbl, "enabled": bool((cfg.get(t) or {}).get("enabled")), "sku": sku(t)} for t, lbl in TYPES.items()}

def _paid_needed(db: Session, t: str) -> bool:
    from .price_book import PriceItem, ensure
    ensure(db); i = db.get(PriceItem, sku(t)); return bool(i and i.active)

def _type(db, t: str, need_on=True) -> dict:
    ts = types(db)
    if t not in ts: raise HTTPException(404, "Unknown badge type")
    if need_on and not ts[t]["enabled"]: raise HTTPException(403, "This badge isn't open for requests")
    return ts[t]

@router.get("/badges/types")
def list_types(db: Session = Depends(get_db)):
    return [{"type": t, "label": v["label"], "paid": _paid_needed(db, t), "sku": v["sku"]} for t, v in types(db).items() if v["enabled"]]

class ApplyIn(BaseModel): note: str = Field(default="", max_length=500); orderId: str | None = Field(default=None, max_length=40)

@router.post("/me/badges/{t}/apply")
def apply(t: str, b: ApplyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "trust"): raise HTTPException(409, "Use Trust & Seals: badges are seals now (R135 §9)")   # one badge system; revoke and admin reads keep working
    _type(db, t)
    from .adult import need_adult; need_adult(u, "Badges are for adults (18+)")
    k = f"{u.id}:{t}"; cur = _kv(db, "badgeReq", k, {})
    if cur.get("status") == "pending": raise HTTPException(409, "You already have a request for this badge")
    if t in ((u.profile or {}).get("badges") or []): raise HTTPException(409, "You already have this badge")
    oid = None
    if _paid_needed(db, t):
        from .price_book import OrderLine
        if not b.orderId: raise HTTPException(402, {"message": "Pay for the review first", "sku": sku(t)})
        o = db.get(M.Order, b.orderId)
        if not o or o.user_id != u.id or o.status != "paid": raise HTTPException(402, "That payment isn't confirmed yet")
        if not db.scalar(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.code == sku(t), OrderLine.status == "paid")):
            raise HTTPException(400, "That order isn't for this badge review")
        used = db.scalar(select(M.KV).where(M.KV.ns == "badgeReq", M.KV.value["orderId"].as_string() == o.id))
        if used: raise HTTPException(409, "That payment was already used for a review")
        oid = o.id
    db.merge(M.KV(ns="badgeReq", key=k, value={"status": "pending", "note": b.note.strip(), "orderId": oid, "at": M.now_ms()}))
    audit(db, u.handle, "badge.apply", f"{t} order={oid}"); db.commit()
    return {"type": t, "status": "pending"}

def _close_unreviewed(db: Session, k: str, cur: dict, status: str, reason: str):
    cur.update(status=status, reason=reason, decidedAt=M.now_ms())
    db.merge(M.KV(ns="badgeReq", key=k, value=cur))
    if cur.get("orderId"):
        from .price_book import refund_unreviewed
        refund_unreviewed(db, cur["orderId"], f"badge {k.split(':')[1]}: {reason}")

@router.post("/me/badges/{t}/withdraw")
def withdraw(t: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _type(db, t, need_on=False); k = f"{u.id}:{t}"; cur = _request(db, k)
    if cur.get("status") != "pending": raise HTTPException(409, "Nothing to withdraw")
    _close_unreviewed(db, k, cur, "withdrawn", "withdrawn before review"); audit(db, u.handle, "badge.withdraw", t); db.commit()
    return {"type": t, "status": "withdrawn"}

@router.get("/me/badges")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == "badgeReq", M.KV.key.startswith(f"{u.id}:", autoescape=True))).all()
    return {"badges": (u.profile or {}).get("badges") or [], "verified": bool(u.badge),
            "requests": [{"type": r.key.split(":", 1)[1], "status": r.value.get("status"), "reason": r.value.get("reason")} for r in rows]}

# ---------------- admin ----------------
class TypeIn(BaseModel): enabled: bool | None = None; label: str | None = Field(default=None, min_length=2, max_length=40)

@router.get("/admin/badges/types")
def admin_types(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return types(db)

@router.put("/admin/badges/types/{t}")
def put_type(t: str, b: TypeIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _type(db, t, need_on=False); cfg = _kv(db, "badgeTypes", "all", {}); cur = dict(cfg.get(t) or {})
    cur.update({k: v for k, v in b.model_dump().items() if v is not None}); cfg[t] = cur
    db.merge(M.KV(ns="badgeTypes", key="all", value=cfg)); audit(db, a.handle, "badge.type", f"{t} {cur}"); db.commit()
    return types(db)[t]

@router.get("/admin/badges/requests")
def requests(status: str = "pending", limit: int = Query(500, ge=1, le=2000), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The oldest first (a queue), at most `limit`; the handles come in one query, not one per row (grade, 27 Dec)."""
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == "badgeReq")) if not status or r.value.get("status") == status]
    rows = sorted(rows, key=lambda r: r.value.get("at") or 0)[:limit]
    ids = {r.key.split(":", 1)[0] for r in rows}; handle = {u.id: u.handle for u in db.scalars(select(M.User).where(M.User.id.in_(ids or [""])))}
    return [{"user": uid, "handle": handle.get(uid), "type": t, **{k: r.value.get(k) for k in ("status", "note", "orderId", "at")}} for r in rows for uid, t in [r.key.split(":", 1)]]

class DecideIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject|unable)$"); reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/badges/requests/{t}/{uid}")
def decide(t: str, uid: str, b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _type(db, t, need_on=False); k = f"{uid}:{t}"; cur = _request(db, k)
    if cur.get("status") != "pending": raise HTTPException(409, "Not pending")
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    if u.id == a.id: raise HTTPException(409, "You can't review your own request")
    from .private_account import fresh; fresh(db, u, staff=True)   # the profile is written whole below: read it anew under the row lock (profile_lock)
    if b.decision == "unable": _close_unreviewed(db, k, cur, "closed_unreviewed", b.reason)
    else:
        cur.update(status="approved" if b.decision == "approve" else "rejected", reason=b.reason, by=a.handle, decidedAt=M.now_ms())
        db.merge(M.KV(ns="badgeReq", key=k, value=cur))
        if b.decision == "approve":
            p = dict(u.profile or {}); p["badges"] = sorted(set([*(p.get("badges") or []), t])); u.profile = p; u.badge = True
        db.add(M.Notice(user_id=u.id, kind="system", title=f"{types(db)[t]['label']} badge {'approved' if b.decision == 'approve' else 'not approved'}", body=b.reason[:200], route="Badges"))
    audit(db, a.handle, f"badge.{b.decision}", f"{k} {b.reason}"[:300]); db.commit()
    return {"type": t, "user": uid, "status": cur["status"]}


class RevokeIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/badges/{t}/{uid}/revoke")
def revoke(t: str, uid: str, b: RevokeIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _type(db, t, need_on=False); u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    if u.id == a.id: raise HTTPException(409, "You can't revoke your own badge")
    from .private_account import fresh; fresh(db, u, staff=True)   # as decide
    p = dict(u.profile or {}); have = list(p.get("badges") or [])
    if t not in have: raise HTTPException(409, "This user doesn't have that badge")
    p["badges"] = [x for x in have if x != t]; u.profile = p
    if not p["badges"]: u.badge = False   # verified tick only while at least one approved badge remains
    k = f"{uid}:{t}"; cur = _kv(db, "badgeReq", k, {})
    cur.update(status="revoked", reason=b.reason, by=a.handle, decidedAt=M.now_ms()); db.merge(M.KV(ns="badgeReq", key=k, value=cur))
    db.add(M.Notice(user_id=u.id, kind="system", title=f"{types(db)[t]['label']} badge removed", body=f"{b.reason[:160]} — you can appeal in Speak Up.", route="SpeakUp"))
    audit(db, a.handle, "badge.revoke", f"{k} {b.reason}"[:300]); db.commit()
    return {"type": t, "user": uid, "status": "revoked"}
