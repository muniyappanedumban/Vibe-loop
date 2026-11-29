"""Safe Arrival's clock. States, moves and what a stop leaves: .coord/DESIGN_SAFE_ARRIVAL_STATES (30 Nov 2026), with vibeloop3's six additions.

KV sa_raise/{id} = still to be told: {user, gen, lease, done: {uid or "owner": sent|stored|none}}. KV sa_told/{id} = who was really told: {user, gen, watchers, owner}.
gen is one round of "alerted": what comes late from an earlier round counts for nothing. An alarm twice is better than never; nothing untrue at the moment of sending;
no network while somebody's row is locked; one row's trouble touches no other row; no request runs this."""
import logging, secrets, time
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .v2common import blocked_between, by_itself

log = logging.getLogger("vibeloop.safe_arrival")
LEASE_MS, BUDGET_SEC, OLD_MS, EVERY_SEC = 180_000, 45, 180_000, 40
NOBODY = "Nobody will be alerted"
LATE = "You didn't check in, and nobody who watches your Safe Arrival can be reached. Call someone if you need help."
NOT_YET = "You didn't check in, and we couldn't reach anybody who watches your Safe Arrival yet. Call someone if you need help."


def watchers_of(db: Session, s: M.SafeArrival) -> list[str]:
    """Without those blocked since, by either of them: they aren't told where the other one is."""
    return [w for w in s.watchers or [] if not blocked_between(db, s.user_id, w)]

def reachable(db: Session, s: M.SafeArrival) -> list[str]:
    """The watchers an alert can reach: not blocked, not suspended or deleted, and with a phone that takes pushes."""
    us = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(s.watchers or [""])))}
    phones = set(db.scalars(select(M.PushToken.user_id).where(M.PushToken.user_id.in_(s.watchers or [""]), M.PushToken.provider == "expo")))
    return [w for w in watchers_of(db, s) if w in phones and w in us and not us[w].suspended and not (us[w].settings or {}).get("deletedAt")]

def locked(db: Session, uid: str, sid: str | None = None, wait: bool = True) -> list[M.SafeArrival]:
    """The running ones (active or alerted) of this person, or the one, read again under the lock every writer takes: first the person, then the rows.
    wait=False: somebody holds the person, so not now."""
    if not db.scalar(select(M.User.id).where(M.User.id == uid).with_for_update(key_share=True, skip_locked=not wait)): return []
    q = select(M.SafeArrival).where(M.SafeArrival.user_id == uid, M.SafeArrival.status.in_(("active", "alerted")))
    if sid: q = q.where(M.SafeArrival.id == sid)
    return list(db.scalars(q.order_by(M.SafeArrival.id).with_for_update().execution_options(populate_existing=True)))

def told(db: Session, s: M.SafeArrival) -> list[str]:
    k = db.get(M.KV, ("sa_told", s.id), populate_existing=True); v = (k.value if k else None) or {}
    return [w for w in v.get("watchers") or [] if w in watchers_of(db, s)]

def end_round(db: Session, sid: str) -> None:
    """The person answered, closed or extended it: what is still to be told and what was told belongs to a round that is over."""
    for ns in ("sa_raise", "sa_told"):
        if k := db.get(M.KV, (ns, sid), with_for_update=True, populate_existing=True): db.delete(k)
    db.flush()

def notice(uid: str, title: str, body: str) -> M.Notice:
    return M.Notice(user_id=uid, module="chat", kind="safety", title=title, body=body, route="SafeArrival", params={})

def data_of(sid: str, role: str, gen: str | None = None) -> dict: return {"route": "SafeArrival", "params": {"arrivalId": sid, "as": role, **({"gen": gen} if gen else {})}}

def push_now(uid: str, title: str, body: str, sid: str, role: str) -> None:
    """From a request: past the switches and quiet hours, by the push worker."""
    try:
        from .push import queue
        queue(uid, "addon", title, body, data_of(sid, role), force=True)
    except Exception: log.exception("safe-arrival push could not be queued")


# ---- the clock, step 1: due -> alerted ----
def raise_one(db: Session, sid: str, uid: str) -> bool:
    s = next(iter(locked(db, uid, sid, wait=False)), None)
    if not s or s.status != "active" or s.due_at > M.now_ms(): db.rollback(); return False
    gen = secrets.token_hex(8); s.status = "alerted"
    db.merge(M.KV(ns="sa_raise", key=sid, value={"user": uid, "gen": gen, "lease": 0, "done": {}})); db.merge(M.KV(ns="sa_told", key=sid, value={"user": uid, "gen": gen, "watchers": [], "owner": False}))
    if not reachable(db, s): db.add(notice(uid, NOBODY, LATE))
    db.commit(); return True

@by_itself
def raise_due(db: Session) -> int:
    n = 0
    due = db.execute(select(M.SafeArrival.id, M.SafeArrival.user_id).where(M.SafeArrival.status == "active", M.SafeArrival.due_at <= M.now_ms()).order_by(M.SafeArrival.due_at, M.SafeArrival.id)).all(); db.rollback()
    for sid, uid in due:
        try: n += raise_one(db, sid, uid)
        except Exception: db.rollback(); log.exception("safe arrival %s not raised, next round", sid)
    beat(db, "raise"); return n


# ---- step 2: telling ----
def claim(db: Session) -> tuple[str, dict] | None:
    now = M.now_ms()
    for lease, key in sorted(((k.value or {}).get("lease") or 0, k.key) for k in db.scalars(select(M.KV).where(M.KV.ns == "sa_raise").execution_options(populate_existing=True))):
        if lease >= now: continue
        k = db.get(M.KV, ("sa_raise", key), with_for_update={"skip_locked": True}, populate_existing=True)
        if not k or ((k.value or {}).get("lease") or 0) >= now: continue
        v = {**(k.value or {}), "lease": now + LEASE_MS}; k.value = v; db.commit(); return key, v
    db.rollback(); return None

def _still(db: Session, sid: str) -> M.SafeArrival | None:
    s = db.get(M.SafeArrival, sid, populate_existing=True); ok = s is not None and s.status == "alerted"
    return s if ok else None

def _mark(db: Session, sid: str, gen, who: str, outcome: str) -> bool:
    """Only into the note of this very round; a note that was taken away meanwhile isn't brought back."""
    k = db.get(M.KV, ("sa_raise", sid), with_for_update=True, populate_existing=True)
    if not k or (k.value or {}).get("gen") != gen: db.rollback(); return False
    k.value = {**k.value, "done": {**(k.value.get("done") or {}), who: outcome}}
    if outcome == "sent": _add_told(db, sid, gen, who)
    db.commit(); return True

def _add_told(db: Session, sid: str, gen, who: str) -> None:
    t = db.get(M.KV, ("sa_told", sid), with_for_update=True, populate_existing=True)
    if not t or (t.value or {}).get("gen") != gen: return
    t.value = {**t.value, "owner": True} if who == "owner" else {**t.value, "watchers": sorted({*(t.value.get("watchers") or []), who})}

def _drop_note(db: Session, sid: str, gen) -> None:
    k = db.get(M.KV, ("sa_raise", sid), with_for_update=True, populate_existing=True)
    if k and (k.value or {}).get("gen") == gen: db.delete(k)
    db.commit()

def tell_one(db: Session, sid: str, v: dict) -> None:
    from . import push
    gen, uid, done = v.get("gen"), v.get("user"), dict(v.get("done") or {})
    s = _still(db, sid)
    if not s: return _drop_note(db, sid, gen)
    name = (u.name if (u := db.get(M.User, uid)) else None) or "Your friend"
    note, people = s.note, watchers_of(db, s); db.rollback()
    for w in people:
        if w in done: continue
        s = _still(db, sid); still_there = s is not None and w in watchers_of(db, s); db.rollback()
        if s is None: return _drop_note(db, sid, gen)
        if not still_there: done[w] = "none"; _mark(db, sid, gen, w, "none"); continue
        done[w] = push._send(w, "addon", f"{name} hasn't checked in", f"They expected to arrive by now{' — ' + note if note else ''}. Give them a call.", data_of(sid, "watcher", gen), True, strict=True)
        ours = _mark(db, sid, gen, w, done[w])
        s = db.get(M.SafeArrival, sid, populate_existing=True); status = s.status if s else None; db.rollback()
        if status not in ("alerted", None) and done[w] != "none":   # they answered while it was on its way, and "arrived" may have come first
            push._send(w, "addon", f"{name} arrived safely" if status == "arrived" else f"{name} has answered", "The alert you may just have got is over.", data_of(sid, "correction"), True)
        if status != "alerted": return _drop_note(db, sid, gen)
        if not ours: return   # another round has begun: it tells everybody itself
    if "owner" not in done and "sent" not in done.values():
        s = _still(db, sid); t = db.get(M.KV, ("sa_told", sid), populate_existing=True); nobody = s is not None and not ((t.value if t else None) or {}).get("watchers"); db.rollback()
        if nobody: _mark(db, sid, gen, "owner", push._send(uid, "addon", NOBODY if "stored" not in done.values() else "Nobody has been alerted yet", NOT_YET if "stored" in done.values() else LATE, data_of(sid, "owner", gen), True, strict=True))
    _drop_note(db, sid, gen)

@by_itself
def tell(db: Session, budget: float = BUDGET_SEC) -> int:
    n, end = 0, time.monotonic() + budget
    while time.monotonic() < end and n < 100:
        try:
            c = claim(db)
            if not c: break
            n += 1; tell_one(db, *c)
        except Exception: db.rollback(); n += 1; log.exception("safe arrival not told, again when its pause is over")
    beat(db, "tell"); return n


# ---- what comes back later ----
def _params(data) -> dict:
    p = data.get("params") if isinstance(data, dict) else None
    return p if isinstance(p, dict) and p.get("arrivalId") else {}

def still_true(db: Session, uid: str, data: dict) -> bool:
    """Asked right before a later try of a push (deadletter), up to hours later."""
    p = _params(data)
    if not p: return True
    s = db.get(M.SafeArrival, str(p["arrivalId"]), populate_existing=True)
    if not s: return False
    t = db.get(M.KV, ("sa_told", s.id), populate_existing=True); v = (t.value if t else None) or {}; same = p.get("gen") == v.get("gen")
    if p.get("as") == "owner":
        if uid != s.user_id: return False
        return (s.status == "alerted" and same and not v.get("watchers")) if p.get("gen") else (s.status in ("active", "alerted") and not reachable(db, s))
    if blocked_between(db, s.user_id, uid): return False
    if p.get("as") == "watcher": return s.status == "alerted" and same and uid in (s.watchers or [])
    if p.get("as") == "replaced": return db.scalar(select(M.SafeArrival.id).where(M.SafeArrival.user_id == s.user_id, M.SafeArrival.status.in_(("active", "alerted"))).limit(1)) is not None
    return True   # an answer, a correction

def came_through(db: Session, uid: str, data: dict) -> None:
    """A later try was taken."""
    p = _params(data)
    if p.get("gen") and p.get("as") in ("watcher", "owner"): _add_told(db, str(p["arrivalId"]), p["gen"], uid if p["as"] == "watcher" else "owner"); db.commit()

def not_delivered(db: Session, uid: str, data: dict) -> None:
    """Expo had taken it and the phone never got it, or a letter was given up: that watcher wasn't told. If nobody was, the owner hears it, once in this round."""
    p = _params(data)
    if not p.get("gen") or p.get("as") not in ("watcher", "owner"): return
    sid, gen = str(p["arrivalId"]), p["gen"]
    t = db.get(M.KV, ("sa_told", sid), with_for_update=True, populate_existing=True)
    if not t or (t.value or {}).get("gen") != gen: db.rollback(); return
    if p["as"] == "owner": t.value = {**t.value, "owner": False}; db.commit(); return
    left = [w for w in t.value.get("watchers") or [] if w != uid]; t.value = {**t.value, "watchers": left}
    s = db.get(M.SafeArrival, sid, populate_existing=True)
    if not left and not t.value.get("owner") and s and s.status == "alerted" and not db.get(M.KV, ("sa_raise", sid), populate_existing=True):
        db.add(M.KV(ns="sa_raise", key=sid, value={"user": s.user_id, "gen": gen, "lease": 0, "done": {w: "stored" for w in s.watchers or []}}))
    db.commit()


# ---- is the clock running? (in the database: a process without Redis knows only its own loops) ----
def beat(db: Session, step: str) -> None:
    try: db.merge(M.KV(ns="sa_clock", key=step, value={"at": M.now_ms()})); db.commit()
    except Exception: db.rollback(); log.exception("safe arrival heartbeat")

def clock_ok(db: Session) -> bool:
    at = [((k.value or {}).get("at") or 0) for k in (db.get(M.KV, ("sa_clock", s), populate_existing=True) for s in ("raise", "tell")) if k]
    return len(at) == 2 and min(at) > M.now_ms() - OLD_MS

def raise_loop(stop, every_sec: int = EVERY_SEC): _loop(stop, every_sec, raise_due)
def tell_loop(stop, every_sec: int = EVERY_SEC): _loop(stop, every_sec, tell)
def _loop(stop, every_sec, step):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: step(db)
        except Exception: log.exception("safe arrival clock"); db.rollback()
        finally: db.close()
