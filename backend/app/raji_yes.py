"""One clear yes, with a receipt (RAJI page sample 3, owner's yes 16 Dec). Extends the RAJI inbox; switch rjiYes, OFF.

A yes is bound to what the person saw: the words, the place, the cost and an end time. `fp` is the mark of exactly that. The app sends it back with the yes;
when anything is different by then, nothing happens and the new version is shown. After the end time the request is closed.

ANOTHER PART ASKS LIKE THIS (nothing else to build, the inbox page shows it):
    from .raji_yes import register, ask
    register("post", "autoPost", "Post to Glow", look, run, edit)      # once, at import. "autoPost" = the RAJI feature in rji_ai.CATALOGUE whose gate runs again at the yes
    ask(db, u, "post", {"draftId": d.id})                               # puts it in the person's inbox; the caller commits. Asking twice for the same thing gives the same request
look(db, u, payload) -> {"words": str, "where": str, "costPaise": int}   read NOW from the real thing; raise HTTPException when it is gone or no longer theirs
run(db, u, payload) -> str                                               does it through the ordinary path and its checks, does NOT commit; a short result for the receipt
edit(db, u, payload, words) -> payload                                   optional: the person changed the words

A request never pays: a cost is shown, and run may only bring the person to the ordinary payment page.
Before run starts, the request is marked "doing" and saved. If the server stops in the middle it is never done a second time: the person sees "not sure".
KV ("rji", "inbox:<uid>") items kind "ask"; KV ("rji", "receipts:<uid>") the last RECEIPTS; KV ("rji", "yes") {hours}; KV ("rji", "yestime:<uid>") {hours}."""
import copy, hashlib, json, logging
from typing import Callable, NamedTuple
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

log = logging.getLogger("vibeloop.rji")
router = APIRouter(tags=["rji-yes"])
SWITCH, NS, RECEIPTS, HOURS, UNSURE_MS = "rjiYes", "rji", 100, 24, 5 * 60_000
BASE["features"].setdefault(SWITCH, False)
META[SWITCH] = ("rji", "vibeloop3", "medium", ["rji"])
CHANGED = "Something changed since you looked. Please read it again."
ENDED = "This request has ended. Ask RAJI again if you still want it."


class Kind(NamedTuple):
    fid: str; title: str; look: Callable; run: Callable; edit: Callable | None

KINDS: dict[str, Kind] = {}

def register(kind: str, fid: str, title: str, look: Callable, run: Callable, edit: Callable | None = None) -> None:
    from .rji_ai import CATALOGUE
    if fid not in CATALOGUE: raise ValueError(f"unknown RAJI feature {fid}")
    KINDS[kind] = Kind(fid, title, look, run, edit)


def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    from .rji_ai import on_for
    return on_for(db, u) and feature(db, u, "rjiYes") is True

def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict((r.value if r else None) or {})

def hours_for(db: Session, uid: str) -> int:
    """The admin's longest time; a person may choose a shorter one for themselves."""
    top = int(_kv(db, "yes").get("hours") or HOURS); mine = _kv(db, f"yestime:{uid}").get("hours")
    return min(top, int(mine)) if mine else top

def mark(x: dict) -> str:
    """The same for the same words, place and cost of the same request, different for anything else."""
    return hashlib.sha256(json.dumps([x.get("id"), x.get("kind"), x.get("does"), x.get("payload"), x.get("convId"), x.get("postId"), x.get("commentId"), x.get("leadId"),
                                      x.get("draft"), x.get("where"), int(x.get("costPaise") or 0), x.get("endsAt")], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]

def dress(x: dict, hours: int) -> dict:
    """An inbox item with its place, cost, end time and mark. Replies and comments from rules get theirs here; they cost nothing."""
    x = dict(x); by = f"@{x['from']}" if x.get("from") else ""
    if x.get("kind") != "ask":
        x["where"] = {"dm": f"Your chat with {by}" if by else "Your chat", "comment": f"A comment under your post, to {by}. Everyone who sees the post can read it.", "lead": f"A first message to {by or 'the person who filled in your form'}"}.get(x.get("kind"), "")
        x["costPaise"], x["endsAt"] = 0, int(x.get("at") or 0) + hours * 3_600_000
    if x.get("status") == "doing" and M.now_ms() - int(x.get("doingAt") or 0) > UNSURE_MS: x["status"] = "unsure"
    x["fp"] = mark(x); x.pop("payload", None); return x

def receipt(db: Session, uid: str, x: dict, status: str, result: str = "") -> None:
    """What was agreed and what came of it. Only for the person; staff see counts in the audit, never the words.
    Other parts with a yes of their own may call it while on(db, u): x = {id, title, draft, where, costPaise}, status done | failed | ended | unsure. The caller commits."""
    row = kv_lock(db, NS, f"receipts:{uid}", {"items": []}); items = list((row.value or {}).get("items") or [])
    items.append({"id": x["id"], "title": x.get("title") or {"dm": "Reply in a chat", "comment": "Comment", "lead": "First message"}.get(x.get("kind"), "Request"), "words": (x.get("draft") or "")[:1000],
                  "where": x.get("where") or "", "costPaise": int(x.get("costPaise") or 0), "status": status, "result": str(result or "")[:200], "at": M.now_ms()})
    row.value = {"items": items[-RECEIPTS:]}

def _look(db: Session, u: M.User, k: Kind, payload: dict) -> dict:
    v = k.look(db, u, payload); cost = int(v.get("costPaise") or 0)
    if cost < 0 or not str(v.get("words") or "").strip() or not str(v.get("where") or "").strip(): raise ValueError("a request needs its words, its place and its cost")
    return {"draft": str(v["words"])[:1000], "where": str(v["where"])[:200], "costPaise": cost}

def ask(db: Session, u: M.User, kind: str, payload: dict, hours: int | None = None) -> dict:
    """Put a request in the person's inbox. The caller commits."""
    if not on(db, u): raise HTTPException(404, "Not available")
    from .rji_ai import gate
    from .rji_auto import MAX_INBOX, _held
    k = KINDS[kind]; gate(db, u, k.fid, count=False, confirm=True); seen = _look(db, u, k, payload); now = M.now_ms(); top = hours_for(db, u.id)
    row, items = _held(db, f"inbox:{u.id}")
    old = next((x for x in items if x.get("kind") == "ask" and x.get("status") == "waiting" and x.get("does") == kind and x.get("payload") == payload and x["endsAt"] > now), None)
    if old:
        old.update(seen); row.value = {"items": items}; return dress(old, top)
    if sum(1 for x in items if x.get("status") == "waiting") >= MAX_INBOX: raise HTTPException(429, "Your RAJI inbox is full. Answer or drop something first.")
    it = {"id": M.nid("rin"), "kind": "ask", "does": kind, "title": k.title, "canEdit": k.edit is not None, "payload": payload, **seen, "at": now, "endsAt": now + min(hours or top, top) * 3_600_000, "status": "waiting"}
    items.append(it); row.value = {"items": items}
    from .rji_ai import settings_of
    if settings_of(db, u)["switches"]["notifications"]: db.add(M.Notice(user_id=u.id, kind="rji", title="RAJI needs your yes", body=k.title[:200], route="RjiInbox", params={"id": it["id"]}))
    return dress(it, top)

def close_ended(db: Session, u: M.User) -> None:
    """Requests past their end time leave the inbox with a receipt. The caller commits."""
    from .rji_auto import _held
    h, now = hours_for(db, u.id), M.now_ms(); row, items = _held(db, f"inbox:{u.id}"); hit = False
    for x in items:
        if x.get("status") == "waiting" and dress(x, h)["endsAt"] <= now: x["status"] = "ended"; receipt(db, u.id, dress(x, h), "ended"); hit = True
    if hit: row.value = {"items": items}

def check(db: Session, u: M.User, it: dict, fp: str | None) -> dict:
    """Before anything goes out: is this still exactly what the person saw, and in time?"""
    d = dress(it, hours_for(db, u.id))
    if d["endsAt"] <= M.now_ms(): raise HTTPException(410, ENDED)
    if not fp or fp != d["fp"]: raise HTTPException(409, CHANGED)
    return d

def do(db: Session, u: M.User, iid: str, fp: str | None) -> dict:
    """The person's yes to an "ask". Once only, whatever happens in between."""
    from .rji_ai import gate
    from .rji_auto import _held, _take
    row, items, it = _take(db, u, iid); k = KINDS.get(it.get("does") or "")
    if not k or not on(db, u): raise HTTPException(404, "Not available")
    check(db, u, it, fp)
    now_seen = _look(db, u, k, it["payload"])                        # read again from the real thing
    if any(it[f] != v for f, v in now_seen.items()):
        it.update(now_seen); row.value = {"items": items}; db.commit(); raise HTTPException(409, CHANGED)
    gate(db, u, k.fid, confirm=True)                                 # switches, plan, pause and stops as they are now, not as they were when RAJI asked
    it["status"], it["doingAt"] = "doing", M.now_ms(); row.value = {"items": items}; db.commit()
    status, result = "done", ""
    try:
        with db.begin_nested(): result = k.run(db, u, copy.deepcopy(it["payload"])) or ""
    except HTTPException as e: status, result = "failed", str(e.detail)
    except Exception: log.exception("rji yes %s failed", it["does"]); status, result = "failed", "That did not work. Nothing was changed."
    row, items = _held(db, f"inbox:{u.id}"); it = next((x for x in items if x["id"] == iid), it); it["status"] = "sent" if status == "done" else "failed"
    row.value = {"items": items}; d = dress(it, hours_for(db, u.id)); receipt(db, u.id, d, status, result)
    audit(db, u.handle, "rji.yes", f"{it['does']} {iid} {status} cost={d['costPaise']}"); db.commit()
    return {**d, "result": result}


# ---------------------------------------------------------------- the person
@router.get("/rji/receipts")
def receipts(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    top = int(_kv(db, "yes").get("hours") or HOURS)
    return {"items": list(_kv(db, f"receipts:{u.id}").get("items") or [])[::-1], "hours": hours_for(db, u.id), "longest": top}

@router.delete("/rji/receipts")
def clear(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    row = kv_lock(db, NS, f"receipts:{u.id}", {"items": []}); row.value = {"items": []}; db.commit(); return {"items": []}

class HoursIn(BaseModel): hours: int = Field(ge=1, le=168)

@router.put("/rji/yes/time")
def my_time(b: HoursIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    row = kv_lock(db, NS, f"yestime:{u.id}", {}); row.value = {"hours": b.hours}; db.commit(); return {"hours": hours_for(db, u.id)}


# ---------------------------------------------------------------- the admin
def _admin(db: Session) -> dict:
    from .config_resolver import resolve
    return {"on": resolve(db)["features"].get(SWITCH) is True, "hours": int(_kv(db, "yes").get("hours") or HOURS), "kinds": [{"id": i, "title": k.title, "feature": k.fid} for i, k in KINDS.items()]}

@router.get("/admin/rji/yes")
def admin_get(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return _admin(db)

@router.put("/admin/rji/yes")
def admin_put(b: HoursIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    row = kv_lock(db, NS, "yes", {}); row.value = {"hours": b.hours}; audit(db, a.handle, "rji.yes.hours", str(b.hours)); db.commit(); return _admin(db)
