"""EM-07 Vibe Desk · support tickets on top of Speak Up (one ticket system: speakup_tickets; no new tables).

A support ticket is a Speak Up ticket with a support category. What Speak Up lacked is added here:
  module (hush | glow), subject, department, rating, merge / related links  → KV ticketMeta:<id>
  the conversation (user ↔ staff replies, staff-only internal notes)       → entries in the ticket's history
  statuses: open (new) · assigned · reviewing (in progress) · waiting (for the user) · internal (waiting for our team) ·
            escalated · actioned (resolved) · closed · reopened                     — routes_speakup.STATUSES
User
  POST /support/tickets {module, category, subject, details, attachments}   own uploads only (images, documents, voice)
  GET  /support/tickets/{id}            the ticket + the public conversation (never internal notes)
  POST /support/tickets/{id}/reply (one that was resolved comes back by it) · /reopen (≤ 7 days after it was resolved or closed) · /escalate (open > 48 h, once)
  rating: Speak Up's POST /speakup/{id}/rate (#339) — read here for reports, not duplicated
Staff (support perm, audited)
  GET/PUT /admin/support/departments · GET/PUT /admin/support/routing (first matching rule wins: category / module / keyword)
  GET  /admin/support/queue?department=&status=
  POST /admin/support/tickets/{id}/reply {text | cannedId + lang, internal, waitForUser}
  POST /admin/support/tickets/{id}/set {status?, priority?, department?}
  POST /admin/support/tickets/{id}/merge {into} · /link {other}
  GET  /admin/support/reports.csv?days=   the same numbers as a file, without ticket texts (features.supportReportFile, OFF; audited)
  GET  /admin/support/reports?days=   per agent (resolved, first response, resolution time, rating), ratings, pending
Duplicate detection: a new ticket from the same person, same category, open in the last 7 days with a similar subject is
flagged `possibleDuplicateOf` (the person sees it, staff can merge). Canned replies (grievance_desk) take per-language
texts, so templates are multilingual. Privacy: a ticket holds only what the person sent; staff get no access to their
chats or Hush messages through it."""
import logging
import re
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from . import support_rules as SR
from .security import audit, current_user
from .perms import perm

BASE["features"].setdefault("liveSupport", False)
BASE["features"].setdefault("supportReportFile", False)      # R67 the support report as a file (staff)
BASE["features"].setdefault("ticketPhotos", False); __import__("app.feature_registry", fromlist=["META"]).META["ticketPhotos"] = ("core", "vibeloop8", "normal", [])      # 26 Dec UX gap 12: the app's "Add a screenshot" (the route always took own uploads)
log = logging.getLogger(__name__)
router = APIRouter()
SUP = perm("support")
REPORT_MAX = 20_000      # tickets one report reads, the newest first; the page and the file say when there were more
SUPPORT_CATS = ("account", "login", "payment", "ads_billing", "technical", "privacy_help", "feature_request", "feedback",
                "booking", "table", "food", "takeaway", "delivery", "ride", "driver", "restaurant", "vendor", "refund_help", "subscription", "catering")      # the second line: support_kinds.py, only with its switch
DAY = 86_400_000
REOPEN_DAYS = 7
ESCALATE_AFTER = 2 * DAY
OPEN_STATES = ("open", "assigned", "reviewing", "waiting", "internal", "escalated", "reopened")
# R67: the owner's names for the same statuses (one store; names on the wire). New · Open · Assigned · Waiting user · Waiting admin ·
# Escalated · Resolved · Closed (+ Reopened). The stored values stay; both forms are accepted by /set.
LABEL = {"open": "New", "reviewing": "Open", "assigned": "Assigned", "waiting": "Waiting user", "internal": "Waiting admin",
         "escalated": "Escalated", "actioned": "Resolved", "closed": "Closed", "reopened": "Reopened"}
FROM_LABEL = {v.lower(): k for k, v in LABEL.items()} | {"new": "open", "in progress": "reviewing", "resolved": "actioned"}
# Which status may follow which (staff): a closed ticket only reopens; nothing goes back to New.
NEXT = {"open": {"assigned", "reviewing", "waiting", "internal", "escalated", "actioned", "closed"},
        "assigned": {"reviewing", "waiting", "internal", "escalated", "actioned", "closed"},
        "reviewing": {"assigned", "waiting", "internal", "escalated", "actioned", "closed"},
        "waiting": {"reviewing", "assigned", "internal", "escalated", "actioned", "closed"},
        "internal": {"reviewing", "assigned", "waiting", "escalated", "actioned", "closed"},
        "escalated": {"reviewing", "assigned", "waiting", "internal", "actioned", "closed"},
        "actioned": {"closed", "reopened"}, "closed": {"reopened"},
        "reopened": {"assigned", "reviewing", "waiting", "internal", "escalated", "actioned", "closed"}}


def meta(db: Session, tid: str) -> dict:
    r = db.get(M.KV, ("ticketMeta", tid)); return dict((r.value if r else None) or {})

def _save_meta(db: Session, tid: str, m: dict): db.merge(M.KV(ns="ticketMeta", key=tid, value=m))

def metas(db: Session, ids: list[str]) -> dict[str, dict]:
    return {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == "ticketMeta", M.KV.key.in_(ids or [""])))}

def _words(s: str) -> set[str]: return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(w) > 2}

def similar(a: str, b: str) -> bool:
    x, y = _words(a), _words(b)
    return bool(x and y) and (x == y or len(x & y) / len(x | y) >= 0.6)

def _settings(db: Session, key: str, default):
    r = db.get(M.KV, ("supportDesk", key)); return (r.value if r else None) or default

def route(db: Session, category: str, module: str, text: str) -> str | None:
    t = text.lower()
    for r in _settings(db, "routing", {"rules": []})["rules"]:
        if not r.get("department") or r.get("on") is False: continue
        if r.get("category") and r["category"] != category: continue
        if r.get("module") and r["module"] != module: continue
        if r.get("keyword") and r["keyword"].lower() not in t: continue
        return r["department"]
    return None

def _thread(t: M.Ticket, staff: bool) -> list[dict]:
    return [{"at": h["at"], "from": h.get("from"), "by": h.get("by") if staff else None, "text": h.get("msg"), "attachments": h.get("attachments") or [],
             **({"internal": True} if h.get("internal") else {})} for h in (t.history or []) if "msg" in h and (staff or not h.get("internal"))]

def rating(t: M.Ticket) -> dict | None:
    """Ratings are Speak Up's own (POST /speakup/{id}/rate, #339): a history entry {rating, ratingNote}. Read, never duplicated."""
    r = next((h for h in reversed(t.history or []) if "rating" in h), None)
    return {"stars": r["rating"], "note": r.get("ratingNote", ""), "at": r["at"]} if r else None

def live(db: Session, t: M.Ticket, department: str | None) -> bool:
    """EM-06-025 live chat: an open ticket during support hours is a conversation that both sides see grow. features.liveSupport is OFF."""
    from .help_center import availability
    from .realtime import feature
    return t.status in OPEN_STATES and feature(db, None, "liveSupport") is True and availability(db, department)["status"] in ("available", "limited")

def view(db: Session, t: M.Ticket, staff: bool = False) -> dict:
    from .routes_speakup import ticket_json
    m = meta(db, t.id)
    out = {**ticket_json(db, t, staff), "module": m.get("module"), "subject": m.get("subject"), "department": m.get("department"),
           "rating": rating(t), **({"campaign": m["campaign"]} if m.get("campaign") else {}), "mergedInto": m.get("mergedInto"), "related": m.get("related", []), "possibleDuplicateOf": m.get("possibleDuplicateOf"),
           "conversation": _thread(t, staff), "statusLabel": LABEL.get(t.status, t.status),
           "live": not m.get("mergedInto") and live(db, t, m.get("department"))}
    out.update(__import__("app.support_kinds", fromlist=["x"]).extra(db, t, m, staff))      # what it is about, and for staff the short text (supportKinds)
    if staff:
        from .routes_speakup import sla
        from .grievance_desk import assignee
        out["tags"] = m.get("tags", []); out["personFirst"] = m.get("personFirst") is True
        out["sla"] = sla(t); out["assignee"] = assignee(t)        # the Speak Up SLA and assignment, reused (one ticket system)
    return out

def _log(t: M.Ticket, entry: dict):
    t.history = [*(t.history or []), {"at": M.now_ms(), **entry}]; t.updated_at = M.now_ms()

SAID = {"waiting": "Support needs something from you", "actioned": "Your request is solved", "closed": "Your request is closed"}      # our own words for a status ("reviewing") say nothing to people

def _notify(db: Session, t: M.Ticket, body: str):
    """A tap opens the ticket itself, where the person can answer."""
    db.add(M.Notice(user_id=t.reporter_id, kind="system", title=f"{SAID.get(t.status, 'Support answered you')} ({t.code})", body=body[:300], route="SupportTicket", params={"id": t.id}))

def tell_helper(db: Session, t: M.Ticket, title: str, but: str | None = None) -> None:
    """The staff member who has this ticket hears about it. but: who did it themselves."""
    from .grievance_desk import assignee
    if not (h := assignee(t)) or h == but: return
    if (u := db.scalar(select(M.User).where(M.User.handle == h))) and not u.suspended:
        db.add(M.Notice(user_id=u.id, kind="system", title=f"{title} ({t.code})", body=f"{(meta(db, t.id).get('subject') or 'A report')[:120]}. Open the admin console.", route="Notifications"))

def _attachments(db: Session, u: M.User, urls: list[str]) -> list[str]:
    from .routes_speakup import own_attachments
    if any(not re.match(r"^/media/[\w.-]+$", x) for x in urls): raise HTTPException(400, "Attach files you uploaded (images, documents or a voice note)")
    own_attachments(db, u, urls)
    return urls


# ---------------- user ----------------
class NewIn(BaseModel):
    module: Literal["hush", "glow"]; category: Literal[SUPPORT_CATS]  # type: ignore[valid-type]
    subject: str = Field(min_length=4, max_length=120); details: str = Field(min_length=10, max_length=2000)
    attachments: list[str] = Field(default_factory=list, max_length=10); about: dict | None = None      # {type, id}: support_kinds.About

@router.post("/support/tickets")
def create(b: NewIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_speakup import gate, new_code
    from .ratelimit import enforce_write, client_ip
    gate(db, u); enforce_write("report", u.id, client_ip(req))
    from . import support_kinds as K
    K.door(db, u, b.category); thing = K.check(db, u, K.About(**b.about) if b.about else None) if K.on(db, u) else None
    att = _attachments(db, u, b.attachments)
    now = M.now_ms()
    dup = None
    for t in db.scalars(select(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.category == b.category, M.Ticket.status.in_(OPEN_STATES), M.Ticket.at >= now - 7 * DAY)):
        if similar(meta(db, t.id).get("subject", ""), b.subject): dup = t; break
    t = M.Ticket(code=new_code(db), reporter_id=u.id, category=b.category, target_type="none", target_id=None, details=b.details.strip(), evidence=att,
                 priority="high" if b.category in ("payment", "ads_billing", "login", "refund_help") else "normal", status="open", at=now, updated_at=now,
                 history=[{"at": now, "status": "open", "public": "We got it. Your ticket is in the queue."}])
    db.add(t); db.flush()
    text = f"{b.subject} {b.details}"
    from .realtime import feature
    if feature(db, None, "supportRules"):      # R67: staff-made rules; what sounds like danger goes to a person first
        x = SR.apply(_settings(db, "routing", {"rules": []})["rules"], b.category, b.module, text)
        m = {"module": b.module, "subject": b.subject.strip(), "department": x["department"], **({"tags": x["tags"]} if x["tags"] else {}), **({"personFirst": True} if x["personFirst"] else {})}
        if x["personFirst"]: t.priority = "urgent"
        elif x["high"] and t.priority == "normal": t.priority = "high"
    else: m = {"module": b.module, "subject": b.subject.strip(), "department": route(db, b.category, b.module, text)}
    if dup: m["possibleDuplicateOf"] = dup.code
    if thing: m["about"] = thing
    K.start(db, t, m)
    _save_meta(db, t.id, m)
    if t.priority != "urgent" and not m.get("personFirst"):      # RAJI's own first line (admin: RAJI, Super agent; off by default). No "by": it never counts as a staff answer, so the timers keep running
        try:
            from .rji_support import first_reply
            with db.begin_nested(): said = first_reply(db, u, b.category, b.module, m.get("department"), f"{b.subject.strip()}. {b.details.strip()}" if not b.details.startswith("[asked RAJI first]") else b.details)
            if said: _log(t, {"from": "raji", "msg": said})
        except Exception: log.exception("raji first reply failed")      # a ticket is never lost because of it
    audit(db, u.handle, "support.create", f"{t.code} {b.module}/{b.category}" + (f" dup?{dup.code}" if dup else "")); db.commit()
    return view(db, t)

def _own(db: Session, u: M.User, tid: str, lock: bool = True) -> M.Ticket:
    t = db.get(M.Ticket, tid, with_for_update=lock)
    if not t or t.reporter_id != u.id: raise HTTPException(404, "Ticket not found")
    return t

@router.get("/support/tickets/{tid}")
def get_one(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return view(db, _own(db, u, tid, lock=False))      # read every few seconds in a live chat: never waits for a write

class ReplyIn(BaseModel): text: str = Field(min_length=1, max_length=2000); attachments: list[str] = Field(default_factory=list, max_length=5)

@router.post("/support/tickets/{tid}/reply")
def reply(tid: str, b: ReplyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _own(db, u, tid)
    if t.status == "closed" or meta(db, t.id).get("mergedInto"): raise HTTPException(409, "This ticket is closed — reopen it or open a new one")
    again = t.status == "actioned"      # "Resolved. If it isn't, reply": the answer brings the ticket back, or nobody would ever read it
    if again: _in_time(db, t)
    files = _attachments(db, u, b.attachments); last = next((h for h in reversed(t.history or []) if h.get("msg") and not h.get("internal")), {})
    _log(t, {"from": "user", "msg": b.text.strip(), "attachments": files})
    if again: t.status = "reopened"; _log(t, {"from": "user", "status": "reopened", "public": "You answered, so this ticket is open again."}); audit(db, u.handle, "support.reopen", f"{t.code} by an answer")
    elif t.status == "waiting": t.status = "reviewing"
    if again or last.get("from") != "user": tell_helper(db, t, "A person answered on your ticket")      # once until staff write again, not for every line
    db.commit(); return view(db, t)

def _done_at(t: M.Ticket) -> int | None:
    return next((h["at"] for h in reversed(t.history or []) if h.get("status") in ("actioned", "closed")), None)

def _in_time(db: Session, t: M.Ticket) -> None:
    from .user_app import setting as _st
    days = int(_st(db, "limits.supportReopenDays") or REOPEN_DAYS)   # R96: admin value
    if (M.now_ms() - (_done_at(t) or 0)) > days * DAY: raise HTTPException(409, f"Tickets can be reopened within {days} days — open a new one")

@router.post("/support/tickets/{tid}/reopen")
def reopen(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _own(db, u, tid)
    if t.status not in ("actioned", "closed") or meta(db, t.id).get("mergedInto"): raise HTTPException(409, "Only resolved or closed tickets can be reopened")
    _in_time(db, t)
    t.status = "reopened"; _log(t, {"from": "user", "status": "reopened", "public": "You reopened this ticket."}); tell_helper(db, t, "A person opened your ticket again")
    audit(db, u.handle, "support.reopen", t.code); db.commit(); return view(db, t)

@router.post("/support/tickets/{tid}/escalate")
def escalate(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _own(db, u, tid); m = meta(db, t.id)
    if t.status not in OPEN_STATES or t.status == "escalated": raise HTTPException(409, "Only open tickets can be escalated")
    if m.get("escalatedAt"): raise HTTPException(409, "Already escalated once")
    if M.now_ms() - t.at < ESCALATE_AFTER: raise HTTPException(409, "You can escalate if it's still unresolved after 48 hours")
    t.status, t.priority = "escalated", "high" if t.priority == "normal" else t.priority
    m["escalatedAt"] = M.now_ms(); _save_meta(db, t.id, m); __import__("app.support_kinds", fromlist=["x"]).higher(db, t)
    _log(t, {"from": "user", "status": "escalated", "public": "Escalated to a senior member of the team."})
    audit(db, u.handle, "support.escalate", t.code); db.commit(); return view(db, t)

# ---------------- staff ----------------
class Dept(BaseModel): id: str = Field(pattern=r"^[a-z0-9_-]{2,30}$"); name: str = Field(min_length=2, max_length=60)
class Rule(BaseModel):
    department: str | None = Field(default=None, max_length=30); category: str | None = Field(default=None, max_length=16)
    module: Literal["hush", "glow"] | None = None; keyword: str | None = Field(default=None, min_length=2, max_length=40)
    tags: list[Annotated[str, Field(pattern=r"^[a-z0-9-]{2,24}$")]] = Field(default_factory=list, max_length=5); priority: Literal["high"] | None = None; on: bool = True   # support_rules.py

@router.get("/admin/support/departments")
def get_depts(a: M.User = Depends(SUP), db: Session = Depends(get_db)): return _settings(db, "departments", {"items": []})["items"]

@router.put("/admin/support/departments")
def put_depts(items: list[Dept], a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    if len(items) > 30 or len({d.id for d in items}) != len(items): raise HTTPException(400, "Up to 30 departments with unique ids")
    db.merge(M.KV(ns="supportDesk", key="departments", value={"items": [d.model_dump() for d in items]}))
    audit(db, a.handle, "support.departments", ",".join(d.id for d in items)); db.commit(); return get_depts(a, db)

@router.get("/admin/support/routing")
def get_routing(a: M.User = Depends(SUP), db: Session = Depends(get_db)): return _settings(db, "routing", {"rules": []})["rules"]

@router.put("/admin/support/routing")
def put_routing(rules: list[Rule], a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    known = {d["id"] for d in _settings(db, "departments", {"items": []})["items"]}
    if len(rules) > 100 or any(r.department and r.department not in known for r in rules): raise HTTPException(400, "Rules must point at existing departments (max 100)")
    if any(not (r.department or r.tags or r.priority) for r in rules): raise HTTPException(400, "Each rule needs a department, a tag or a priority")
    old, new = get_routing(a, db), [r.model_dump() for r in rules]
    db.merge(M.KV(ns="supportDesk", key="routing", value={"rules": new}))
    for what, rule in SR.changes(old, new): audit(db, a.handle, f"support.rule.{what}", rule)      # every changed rule, in words
    audit(db, a.handle, "support.routing", f"{len(rules)} rules"); db.commit(); return get_routing(a, db)

@router.get("/admin/support/queue")
def queue(department: str | None = None, status: str | None = None, limit: int = Query(200, ge=1, le=1000), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    from .grievance_desk import assignee
    q = select(M.Ticket).where(M.Ticket.category.in_(SUPPORT_CATS)).order_by(M.Ticket.updated_at.desc()).limit(2000)
    q = q.where(M.Ticket.status == status) if status else q.where(M.Ticket.status.in_(OPEN_STATES))
    # urgent tickets are read on their own: one that has waited long can't drop out behind 2,000 newer ones
    rows = list({t.id: t for t in [*db.scalars(q.where(M.Ticket.priority == "urgent")), *db.scalars(q)]}.values()); ms = metas(db, [t.id for t in rows])
    if department: rows = [t for t in rows if ms.get(t.id, {}).get("department") == department or ms.get(t.id, {}).get("personFirst")]   # shown to every department
    from .routes_speakup import sla, target_info
    if a.role != "owner": rows = [t for t in rows if not t.target_id or (target_info(db, t) or {}).get("userId") != a.id]      # a report about themselves
    rows.sort(key=lambda t: not ms.get(t.id, {}).get("personFirst"))        # a person looks at these first
    return [{"id": t.id, "tags": ms.get(t.id, {}).get("tags", []), "personFirst": ms.get(t.id, {}).get("personFirst") is True, "ticket": t.code, "status": t.status, "statusLabel": LABEL.get(t.status, t.status), "sla": sla(t), "priority": t.priority, "category": t.category, "module": ms.get(t.id, {}).get("module"),
             "subject": ms.get(t.id, {}).get("subject"), "department": ms.get(t.id, {}).get("department"), "assignee": assignee(t),
             "possibleDuplicateOf": ms.get(t.id, {}).get("possibleDuplicateOf"), "updatedAt": t.updated_at} for t in rows[:limit]]

def _ticket(db: Session, tid: str, a: M.User | None = None) -> M.Ticket:      # a: who wants to change it
    t = db.get(M.Ticket, tid, with_for_update=True)
    if not t: raise HTTPException(404, "Ticket not found")
    if a:
        from .routes_speakup import refuse_sealed; refuse_sealed(db, t, a)
    return t

@router.get("/admin/support/tickets/{tid}/view")
def staff_view(tid: str, a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    t = db.get(M.Ticket, tid)
    if not t: raise HTTPException(404, "Ticket not found")
    return view(db, t, True)

class StaffReplyIn(BaseModel):
    text: str | None = Field(default=None, max_length=2000); cannedId: str | None = Field(default=None, max_length=32)
    lang: str = Field(default="en", max_length=5); internal: bool = False; waitForUser: bool = False
    reasonId: str | None = Field(default=None, max_length=32)      # R67: why (from the admin's reasons list), kept with the reply


def fill(text: str, t: M.Ticket, db: Session, a: M.User) -> str:
    """Placeholders in a template: {name} {ticket} {agent} {status}. Unknown ones stay as written; nothing else is looked up."""
    who = db.get(M.User, t.reporter_id) if t.reporter_id else None
    vals = {"name": (who.name.split()[0] if who and who.name else "there"), "ticket": t.code, "agent": a.name.split()[0] if a.name else "our team", "status": LABEL.get(t.status, t.status)}
    return re.sub(r"\{(name|ticket|agent|status)\}", lambda m: vals[m.group(1)], text)

@router.post("/admin/support/tickets/{tid}/reply")
def staff_reply(tid: str, b: StaffReplyIn, a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    t = _ticket(db, tid, a); text = (b.text or "").strip()
    if b.cannedId:
        from .grievance_desk import get_canned
        c = next((x for x in get_canned(a, db) if x["id"] == b.cannedId), None)
        if not c: raise HTTPException(404, "No such canned reply")
        if c.get("on") is False: raise HTTPException(409, "That reply template is switched off")
        text = fill(((c.get("texts") or {}).get(b.lang) or c["text"]).strip(), t, db, a)
    if b.reasonId:
        rs = {r["id"] for r in _settings(db, "reasons", {"items": []})["items"] if r.get("on", True)}
        if b.reasonId not in rs: raise HTTPException(400, "Pick one of the reasons")
    if not text: raise HTTPException(400, "Write a reply or pick a canned one")
    _log(t, {"by": a.handle, "from": "staff", "msg": text, **({"internal": True} if b.internal else {}), **({"reason": b.reasonId} if b.reasonId else {}),
             **({"template": b.cannedId} if b.cannedId else {})})
    if not b.internal:
        if b.waitForUser: t.status = "waiting"
        elif t.status in ("open", "assigned", "reopened"): t.status = "reviewing"
        _notify(db, t, text)
    audit(db, a.handle, "support.reply", f"{t.code} {'internal' if b.internal else 'public'}"); db.commit(); return view(db, t, True)

class SetIn(BaseModel):
    status: str | None = Field(default=None, max_length=20)    # a stored status or the owner's name for it (LABEL)
    priority: Literal["urgent", "high", "normal"] | None = None; department: str | None = Field(default=None, max_length=30)

@router.post("/admin/support/tickets/{tid}/set")
def staff_set(tid: str, b: SetIn, a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    t = _ticket(db, tid, a); m = meta(db, t.id); ch = []
    if b.department is not None:
        if b.department and b.department not in {d["id"] for d in _settings(db, "departments", {"items": []})["items"]}: raise HTTPException(400, "Unknown department")
        m["department"] = b.department or None; _save_meta(db, t.id, m); ch.append(f"department={b.department}")
    if b.priority and b.priority != t.priority: t.priority = b.priority; ch.append(f"priority={b.priority}")
    st = (b.status or "").strip()
    st = st if st in LABEL else FROM_LABEL.get(st.lower(), "") if st else ""
    if b.status and not st: raise HTTPException(422, "Unknown status")
    if st and st != t.status and st not in NEXT.get(t.status, set()): raise HTTPException(409, f"A ticket that is {LABEL.get(t.status, t.status)} can't become {LABEL[st]}")
    if st and st != t.status:
        t.status = st; ch.append(f"status={st}")
        msg = {"actioned": "Resolved. If it isn't, reply or reopen within 7 days.", "closed": "Closed.", "waiting": "We need something from you — please reply."}.get(st)
        _log(t, {"by": a.handle, "status": st, **({"public": msg} if msg else {})})
        if st == "escalated": __import__("app.support_kinds", fromlist=["x"]).higher(db, t)
        if msg: _notify(db, t, msg)
    if not ch: raise HTTPException(400, "Nothing to change")
    t.updated_at = M.now_ms(); audit(db, a.handle, "support.set", f"{t.code} {' '.join(ch)}"); db.commit(); return view(db, t, True)

class MergeIn(BaseModel): into: str = Field(max_length=40)

@router.post("/admin/support/tickets/{tid}/merge")
def merge(tid: str, b: MergeIn, a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    src, dst = _ticket(db, tid, a), _ticket(db, b.into, a)
    if src.id == dst.id or src.reporter_id != dst.reporter_id: raise HTTPException(400, "Merge only two different tickets from the same person")
    if meta(db, dst.id).get("mergedInto"): raise HTTPException(400, "That ticket was itself merged")
    ms = meta(db, src.id); ms["mergedInto"] = dst.code; _save_meta(db, src.id, ms)
    src.status = "closed"; _log(src, {"by": a.handle, "status": "closed", "public": f"Merged into {dst.code} — we'll continue there."})
    _log(dst, {"by": a.handle, "from": "staff", "internal": True, "msg": f"Merged {src.code} into this ticket: {src.details[:300]}"})
    _notify(db, src, f"Merged into {dst.code} — we'll continue there.")
    audit(db, a.handle, "support.merge", f"{src.code} -> {dst.code}"); db.commit(); return view(db, dst, True)

class LinkIn(BaseModel): other: str = Field(max_length=40)

@router.post("/admin/support/tickets/{tid}/link")
def link(tid: str, b: LinkIn, a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    x, y = _ticket(db, tid), _ticket(db, b.other)
    if x.id == y.id: raise HTTPException(400, "Pick another ticket")
    for p, q in ((x, y), (y, x)):
        m = meta(db, p.id); m["related"] = sorted(set(m.get("related", [])) | {q.code}); _save_meta(db, p.id, m)
    audit(db, a.handle, "support.link", f"{x.code} <-> {y.code}"); db.commit(); return view(db, x, True)

@router.get("/admin/support/reports")
def reports(days: int = Query(30, ge=1, le=365), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    from .grievance_desk import assignee
    since = M.now_ms() - days * DAY
    rows = list(db.scalars(select(M.Ticket).where(M.Ticket.category.in_(SUPPORT_CATS), M.Ticket.at >= since).order_by(M.Ticket.at.desc()).limit(REPORT_MAX + 1)))
    more = len(rows) > REPORT_MAX; rows = rows[:REPORT_MAX]
    ms = metas(db, [t.id for t in rows]); agents: dict[str, dict] = {}; stars = []; pending: dict[str, int] = {}
    low: list[dict] = []
    for t in rows:
        m = ms.get(t.id, {})
        if t.status in OPEN_STATES: k = m.get("department") or "unrouted"; pending[k] = pending.get(k, 0) + 1
        if (r := rating(t)):
            stars.append(r["stars"])
            if r["stars"] <= 2: low.append({"id": t.id, "ticket": t.code, "stars": r["stars"], "note": r["note"], "category": t.category, "subject": m.get("subject")})
        who = assignee(t) or next((h["by"] for h in (t.history or []) if h.get("from") == "staff"), None)
        if not who: continue
        g = agents.setdefault(who, {"agent": who, "tickets": 0, "resolved": 0, "firstResponseMs": [], "resolutionMs": [], "ratings": []})
        g["tickets"] += 1
        fr = next((h["at"] for h in (t.history or []) if h.get("from") == "staff" and not h.get("internal")), None)
        if fr: g["firstResponseMs"].append(fr - t.at)
        if (d := _done_at(t)): g["resolved"] += 1; g["resolutionMs"].append(d - t.at)
        if (r := rating(t)): g["ratings"].append(r["stars"])
    avg = lambda v: round(sum(v) / len(v)) if v else None  # noqa: E731
    from .realtime import feature
    return {"days": days, "file": feature(db, a, "supportReportFile"), "onlyNewest": REPORT_MAX if more else None, "tickets": len(rows), "pendingByDepartment": pending, "lowRatings": low[:100],
            "csat": {"ratings": len(stars), "average": round(sum(stars) / len(stars), 2) if stars else None, "distribution": {s: stars.count(s) for s in range(1, 6)}},
            "agents": [{"agent": g["agent"], "tickets": g["tickets"], "resolved": g["resolved"], "avgFirstResponseMs": avg(g["firstResponseMs"]),
                        "avgResolutionMs": avg(g["resolutionMs"]), "avgRating": round(sum(g["ratings"]) / len(g["ratings"]), 2) if g["ratings"] else None}
                       for g in sorted(agents.values(), key=lambda g: -g["resolved"])]}

@router.get("/admin/support/reports.csv")
def reports_csv(days: int = Query(30, ge=1, le=365), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    from .routes_admin_extras import _csv
    r = reports(days, a, db)
    if not r["file"]: raise HTTPException(404, "Not available")
    hours = lambda ms: None if ms is None else round(ms / 3_600_000, 1)  # noqa: E731
    rows = [["All tickets", "", r["tickets"], None, None, None, r["csat"]["average"]],
            *(["Waiting, by department", k, n, None, None, None, None] for k, n in sorted(r["pendingByDepartment"].items())),
            *(["Staff member", g["agent"], g["tickets"], g["resolved"], hours(g["avgFirstResponseMs"]), hours(g["avgResolutionMs"]), g["avgRating"]] for g in r["agents"])]
    if r["onlyNewest"]: rows.append([f"Only the newest {r['onlyNewest']} tickets are counted", "", None, None, None, None, None])
    audit(db, a.handle, "support.report_export", f"{days} days, {len(rows)} rows"); db.commit()
    return _csv(rows, ["part", "name", "tickets", "resolved", "first_reply_hours", "resolution_hours", "rating_of_5"], f"loopvib-support-{days}-days.csv")



# ---------------- R67 reasons list (on/off, per language) ----------------
class Reason(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_-]{2,32}$"); label: str = Field(min_length=2, max_length=60)
    labels: dict[str, str] = Field(default_factory=dict, max_length=23); on: bool = True


@router.get("/admin/support/reasons")
def get_reasons(a: M.User = Depends(SUP), db: Session = Depends(get_db)): return _settings(db, "reasons", {"items": []})["items"]


@router.put("/admin/support/reasons")
def put_reasons(items: list[Reason], a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    if len(items) > 100 or len({i.id for i in items}) != len(items): raise HTTPException(400, "At most 100 reasons, each id once")
    v = [i.model_dump() for i in items]; db.merge(M.KV(ns="supportDesk", key="reasons", value={"items": v}))
    audit(db, a.handle, "support.reasons", ",".join(i.id for i in items)[:300]); db.commit(); return v
