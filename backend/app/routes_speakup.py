"""v5 Speak Up: reports & support tickets. Feature `speakUp` (403 when off).
self_harm or urgent=true → priority "urgent" and the response carries SOS Lane info. Staff actions are audited and the reporter gets a notice."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, require, audit
from .ratelimit import write_limit
from . import config_resolver as R

router = APIRouter()
from . import grievance_desk as _GD  # noqa: E402  ADMIN-8 (mounted first so /queue,/report,/canned beat /{tid})
router.include_router(_GD.router)
from . import support_desk as _SD  # noqa: E402  EM-07 Vibe Desk (support tickets, conversation, routing, merge, CSAT)
router.include_router(_SD.router)
from .perms import perm, STAFF_ROLES
STAFF = perm("support")
CATEGORIES = ("harassment", "violation", "complaint", "collab_dispute", "scam", "impersonation", "self_harm", "grievance", "intimate_imagery", "other")
TARGETS = ("user", "post", "message", "product", "hood", "none")
# HGV2-31 (#182): modules register their own report targets (job, meeting, lead_form, room, transfer, …) so Speak Up
# never needs editing per module. A target type is ≤ 10 chars (speakup_tickets.target_type).
#   info(db, id)       → {"label", "userId", …} or None        what staff see; userId = whose content it is
#   visible(db, u, id) → bool                                   the reporter may only report what they can see (IDOR)
#   remove(db, id)     → str | None                             "remove_content" action; None = not removable here
REPORT_TARGETS: dict = {}
def register_target(kind: str, info, visible, remove=None):
    assert 1 <= len(kind) <= 10 and kind not in TARGETS
    REPORT_TARGETS[kind] = {"info": info, "visible": visible, "remove": remove}
def target_types() -> tuple: return TARGETS + tuple(REPORT_TARGETS)
ADMIN_CATS = CATEGORIES + ("legal_order", "account_recovery") + ("account", "login", "payment", "ads_billing", "technical", "privacy_help", "feature_request", "feedback") + ("refund",)  # + EM-07 support categories; refund: payer refund requests (refund_requests.py)
STATUSES = ("open", "reviewing", "actioned", "closed", "assigned", "waiting", "internal", "escalated", "reopened")  # EM-07 adds the last five
HIGH = {"harassment", "scam", "impersonation"}
PRIORITY_RANK = {"urgent": 0, "high": 1, "normal": 2}
DAILY_CAP = 20
# India IT Rules 2021, Rule 3(2) (+ 2022 amendment): acknowledge every grievance within 24 hours; dispose of it within 15 days;
# requests to remove unlawful content within 72 hours; content showing a person's private area / nudity / sexual act or
# impersonation in morphed images ("intimate_imagery") must be removed within 24 hours of the complaint.
HOUR = 3_600_000
ACK_MS = 24 * HOUR
RESOLVE_MS = {"intimate_imagery": 24 * HOUR, "legal_order": 36 * HOUR}  # Rule 3(1)(d): act on a court/government order within 36 hours
REMOVAL_MS = 72 * HOUR; DEFAULT_RESOLVE_MS = 15 * 24 * HOUR
REMOVAL_CATS = {"harassment", "violation", "scam", "impersonation"}
DONE = ("actioned", "closed")
SOS = {"page": "sos-lane", "title": "SOS Lane", "message": "If you're in danger right now, call 112. You're not alone — our team reads urgent reports first.",
       "lines": [{"label": "Emergency (India)", "value": "112", "type": "phone"}, {"label": "Cyber crime helpline", "value": "1930", "type": "phone"},
                 {"label": "Women helpline", "value": "181", "type": "phone"}]}

def gate(db: Session, u: M.User | None):
    if not R.resolve(db, u)["features"].get("speakUp", True): raise HTTPException(403, "Not enabled")

def new_code(db: Session) -> str:
    while True:
        c = "SU-" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(5))
        if not db.scalar(select(M.Ticket.id).where(M.Ticket.code == c)): return c

def resolve_window(t: M.Ticket) -> int:
    if t.category in RESOLVE_MS: return RESOLVE_MS[t.category]
    if t.category in REMOVAL_CATS and t.target_type != "none": return REMOVAL_MS
    return DEFAULT_RESOLVE_MS

def sla(t: M.Ticket, now: int | None = None) -> dict:
    """Grievance timers. ackAt = first staff update; resolvedAt = first move to actioned/closed (reopening doesn't reset it)."""
    now = now or M.now_ms(); h = t.history or []
    ack_at = t.at if t.category == "legal_order" else next((x["at"] for x in h[1:] if x.get("by")), None)  # staff-filed orders are acknowledged on intake
    res_at = next((x["at"] for x in h if x.get("status") in DONE), None)
    ack_due, res_due = t.at + ACK_MS, t.at + resolve_window(t)
    return {"ackDueAt": ack_due, "ackAt": ack_at, "resolveDueAt": res_due, "resolvedAt": res_at,
            "ackOverdue": (ack_at or now) > ack_due, "resolveOverdue": (res_at or now) > res_due,
            "windowHours": resolve_window(t) // HOUR}

def overdue(t: M.Ticket, now: int) -> bool:
    s = sla(t, now); return t.status not in DONE and (s["ackOverdue"] or s["resolveOverdue"])

def rating_of(t: M.Ticket) -> dict | None:
    """EM-17-127: the reporter's latest rating after resolution. Stored as a history entry without "by"/"status", so it
    never counts as a staff acknowledgement or a status change in the SLA timers."""
    r = next((h for h in reversed(t.history or []) if "rating" in h), None)
    return {"stars": r["rating"], "note": r.get("ratingNote", ""), "at": r["at"]} if r else None

def ticket_json(db: Session, t: M.Ticket, admin: bool = False) -> dict:
    d = {"id": t.id, "ticket": t.code, "category": t.category, "targetType": t.target_type, "targetId": t.target_id, "details": t.details,
         "evidence": t.evidence or [], "priority": t.priority, "status": t.status, "at": t.at, "updatedAt": t.updated_at,
         "updates": [{"at": h["at"], "status": h.get("status"), "message": h.get("public")} for h in (t.history or []) if h.get("public")], "sla": sla(t),
         "rating": rating_of(t)}
    if admin:
        r = db.get(M.User, t.reporter_id)
        d["reporter"] = {"id": r.id, "handle": r.handle, "name": r.name} if r else None
        d["history"] = t.history or []; d["target"] = target_info(db, t)
    return d

def target_info(db: Session, t: M.Ticket) -> dict | None:
    """Who/what the ticket points at, plus the user an action would hit."""
    if not t.target_id or t.target_type == "none": return None
    ty, tid = t.target_type, t.target_id
    if ty in REPORT_TARGETS: return REPORT_TARGETS[ty]["info"](db, tid)
    if ty == "user":
        u = db.get(M.User, tid) or db.scalar(select(M.User).where(M.User.handle == "@" + tid.lstrip("@").lower()))
        return {"label": u.handle, "userId": u.id, "suspended": u.suspended} if u else None
    if ty == "post":
        p = db.get(M.Post, tid); return {"label": p.text[:80], "userId": p.author_id, "hidden": p.hidden} if p else None
    if ty == "message":
        m = db.get(M.ChatMsg, tid); return {"label": m.text[:80], "userId": m.sender, "deleted": m.deleted} if m else None
    if ty == "product":
        p = db.get(M.Product, tid); return {"label": p.title, "userId": p.creator_id, "active": p.active} if p else None
    if ty == "hood":
        h = db.get(M.Town, tid); return {"label": h.name, "userId": h.owner_id, "suspended": h.suspended} if h else None
    return None

class SpeakUpIn(BaseModel):
    category: Literal[CATEGORIES]; targetType: str = Field(default="none", max_length=10)  # one of target_types()
    targetId: str | None = Field(default=None, max_length=60); details: str = Field(min_length=1, max_length=2000)
    evidence: list[str] = Field(default_factory=list, max_length=10); urgent: bool = False

def own_attachments(db: Session, u: M.User, evidence: list[str]):
    """HGV2-06: an uploaded attachment must be the reporter's own file — a ticket can't pull someone else's private media
    (e.g. a chat photo) into the staff queue by guessing its name."""
    for e in evidence:
        if e.startswith("/media/"):
            mf = db.get(M.MediaFile, e[7:].split("?")[0].rsplit(".", 1)[0])
            if not mf or mf.owner_id != u.id: raise HTTPException(400, "Attach files you uploaded yourself")
            from .paid_files import is_paid
            if is_paid(db, mf.id): raise HTTPException(400, "People pay for this file, so the team couldn't open it here. Upload it again to attach it")

@router.post("/speakup")
def speak_up(b: SpeakUpIn, u: M.User = Depends(write_limit("report")), db: Session = Depends(get_db)):
    gate(db, u)
    import re
    if any(not re.match(r"^(/media/[\w.-]+|https://\S{1,290})$", e) for e in b.evidence): raise HTTPException(400, "Evidence must be uploaded media (/media/…) or https links")
    own_attachments(db, u, b.evidence)
    if b.targetType not in target_types(): raise HTTPException(422, f"targetType is one of {', '.join(target_types())}")
    if b.targetType != "none" and not b.targetId: raise HTTPException(400, "targetId is required for this target type")
    if (rt := REPORT_TARGETS.get(b.targetType)) and not rt["visible"](db, u, b.targetId): raise HTTPException(404, "Not found")  # module IDOR rule
    if b.targetType == "message":  # IDOR: you can only report messages from conversations you're in (else staff would see others' private chats)
        m = db.get(M.ChatMsg, b.targetId); c = db.get(M.Conv, m.conv_id) if m else None
        if not c or u.id not in (c.members or []): raise HTTPException(404, "Message not found")
    urgent = b.urgent or b.category in ("self_harm", "intimate_imagery")
    if not urgent and (db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.at > M.now_ms() - 86_400_000)) or 0) >= DAILY_CAP:
        raise HTTPException(429, "That's a lot of reports today — our team is on it. Try again tomorrow.")
    pr = "urgent" if urgent else "high" if b.category in HIGH else "normal"
    now = M.now_ms()
    t = M.Ticket(code=new_code(db), reporter_id=u.id, category=b.category, target_type=b.targetType, target_id=b.targetId if b.targetType != "none" else None,
                 details=b.details.strip(), evidence=b.evidence, priority=pr, status="open", at=now, updated_at=now,
                 history=[{"at": now, "by": u.handle, "status": "open", "public": "We got it. Your ticket is in the queue."}])
    db.add(t); db.flush(); audit(db, u.handle, "speakup.create", f"{t.code} {b.category} {pr} {b.targetType}:{b.targetId or '-'}"); db.commit()
    out = {"id": t.id, "ticket": t.code, "status": t.status, "priority": pr}
    if urgent and b.category != "intimate_imagery" or b.urgent: out["sos"] = SOS
    out["sla"] = sla(t, now)
    return out

@router.get("/speakup/grievance-officer")
def grievance_officer(db: Session = Depends(get_db)):
    """Public (no sign-in): who handles grievances and the response times we commit to (IT Rules 2021, Rule 3(2)).
    Contact details come from the admin-managed page `grievance-officer` (Admin → Pages, contacts items)."""
    p = db.get(M.Page, "grievance-officer")
    base = {"ackHours": ACK_MS // HOUR, "resolveDays": DEFAULT_RESOLVE_MS // (24 * HOUR), "removalHours": REMOVAL_MS // HOUR,
            "intimateImageryHours": RESOLVE_MS["intimate_imagery"] // HOUR, "fileVia": "Speak Up → category Grievance"}
    if not p or not p.published: return {**base, "configured": False, "title": "Grievance Officer", "body": "", "contacts": []}
    return {**base, "configured": True, "title": p.title, "body": p.body, "contacts": p.items or [], "updatedAt": p.updated_at}

@router.get("/speakup/mine")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u)
    return [ticket_json(db, t) for t in db.scalars(select(M.Ticket).where(M.Ticket.reporter_id == u.id).order_by(M.Ticket.at.desc()).limit(100))]

class RateIn(BaseModel):
    stars: int = Field(ge=1, le=5); note: str = Field(default="", max_length=300)

@router.post("/speakup/{tid}/rate")
def rate(tid: str, b: RateIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u); t = db.get(M.Ticket, tid)
    if not t or t.reporter_id != u.id: raise HTTPException(404, "Ticket not found")
    if t.status not in DONE: raise HTTPException(409, "You can rate once the ticket is resolved")
    t.history = [*(t.history or []), {"at": M.now_ms(), "rating": b.stars, "ratingNote": b.note.strip()}]
    db.commit(); return ticket_json(db, t)

# ---------- admin ----------
@router.get("/admin/speakup")
def admin_list(status: Literal[STATUSES] | None = None, category: Literal[ADMIN_CATS] | None = None, priority: Literal["urgent", "high", "normal"] | None = None,  # type: ignore[valid-type]
               overdue_only: bool = Query(default=False, alias="overdue"), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    now = M.now_ms()
    q = select(M.Ticket).order_by(M.Ticket.at.desc()).limit(500 if overdue_only else 100)
    if status: q = q.where(M.Ticket.status == status)
    if category: q = q.where(M.Ticket.category == category)
    if priority: q = q.where(M.Ticket.priority == priority)
    rows = list(db.scalars(q))
    if overdue_only: rows = [t for t in rows if overdue(t, now)][:100]
    rows = sorted(rows, key=lambda t: (t.status in DONE, not overdue(t, now), PRIORITY_RANK.get(t.priority, 3), -t.at))
    counts = dict(db.execute(select(M.Ticket.status, func.count()).group_by(M.Ticket.status)).all())
    live = ("open", "reviewing", "assigned", "waiting", "internal", "escalated", "reopened")
    urgent_open = db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.priority == "urgent", M.Ticket.status.in_(live))) or 0
    open_rows = db.scalars(select(M.Ticket).where(M.Ticket.status.in_(live)).limit(2000))
    return {"items": [ticket_json(db, t, True) for t in rows], "counts": {s: counts.get(s, 0) for s in STATUSES}, "urgentOpen": urgent_open,
            "overdue": sum(1 for t in open_rows if overdue(t, now))}

class LegalOrderIn(BaseModel):
    authority: str = Field(min_length=3, max_length=120)  # e.g. "MeitY s69A", "Court of …", "Police (Cyber Cell) …"
    reference: str = Field(min_length=2, max_length=80); orderDate: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    targetType: Literal[TARGETS] = "post"; targetId: str = Field(min_length=1, max_length=60)  # type: ignore[valid-type]
    details: str = Field(default="", max_length=2000); evidence: list[str] = Field(default_factory=list, max_length=10)

@router.post("/admin/speakup/legal-order")
def legal_order(b: LegalOrderIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Record a takedown order from a court or the government as an urgent ticket with a 36-hour clock (IT Rules 2021, Rule 3(1)(d)).
    The staff member who files it is the 'reporter'; act on it with the normal ticket actions (remove content / suspend)."""
    import re
    if any(not re.match(r"^(/media/[\w.-]+|https://\S{1,290})$", e) for e in b.evidence): raise HTTPException(400, "Evidence must be uploaded media (/media/…) or https links")
    own_attachments(db, a, b.evidence)      # like any reporter: their own uploads (the scanned order), so a typed address opens nothing
    now = M.now_ms()
    t = M.Ticket(code=new_code(db), reporter_id=a.id, category="legal_order", target_type=b.targetType, target_id=b.targetId,
                 details=f"[{b.authority} · ref {b.reference} · dated {b.orderDate}] {b.details.strip()}"[:2000], evidence=b.evidence, priority="urgent",
                 status="reviewing", at=now, updated_at=now, history=[{"at": now, "by": a.handle, "status": "reviewing", "note": "legal order recorded"}])
    db.add(t); db.flush(); audit(db, a.handle, "speakup.legal_order", f"{t.code} {b.authority} ref {b.reference} {b.targetType}:{b.targetId}"); db.commit()
    return ticket_json(db, t, True)

class EvidenceIn(BaseModel): url: str = Field(max_length=200, pattern=r"^/media/[\w.-]+$")

@router.post("/admin/speakup/{tid}/evidence")
def open_evidence(tid: str, b: EvidenceIn, a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    """One attachment of one report, for its reviewer; written to the audit log. A file people pay for gets a link bound to this report."""
    from . import paid_files as PF
    from .media_publish import attached
    t = db.get(M.Ticket, tid); mid = PF.mid_of(b.url); m = db.get(M.MediaFile, mid or "")
    if not t or not m or not attached(t, m): raise HTTPException(404, "Not an attachment of this report")
    audit(db, a.handle, "report.evidence_opened", f"{t.code} {m.id}"); db.commit()
    return {"url": PF.link_for(b.url, t.id, a.id, kind="report") if PF.items(db, m) else b.url}

@router.get("/admin/speakup/{tid}")
def admin_get(tid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    t = db.get(M.Ticket, tid)
    if not t: raise HTTPException(404, "Ticket not found")
    return ticket_json(db, t, True)

class TicketPatch(BaseModel):
    status: Literal[STATUSES] | None = None; note: str = Field(default="", max_length=1000)  # type: ignore[valid-type]
    action: Literal["warn", "remove_content", "suspend_user"] | None = None; message: str = Field(default="", max_length=300)  # message → reporter (optional)

def do_action(db: Session, a: M.User, t: M.Ticket, action: str) -> str:
    info = target_info(db, t)
    if not info: raise HTTPException(400, "This ticket has no actionable target")
    uid = info["userId"]
    if action == "warn":
        db.add(M.Notice(user_id=uid, kind="system", title="A heads-up from the VibeLoop team",
                        body="Something you shared was reported and goes against House Rules. Please give them a read — repeat issues can lead to a suspension.", route="Page", params={"slug": "house-rules"}))
        return f"warned {uid}"
    if action == "remove_content":
        ty, tid = t.target_type, t.target_id
        if ty == "post": db.get(M.Post, tid).hidden = True
        elif ty == "message": m = db.get(M.ChatMsg, tid); m.deleted, m.text = True, ""
        elif ty == "product": db.get(M.Product, tid).active = False
        elif ty == "hood": db.get(M.Town, tid).suspended = True
        elif ty in REPORT_TARGETS and REPORT_TARGETS[ty]["remove"]:
            if (r := REPORT_TARGETS[ty]["remove"](db, tid)) is None: raise HTTPException(404, f"{ty} not found")
            return r
        else: raise HTTPException(400, "remove_content needs a post, message, product, hood or a module target that supports removal")
        return f"removed {ty}:{tid}"
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    if u.role in STAFF_ROLES: raise HTTPException(400, "Staff accounts can't be suspended from Speak Up")
    u.suspended = True; u.token_version = (u.token_version or 0) + 1
    return f"suspended {u.handle}"

@router.patch("/admin/speakup/{tid}")
def admin_patch(tid: str, b: TicketPatch, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    t = db.get(M.Ticket, tid)
    if not t: raise HTTPException(404, "Ticket not found")
    if not (b.status or b.note.strip() or b.action): raise HTTPException(400, "Nothing to change")
    did = do_action(db, a, t, b.action) if b.action else None
    if did and not b.status: b.status = "actioned"
    now = M.now_ms()
    public = b.message.strip() or ({"reviewing": "A real human is looking at your report now.", "actioned": "We took action on your report. Thanks for speaking up.",
                                    "closed": "Your ticket is closed. If it's still happening, open a new one anytime.", "open": "Your ticket was reopened."}.get(b.status or "") if b.status and b.status != t.status else None)
    t.history = [*(t.history or []), {"at": now, "by": a.handle, "status": b.status, "note": b.note.strip() or None, "action": b.action, "result": did, "public": public}]
    if b.status: t.status = b.status
    t.updated_at = now
    if public:
        db.add(M.Notice(user_id=t.reporter_id, kind="system", title=f"Speak Up {t.code}: {t.status}", body=public, route="SpeakUp", params={"id": t.id}))
    audit(db, a.handle, "speakup.update", f"{t.code} status={t.status}" + (f" action={b.action} ({did})" if did else "") + (" +note" if b.note.strip() else "")); db.commit()
    return ticket_json(db, t, True)
