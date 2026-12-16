"""RAJI Daily Brief (R192, owner 12 Dec preview #2): one read that answers "RAJI, what's my day?".
features.rjiBrief OFF by default; admin + the person's own RAJI switch both gate it. Read-only: it only
aggregates RAJI-owned stores the person already has — the inbox of drafted replies (rji_auto), their
reminders/tasks (rji_auto), and RAJI Shield flags (rji_shield). No new data, nothing invented, no model call."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("rjiBrief", False); META["rjiBrief"] = ("core", "vibeloop-rji", "low", ["rji"])
router = APIRouter(tags=["rji"])
NS = "rji"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DAY_MS = 86_400_000


def _doc(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return (r.value or {}) if r and isinstance(r.value, dict) else {}


@router.get("/rji/brief")
def brief(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rjiBrief") is not True: raise HTTPException(404, "Not available")
    now = M.now_ms()
    end_today = int(dt.datetime.now(IST).replace(hour=23, minute=59, second=59, microsecond=0).timestamp() * 1000)

    tasks = [x for x in (_doc(db, f"tasks:{u.id}").get("items") or []) if x.get("status") == "waiting"]
    due_today = sorted((x for x in tasks if isinstance(x.get("dueAt"), int) and x["dueAt"] <= end_today), key=lambda z: z.get("dueAt") or 0)
    overdue = [x for x in tasks if isinstance(x.get("dueAt"), int) and x["dueAt"] < now]
    inbox = [x for x in (_doc(db, f"inbox:{u.id}").get("items") or []) if x.get("status") == "waiting"]
    asks = [x for x in inbox if x.get("kind") == "ask"]; inbox = [x for x in inbox if x.get("kind") != "ask"]      # raji_yes: requests, not messages
    flags = [x for x in (_doc(db, f"shield:{u.id}").get("items") or []) if isinstance(x.get("at"), int) and now - x["at"] < DAY_MS]

    bits = []
    if asks: bits.append(f"{len(asks)} request{'s' if len(asks) != 1 else ''} waiting for your yes")
    if inbox: bits.append(f"{len(inbox)} message{'s' if len(inbox) != 1 else ''} waiting for a reply")
    if due_today: bits.append(f"{len(due_today)} reminder{'s' if len(due_today) != 1 else ''} due today")
    if overdue: bits.append(f"{len(overdue)} overdue")
    if flags: bits.append(f"{len(flags)} safety flag{'s' if len(flags) != 1 else ''}")
    line = "Here's your day: " + ("; ".join(bits) + "." if bits else "nothing pending — you're all caught up.")

    def _task(x):
        return {"id": x.get("id"), "action": x.get("action"), "dueAt": x.get("dueAt"), "text": (x.get("payload") or {}).get("text")}
    return {
        "line": line,
        "inboxWaiting": len(inbox), "tasksDueToday": len(due_today), "tasksOverdue": len(overdue), "shieldFlags": len(flags),
        "top": {
            "inbox": [{"id": x.get("id"), "from": x.get("from"), "kind": x.get("kind"), "preview": (x.get("draft") or x.get("heard") or "")[:80]} for x in inbox[:3]],
            "tasks": [_task(x) for x in due_today[:3]],
            "shield": [{"id": x.get("id"), "kind": x.get("kind"), "level": x.get("level"), "why": (x.get("why") or [])[:2]} for x in flags[:3]],
        },
    }
