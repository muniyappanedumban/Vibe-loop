"""Error desk (owner, 17 Dec): the same fault once, kept in the database with how often it came, until somebody solved it, and after that too.
observability.capture() stays as it is: a ring of the last 200 errors, so a failing server never waits for the database. keep() moves what is new from there into kv "fault": every minute
(alert loop) and whenever the page is opened. More than 200 errors within one minute are not all counted; the fault itself is still there. What is kept was cleaned of e-mails, numbers and tokens by scrub().
  GET  /admin/faults?source=&severity=&state=open|solved|all&days=&q=     (ops.read)
  POST /admin/faults/{id} {solved, note}                                  (ops.write)"""
import hashlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

router = APIRouter(tags=["error-desk"])
NS, MOST, DAYS = "fault", 3000, 60
PLACE = {"api": "Server", "job": "Background work", "service": "Outside service", "admin": "Admin", "web": "Web app", "mobile": "App", "website": "Website"}

def severity(e: dict) -> str:
    if e["source"] == "api" or e.get("fatal") == "True": return "high"
    return "medium" if e["source"] in ("job", "service", "admin") else "low"

def module(e: dict) -> str:
    """The first word of the address or page: /shop/orders -> shop. A background job and an outside service carry their own name."""
    if e["source"] == "job": return e["message"].split(":")[0][:40]
    p = [x for x in (e.get("path") or e.get("route") or "").lstrip("#/").split("/") if x]
    return (p[1] if len(p) > 1 and p[0] == "admin" else p[0])[:40].split("?")[0] if p else ""

def keep(db: Session) -> int:
    """New errors of the ring into the database. One at a time across all servers; an error is counted once, by its id."""
    ring = [e for e in O.recent(O.RING_MAX) if e.get("id")]
    if not ring: return 0
    mark = kv_lock(db, "fault_mark", "seen"); seen = set((mark.value or {}).get("ids") or []); new = [e for e in ring if e["id"] not in seen]
    if not new: db.rollback(); return 0
    for g in O.grouped(new):
        e = g["items"][0]; key = hashlib.sha256("\n".join(g["key"]).encode()).hexdigest()[:20]; r = kv_lock(db, NS, key); v = dict(r.value or {}); days = dict(v.get("days") or {})
        for x in g["items"]: d = O._ist_day(x["at"]); days[d] = days.get(d, 0) + 1
        back = bool(v.get("solved"))      # it came again after somebody solved it: open again, and it says so
        r.value = {**v, "source": e["source"], "message": e["message"], "stack": e.get("stack") or v.get("stack") or "", "where": e.get("path") or e.get("route") or "", "method": e.get("method"), "rid": e.get("rid") or v.get("rid") or "",
                   "version": e.get("version") or v.get("version"), "platform": e.get("platform") or v.get("platform"), "module": module(e), "severity": max((severity(e), v.get("severity") or "low"), key=("low", "medium", "high").index),
                   "first": v.get("first") or g["first"], "last": max(g["last"], v.get("last") or 0), "count": int(v.get("count", 0)) + g["count"], "days": dict(sorted(days.items())[-DAYS:]),
                   "solved": False, "back": back or bool(v.get("back")), "log": v.get("log") or []}
    mark.value = {"ids": [e["id"] for e in ring]}; db.commit(); return len(new)

def _out(r: M.KV) -> dict: return {"id": r.key, **r.value, "place": PLACE.get(r.value["source"], r.value["source"])}

@router.get("/admin/faults")
def faults(source: str = Query("", max_length=12), severity: Literal["", "high", "medium", "low"] = "", state: Literal["open", "solved", "all"] = "open", days: int = Query(30, ge=1, le=3650),
           q: str = Query("", max_length=120), a: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)):
    keep(db); from_ = M.now_ms() - days * 86_400_000; s = q.strip().lower()
    rows = [_out(r) for r in db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(M.KV.value["last"].as_float().desc()).limit(MOST))]
    inside = [x for x in rows if x["last"] >= from_ and (not source or x["source"] == source) and (not severity or x["severity"] == severity)
              and (not s or any(s in str(x.get(k) or "").lower() for k in ("message", "where", "module", "rid", "version", "stack", "id")))]
    out = [x for x in inside if state == "all" or bool(x["solved"]) == (state == "solved")]
    return {"items": out[:200], "more": max(0, len(out) - 200), "open": sum(1 for x in inside if not x["solved"]), "solved": sum(1 for x in inside if x["solved"]), "places": [{"id": k, "name": n} for k, n in PLACE.items()]}

class DoneIn(BaseModel):
    solved: bool; note: str = Field(default="", max_length=500)

@router.post("/admin/faults/{fid}")
def decide(fid: str, b: DoneIn, a: M.User = Depends(perm("ops.write")), db: Session = Depends(get_db)):
    if not db.get(M.KV, (NS, fid)): raise HTTPException(404, "No such fault")
    r = kv_lock(db, NS, fid); v = dict(r.value); note = O.scrub(b.note.strip(), 500)
    v |= {"solved": b.solved, "back": False if b.solved else v.get("back", False), "log": [*(v.get("log") or []), {"at": M.now_ms(), "by": a.handle, "solved": b.solved, "note": note}][-30:]}
    r.value = v; audit(db, a.handle, "fault.solved" if b.solved else "fault.open", f"{fid} {note}"[:300]); db.commit(); return _out(r)


# ---------------------------------------------------------------- next phase #19 Health board (owner 21 Dec; features.healthBoard OFF)
# Real counts only, from the faults kept above: per area (the first word of the address, as module() gives it) how many came each
# day, how many are open, and whether the last day is above the days before. Next to it, the switch changes of the same days
# (Switch Desk history), so staff can see "this switch changed, then that area got worse". Nothing is guessed or linked by itself.
@router.get("/admin/health-board")
def health_board(days: int = Query(7, ge=2, le=30), a: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, None, "healthBoard") is not True: raise HTTPException(404, "Not found")
    keep(db); now = M.now_ms(); span = [O._ist_day(now - i * 86_400_000) for i in range(days - 1, -1, -1)]; areas: dict[str, dict] = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(MOST)):
        v = r.value or {}; per = v.get("days") or {}
        if not any(per.get(d) for d in span): continue
        x = areas.setdefault(v.get("module") or "other", {"area": v.get("module") or "other", "open": 0, "high": 0, "byDay": dict.fromkeys(span, 0)})
        for d in span: x["byDay"][d] += int(per.get(d, 0))
        if not v.get("solved"): x["open"] += 1; x["high"] += v.get("severity") == "high"
    out = []
    for x in areas.values():
        c = list(x["byDay"].values()); before = c[:-1]; avg = sum(before) / len(before)
        out.append({**x, "total": sum(c), "rising": c[-1] > max(2, 2 * avg)})
    from .feature_registry import history
    since = now - days * 86_400_000
    changes = sorted(({"key": k, "kind": h.get("kind"), "at": h.get("at"), "by": h.get("byHandle"), "reason": h.get("reason")}
                      for k, rows in history(db).items() for h in rows if (h.get("at") or 0) >= since), key=lambda h: -(h["at"] or 0))[:100]
    return {"days": span, "areas": sorted(out, key=lambda x: (not x["rising"], -x["total"])), "changes": changes, "asOf": now,
            "note": "Counts of kept faults per area and day. Rising: the last day is over twice the days before (and over 2). Changes are listed, not blamed."}


from . import observability as O  # noqa: E402  last: observability takes this router while it loads, so whoever imports the error desk first needs the router to be there already
