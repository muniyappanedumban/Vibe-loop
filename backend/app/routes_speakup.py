"""v5 Speak Up: reports & support tickets. Feature `speakUp` (403 when off).
self_harm or urgent=true → priority "urgent" and the response carries SOS Lane info. Staff actions are audited and the reporter gets a notice."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, require, audit
from .ratelimit import client_ip, enforce_write
from . import config_resolver as R

router = APIRouter()
from . import grievance_desk as _GD  # noqa: E402  ADMIN-8 (mounted first so /queue,/report,/canned beat /{tid})
router.include_router(_GD.router)
from . import support_desk as _SD  # noqa: E402  EM-07 Vibe Desk (support tickets, conversation, routing, merge, CSAT)
router.include_router(_SD.router)
from . import support_kinds as _SK  # noqa: E402  27 Dec: kinds of tickets with their own times (supportKinds, OFF)
router.include_router(_SK.router)
from . import support_problems as _SP  # noqa: E402  R67: repeated support problems become an article or a task
router.include_router(_SP.router)
from .perms import perm, STAFF_ROLES
STAFF = perm("support")
R.BASE["features"].setdefault("reportDeepfake", False)
__import__("app.feature_registry", fromlist=["META"]).META["reportDeepfake"] = ("both", "vibeloop4", "normal", [])   # L1484, OFF
from . import report_desk as RD  # noqa: E402
CATEGORIES = ("harassment", "violation", "complaint", "collab_dispute", "scam", "impersonation", "self_harm", "grievance", "intimate_imagery", "child_safety", "deepfake", "other")
TARGETS = ("user", "post", "message", "product", "hood", "none")
# HGV2-31 (#182): modules register their own report targets (job, meeting, lead_form, room, transfer, …) so Speak Up
# never needs editing per module. A target type is ≤ 10 chars (speakup_tickets.target_type).
#   info(db, id)       → {"label", "userId", …} or None        what staff see; userId = whose content it is
#   visible(db, u, id) → bool                                   the reporter may only report what they can see (IDOR)
#   remove(db, id)     → str | None                             "remove_content" action; None = not removable here
REPORT_TARGETS: dict = {}
#   keep               → True: what was reported, and whose it is, is saved with the ticket (staff only), so deleting it doesn't end the case
#   insiders(db, id)   → set of user ids                        a nameless note: staff among these people (or who reported it) never see who wrote it
def register_target(kind: str, info, visible, remove=None, others_only: bool = False, keep: bool = False, insiders=None):      # others_only: staff can't act on their own report about it
    assert 1 <= len(kind) <= 10 and kind not in TARGETS
    REPORT_TARGETS[kind] = {"info": info, "visible": visible, "remove": remove, "others_only": others_only, "keep": keep, "insiders": insiders}
def target_types() -> tuple: return TARGETS + tuple(REPORT_TARGETS)
ADMIN_CATS = CATEGORIES + ("legal_order", "account_recovery") + ("account", "login", "payment", "ads_billing", "technical", "privacy_help", "feature_request", "feedback") + ("refund",) + ("booking", "table", "food", "takeaway", "delivery", "ride", "driver", "restaurant", "vendor", "refund_help", "subscription")  # + EM-07 support categories; refund: payer refund requests (refund_requests.py)
STATUSES = ("open", "reviewing", "actioned", "closed", "assigned", "waiting", "internal", "escalated", "reopened")  # EM-07 adds the last five
HIGH = {"harassment", "scam", "impersonation"}
PRIORITY_RANK = {"urgent": 0, "high": 1, "normal": 2}
DAILY_CAP = 20
URGENT = ("self_harm", "intimate_imagery", "child_safety", "impersonation", "deepfake")      # their time is short: first in the queue, and never refused for the day's limit
# India IT Rules 2021, Rule 3(2) (+ 2022 amendment): acknowledge every grievance within 24 hours; dispose of it within 7 days (15 before 20 Feb 2026);
# requests to remove unlawful content within 36 hours (was 72); content showing a person's private area / nudity / sexual act or
# impersonation of them, morphed images included ("intimate_imagery", "impersonation"), must be removed within 2 hours of the complaint (2026 amendment).
HOUR = 3_600_000
ACK_MS = 24 * HOUR
RESOLVE_MS = {"intimate_imagery": 2 * HOUR, "impersonation": 2 * HOUR, "deepfake": 2 * HOUR, "child_safety": 24 * HOUR, "legal_order": 3 * HOUR}  # IT (Intermediary Guidelines) Amendment Rules 2026, notified by MeitY 10 Feb 2026, in force 20 Feb 2026 (as reported by law-firm notes, e.g. Khaitan & Co, Mondaq, LiveLaw): a court/government order within 3 hours (was 36); non-consensual intimate or morphed imagery within 2 hours (was 24). TO BE CONFIRMED BY THE LAWYER against the gazette text: the G.S.R. number and sub-rule numbers (sources differ: 3(1)(d), 3(2)(b)), and whether "impersonation" belongs in the 2-hour group (the reports name intimate/morphed imagery only). R125 row 9
REMOVAL_MS = 36 * HOUR; DEFAULT_RESOLVE_MS = 7 * 24 * HOUR
REMOVAL_CATS = {"harassment", "violation", "scam"}
DONE = ("actioned", "closed")
SOS = {"page": "sos-lane", "title": "SOS Lane", "message": "If you're in danger right now, call 112. You're not alone — our team reads urgent reports first.",
       "lines": [{"label": "Emergency (India)", "value": "112", "type": "phone"}, {"label": "Cyber crime helpline", "value": "1930", "type": "phone"},
                 {"label": "Women helpline", "value": "181", "type": "phone"},
                 {"label": "Tele-MANAS, someone to talk to, free, day and night", "value": "14416", "type": "phone"}]}

def gate(db: Session, u: M.User | None):
    if not R.resolve(db, u)["features"].get("speakUp") is True: raise HTTPException(403, "Speak Up is closed just now, so nobody got this. In danger call 112. To reach us, write to the grievance officer (Help, Legal)")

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
    ack_due, res_due = __import__("app.support_kinds", fromlist=["x"]).sooner(t, t.at + ACK_MS, t.at + resolve_window(t))      # typed times per kind; never later than the law's
    return {"ackDueAt": ack_due, "ackAt": ack_at, "resolveDueAt": res_due, "resolvedAt": res_at,
            "ackOverdue": (ack_at or now) > ack_due, "resolveOverdue": (res_at or now) > res_due,
            "windowHours": resolve_window(t) // HOUR}

def overdue(t: M.Ticket, now: int) -> bool:
    s = sla(t, now); return t.status not in DONE and (s["ackOverdue"] or s["resolveOverdue"])

def may_be_late(now: int):
    """The open ones old enough to be overdue (the shortest limit is 2 hours, or 15 minutes typed for a kind of support ticket), for SQL; overdue() then says which of them are."""
    return M.Ticket.status.not_in(DONE), M.Ticket.at < now - min(ACK_MS, 15 * 60_000, *RESOLVE_MS.values())

def rating_of(t: M.Ticket) -> dict | None:
    """EM-17-127: the reporter's latest rating after resolution. Stored as a history entry without "by"/"status", so it
    never counts as a staff acknowledgement or a status change in the SLA timers."""
    r = next((h for h in reversed(t.history or []) if "rating" in h), None)
    return {"stars": r["rating"], "note": r.get("ratingNote", ""), "at": r["at"]} if r else None

def saved_target(t: M.Ticket) -> dict:
    """What a "keep" target looked like when it was reported. In the first history entry, which no export and no reporter gets."""
    h = t.history[0] if isinstance(t.history, list) and t.history else {}
    return (h.get("saw") if isinstance(h, dict) else None) or {}

def save_target(db: Session, ty: str, tid: str | None) -> dict:
    rt = REPORT_TARGETS.get(ty)
    if not rt or not rt["keep"] or not (info := rt["info"](db, tid)): return {}
    return {"saw": {**info, **({"insiders": sorted(rt["insiders"](db, tid))} if rt["insiders"] else {})}}

def sealed_for(db: Session, t: M.Ticket, viewer: M.User | None) -> bool:
    """A nameless note: its writer isn't shown to staff who reported it or who are (or were, when it was reported) in that group. Nobody named = not shown."""
    rt = REPORT_TARGETS.get(t.target_type)
    if not rt or not rt["insiders"]: return False
    return viewer is None or viewer.id == t.reporter_id or viewer.id in (saved_target(t).get("insiders") or []) or viewer.id in rt["insiders"](db, t.target_id)

def refuse_sealed(db: Session, t: M.Ticket, a: M.User):
    """Closing or merging a report decides it as much as a warning does."""
    if sealed_for(db, t, a): raise HTTPException(403, "Somebody who isn't in this group, and didn't report it, has to handle this report")

def ticket_json(db: Session, t: M.Ticket, admin: bool = False, viewer: M.User | None = None) -> dict:
    d = {"id": t.id, "ticket": t.code, "category": t.category, "targetType": t.target_type, "targetId": t.target_id, "details": t.details,
         "evidence": t.evidence or [], "priority": t.priority, "status": t.status, "at": t.at, "updatedAt": t.updated_at,
         "updates": [{"at": h["at"], "status": h.get("status"), "message": h.get("public")} for h in (t.history or []) if h.get("public")], "sla": sla(t),
         "rating": rating_of(t)}
    if admin:
        r = db.get(M.User, t.reporter_id)
        d["reporter"] = {"id": r.id, "handle": r.handle, "name": r.name} if r else None
        d["history"] = [{k: v for k, v in h.items() if k != "saw"} if isinstance(h, dict) else h for h in t.history or []]; d["target"] = target_info(db, t)
        if sealed_for(db, t, viewer):
            d["target"] = {"label": "Not shown: you are in this group or reported it yourself. Somebody else has to decide", "userId": None}
            d["history"] = [{k: v for k, v in h.items() if k not in ("result", "note")} for h in d["history"]]
        if (z := db.info.get("staff_zones")) and t.target_id and t.target_type != "none":      # staff with a state limit: never the words or name of somebody who lives elsewhere (or whose place isn't known)
            from .staff_security import outside_zones
            who = (d["target"] or {}).get("userId")
            if not who or outside_zones(db, z, who):
                d["target"], d["targetId"] = {"label": "Not shown: outside your states"}, None
                d["history"] = [{k: v for k, v in h.items() if k != "result"} for h in d["history"]]      # "suspended @name"
    return d

def post_note(p: M.Post) -> dict:
    from .layers import post_words
    w = post_words(p.canvas); return {"onPhoto": w[:400]} if w else {}

def target_info(db: Session, t: M.Ticket) -> dict | None:
    """Who/what the ticket points at, plus the user an action would hit."""
    if not t.target_id or t.target_type == "none": return None
    ty, tid = t.target_type, t.target_id
    if ty in REPORT_TARGETS:
        now, was = REPORT_TARGETS[ty]["info"](db, tid), {k: v for k, v in saved_target(t).items() if k != "insiders"}
        if not was: return now
        return {**now, "label": was["label"]} if now else {**was, "gone": True}      # the words as they were reported, also after they were changed or deleted
    if ty == "user":
        u = db.get(M.User, tid) or db.scalar(select(M.User).where(M.User.handle == "@" + tid.lstrip("@").lower()))
        return {"label": u.handle, "userId": u.id, "suspended": u.suspended} if u else None
    if ty == "post":
        p = db.get(M.Post, tid); return {"label": __import__("app.serial", fromlist=["post_label"]).post_label(p), **post_note(p), "userId": p.author_id, "hidden": p.hidden} if p else None
    if ty == "message":
        m = db.get(M.ChatMsg, tid); return {"label": "[deleted message]" if m.deleted else "[message not shown]" if t.category == "legal_order" else m.text[:80], "userId": m.sender, "deleted": m.deleted} if m else None
    if ty == "product":
        p = db.get(M.Product, tid); return {"label": p.title, "userId": p.creator_id, "active": p.active} if p else None
    if ty == "hood":
        h = db.get(M.Town, tid); return {"label": h.name, "userId": h.owner_id, "suspended": h.suspended} if h else None
    return None

class SpeakUpIn(BaseModel):
    category: Literal[CATEGORIES]; targetType: str = Field(default="none", max_length=10)  # one of target_types()
    targetId: str | None = Field(default=None, max_length=60); details: str = Field(min_length=1, max_length=2000)
    evidence: list[str] = Field(default_factory=list, max_length=10); urgent: bool = False
    id: str | None = Field(default=None, pattern=r"^su_[a-z0-9]{12,32}$")      # made by the app, once per report: sent again after a lost answer it is the same report

ID_USED = "This report id was used before. Please send the report again"
def same_report(t: M.Ticket, b: "SpeakUpIn", u: M.User) -> bool:
    """Compared with what was SENT: staff may have changed the priority since. Marked urgent now, or another picture: another report."""
    first = (t.history or [{}])[0] if isinstance(t.history, list) else {}
    return (t.reporter_id, t.category, t.target_type, t.target_id, t.details) == (u.id, b.category, b.targetType, b.targetId if b.targetType != "none" else None, b.details.strip()) \
        and isinstance(first, dict) and first.get("sent") == sent_of(b)
def sent_of(b: "SpeakUpIn") -> dict: return {"urgent": b.urgent, "evidence": list(b.evidence)}

def created_json(t: M.Ticket, b: "SpeakUpIn") -> dict:
    out = {"id": t.id, "ticket": t.code, "status": t.status, "priority": t.priority}
    if b.urgent or b.category in ("self_harm", "child_safety"): out["sos"] = SOS
    out["sla"] = sla(t, M.now_ms())
    return out

def own_attachments(db: Session, u: M.User, evidence: list[str]):
    """HGV2-06: an uploaded attachment must be the reporter's own file — a ticket can't pull someone else's private media
    (e.g. a chat photo) into the staff queue by guessing its name."""
    for e in evidence:
        if e.startswith("/media/"):
            mf = db.get(M.MediaFile, e[7:].split("?")[0].rsplit(".", 1)[0])
            if not mf or mf.owner_id != u.id: raise HTTPException(400, "Attach files you uploaded yourself")

URGENT_NOW = ("An urgent report came in", "Open Speak Up Desk in the admin")      # no names, no code, no words of the report: a phone may lie on a table
def _urgent_staff(db: Session, t: M.Ticket) -> tuple[list[str], bool]:
    """An urgent report reaches the team at once, every one of them: the alert clock (report_desk.waiting) only tells after an hour and once a day. Never the one who reports nor the one it is about.
    Several from one person within ten minutes are one notice. Loud for the first five in an hour. Caller commits."""
    from .help_now import LOUD_PER_HOUR
    from .perms import staff_with
    new = lambda ms, *w: db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.priority == "urgent", M.Ticket.id != t.id, M.Ticket.at > t.at - ms, *w)) or 0      # noqa: E731
    if new(600_000, M.Ticket.reporter_id == t.reporter_id): return [], False
    not_them = {t.reporter_id, (target_info(db, t) or {}).get("userId")}
    ids = [s.id for s in staff_with(db, "moderation.write", "support.write") if s.id not in not_them]
    for i in ids: db.add(M.Notice(user_id=i, kind="safety", title=URGENT_NOW[0], body=URGENT_NOW[1], route="Notifications"))
    return ids, new(3_600_000) < LOUD_PER_HOUR

@router.post("/speakup")
def speak_up(b: SpeakUpIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u)
    if b.id:
        enforce_write("report_repeat", u.id, client_ip(req), db, u)
        if ex := db.get(M.Ticket, b.id):
            if same_report(ex, b, u): return created_json(ex, b)
            raise HTTPException(409, ID_USED)      # the same words whoever it belongs to
    enforce_write("report", u.id, client_ip(req), db, u)      # R96: the admin's value, as write_limit("report") did
    import re
    if any(not re.match(r"^(/media/[\w.-]+|https://\S{1,290})$", e) for e in b.evidence): raise HTTPException(400, "Evidence must be uploaded media (/media/…) or https links")
    own_attachments(db, u, b.evidence)
    if b.targetType not in target_types(): raise HTTPException(422, f"targetType is one of {', '.join(target_types())}")
    if b.targetType != "none" and not b.targetId: raise HTTPException(400, "targetId is required for this target type")
    if (rt := REPORT_TARGETS.get(b.targetType)) and not rt["visible"](db, u, b.targetId): raise HTTPException(404, "Not found")  # module IDOR rule
    if b.targetType == "message":  # IDOR: you can only report messages from conversations you're in (else staff would see others' private chats)
        m = db.get(M.ChatMsg, b.targetId); c = db.get(M.Conv, m.conv_id) if m else None
        if not c or u.id not in (c.members or []): raise HTTPException(404, "Message not found")
    if b.category == "deepfake":      # L1484 (features.reportDeepfake, OFF): "a made-up picture, video or voice of a real person"
        from .realtime import feature
        if not feature(db, u, "reportDeepfake"): raise HTTPException(422, "Choose another reason")
    urgent = b.urgent or b.category in URGENT
    from .review_account import report_ok; report_ok(db, u, b.targetType, b.targetId, urgent)
    if not urgent and (db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.at > M.now_ms() - 86_400_000)) or 0) >= int(__import__("app.user_app", fromlist=["setting"]).setting(db, "limits.speakupPerDay", u) or DAILY_CAP):   # R96
        raise HTTPException(429, "That's a lot of reports today — our team is on it. Try again tomorrow.")
    pr = "urgent" if urgent else "high" if b.category in HIGH else "normal"
    now = M.now_ms()
    for left in (2, 1, 0):      # a ticket code can be taken by somebody at the same moment
        t = M.Ticket(**({"id": b.id} if b.id else {}), code=new_code(db), reporter_id=u.id, category=b.category, target_type=b.targetType, target_id=b.targetId if b.targetType != "none" else None,
                     details=b.details.strip(), evidence=b.evidence, priority=pr, status="open", at=now, updated_at=now,
                     history=[{"at": now, "by": u.handle, "status": "open", "public": "We got it. Your ticket is in the queue.", **({"sent": sent_of(b)} if b.id else {}), **save_target(db, b.targetType, b.targetId)}])
        try:
            with db.begin_nested(): db.add(t); db.flush()
            break
        except IntegrityError:
            ex = db.get(M.Ticket, b.id, populate_existing=True) if b.id else None      # the other one of two at once was first
            if ex is not None:
                if same_report(ex, b, u): return created_json(ex, b)
                raise HTTPException(409, ID_USED)
            if not left: raise
    staff, loud = _urgent_staff(db, t) if urgent else ([], False)
    audit(db, u.handle, "speakup.create", f"{t.code} {b.category} {pr} {b.targetType}"); db.commit()
    if staff:
        from .help_now import tell_staff
        tell_staff(staff, *URGENT_NOW, loud)
    return created_json(t, b)

@router.get("/speakup/grievance-officer")
def grievance_officer(db: Session = Depends(get_db)):
    """Public (no sign-in): who handles grievances and the response times we commit to (IT Rules 2021, Rule 3(2)).
    Contact details come from the admin-managed page `grievance-officer` (Admin → Pages, contacts items)."""
    from .legal_settings import with_support
    p = db.get(M.Page, "grievance-officer")
    base = {"ackHours": ACK_MS // HOUR, "resolveDays": DEFAULT_RESOLVE_MS // (24 * HOUR), "removalHours": REMOVAL_MS // HOUR,
            "intimateImageryHours": RESOLVE_MS["intimate_imagery"] // HOUR, "impersonationHours": RESOLVE_MS["impersonation"] // HOUR, "fileVia": "Speak Up → category Grievance"}
    if not p or not p.published: return {**base, "configured": False, "title": "Grievance Officer", "body": "", "contacts": []}
    return {**base, "configured": True, "title": p.title, "body": with_support(db, p.body), "contacts": with_support(db, p.items or []), "updatedAt": p.updated_at}

@router.get("/speakup/mine")
def mine(resp: Response, limit: int = Query(100, ge=1, le=200), before: str | None = Query(None, max_length=80),
         u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .paging import page
    gate(db, u)
    return [ticket_json(db, t) for t in page(db, select(M.Ticket).where(M.Ticket.reporter_id == u.id), M.Ticket.at, M.Ticket.id, limit, before, resp)]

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
    q = select(M.Ticket).order_by(*__import__("app.report_desk", fromlist=["x"]).ticket_order()).limit(100) if not overdue_only else select(M.Ticket).where(*may_be_late(now)).order_by(M.Ticket.at, M.Ticket.id).limit(5000)
    if status: q = q.where(M.Ticket.status == status)
    if category: q = q.where(M.Ticket.category == category)
    if priority: q = q.where(M.Ticket.priority == priority)
    rows = list(db.scalars(q))
    if overdue_only: rows = [t for t in rows if overdue(t, now)][:100]
    if a.role != "owner": rows = [t for t in rows if (target_info(db, t) or {}).get("userId") != a.id]      # a report about themselves
    rows = sorted(rows, key=lambda t: (t.status in DONE, not overdue(t, now), PRIORITY_RANK.get(t.priority, 3), -t.at))
    counts = dict(db.execute(select(M.Ticket.status, func.count()).group_by(M.Ticket.status)).all())
    live = ("open", "reviewing", "assigned", "waiting", "internal", "escalated", "reopened")
    urgent_open = db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.priority == "urgent", M.Ticket.status.in_(live))) or 0
    late = sum(1 for t in db.scalars(select(M.Ticket).where(*may_be_late(now)).execution_options(yield_per=1000)) if overdue(t, now))      # every one, a thousand at a time
    return {"items": [ticket_json(db, t, True, a) for t in rows], "counts": {s: counts.get(s, 0) for s in STATUSES}, "urgentOpen": urgent_open, "overdue": late}

class LegalOrderIn(BaseModel):
    authority: str = Field(min_length=3, max_length=120)  # e.g. "MeitY s69A", "Court of …", "Police (Cyber Cell) …"
    reference: str = Field(min_length=2, max_length=80); orderDate: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    targetType: Literal[TARGETS] = "post"; targetId: str = Field(min_length=1, max_length=60)  # type: ignore[valid-type]
    details: str = Field(default="", max_length=2000); evidence: list[str] = Field(default_factory=list, max_length=10)

@router.post("/admin/speakup/legal-order")
def legal_order(b: LegalOrderIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Record a takedown order from a court or the government as an urgent ticket with a 3-hour clock (IT Rules 2021 Rule 3(1)(d) as amended in 2026).
    The staff member who files it is the 'reporter'; act on it with the normal ticket actions (remove content / suspend)."""
    import re
    if any(not re.match(r"^(/media/[\w.-]+|https://\S{1,290})$", e) for e in b.evidence): raise HTTPException(400, "Evidence must be uploaded media (/media/…) or https links")
    now = M.now_ms()
    t = M.Ticket(code=new_code(db), reporter_id=a.id, category="legal_order", target_type=b.targetType, target_id=b.targetId,
                 details=f"[{b.authority} · ref {b.reference} · dated {b.orderDate}] {b.details.strip()}"[:2000], evidence=b.evidence, priority="urgent",
                 status="reviewing", at=now, updated_at=now, history=[{"at": now, "by": a.handle, "status": "reviewing", "note": "legal order recorded"}])
    db.add(t); db.flush(); audit(db, a.handle, "speakup.legal_order", f"{t.code} {b.authority} ref {b.reference} {b.targetType}:{b.targetId}"); db.commit()
    return ticket_json(db, t, True, a)

@router.get("/admin/speakup/{tid}")
def admin_get(tid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    t = db.get(M.Ticket, tid)
    if not t: raise HTTPException(404, "Ticket not found")
    return ticket_json(db, t, True, a)

class TicketPatch(BaseModel):
    status: Literal[STATUSES] | None = None; note: str = Field(default="", max_length=1000)  # type: ignore[valid-type]
    action: Literal["warn", "remove_content", "suspend_user"] | None = None; message: str = Field(default="", max_length=300)  # message → reporter (optional)

def do_action(db: Session, a: M.User, t: M.Ticket, action: str) -> str:
    if (rt := REPORT_TARGETS.get(t.target_type)) and rt.get("others_only") and t.reporter_id == a.id:
        audit(db, a.handle, "speakup.own_refused", f"{t.code} {action}"); db.commit()
        raise HTTPException(403, "Somebody else has to act on a report you filed yourself")
    info = target_info(db, t)
    if not info: raise HTTPException(400, "This ticket has no actionable target")
    uid = info["userId"]
    if not uid and db.info.get("staff_zones"): raise HTTPException(403, "Your admin access doesn't cover this person's state")      # whose it is isn't known
    if not uid and action != "remove_content": raise HTTPException(400, "Nobody is named behind this. Look at it on its own admin page")
    if action == "warn":
        db.add(M.Notice(user_id=uid, kind="system", title="A heads-up from the LoopVib team",
                        body="Something you shared was reported and goes against House Rules. Please give them a read — repeat issues can lead to a suspension.", route="PageView", params={"slug": "house-rules"}))
        return f"warned {uid}"
    if action == "remove_content":
        ty, tid = t.target_type, t.target_id
        again = ty == "post"; told = lambda: t.category in ("child_safety", "legal_order") or RD.taken_down(db, uid, again)      # noqa: E731      not there: it could warn somebody who is being looked into
        if ty == "post": RD.take_post(db, db.get(M.Post, tid))
        elif ty == "message":
            m = db.get(M.ChatMsg, tid); m.deleted, m.text = True, ""
            from .taken_back import take_back; take_back(db, m.conv_id, [m.attachment])
        elif ty == "product": RD.product_off(db, db.get(M.Product, tid))
        elif ty == "hood": db.get(M.Town, tid).suspended = True
        elif ty in REPORT_TARGETS and REPORT_TARGETS[ty]["remove"]:
            from . import removed_content as B
            with B.recording(db) as seen: r = REPORT_TARGETS[ty]["remove"](db, tid)
            if r is None: raise HTTPException(404, f"{ty} not found")
            # a nameless note can't be appealed: staff of that group would learn who wrote it
            again = B.save(db, uid, info["label"], ty, a.id, seen, quiet=t.category in ("child_safety", "legal_order") or bool(REPORT_TARGETS[ty]["insiders"]))
            if not tid.startswith("brief:"): told()      # a brief tells its owner itself
            return r
        else: raise HTTPException(400, "remove_content needs a post, message, product, hood or a module target that supports removal")
        told(); return f"removed {ty}:{tid}"
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    if u.role in STAFF_ROLES: raise HTTPException(400, "Staff accounts can't be suspended from Speak Up")
    mark_suspended(db, u)
    u.suspended = True; u.token_version = (u.token_version or 0) + 1
    from .session_end import drop_tokens; drop_tokens(db, uid)
    from .routes_orbit import end_for; end_for(db, uid)
    return f"suspended {u.handle}"


def mark_suspended(db: Session, u: M.User):
    """R114 (41b78a9dc): every staff suspension sets settings.suspendedAt (the appeal window counts from it); settings read anew under lock first."""
    from .private_account import fresh_settings; fresh_settings(db, u)
    u.settings = {**(u.settings or {}), "suspendedAt": M.now_ms()}

@router.patch("/admin/speakup/{tid}")
def admin_patch(tid: str, b: TicketPatch, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    t = db.get(M.Ticket, tid)
    if not t: raise HTTPException(404, "Ticket not found")
    if not (b.status or b.note.strip() or b.action): raise HTTPException(400, "Nothing to change")
    if b.action and (rt := REPORT_TARGETS.get(t.target_type)) and rt.get("others_only") and t.reporter_id == a.id:
        audit(db, a.handle, "speakup.own_refused", f"{t.code} {b.action}"); db.commit()
        raise HTTPException(403, "Somebody else has to act on a report you filed yourself")
    try: refuse_sealed(db, t, a); RD.may_decide(db, a, t, (target_info(db, t) or {}).get("userId"))
    except HTTPException as e:      # a refused try on one's own report always leaves a trace, whichever check refused it
        if e.status_code == 403 and b.action and t.reporter_id == a.id: db.rollback(); audit(db, a.handle, "speakup.own_refused", f"{t.code} {b.action}"); db.commit()
        raise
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
    audit(db, a.handle, "speakup.update", f"{t.code} status={t.status}" + ((f" action={b.action}" if (REPORT_TARGETS.get(t.target_type) or {}).get("insiders") else f" action={b.action} ({did})") if did else "") + (" +note" if b.note.strip() else "")); db.commit()
    return ticket_json(db, t, True, a)
