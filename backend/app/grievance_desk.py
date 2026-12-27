"""ADMIN-8 grievance/support desk extras on top of Speak Up (support perm, audited; no new tables).
  POST /admin/speakup/{tid}/assign     {handle|null}  assign to a staff member (kept in the ticket history)
  GET  /admin/speakup/queue            open tickets with assignee + SLA, ?mine=true, ?overdue=true
  GET  /admin/speakup/report?month=&months=   IT Rules 2021 Rule 4(1)(d)-style report for a month, or for up to 6 months ending with it (the
                                       half-yearly transparency report: counts only, nobody named). JSON, or format=csv; audited
  GET/PUT /admin/speakup/canned        canned replies [{id, title, text}] (max 50)"""
import csv, io
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .activity import IST
from .security import audit
from .perms import perm, STAFF_ROLES

router = APIRouter()
SUP = perm("support")


def assignee(t: M.Ticket) -> str | None:
    return next((x["assign"] for x in reversed(t.history or []) if "assign" in x), None)

class AssignIn(BaseModel): handle: str | None = Field(default=None, max_length=120)

@router.post("/admin/speakup/{tid}/assign")
def assign(tid: str, b: AssignIn, a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    t = db.get(M.Ticket, tid, with_for_update=True)
    if not t: raise HTTPException(404, "Ticket not found")
    h = None
    if b.handle:
        h = b.handle if b.handle.startswith("@") else "@" + b.handle
        u = db.scalar(select(M.User).where(M.User.handle == h))
        if not u or (u.role not in STAFF_ROLES and u.role != "owner"): raise HTTPException(400, "Assign to a staff member")
    was = assignee(t); t.history = [*(t.history or []), {"at": M.now_ms(), "assignedBy": a.handle, "assign": h}]; t.updated_at = M.now_ms()  # no "by": assigning is not an acknowledgement
    if h and h != was:
        from .support_desk import tell_helper
        tell_helper(db, t, "A ticket was given to you", but=a.handle)
    audit(db, a.handle, "speakup.assign", f"{t.code} → {h or 'nobody'}"); db.commit()
    return {"id": t.id, "code": t.code, "assignee": h}

@router.get("/admin/speakup/queue")
def queue(mine: bool = False, overdue: bool = False, limit: int = Query(200, ge=1, le=1000), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    from .routes_speakup import sla, DONE, PRIORITY_RANK
    out = []
    for t in db.scalars(select(M.Ticket).where(M.Ticket.status.not_in(DONE)).order_by(M.Ticket.at).limit(5000)):
        s = sla(t); who = assignee(t)
        if mine and who != a.handle: continue
        if overdue and not (s["ackOverdue"] or s["resolveOverdue"]): continue
        out.append({"id": t.id, "code": t.code, "category": t.category, "priority": t.priority, "status": t.status, "at": t.at, "assignee": who, "sla": s})
    out.sort(key=lambda x: (not (x["sla"]["ackOverdue"] or x["sla"]["resolveOverdue"]), PRIORITY_RANK.get(x["priority"], 9), x["sla"]["resolveDueAt"]))
    return out[:limit]

def _month(m: str) -> tuple[int, int]:
    """A month in India: what came in the first hours of 1 January is not counted in December (nor in the half-year of transparency.py)."""
    try: d = dt.datetime.strptime(m, "%Y-%m").replace(tzinfo=IST)
    except ValueError: raise HTTPException(400, "month is YYYY-MM")  # noqa: B904
    e = d.replace(year=d.year + (d.month == 12), month=d.month % 12 + 1)
    return int(d.timestamp() * 1000), int(e.timestamp() * 1000)

@router.get("/admin/speakup/report")
def report(month: str = Query(..., pattern=r"^\d{4}-\d{2}$"), format: str = Query("json", pattern="^(json|csv)$"), months: int = Query(1, ge=1, le=6), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    from .routes_speakup import sla
    s, e = _month(month); cats: dict = {}
    if months > 1: y, m = divmod(int(month[:4]) * 12 + int(month[5:]) - months, 12); s = _month(f"{y:04d}-{m + 1:02d}")[0]
    for t in db.scalars(select(M.Ticket).where(M.Ticket.at >= s, M.Ticket.at < e).execution_options(yield_per=1000)):   # R80: streamed, not all in memory
        x = sla(t); c = cats.setdefault(t.category, {"received": 0, "acknowledgedInTime": 0, "resolved": 0, "resolvedInTime": 0, "actioned": 0, "pending": 0})
        c["received"] += 1
        if x["ackAt"] and not x["ackOverdue"]: c["acknowledgedInTime"] += 1
        if x["resolvedAt"]:
            c["resolved"] += 1
            if not x["resolveOverdue"]: c["resolvedInTime"] += 1
        else: c["pending"] += 1
        if any(h.get("action") for h in t.history or []): c["actioned"] += 1
    tot = {k: sum(c[k] for c in cats.values()) for k in ("received", "acknowledgedInTime", "resolved", "resolvedInTime", "actioned", "pending")}
    audit(db, a.handle, "speakup.report", f"{month} {months}m {format}"); db.commit()
    if format == "csv":
        b = io.StringIO(); w = csv.writer(b); keys = list(tot); w.writerow(["category", *keys])
        for k, c in sorted(cats.items()): w.writerow([k, *(c[x] for x in keys)])
        w.writerow(["TOTAL", *(tot[x] for x in keys)])
        return Response(b.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="grievance-report-{month}.csv"'})
    return {"month": month, "months": months, "byCategory": cats, "totals": tot,
            "note": "Counts of complaints received and actioned in the month (IT Rules 2021, Rule 4(1)(d) monthly compliance report)."}

class Canned(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_-]{2,32}$"); title: str = Field(min_length=2, max_length=60); text: str = Field(min_length=2, max_length=1000)
    texts: dict[str, str] = Field(default_factory=dict, max_length=23)  # EM-07: the same reply in other languages {ta: …, hi: …}; `text` is the fallback
    on: bool = True                                                     # R67: a template can be switched off without deleting it

@router.get("/admin/speakup/canned")
def get_canned(a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("support", "canned")); return ((r.value if r else None) or {}).get("items", [])

@router.get("/admin/speakup/canned/history")
def canned_history(a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    """The templates, their version, and the last 20 earlier ones (newest first)."""
    r = db.get(M.KV, ("support", "canned")); v = (r.value if r else None) or {}; n = int(v.get("version") or 0)
    return {"version": n, "current": v.get("items", []), "earlier": [{"version": n - 1 - i, **h} for i, h in enumerate(v.get("history") or [])]}

@router.put("/admin/speakup/canned")
def put_canned(items: list[Canned], was: int | None = Query(None), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    """?was=<version the page loaded>: 409 instead of overwriting somebody else's newer one."""
    if len(items) > 50: raise HTTPException(400, "At most 50 canned replies")
    if len({i.id for i in items}) != len(items): raise HTTPException(400, "Duplicate id")
    v = [i.model_dump() for i in items]
    from .kvutil import kv_lock
    r = kv_lock(db, "support", "canned"); old = r.value or {}
    if was is not None and was != int(old.get("version") or 0): raise HTTPException(409, "Somebody changed the templates after you opened them. Nothing was saved: load the page again")
    hist = [{"at": M.now_ms(), "by": a.handle, "items": old.get("items", [])}, *(old.get("history") or [])][:20] if old.get("items") else (old.get("history") or [])
    ver = int(old.get("version") or 0) + 1                               # R67: versioned, the last 20 kept
    r.value = {"items": v, "version": ver, "history": hist}; audit(db, a.handle, "speakup.canned", f"v{ver} " + ",".join(i.id for i in items)[:280]); db.commit()
    return v
