"""Account life (owner, 20 Dec 2026): named account states under admin control. features.accountLife, OFF: while off, none of these routes exists.

Extends what is there, stores no second status:
  - the state sits in users.settings["life"] = {state, reason, since, until, review, by, features}; the history in KV acctLife/<id> (newest first)
  - states that stop the account (BLOCK) set the existing users.suspended flag the way PATCH /admin/users does (security._auth then refuses login, OTP,
    tokens and every Hush, Glow, Shop, Lift and payment route), bump token_version and end every sign-in (session_end.drop_tokens)
  - "restricted" turns the named features off in the person's own config layer ("user:" layer, the same one their own switches use)
  - high-risk moves (HIGH) wait for a second staff member (makerchecker, always), also while maker-checker is off
  - deletion goes through privacy_act's own timer; money records (orders, ledger, bills) are never removed here
  - active shop orders and Lift rides are counted in the preview and left to finish (policy: finish what is running, take nothing new)
  - a state with an end date goes back to active by itself (loop, every 5 minutes)
Every change: a reason of 5+ characters, the staff member's name and time, a history row, an audit row and a notice (account_notices)."""
import logging, threading
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import makerchecker as MC, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

KEY = "accountLife"
BASE["features"].setdefault(KEY, False); META[KEY] = ("both", "vibeloop4", "normal", [])
router = APIRouter(tags=["account-life"])
STAFF = perm("users")
NS = "acctLife"

STATES = {"active": "Active", "inactive": "Inactive", "suspended_temp": "Temporarily suspended", "hold": "Temporary hold", "review": "Under review",
          "restricted": "Restricted", "deactivated_user": "Deactivated by the person", "deactivated_admin": "Deactivated by staff",
          "pending_verification": "Waiting for verification", "suspended_perm": "Permanently suspended", "deletion_requested": "Deletion asked for",
          "deletion_scheduled": "Deletion scheduled", "deleted": "Deleted", "reactivation_pending": "Waiting to be opened again"}
BLOCK = {"suspended_temp", "hold", "deactivated_user", "deactivated_admin", "suspended_perm", "deletion_scheduled", "deleted"}
HIGH = {"suspended_perm", "deactivated_admin", "deletion_scheduled", "deleted"}
TIMED = {"suspended_temp", "hold", "restricted", "review"}          # these take an end date (until); review takes a review date too
_ALL = set(STATES)
MOVES: dict[str, set[str]] = {
    "active": _ALL - {"active", "deleted", "reactivation_pending"},
    "inactive": {"active", "suspended_temp", "hold", "review", "restricted", "deactivated_admin", "suspended_perm", "deletion_requested", "deletion_scheduled"},
    "suspended_temp": {"active", "suspended_perm", "review", "restricted", "deletion_scheduled"},
    "hold": {"active", "review", "suspended_temp", "suspended_perm", "restricted"},
    "review": {"active", "restricted", "hold", "suspended_temp", "suspended_perm", "deactivated_admin"},
    "restricted": {"active", "review", "hold", "suspended_temp", "suspended_perm"},
    "pending_verification": {"active", "review", "hold", "suspended_temp", "suspended_perm", "deletion_scheduled"},
    "deactivated_user": {"reactivation_pending", "deletion_requested", "deletion_scheduled", "suspended_perm"},
    "deactivated_admin": {"reactivation_pending", "deletion_scheduled", "suspended_perm"},
    "reactivation_pending": {"active", "deactivated_admin", "deactivated_user", "review"},
    "suspended_perm": {"review", "deletion_scheduled"},                 # out of a permanent suspension only through a review (an appeal)
    "deletion_requested": {"active", "deletion_scheduled"},
    "deletion_scheduled": {"active", "deleted"},                        # active = the deletion was called off
    "deleted": set(),
}
DAY = 86_400_000


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "accountLife") is True

def _need(db: Session) -> None:
    if not on(db): raise HTTPException(404, "Not found")

def state_of(u: M.User) -> dict:
    s = u.settings or {}; life = s.get("life") if isinstance(s.get("life"), dict) else None
    if life and not (life.get("state") == "active" and (u.suspended or s.get("deleteAt") or s.get("deletedAt"))): return life      # the person's own deactivation or deletion after it counts
    if s.get("deletedAt"): st = "deleted"
    elif s.get("deleteAt"): st = "deletion_scheduled"
    elif s.get("_deactivatedAt"): st = "deactivated_user"
    elif u.suspended: st = "suspended_temp"
    else: st = "active"
    return {"state": st, "reason": "", "since": None, "until": None, "review": None, "by": None, "features": []}

def history(db: Session, uid: str) -> list:
    r = db.get(M.KV, (NS, uid)); return list(r.value) if r and isinstance(r.value, list) else []

def running(db: Session, uid: str) -> dict:
    """What is still going on for this person: it runs to its end (policy), nothing new starts while the account is stopped."""
    from . import models_lift as L, models_shop as S
    shop = db.scalar(select(func.count()).select_from(S.ShopOrderPart).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id)
                     .where(S.ShopOrder.buyer_id == uid, S.ShopOrderPart.state.not_in(("refused", "cancelled", "delivered", "done", "back", "ended", "none")))) or 0
    lift = db.scalar(select(func.count()).select_from(L.LiftOrder).where((L.LiftOrder.person_id == uid) | (L.LiftOrder.driver_id == uid), L.LiftOrder.state.not_in(L.OVER + ("asking",)))) or 0
    return {"shopOrders": int(shop), "rides": int(lift)}

def check(db: Session, u: M.User | None, a: M.User | None, to: str) -> str | None:
    """Why this move can't be made, or None. a=None: the system (an end date was reached)."""
    from .perms import STAFF_ROLES
    if not u: return "Not found"
    if a is None: pass
    elif u.id == a.id: return "You can't change your own account"
    if u.role in STAFF_ROLES and a.role != "owner": return "Only the owner changes staff accounts"
    if to not in STATES: return "Unknown state"
    cur = state_of(u)["state"]
    if to not in MOVES.get(cur, set()): return f"An account that is {STATES[cur].lower()} can't become {STATES[to].lower()}"
    return None


class MoveIn(BaseModel):
    to: str = Field(max_length=24); reason: str = Field(min_length=5, max_length=300)
    until: int | None = Field(None, ge=0); review: int | None = Field(None, ge=0); features: list[str] = Field(default_factory=list, max_length=40)

def _dates(b: MoveIn) -> None:
    now = M.now_ms()
    if b.until is not None and b.until <= now: raise HTTPException(422, "The end date must be in the future")
    if b.review is not None and b.review <= now: raise HTTPException(422, "The review date must be in the future")
    if b.to in ("suspended_temp", "hold") and b.until is None: raise HTTPException(422, "A temporary state needs an end date")
    if b.to == "review" and b.review is None: raise HTTPException(422, "Under review needs a review date")
    if b.to == "restricted":
        if not b.features: raise HTTPException(422, "Name the features to restrict")
        if any(f not in BASE["features"] for f in b.features): raise HTTPException(422, "Unknown feature")
    if b.until is not None and b.to not in TIMED: raise HTTPException(422, "This state has no end date")

def _restrict(db: Session, uid: str, off: list[str], was: list[str]) -> None:
    from .config_resolver import USER_NS
    r = db.get(M.KV, (USER_NS, uid)); v = dict(r.value) if r and isinstance(r.value, dict) else {}
    f = dict(v.get("features") or {})
    for k in was: f.pop(k, None) if f.get(k) is False else None
    for k in off: f[k] = False
    v["features"] = f
    if r: r.value = v
    else: db.add(M.KV(ns=USER_NS, key=uid, value=v))
    db.info["cfg_dirty"] = True

def apply(db: Session, uid: str, b: MoveIn, a: M.User | None, by: str) -> dict:
    """The move itself, in the caller's transaction (committed here). a = who asked; by = name(s) kept in the history."""
    u = db.get(M.User, uid)
    if (why := check(db, u, a, b.to)): raise HTTPException(409, why)
    from .private_account import fresh_settings; fresh_settings(db, u, staff=True)
    old = state_of(u); now = M.now_ms(); s = dict(u.settings or {}); was = bool(u.suspended); moved = False
    if old["state"] == "restricted" or b.to == "restricted": _restrict(db, uid, b.features if b.to == "restricted" else [], old.get("features") or [])
    stop = b.to in BLOCK
    if stop != bool(u.suspended):
        u.suspended = stop
        if stop:
            s["suspendedAt"] = s.get("suspendedAt") or now
            from .routes_orbit import end_for; end_for(db, uid)      # live location ends at once
        else:
            s.pop("suspendedAt", None); s.pop("_deactivatedAt", None)
    if stop:
        u.token_version = (u.token_version or 0) + 1
        from .session_end import drop_tokens; drop_tokens(db, uid)
    if b.to == "deleted": s["deleteRequestedAt"] = s.get("deleteRequestedAt") or now; s["deleteAt"] = now      # privacy_act erases now; money records stay
    if b.to == "deletion_scheduled": s["deleteRequestedAt"] = s.get("deleteRequestedAt") or now; s["deleteAt"] = b.until or now + 30 * DAY      # privacy_act runs it
    if b.to == "active": s.pop("deleteAt", None); s.pop("deleteRequestedAt", None)
    life = {"state": b.to, "reason": b.reason.strip(), "since": now, "until": b.until, "review": b.review, "by": by, "features": b.features if b.to == "restricted" else []}
    s["life"] = life; u.settings = s
    if was and not u.suspended:
        from .privacy_act import after_suspension; moved = after_suspension(db, u)      # the time a deletion waited is given back, as elsewhere
    row = {**life, "from": old["state"], "at": now, "running": running(db, uid)}
    r = db.get(M.KV, (NS, uid))
    if r: r.value = [row, *list(r.value or [])][:200]
    else: db.add(M.KV(ns=NS, key=uid, value=[row]))
    audit(db, a.handle if a else "system", "account.state", f"{uid} {old['state']}->{b.to} by {by}: {b.reason[:200]}")
    from .account_notices import told
    told(db, uid, "account.state", state=STATES[b.to], reason=b.reason.strip())
    db.commit()
    if moved:
        from .privacy_act import told_later; told_later(moved, uid)
    return {"id": uid, **life, "from": old["state"]}


@MC.register("acct.life")
def _second(db: Session, p: dict, ap: M.User):
    asker = db.get(M.User, p.get("by") or "")
    if not asker: raise HTTPException(409, "Whoever asked for this no longer exists")
    b = MoveIn(**p["move"]); out = {"done": [], "failed": {}}
    for uid in p["ids"]:
        try: apply(db, uid, b, asker, f"{asker.handle} + {ap.handle}"); out["done"].append(uid)
        except HTTPException as e: db.rollback(); out["failed"][uid] = str(e.detail)
    return out

def _move(db: Session, ids: list[str], b: MoveIn, a: M.User):
    from .perms import may_suspend
    if b.to in BLOCK or b.to in HIGH: may_suspend(db, a)
    _dates(b)
    if b.to in HIGH:
        bad = {uid: w for uid in ids if (w := check(db, db.get(M.User, uid), a, b.to))}
        if bad: raise HTTPException(409, {"failed": bad})
        g = MC.gate(db, a, "policy", "acct.life", {"ids": ids, "move": b.model_dump(), "by": a.id}, 0, f"{STATES[b.to]}: {len(ids)} account(s). {b.reason[:200]}", always=True)
        if g is not None: return g
    out = {"done": [], "failed": {}}
    for uid in ids:
        try: apply(db, uid, b, a, a.handle); out["done"].append(uid)
        except HTTPException as e: db.rollback(); out["failed"][uid] = str(e.detail)
    return out


@router.get("/admin/account-life")
def lists(state: str = Query("", max_length=24), reason: str = Query("", max_length=60), limit: int = Query(50, ge=1, le=200), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The states, their moves, and the people in one state (or with these words in the reason)."""
    _need(db); s = select(M.User).order_by(M.User.created_at.desc()).limit(limit)
    if state:
        if state not in STATES: raise HTTPException(422, "Unknown state")
        s = s.where(M.User.settings["life"]["state"].as_string() == state)
    if reason: s = s.where(M.User.settings["life"]["reason"].as_string().ilike(f"%{reason.replace('%', '').replace('_', '')}%"))
    rows = db.scalars(s).all() if state or reason else []
    from .staff_security import staff_zones
    if (z := staff_zones(db, a)): rows = [u for u in rows if u.state in z]
    return {"states": STATES, "moves": {k: sorted(v) for k, v in MOVES.items()}, "high": sorted(HIGH), "stops": sorted(BLOCK),
            "people": [{"id": u.id, "handle": u.handle, **state_of(u)} for u in rows]}

@router.get("/admin/users/{uid}/life")
def one(uid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db); u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "Not found")
    cur = state_of(u)["state"]
    return {**state_of(u), "label": STATES[cur], "next": sorted(MOVES.get(cur, set())), "running": running(db, uid), "history": history(db, uid)}

@router.post("/admin/users/{uid}/life")
def move(uid: str, b: MoveIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db); out = _move(db, [uid], b, a)
    if isinstance(out, dict) and out["failed"]: raise HTTPException(409, out["failed"][uid])
    return out

class BulkIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=100); move: MoveIn; confirm: bool = False

@router.post("/admin/account-life/preview")
def preview(b: BulkIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """What a bulk move would do, account by account. Changes nothing."""
    _need(db); _dates(b.move); ids = list(dict.fromkeys(b.ids)); rows = []
    for uid in ids:
        u = db.get(M.User, uid); why = check(db, u, a, b.move.to)
        rows.append({"id": uid, "handle": u.handle if u else None, "from": state_of(u)["state"] if u else None, "ok": why is None, "why": why, "running": running(db, uid) if u else None})
    return {"to": b.move.to, "secondApproval": b.move.to in HIGH, "signsOut": b.move.to in BLOCK, "rows": rows, "ok": sum(r["ok"] for r in rows)}

@router.post("/admin/account-life/bulk")
def bulk(b: BulkIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db)
    if not b.confirm: raise HTTPException(422, "Look at the preview first, then confirm")
    from .staff_security import staff_zones
    if staff_zones(db, a): raise HTTPException(403, "Your admin access covers some states only: change accounts one by one")
    return _move(db, list(dict.fromkeys(b.ids)), b.move, a)


def due(db: Session) -> int:
    """States whose end date has passed go back to active (also while the switch is off: the person was told the date)."""
    now = M.now_ms(); n = 0
    for u in db.scalars(select(M.User).where(M.User.settings["life"]["until"].as_string().is_not(None)).limit(500)).all():
        life = state_of(u)
        if life["state"] in TIMED and life.get("until") and life["until"] <= now:
            try: apply(db, u.id, MoveIn(to="active", reason="The end date was reached"), None, "system"); n += 1
            except HTTPException: db.rollback()
    return n

def loop(stop: threading.Event, every_sec: int = 300):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: due(db)
        except Exception: logging.getLogger("vibeloop").exception("account states that should end")
