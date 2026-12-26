"""Safe Arrival's clock. States, moves and what a stop leaves: .coord/DESIGN_SAFE_ARRIVAL_STATES (30 Nov 2026), with vibeloop3's six additions.

KV sa_raise/{id} = still to be told: {user, gen, at, lease, done: {uid or "owner": sending|sent|stored|none|failed}}. KV sa_told/{id} = who was really told: {user, gen, watchers, owner, noticed}.
Both are written by change() and by nothing else: under the arrival's lock, then raise, then told, read again there, only one's own field. The order everywhere: person -> arrival -> raise -> told.
gen is one round of "alerted": what comes late from an earlier round counts for nothing. An alarm twice is better than never; nothing untrue at the moment of sending;
no network while somebody's row is locked; one row's trouble touches no other row; no request runs this."""
import copy, logging, secrets, threading, time
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .v2common import blocked_between, by_itself

log = logging.getLogger("vibeloop.safe_arrival")
LEASE_MS, BUDGET_SEC, OLD_MS, EVERY_SEC = 180_000, 45, 180_000, 40
NOBODY = "Nobody will be alerted"
LATE = "You didn't check in, and nobody who watches your Safe Arrival can be reached. Call someone if you need help."
NOT_YET = "You didn't check in, and we couldn't reach anybody who watches your Safe Arrival yet. Call someone if you need help."


ALARM_WORDS = "They expected to arrive by now. Open LoopVib for their note, or give them a call."      # never the note itself: it is often a place, and this stands on a locked screen
GONE = "Nobody who watches your Safe Arrival can be reached any more. Start it again with someone else."


def watchers_of(db: Session, s: M.SafeArrival) -> list[str]:
    """Without those blocked since, by either of them: they aren't told where the other one is."""
    return [w for w in s.watchers or [] if not blocked_between(db, s.user_id, w)]

def with_phone(db: Session, ids) -> set[str]:
    """Who of them an alert can reach now: a phone that takes pushes and is still signed in (the rule of the sending itself). SafeCircle's canReach too."""
    from .session_end import live
    return {x.id for x in db.scalars(select(M.User).where(M.User.id.in_(list(ids) or [""]))).all() if any(t.provider == "expo" for t in live(db, x))}

def reachable(db: Session, s: M.SafeArrival) -> list[str]:
    """The watchers an alert can reach: not blocked, not suspended or deleted, and with a phone that takes pushes."""
    us = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(s.watchers or [""])))}
    from .session_end import live   # only phones that are still signed in: the rule of the sending itself
    phones = {w for w, x in us.items() if any(t.provider == "expo" for t in live(db, x))}
    return [w for w in watchers_of(db, s) if w in phones and w in us and not us[w].suspended and not (us[w].settings or {}).get("deletedAt")]

def told(db: Session, s: M.SafeArrival) -> int | None:
    """How many of this alarm's watchers the push service has taken the alert for; a phone that never got it is taken out again when that is known. 0 while nobody was. None: no alarm, or one from
    before this was kept: then nothing may be said. A block since doesn't change it."""
    if s.status != "alerted": return None
    k = db.get(M.KV, ("sa_told", s.id), populate_existing=True); w = k.value.get("watchers") if k and isinstance(k.value, dict) else None
    return len(set(w)) if isinstance(w, list) and all(isinstance(x, str) for x in w) else None

def locked(db: Session, uid: str, sid: str | None = None, wait: bool = True) -> list[M.SafeArrival]:
    """The running ones (active or alerted) of this person, or the one, read again under the lock every writer takes: first the person, then the rows.
    wait=False: somebody holds the person, so not now."""
    if not db.scalar(select(M.User.id).where(M.User.id == uid).with_for_update(key_share=True, skip_locked=not wait)): return []
    q = select(M.SafeArrival).where(M.SafeArrival.user_id == uid, M.SafeArrival.status.in_(("active", "alerted")))
    if sid: q = q.where(M.SafeArrival.id == sid)
    return list(db.scalars(q.order_by(M.SafeArrival.id).with_for_update().execution_options(populate_existing=True)))

class Notes:
    """The two notes as they are under the lock; None = isn't there, or belongs to another round. What is set is written, None deletes."""
    def __init__(self, s, raised, told): self.s, self.raised, self.told = s, raised, told
    @property
    def on(self) -> bool: return self.s is not None and self.s.status == "alerted"

ANY = object()
def change(db: Session, sid: str, f, gen=ANY, wait: bool = True):
    """The ONE place that writes a note. f(Notes) decides under the locks; its answer comes back. The caller commits, and sends nothing before that.
    wait=False: somebody holds the arrival, so not now (None)."""
    q = select(M.SafeArrival).where(M.SafeArrival.id == sid).execution_options(populate_existing=True)
    s = db.scalar(q.with_for_update(skip_locked=not wait))
    if not s and not wait and db.scalar(select(M.SafeArrival.id).where(M.SafeArrival.id == sid)): return None
    rows = {ns: db.get(M.KV, (ns, sid), with_for_update=True, populate_existing=True) for ns in ("sa_raise", "sa_told")}
    val = lambda k: copy.deepcopy(k.value) if isinstance(k.value, dict) else {}
    mine = {ns: k is None or gen is ANY or val(k).get("gen") == gen for ns, k in rows.items()}
    n = Notes(s, *(val(k) if k and mine[ns] else None for ns, k in rows.items())); out = f(n)
    for (ns, k), v in zip(rows.items(), (n.raised, n.told)):
        if not mine[ns]: continue      # another round's
        if k and v is None: db.delete(k)
        elif k and v != k.value: k.value = v
        elif not k and v is not None: db.add(M.KV(ns=ns, key=sid, value=v))
    db.flush(); return out

def end_round(db: Session, s: M.SafeArrival) -> list[str]:
    """The person answered, closed or extended it: what is still to be told and what was told belongs to a round that is over. Returns who was alarmed, or is being alarmed
    at this moment; an alerted one from before there were notes: all its watchers."""
    def f(n):
        told, going = n.told, (n.raised or {}).get("done") or {}; n.raised = n.told = None
        return list(s.watchers or []) if told is None and s.status == "alerted" else {*((told or {}).get("watchers") or []), *(w for w, x in going.items() if x == "sending")}
    alarmed = change(db, s.id, f); return [w for w in watchers_of(db, s) if w in alarmed]

def notice(uid: str, title: str, body: str, route: str = "SafeArrival", by: str | None = None) -> M.Notice:
    return M.Notice(user_id=uid, module="chat", kind="safety", title=title, body=body, route=route, params={"by": by} if by else {})

def _free(db: Session, uid: str) -> bool:
    """May something that points at this person be written now, while an arrival is held? Taken without waiting: an erasure holds the person and wants arrivals (a circle over the foreign key)."""
    return db.scalar(select(M.User.id).where(M.User.id == uid).with_for_update(read=True, key_share=True, skip_locked=True)) is not None

def notify(db: Session, items: list[tuple[str, str, str]], route: str = "SafeArrival", by: str | None = None) -> list[tuple]:
    """Notices in the transaction that holds the arrival. Returns those whose person is held at the moment: for later(), after the commit."""
    rest = []
    for x in items: db.add(notice(*x, route, by)) if _free(db, x[0]) else rest.append((*x, route, by))
    return rest

def later(db: Session, items: list[tuple[str, str, str]], tries: int = 5, pause: float = 0.2) -> None:
    """Nothing of an arrival is held any more. A person who is held is asked again after a pause, never waited for in the database: an erasure holds one itself, and two of them
    would wait for each other. Whoever was erased meanwhile gets none."""
    for x in items:
        try:
            who = [x[0], *([x[4]] if len(x) > 4 and x[4] else [])]      # who gets it, and whose name stands in it
            if not any(all(_free(db, w) for w in who) or db.rollback() or time.sleep(pause) for _ in range(tries)): log.warning("a Safe Arrival notice was left out: its person is held"); continue
            us = [db.get(M.User, w, populate_existing=True) for w in who]
            if all(u and not (u.settings or {}).get("deletedAt") for u in us): db.add(notice(*x))
            db.commit()
        except Exception: db.rollback(); log.exception("a Safe Arrival notice was not written")

def _aside(f) -> None: threading.Thread(target=f, daemon=True).start()

def later_aside(db: Session, items: list[tuple[str, str, str]]) -> None:
    """From a request, after its pushes: not on its thread and not on the push workers', so it is in nobody's way. Up to two minutes; then the push was all they got."""
    if not items: return
    bind = db.get_bind()
    def go():
        own = Session(bind=bind, autoflush=False)
        try: later(own, items, 120, 1)
        finally: own.close()
    _aside(go)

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
    gen = secrets.token_hex(8); s.status = "alerted"; db.flush(); nobody = not reachable(db, s)
    def new(n): n.raised = {"user": uid, "gen": gen, "at": M.now_ms(), "lease": 0, "done": {}}; n.told = {"user": uid, "gen": gen, "watchers": [], "owner": False, "noticed": nobody}
    change(db, sid, new)
    if nobody: db.add(notice(uid, NOBODY, LATE))
    db.commit(); return True

@by_itself
def raise_due(db: Session) -> int:
    n = bad = 0
    due = db.execute(select(M.SafeArrival.id, M.SafeArrival.user_id).where(M.SafeArrival.status == "active", M.SafeArrival.due_at <= M.now_ms()).order_by(M.SafeArrival.due_at, M.SafeArrival.id)).all(); db.rollback()
    for sid, uid in due:
        try: n += raise_one(db, sid, uid)
        except Exception: db.rollback(); bad += 1; log.exception("safe arrival %s not raised, next round", sid)
    if not due or bad < len(due): beat(db, "raise")
    return n


# ---- step 2: telling ----
def _int(x) -> int | None: return x if isinstance(x, int) and not isinstance(x, bool) else None

def claim(db: Session) -> tuple[str, dict] | None:
    """The one raised first among those whose lease has passed: a lease that ran out keeps its old place."""
    now, free = M.now_ms(), []
    for k in db.scalars(select(M.KV).where(M.KV.ns == "sa_raise").execution_options(populate_existing=True)):
        v = k.value if isinstance(k.value, dict) else None
        if v is None or (lease := _int(v.get("lease", 0))) is None or not isinstance(v.get("done", {}), dict): log.error("safe arrival note %s can't be read", k.key); continue
        if lease < now: free.append((_int(v.get("at")) or 0, k.key))
    db.rollback()
    def take(n):
        v = n.raised
        if v is None or (_int(v.get("lease", 0)) or 0) >= now: return None
        n.raised = {**v, "lease": now + LEASE_MS}; return n.raised
    for _, key in sorted(free):
        v = change(db, key, take, wait=False); db.commit()
        if v: return key, v
    return None

def _begin(db: Session, sid: str, gen, w: str) -> str:
    """Before the send, committed: from here on w counts as alarmed for an answer. "over" | "other" round | "done" | "none" | "send"."""
    def f(n):
        if not n.on: n.raised = None; return "over"
        if n.raised is None: return "other"
        done = n.raised.get("done") or {}
        if done.get(w, "sending") != "sending": return "done"
        out = "send" if w in watchers_of(db, n.s) else "none"
        n.raised["done"] = {**done, w: "sending" if out == "send" else "none"}
        if n.told is None: n.told = {"user": n.raised.get("user"), "gen": gen, "watchers": [], "owner": False}
        return out
    out = change(db, sid, f, gen); db.commit(); return out

def _finish(db: Session, sid: str, gen, who: str, outcome: str) -> tuple[bool, str | None]:
    """What became of it, only into the note of this very round; a note taken away isn't brought back, a receipt that came first isn't overwritten. (still ours?, the arrival's status)"""
    def f(n):
        st = n.s.status if n.s else None
        if n.raised is None: return False, st
        done = n.raised.get("done") or {}; lost = done.get(who) == "failed"
        n.raised["done"] = {**done, who: "failed" if lost else outcome}
        if outcome == "sent" and not lost: _add_told(n, who)
        if not n.on: n.raised = None
        return True, st
    out = change(db, sid, f, gen); db.commit(); return out

def _add_told(n: Notes, who: str) -> None:
    if n.told is None: return
    if who == "owner": n.told["owner"] = True
    else: n.told["watchers"] = sorted({*(n.told.get("watchers") or []), who})

def _end(db: Session, sid: str, gen) -> tuple[str, str] | None:
    """Everybody was tried: decided under the locks by who was really told. Somebody was: the note is done. Nobody: the owner's alarm (the answer: what to push), with its Notice in the
    same commit, once in a round. The owner's row is held by somebody just now: the push goes, and the note stays until the Notice is written too."""
    def f(n):
        if not n.on or n.raised is None: n.raised = None; return None
        done, t = n.raised.get("done") or {}, n.told or {}
        if t.get("watchers") or (n.told is None and "sent" in done.values()): n.raised = None; return None
        text = ("Nobody has been alerted yet", NOT_YET) if "stored" in (x for w, x in done.items() if w != "owner") else (NOBODY, LATE)
        if not t.get("noticed") and not n.raised.get("noticed") and _free(db, n.s.user_id):
            db.add(notice(n.s.user_id, *text)); n.raised["noticed"] = True
            if n.told is not None: n.told["noticed"] = True
        if done.get("owner", "sending") == "sending": n.raised["done"] = {**done, "owner": "sending"}; return text
        if t.get("noticed") or n.raised.get("noticed"): n.raised = None
        return None
    out = change(db, sid, f, gen); db.commit(); return out

def tell_one(db: Session, sid: str, v: dict, line: dict | None = None) -> None:
    """line: shared by all sends of a round; once Expo didn't answer, the rest are stored as letters at once instead of waiting 10 s each."""
    from . import push
    line = {} if line is None else line; gen, uid = v.get("gen"), v.get("user")
    s = db.get(M.SafeArrival, sid, populate_existing=True); people = list(s.watchers or []) if s else []
    name = (u.name[:60] if uid and (u := db.get(M.User, uid)) else None) or "Your friend"; db.rollback()
    for w in people:
        step = _begin(db, sid, gen, w)
        if step in ("over", "other"): return
        if step != "send": continue
        said = push._send(w, "addon", f"{name} hasn't checked in", ALARM_WORDS, data_of(sid, "watcher", gen), True, strict=True, line=line)
        ours, status = _finish(db, sid, gen, w, said)
        if status not in ("alerted", None) and said != "none":   # they answered while it was on its way, and "arrived" may have come first
            push._send(w, "addon", f"{name} arrived safely" if status == "arrived" else f"{name} has answered", "The alert you may just have got is over.", data_of(sid, "correction"), True, line=line)
        if status != "alerted" or not ours: return   # answered; or another round has begun, and tells everybody itself
    if text := _end(db, sid, gen):
        said = push._send(uid, "addon", *text, data_of(sid, "owner", gen), True, strict=True, line=line); _finish(db, sid, gen, "owner", said)
        _end(db, sid, gen)

@by_itself
def tell(db: Session, budget: float = BUDGET_SEC) -> int:
    n, bad, line, end = 0, 0, {}, time.monotonic() + budget
    while time.monotonic() < end and n < 100:
        try:
            c = claim(db)
            if not c: break
            n += 1; tell_one(db, *c, line)
        except Exception:
            db.rollback(); bad += 1; log.exception("safe arrival not told, again when its pause is over")
            if bad > n: break   # not even a claim
    if not bad or bad < n: beat(db, "tell")
    return n


# ---- what comes back later ----
def _params(data) -> dict:
    p = data.get("params") if isinstance(data, dict) else None
    return p if isinstance(p, dict) and p.get("arrivalId") else {}

def _help(data) -> str | None:
    """Which call for help a push is: of Silent Check, or of Help in danger. What can't be read is none."""
    p = data.get("params") if isinstance(data, dict) and data.get("route") in ("SilentCheck", "HelpNow") else None
    return str(p["help"]) if isinstance(p, dict) and p.get("help") else None

def still_true(db: Session, uid: str, data: dict) -> bool:
    """Asked right before a later try of a push (deadletter), up to hours later."""
    p = _params(data)
    if not p:
        x = data.get("params") if isinstance(data, dict) and data.get("route") == "HelpNow" else None
        if isinstance(x, dict) and x.get("walk"):      # Walk me home, every push of it
            from .walk_home import still as walks; return walks(db, x, uid)
        if h := _help(data):      # a call for help: not to somebody blocked since, not after the check is gone, not an hour late as if it were now
            if data["route"] == "HelpNow":
                from .help_now import still
                return still(db, h, uid)
            from .addons.routes_addons_b17 import B17SilentCheck
            c = db.get(B17SilentCheck, str(h)); return c is not None and c.answer == "need_help" and (c.answered_at or 0) >= M.now_ms() - 3_600_000 and uid in (c.alerted or []) and not blocked_between(db, c.target_id, uid)
        return True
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
    if not p.get("gen") or p.get("as") not in ("watcher", "owner"): return
    who = uid if p["as"] == "watcher" else "owner"
    def f(n):
        _add_told(n, who)
        if n.raised and who in (n.raised.get("done") or {}): n.raised["done"] = {**n.raised["done"], who: "sent"}
    change(db, str(p["arrivalId"]), f, p["gen"]); db.commit()

def not_delivered(db: Session, uid: str, data: dict) -> None:
    """Expo had taken it and the phone never got it, or a letter was given up: that watcher wasn't told. While the clock still tells, it decides at its end; else, if nobody was told, the owner hears it, once in this round."""
    if h := _help(data):
        from .deadletter import help_not_delivered
        help_not_delivered(db, uid, str(h)); return
    p = _params(data)
    if not p.get("gen") or p.get("as") not in ("watcher", "owner"): return
    def f(n):
        if n.told is None: return
        if p["as"] == "owner": n.told["owner"] = False; return
        n.told["watchers"] = left = [w for w in n.told.get("watchers") or [] if w != uid]
        if n.raised is not None:
            if uid in (n.raised.get("done") or {}): n.raised["done"] = {**n.raised["done"], uid: "failed"}
        elif not left and not n.told.get("owner") and n.on: n.raised = {"user": n.s.user_id, "gen": p["gen"], "at": M.now_ms(), "lease": 0, "done": {w: "stored" for w in n.s.watchers or []}}
    change(db, str(p["arrivalId"]), f, p["gen"]); db.commit()

def forget_first(db: Session, uid: str) -> bool:
    """Before the long work of an erasure, in a transaction of its own: others' arrivals aren't held while files are being deleted. Safe to repeat."""
    own = Session(bind=db.get_bind(), autoflush=False)
    try: rest = forget(own, uid); own.commit(); later(own, rest); return True
    except Exception: own.rollback(); log.exception("safe arrival: a person could not be taken out"); return False
    finally: own.close()

def forget(db: Session, uid: str) -> list[tuple[str, str, str]]:
    """Erasure: the person's own arrivals lose their notes, others' arrivals and notes lose the person. All arrivals in the order of their id, each before its notes, and no other person's row is waited for. Returns the notices that could not be written yet: later(), after the commit."""
    rest = []
    ids = sorted(i for i, o, ws in db.execute(select(M.SafeArrival.id, M.SafeArrival.user_id, M.SafeArrival.watchers)) if o == uid or uid in (ws or []))
    def own(n): n.raised = n.told = None
    def other(n):
        for v, k in ((n.raised, "done"), (n.told, "watchers")):
            if v and uid in (v.get(k) or ()): v[k] = {w: x for w, x in v[k].items() if w != uid} if k == "done" else [w for w in v[k] if w != uid]
        if n.s and uid in (n.s.watchers or []): n.s.watchers = [w for w in n.s.watchers if w != uid]; return True
    for sid in ids:
        s = db.get(M.SafeArrival, sid, with_for_update=True, populate_existing=True)
        if not s: continue
        if s.user_id == uid: change(db, sid, own); continue
        if not change(db, sid, other) or s.status not in ("active", "alerted") or reachable(db, s): continue
        rest += notify(db, [(s.user_id, NOBODY, GONE)])
        push_now(s.user_id, NOBODY, GONE, sid, "owner")
    return rest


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
