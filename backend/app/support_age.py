"""R67 support ticket rules by age (audit row 62; vibeloop5, 13 Dec). Staff write up to 10 rules; a job applies them every 5 minutes
while features.supportAgeRules is on (OFF by default), and staff can run them once by hand.

  when "unanswered"   no staff member has answered yet, N hours after the person wrote   → do "raise" (priority one step up) or "escalate"
  when "waiting"      we asked the person something and N hours passed with no answer    → do "close" (the person is told and can reopen)

Each rule touches a ticket once (written into the ticket's history as {"ageRule": id}); nothing is deleted. Only support tickets
(support_desk.SUPPORT_CATS), never Speak Up reports, grievances or legal orders: those keep their own timers."""
import logging, re
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db, SessionLocal
from .config_resolver import BASE
from .feature_registry import META
from .security import audit
from .perms import perm
from .support_desk import SUPPORT_CATS, OPEN_STATES, NEXT, meta, _log, _notify
SUP = perm("support")      # its own guard, so the static staff check sees it

BASE["features"].setdefault("supportAgeRules", False)
META["supportAgeRules"] = ("core", "vibeloop5", "normal", [])
router = APIRouter(tags=["support"])
HOUR = 3_600_000
WHEN = {"unanswered": ("raise", "escalate"), "waiting": ("close",)}
RAISE = {"normal": "high", "high": "urgent"}
ID_RE = re.compile(r"^[a-z0-9_-]{1,24}$")


def rules(db: Session) -> list[dict]:
    r = db.get(M.KV, ("supportDesk", "ageRules")); return list((r.value or {}).get("rules", [])) if r else []


def clean(items) -> list[dict]:
    if not isinstance(items, list) or len(items) > 10: raise HTTPException(422, "Up to 10 rules")
    out, seen = [], set()
    for x in items:
        if not isinstance(x, dict): raise HTTPException(422, "Each rule is an object")
        rid, when, do, hrs = str(x.get("id") or ""), x.get("when"), x.get("do"), x.get("afterHours")
        if not ID_RE.match(rid) or rid in seen: raise HTTPException(422, "Each rule needs its own short id (a-z, 0-9, - or _)")
        if when not in WHEN or do not in WHEN[when]: raise HTTPException(422, f"Rule {rid}: that step is not possible for that kind of wait")
        if not isinstance(hrs, int) or isinstance(hrs, bool) or not 1 <= hrs <= 720: raise HTTPException(422, f"Rule {rid}: hours must be 1 to 720")
        seen.add(rid); out.append({"id": rid, "when": when, "afterHours": hrs, "do": do, "on": x.get("on") is not False})
    return out


def _answered(t: M.Ticket) -> bool: return any(h.get("by") for h in (t.history or [])[1:])
def _done(t: M.Ticket, rid: str) -> bool: return any(h.get("ageRule") == rid for h in (t.history or []))


def sweep(db: Session, now: int | None = None, limit: int = 500) -> dict:
    """Apply every rule that is on. Returns how many tickets each step touched."""
    now = now or M.now_ms(); rs = [r for r in rules(db) if r.get("on") is not False]; done = {"raised": 0, "escalated": 0, "closed": 0}
    if not rs: return done
    oldest = now - min(r["afterHours"] for r in rs) * HOUR
    q = select(M.Ticket).where(M.Ticket.category.in_(SUPPORT_CATS), M.Ticket.status.in_(OPEN_STATES), M.Ticket.at <= oldest).order_by(M.Ticket.at).limit(limit).with_for_update(skip_locked=True)
    for t in db.scalars(q):
        if meta(db, t.id).get("mergedInto"): continue
        for r in rs:
            if _done(t, r["id"]): continue
            if r["when"] == "unanswered" and not _answered(t) and t.status != "waiting" and now - t.at >= r["afterHours"] * HOUR:
                if r["do"] == "raise" and t.priority in RAISE:
                    t.priority = RAISE[t.priority]; _log(t, {"ageRule": r["id"], "note": f"No answer for {r['afterHours']} h: priority is now {t.priority}"}); done["raised"] += 1
                elif r["do"] == "escalate" and "escalated" in NEXT.get(t.status, set()):
                    t.status = "escalated"; _log(t, {"ageRule": r["id"], "status": "escalated", "note": f"No answer for {r['afterHours']} h: escalated"}); done["escalated"] += 1
            elif r["when"] == "waiting" and t.status == "waiting" and now - (t.updated_at or t.at) >= r["afterHours"] * HOUR:
                msg = "Closed because we did not hear back from you. You can reopen it if you still need help."
                t.status = "closed"; _log(t, {"ageRule": r["id"], "status": "closed", "public": msg}); _notify(db, t, msg); done["closed"] += 1
    if any(done.values()): audit(db, "system", "support.age_rules", " ".join(f"{k}={v}" for k, v in done.items()))
    db.commit(); return done


def run_if_on() -> dict | None:
    from .realtime import feature
    db = SessionLocal()
    try: return sweep(db) if feature(db, None, "supportAgeRules") is True else None
    finally: db.close()


def loop(stop, every_sec: float = 300.0):
    while not stop.wait(every_sec):
        try: run_if_on()
        except Exception: logging.getLogger("supportage").exception("support age rules failed")


def _on(db: Session):
    from .realtime import feature
    if feature(db, None, "supportAgeRules") is not True: raise HTTPException(404, "Not found")


@router.get("/admin/support/age-rules")
def get_rules(a: M.User = Depends(SUP), db: Session = Depends(get_db)): _on(db); return rules(db)


@router.put("/admin/support/age-rules")
def put_rules(items: list = Body(...), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    _on(db); rs = clean(items)
    db.merge(M.KV(ns="supportDesk", key="ageRules", value={"rules": rs})); audit(db, a.handle, "support.age_rules_set", f"{len(rs)} rules"); db.commit(); return rs


@router.post("/admin/support/age-rules/run")
def run_now(a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    _on(db); audit(db, a.handle, "support.age_rules_run", ""); return sweep(db)
