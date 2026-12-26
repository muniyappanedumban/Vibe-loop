"""Walk me home (features.walkHome, OFF): up to five friends stay with a person on the way. It stands on "on my way" (live_location.py: the switches, adults, the place gate) and on Help in danger
(help_now.py: the letters that are tried again). A finger stays on the button; when it lets go we ask first, then the friends are told.

  GET  /me/walk-home            may I, whom may I ask, my walk now, who asked me
  POST /me/walk-home            {to, minutes, lat, lng, goal}: each friend is asked anew, every time
  PUT  /me/walk-home            {hold, n, lat, lng}: the walker's phone, every few seconds. n only orders its own messages
  POST /me/walk-home/fine       "I am fine": the question goes away. Also the way for whoever can't hold a button
  POST /me/walk-home/more       fifteen minutes more
  POST /me/walk-home/stop       {home}: always, also with the switch OFF
  GET  /walk-home/{wid}         a chosen friend. The place only after their own yes and only while it runs
  POST /walk-home/{wid}/answer  {yes}

  POST /me/walk-home/take       this phone takes the walk over; until then one phone owns it and the others only show it (x-device-id)
  POST /me/walk-home/off {id}   one friend is taken off without a word; not after an alarm

A walk that began with the lock of the app needs it to end, and for "I am fine" while we ask or after an alarm (the phone checks it and says which PIN it was, by: own or second).
When the time is over without "I am home" that is an alarm too: who said yes sees the last place, with its age, for ALARM_MIN more. The second PIN (duress.py) looks the same on the
phone, and the friends are told that help is needed. An alarm's letters are never taken back: friends read that it was ended on the phone, and to call.

The clock is the server's: a phone that is off, broken or without net is noticed here, and the friends hear what we know and what we don't. We never say that a way is safe, nor that somebody is home
because of a place: only the person says that. Newest place only, never a trail, gone at the end. KV ns "walkhome", key "{uid}:{random}"; the row goes a day after the end, and with the account."""
import secrets, time
from fastapi import APIRouter, Depends, Header, HTTPException
from typing import Literal
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import live_location as LL, models as M
from .db import get_db
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

NAME, NS, MIN, DAY, LOUD_PER_HOUR, JOIN = "walkHome", "walkhome", 60_000, 86_400_000, 5, 5
ALARM_MIN = 60      # after an alarm the friends see the last place for at least so long
PROOF_S, LOCK_S, ASKS_A_DAY, AGE_MS = 60, 30, 3, 600_000      # seconds to answer with a PIN, when a phone came back and in an ordinary question; how old a place may be; how often one friend is asked in a day without a yes
router = APIRouter(tags=["walk-home"])

def _open(db: Session, u: M.User) -> bool:
    """The walker's side: this switch, their own one, and everything "on my way" asks for."""
    return not u.suspended and _on(db, u) and LL.way_on(db, u) and LL._why_not(db, u) is None
def _on(db: Session, u: M.User) -> bool:
    from . import feature_center as FC
    from .realtime import feature
    return feature(db, u, "walkHome") is True and FC.may(db, u, NAME)
def _goes(u: M.User) -> bool:
    """A walk that runs is finished, also when a switch went off meanwhile: only an account that is stopped ends it."""
    return not u.suspended
def _place_ok(db: Session, u: M.User) -> bool:
    from .adult import is_known_adult
    from .location_gate import allowed
    return allowed(db, u) and is_known_adult(u)
def _num(db: Session, u: M.User, name: str, otherwise: int, lo: int, hi: int) -> int:
    from .user_app import setting
    v = setting(db, "defaults.social." + name, u); return min(hi, max(lo, v)) if isinstance(v, int) and not isinstance(v, bool) else otherwise
def _live(v: dict) -> bool: return bool(v) and not v.get("end") and v.get("until", 0) > M.now_ms()
def _first(u: M.User) -> str: return (u.name or "").split(" ")[0][:40] or "Your friend"

def _with(db: Session, u: M.User, ids, runs: bool = False) -> dict[str, M.User]:
    """Of these, who is still a friend: nobody blocked, gone, suspended or under age. runs: the walker of a walk that runs is shown to the friends they asked, also when they are leaving LoopVib."""
    from .adult import is_known_adult
    from .leaving import gone_for
    from .v2common import friends_of
    ids = set(ids) & set(friends_of(db, u.id))
    return {o.id: o for o in db.scalars(select(M.User).where(M.User.id.in_(list(ids) or [""]), M.User.suspended.is_(False))) if (not gone_for(u, o) or runs and not (o.settings or {}).get("deletedAt")) and is_known_adult(o)}
def _watch(db: Session, u: M.User, v: dict) -> dict[str, M.User]:
    """The friends of this walk who may be told now. Who said no is left alone."""
    return _with(db, u, [i for i, yes in v["friends"].items() if yes is not False])

def _rows(db: Session, uid: str) -> list[M.KV]: return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(uid + ":", autoescape=True))))
def _running(db: Session, uid: str) -> M.KV | None:
    """hidden: ended on the phone with the second PIN. The phone is shown nothing of it; the friends are."""
    r = next((r for r in _rows(db, uid) if not r.value.get("end") and not r.value.get("hidden")), None); return kv_lock(db, NS, r.key) if r else None

# ---------------------------------------------------------------- telling
def _ordinary(uid: str, key: str, kind: str, title: str, body: str, by: str | None = None) -> tuple:
    """It comes from the walker (or by), never from whoever just happened to look: a block between two friends silences nobody."""
    return ("push", by or key.split(":")[0], uid, title, body, {"id": key, "walk": True, "kind": kind})
def _notice(db: Session, uid: str, key: str, title: str, body: str) -> None: db.add(M.Notice(user_id=uid, kind="safety", title=title, body=body, route="HelpNow", params={"id": key, "walk": True}))
def _me(db: Session, u: M.User, key: str, v: dict, kind: str, title: str, body: str, by: str | None = None) -> list:
    """To the walker. The question comes through quiet hours, at once. Nothing at all once the phone was told that the walk is over."""
    if v.get("hidden"): return []
    _notice(db, u.id, key, title, body); return [("me", u.id, title, body, {"id": key, "walk": True, "kind": kind, "help": f"walk:{key.split(':')[-1]}:me", "say": -1})] if not by else [_ordinary(u.id, key, kind, title, body, by)]
def _letters(db: Session, u: M.User, key: str, v: dict, kind: str, title: str, body: str, to: list[str], alarm: bool) -> tuple:
    from .deadletter import duty
    v["loudAt"] = M.now_ms()
    return ("letters", duty(db, u.id, f"walk:{key.split(':')[-1]}:{v['say']}", "HelpNow", to, title, body, more={"id": key, "walk": True, "kind": kind, "say": v["say"], **({"alarm": M.now_ms()} if alarm else {})}))
def _friends(db: Session, u: M.User, key: str, v: dict, kind: str, title: str, body: str, alarm: bool = False, at_once: bool = False) -> list:
    """To the friends. In the app for each. On the phone: past every switch, as a letter that is tried again, only for who said yes; an ordinary push for who has not answered.
    What follows an alarm (fine, home, over) goes the same way as the alarm. After LOUD_PER_HOUR loud alarms in an hour the reports of a walk are joined: the newest one, every JOIN minutes."""
    to = list(_watch(db, u, v)); now = M.now_ms(); v["say"] = v.get("say", 0) + 1; out: list = []
    for i in to: _notice(db, i, key, title, body)
    past = [a for r in _rows(db, u.id) if r.key != key for a in r.value.get("alarms", [])] + v.get("alarms", [])
    had = {i for a in v.get("alarms", []) for i in a["to"]}; loud = [i for i in to if v["friends"][i] is True and (alarm or i in had)]
    many = [] if at_once else [i for i in loud if sum(i in a["to"] for a in past if a["at"] > now - 60 * MIN) >= LOUD_PER_HOUR]
    if many and now - v.get("loudAt", 0) >= JOIN * MIN: many = []
    if alarm:
        v["alarms"] = [*v.get("alarms", []), {"at": now, "to": loud}][-20:]; v["alarmed"] = True
        v["now"] = {"to": to, "says": [v["say"]]}
    v["owe"] = {"kind": kind, "title": title, "body": body, "to": many, "alarm": alarm} if many else None      # the newest replaces what was still waiting
    if first := [i for i in loud if i not in many]: out.append(_letters(db, u, key, v, kind, title, body, first, alarm))
    return out + [_ordinary(i, key, kind, title, body) for i in to if i not in loud]
def _owed(db: Session, u: M.User, key: str, v: dict) -> list:
    o = v.get("owe")
    if not o or M.now_ms() - v.get("loudAt", 0) < JOIN * MIN: return []
    v["owe"] = None; to = [i for i in _watch(db, u, v) if i in o["to"]]
    if not to: return []
    v["say"] += 1
    if o["alarm"] and v.get("now"): v["now"] = {**v["now"], "says": [*v["now"]["says"], v["say"]]}
    return [_letters(db, u, key, v, o["kind"], o["title"], o["body"], to, o["alarm"])]
def _send(out: list) -> None:
    """Only after the commit."""
    from . import deadletter, push
    for o in out:
        if o[0] == "letters": push._submit_alarm(deadletter.now, o[1])
        elif o[0] == "me": push._submit_alarm(push._send, o[1], "addon", o[2], o[3], {"route": "HelpNow", "params": o[4], "must": True}, True)
        else: push._submit(push._addon, o[1], o[2], "addon", o[3], o[4], {"route": "HelpNow", "params": o[5], "must": True}, False)
def still(db: Session, params: dict, uid: str) -> bool:
    """Before each later try of a letter. An alarm that was raised is told for an hour, whatever was pressed since; what followed it only while it is the newest. Never to somebody who left or blocked."""
    r = db.get(M.KV, (NS, str(params.get("id"))), populate_existing=True); v = (r.value if r else None) or {}; u = db.get(M.User, r.key.split(":")[0]) if r else None; now = M.now_ms()
    fresh = _live(v) if "say" not in params else params["alarm"] > now - 60 * MIN if params.get("alarm") else v.get("say") == params.get("say") and (not v.get("end") or v["end"] > now - 60 * MIN)
    return bool(u and v and fresh and uid in _watch(db, u, v))
def _heard(db: Session, key: str, v: dict) -> dict | None:
    """Of this alarm: how many we write to, how many letters were taken for delivery, how many friends opened it since. Never more than we know."""
    if not v.get("told") or not v.get("now"): return None
    from .deadletter import DeadLetter as D
    rnd = key.split(":")[-1]; to = v["now"]["to"]; ref = {f"help:walk:{rnd}:{n}:{i}"[:80]: i for n in v["now"]["says"] for i in to}
    sent = {ref[x] for x in db.scalars(select(D.ref).where(D.ref.in_(list(ref) or [""]), D.status == "done"))}; seen = {i for i in to if v.get("seen", {}).get(i, 0) >= v["toldAt"]}
    return {"asked": len(to), "sent": len(sent | seen), "opened": len(seen)}

# ---------------------------------------------------------------- the clock
ENDED = "An alarm was sent and was then ended on their phone. Call them to be sure."
def _over(db: Session, u: M.User, key: str, v: dict, how: str) -> list:
    """The place goes first of all. how: home, stop (their own press), time, closed (the account was stopped)."""
    first = _first(u); late = how == "time" and v["until"] or None; hidden = v.get("hidden")
    for k in ("lat", "lng", "at", "goal", "beat", "told", "ask", "there", "quiet"): v.pop(k, None)
    v.update(end=late or M.now_ms(), how=how); gone = "Their place is no longer shared."; own = f"{ENDED if v.get('alarmed') else 'They ended it on their phone.'} {gone}"
    title, body = {"home": (f"{first} says: I am home", own), "stop": (f"{first} ended the walk", own),
                   "time": (f"{first}: the walk has ended", f"The time is over. They did not say that they are home, and we do not know. Call them. {gone}"),
                   "closed": (f"{first}: the walk has ended", f"LoopVib ended it. We do not know if they are home. Call them. {gone}")}[how]
    out = _friends(db, u, key, v, how, title, body, alarm=how in ("time", "closed"))
    if how in ("time", "closed") and not hidden: out += _me(db, u, key, v, "ended", "The walk has ended", "The time is over, and we ask your friends to call you. Your place is no longer shared." if how == "time" else "LoopVib ended it, and we ask your friends to call you. Your place is no longer shared.")
    return out

def _alarm(db: Session, u: M.User, key: str, v: dict, kind: str, title: str, body: str) -> list:
    now = M.now_ms(); end = now + ALARM_MIN * MIN; v.update(told=kind, toldAt=now, ask=None, last=v["until"] <= end, until=max(v["until"], end), proof=bool(v.get("lock")))      # last: this alarm set the end, so nothing more comes after it
    return _friends(db, u, key, v, kind, title, body, alarm=True)
def _secs(v: dict) -> int: return max(v["askS"], PROOF_S if v.get("proof") else LOCK_S if v.get("lock") else 0)
def _ask(db: Session, u: M.User, key: str, v: dict) -> list:
    s = _secs(v); v["ask"] = M.now_ms() + s * 1000
    return _me(db, u, key, v, "ask", "Are you all right?", f"Open LoopVib and {'say you are fine' if v.get('proof') else 'hold the button, or say you are fine'}. Else we write to your friends in {s} seconds.")
def _tick(db: Session, u: M.User, key: str, v: dict, seen_since: int = 0) -> list:
    """What the time has done to this walk. Changes v, answers what is to be sent. seen_since: when this server began to listen without a break. A break of ours is forgiven once for one silence, so that
    rounds that are slow again and again can never keep a silent phone quiet."""
    now = M.now_ms(); first = _first(u); out = _owed(db, u, key, v)
    if v.get("end"): return out
    if not _goes(u): return out + _over(db, u, key, v, "closed")
    if now >= v["until"]:
        if v.get("hidden") or v.get("told") and v.get("last"): return out + _over(db, u, key, v, "time")
        v["soon"] = False; out += _me(db, u, key, v, "over", "The time is over", "You did not say that you are home, so we write to your friends now. Say that you are home, or that you are fine.")
        out += _alarm(db, u, key, v, "time", f"{first}: the time is over", f"They did not say that they are home, and we do not know why. Call them now. Who said yes sees the last place we know for {ALARM_MIN} minutes more. In danger, call 112.")
    if "lat" in v and not _place_ok(db, u):
        for k in ("lat", "lng", "at"): v.pop(k, None)
    if v.get("hidden"): return out
    if v.get("told") is None:
        base = v["beat"]; g = v.get("grace") or [0, 0]
        if seen_since > base and g[0] != base: g = v["grace"] = [base, seen_since]
        if g[0] == base: base = max(base, g[1])
        if v.get("ask") and now >= v["ask"]: return out + _alarm(db, u, key, v, "letgo", f"{first} let go of the button", "We asked them and got no answer. We do not know why. Call them now. In danger, call 112.")
        if now - base >= v["lostS"] * 1000: return out + _alarm(db, u, key, v, "lost", f"We lost touch with {first}'s phone", "It may have no net or no battery. We do not know more than that. Call them now. In danger, call 112.")
        if not v.get("hold") and not v.get("ask") and now >= v.get("rest", 0): return out + _ask(db, u, key, v)
    if not v.get("soon") and v["until"] - now <= 5 * MIN: v["soon"] = True; out += _me(db, u, key, v, "soon", "Five minutes are left", "Say that you are home, or add time. Else we write to your friends that the time is over.")
    return out

_clock = {"at": 0.0, "since": 0}; _BORN = M.now_ms()
CLOCK, CLOCK_S = "walkclock", 45
def _clock_ok(db: Session) -> bool:
    """Did the clock look at the walks a moment ago? If not, the phone says that we can't reach anybody now."""
    r = db.get(M.KV, (CLOCK, "at"), populate_existing=True); return bool(r and (r.value or {}).get("at", 0) > M.now_ms() - CLOCK_S * 1000)
def sweep(db: Session) -> int:
    """Every five seconds, a job of its own. After a restart or a break of ours, a silence counts from now, once."""
    from .kvutil import kv_put
    t = time.monotonic(); now = M.now_ms(); n = 0
    if not _clock["at"] or t - _clock["at"] > 60: _clock["since"] = now
    _clock["at"] = t; since = _clock["since"]
    due = [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if not r.value or not r.value.get("end") or r.value.get("owe") or r.value["end"] <= now - DAY]; db.commit()
    for k in due:
        try:
            r = kv_lock(db, NS, k); v = dict(r.value or {}); u = db.get(M.User, k.split(":")[0], populate_existing=True); out: list = []
            if not v or not u or (v.get("end") or now) <= now - DAY: db.delete(r)
            else:
                out = _tick(db, u, k, v, since)
                if v != r.value: r.value = v
                n += bool(out)
            db.commit(); _send(out)
        except Exception:      # one walk's trouble silences no other
            db.rollback(); import logging; logging.getLogger("vibeloop.walk_home").exception("a walk's clock failed")
    kv_put(db, CLOCK, "at", {"at": M.now_ms()}); db.commit(); return n
def loop(stop, every_sec: int = 5):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: sweep(db)
        except Exception: import logging; logging.getLogger("vibeloop.walk_home").exception("walk me home: the clock failed")

# ---------------------------------------------------------------- what is shown
def _dev(x_device_id: str = Header(default="")) -> str: return x_device_id[:80]
def _wakes(db: Session, o: M.User, v: dict) -> bool:
    """Can we ring a phone of theirs at all? No phone that takes our messages, or their phone said that it may not show them."""
    from .session_end import live
    return o.id not in v.get("deaf", []) and bool(live(db, o))
def _view(db: Session, u: M.User, r: M.KV | None, dev: str) -> dict | None:
    if not r or not r.value or r.value.get("end") or r.value.get("hidden"): return None
    v = r.value; now = M.now_ms(); who = _with(db, u, v["friends"]); name = lambda i: who[i].name
    return {"id": r.key, "mine": v.get("dev", "") == dev, "clock": _clock_ok(db), "lock": bool(v.get("lock")), "secs": _secs(v), "needs": bool(v.get("lock") and v.get("alarmed")), "proof": bool(v.get("proof")), "fine": bool(v.get("fine")), "leftMs": max(0, v["until"] - now), "hold": bool(v.get("hold")), "n": v.get("n", 0), "askMs": max(0, v["ask"] - now) if v.get("ask") else None,
            "restMs": max(0, v.get("rest", 0) - now), "told": v.get("told"), "heard": _heard(db, r.key, v),
            "place": "lat" in v, "goal": (v.get("goal") or {}).get("name"), "metres": LL._left(v) if "lat" in v else None, "there": bool(v.get("there")),
            "friends": [{"id": i, "name": name(i), "yes": yes, "wake": _wakes(db, who[i], v)} for i, yes in v["friends"].items() if i in who]}
def _asks(db: Session, u: M.User) -> list[dict]:
    """Walks that run now and name me; only the friends' rows are looked at."""
    from .v2common import friends_of
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, func.split_part(M.KV.key, ":", 1).in_(friends_of(db, u.id) or [""]))) if _live(r.value) and u.id in r.value["friends"]]
    who = _with(db, u, [r.key.split(":")[0] for r in rows], runs=True); return [{"id": r.key, "name": who[i].name, "yes": r.value["friends"][u.id]} for r in rows if (i := r.key.split(":")[0]) in who]

@router.get("/me/walk-home")
def mine(dev: str = Depends(_dev), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import friends_of
    ok = _open(db, u); r = _running(db, u.id); out: list = []
    if r:
        v = dict(r.value); out = _tick(db, u, r.key, v, _BORN)
        if v != r.value: r.value = v; db.flush()
    can = [o for o in sorted(_with(db, u, friends_of(db, u.id)).values(), key=lambda o: o.name.lower())[:100] if _on(db, o)] if ok and not (r and not r.value.get("end")) else []
    # a friend's side needs no switch here: what they were asked still opens
    ans = {"available": ok, "clock": _clock_ok(db), "lockSecs": LOCK_S, "most": _num(db, u, "walkFriends", 4, 2, 5), "longest": LL.longest(db, u), "askSecs": _num(db, u, "walkAskSecs", 15, 10, 60), "lostSecs": _num(db, u, "walkLostSecs", 90, 60, 300), "restSecs": _num(db, u, "walkRestSecs", 120, 30, 600),
           "people": [{"id": o.id, "name": o.name} for o in can], "walk": _view(db, u, r, dev), "last": next((v["how"] for v in (q.value for q in _rows(db, u.id)) if v.get("how") in ("time", "closed") and not v.get("hidden") and v["end"] > M.now_ms() - 60 * MIN), None) if not r or r.value.get("end") else None, "asks": _asks(db, u)}
    db.commit(); _send(out); return ans

class Place(BaseModel): lat: float | None = Field(None, ge=-90, le=90, allow_inf_nan=False); lng: float | None = Field(None, ge=-180, le=180, allow_inf_nan=False); age: int = Field(0, ge=0, le=2 ** 53)      # age: how old the fix is, in ms
class Start(Place): to: list[str] = Field(min_length=1, max_length=5); minutes: int = Field(ge=LL.SHORT, le=LL.LONG); goal: LL.Goal | None = None; lock: bool = False      # lock: this phone has the lock of the app
def _at(b: Place) -> dict:
    """With the time it was found, not the time it came. A place older than AGE_MS is none."""
    return {"lat": round(b.lat, 5), "lng": round(b.lng, 5), "at": M.now_ms() - b.age} if b.lat is not None and b.lng is not None and b.age <= AGE_MS else {}
def _decoy(db: Session) -> bool:
    from .duress import decoy
    return decoy(db)

@router.post("/me/walk-home")
def start(b: Start, dev: str = Depends(_dev), u: M.User = Depends(write_limit("live_location")), db: Session = Depends(get_db)):
    if not _open(db, u): raise HTTPException(404, "Not available")
    ids = list(dict.fromkeys(b.to)); most = _num(db, u, "walkFriends", 4, 2, 5)
    if len(ids) > most: raise HTTPException(400, f"You can ask up to {most} friends")
    if b.minutes > (m := LL.longest(db, u)): raise HTTPException(400, f"At most {m} minutes")
    who = _with(db, u, ids)
    if len(who) != len(ids) or not all(_on(db, o) for o in who.values()): raise HTTPException(404, "One of them can't be asked now")
    if not _clock_ok(db): raise HTTPException(409, "We could not notice a silent phone now, so no walk can start. Call a friend and stay on the line")
    db.execute(select(M.User.id).where(M.User.id == u.id).with_for_update())      # two taps at once: one walk
    out: list = []
    if old := _running(db, u.id):
        v = dict(old.value); out = _tick(db, u, old.key, v, _BORN); old.value = v      # a new walk never makes the end of an old one quiet
        if not v.get("end"): db.commit(); _send(out); raise HTTPException(409, "A walk is running already")
        db.flush()
    now = M.now_ms(); past = [r.value for r in _rows(db, u.id) if r.value.get("start", 0) > now - DAY]
    for i in ids:
        if sum(i in v.get("off", []) or i in v["friends"] and v["friends"][i] is not True for v in past) >= ASKS_A_DAY: raise HTTPException(429, f"You asked {who[i].name} {ASKS_A_DAY} times today without a yes. Call them, or ask somebody else")
    key = f"{u.id}:{secrets.token_hex(8)}"; rest = _num(db, u, "walkRestSecs", 120, 30, 600)
    v = {"from": u.id, "start": now, "until": now + b.minutes * MIN, "friends": {i: None for i in ids}, "beat": now, "hold": False, "rest": now + rest * 1000, "ask": None, "told": None, "n": 0, "dev": dev, "lock": b.lock, "decoy": _decoy(db),
         "askS": _num(db, u, "walkAskSecs", 15, 10, 60), "lostS": _num(db, u, "walkLostSecs", 90, 60, 300), "restS": rest, **_at(b)}      # the seconds stay as the person saw them at the start
    if b.goal and b.goal.name.strip(): v["goal"] = {"name": b.goal.name.strip(), "lat": round(b.goal.lat, 5), "lng": round(b.goal.lng, 5)}
    r = M.KV(ns=NS, key=key, value=v); db.add(r); title, body = f"{_first(u)}: stay with me on my way?", "Say yes or no. You see where they are only after your yes, and only until it ends."
    for i in ids: _notice(db, i, key, title, body); out.append(_ordinary(i, key, "please", title, body))
    db.flush(); ans = _view(db, u, r, dev); db.commit(); _send(out); return ans

def _own(db: Session, u: M.User, dev: str, by: str | None = None) -> tuple[M.KV | None, dict]:
    """My running walk, for something only its own phone may do. A quiet call for help is heard from every phone."""
    r = _running(db, u.id); v = dict(r.value) if r else {}
    if v and v.get("dev", "") != dev and by != "second": raise HTTPException(409, "This walk runs on another phone. Take it over here first")
    return r, v

class Beat(Place): hold: bool; n: int = Field(ge=0, le=2 ** 53)
@router.put("/me/walk-home")
def beat(b: Beat, dev: str = Depends(_dev), u: M.User = Depends(write_limit("walk_beat")), db: Session = Depends(get_db)):
    """An older message that comes late still says that the phone lives, but never takes a let-go back. Another phone of the same person changes nothing."""
    r = _running(db, u.id)
    if not r: return {"walk": None}
    v = dict(r.value); now = M.now_ms(); out: list = []; first = _first(u)
    if _live(v) and v.get("dev", "") == dev:
        v["beat"] = now
        if b.n > v.get("n", 0):
            v["n"] = b.n; was = v.get("told")
            if (p := _at(b)) and p["at"] >= v.get("at", 0) and _place_ok(db, u): v.update(p)
            if (m := LL._left(v) if "lat" in v else None) is not None: v["there"] = m <= LL.THERE_M
            if b.hold: v.update(hold=True, fine=False)
            elif v.get("hold"): v.update(hold=False, fine=False, rest=0)      # let go just now: the question starts at once
            back = "An alarm was sent before that. We do not know if all is well. Call them to be sure."
            if was == "lost" and v.get("lock"):      # the phone is back, the person has not said anything yet: asked, and only the lock answers
                v.update(told=None); out += _calm(db, u, r.key, v, "back", f"{first}'s phone is back", back) + _ask(db, u, r.key, v)
            elif was == "lost" and not b.hold: v.update(told=None, rest=0); out += _calm(db, u, r.key, v, "back", f"{first}'s phone is back", back)
            elif b.hold and not v.get("proof") and was != "time":      # the finger was on the button when the time ended: only words answer that
                v.update(ask=None, rest=0)
                if was: v.update(told=None); out += _calm(db, u, r.key, v, "back", f"{first} holds the button again", ENDED)
    out += _tick(db, u, r.key, v, _BORN)
    r.value = v; db.flush(); ans = {"walk": _view(db, u, r, dev)}; db.commit(); _send(out); return ans

def _calm(db: Session, u: M.User, key: str, v: dict, kind: str, title: str, body: str) -> list:
    """Nothing calm is said to the friends after a quiet call for help."""
    return [] if v.get("quiet") else _friends(db, u, key, v, kind, title, body)
class By(BaseModel): by: Literal["own", "second"] | None = None; id: str | None = Field(None, max_length=80)      # which PIN opened the lock, as the phone found; id: the walk it was said for, when it comes late
def _quiet(db: Session, v: dict, by: str | None, lock: bool) -> bool:
    """Was this pressed under force? The second PIN, or a phone whose app was opened with it since the walk began, or no word of the lock after a quiet call. lock: this needs the lock, if the walk began with one; without it, refused."""
    if by: return by == "second"
    if _decoy(db) and not v.get("decoy"): return True
    if v.get("lock") and lock: raise HTTPException(403, "Unlock LoopVib first, then say it again")
    return False
def _help(db: Session, u: M.User, key: str, v: dict) -> list:
    """Nothing of it is shown on the walker's phone."""
    if v.get("quiet"): return []
    v["quiet"] = M.now_ms(); first = _first(u)
    return _friends(db, u, key, v, "help", f"{first} needs help", "They asked for it in a way that their phone does not show. Somebody may be next to them. Call 112 for them. Do not write to them about it.", alarm=True, at_once=True)

def _late(db: Session, u: M.User, b: By, r: M.KV | None, v: dict, dev: str) -> bool:
    """The second PIN, said without a net, comes when it can: for a walk that ran out meanwhile, or from a phone that does not own it any more, the friends are still told, and nothing else changes."""
    if b.by != "second": return False
    if b.id and (not r or r.key != b.id):
        r = kv_lock(db, NS, b.id) if b.id.startswith(u.id + ":") and db.get(M.KV, (NS, b.id)) else None; v = dict(r.value) if r else {}
        if v.get("how") != "time": return True      # ended with the lock, or gone, or told already (hidden)
    elif not r or v.get("dev", "") == dev: return False
    out = _help(db, u, r.key, v); r.value = v; db.commit(); _send(out); return True

@router.post("/me/walk-home/fine")
def fine(b: By = By(), dev: str = Depends(_dev), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, v = _own(db, u, dev, b.by)
    if _late(db, u, b, r, v, dev): return {"walk": _view(db, u, _running(db, u.id), dev)}
    if not r: return {"walk": None}
    now = M.now_ms(); out: list = []
    if _live(v):
        quiet = _quiet(db, v, b.by, bool(v.get("alarmed") or v.get("ask") or v.get("proof"))); open_ = v.get("told") or v.get("proof") or v.get("quiet")
        v.update(beat=now, ask=None, told=None, proof=False, fine=True, rest=now + v["restS"] * 1000)
        if quiet: out = _help(db, u, r.key, v)
        elif open_:
            if b.by == "own": v["quiet"] = None
            out = _calm(db, u, r.key, v, "fine", f"{_first(u)} says: I am fine", ENDED)
    out += _tick(db, u, r.key, v, _BORN); r.value = v; db.flush(); ans = {"walk": _view(db, u, r, dev)}; db.commit(); _send(out); return ans

@router.post("/me/walk-home/more")
def more(dev: str = Depends(_dev), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, v = _own(db, u, dev)
    if not _live(v) or not _open(db, u): raise HTTPException(409, "No walk is running")
    top = max(v["until"], v["start"] + LL.longest(db, u) * MIN); new = min(top, v["until"] + 15 * MIN)
    if new <= v["until"]: raise HTTPException(409, "This is the longest time. End it and start again")
    r.value = {**v, "until": new, "soon": False}; db.flush(); ans = {"walk": _view(db, u, r, dev)}; db.commit(); return ans

class Take(BaseModel): lock: bool = False
@router.post("/me/walk-home/take")
def take(b: Take, dev: str = Depends(_dev), u: M.User = Depends(write_limit("live_location")), db: Session = Depends(get_db)):
    """The old phone only shows it from now on. After an alarm the lock is still asked for, and here the lock of this phone."""
    r = _running(db, u.id); v = dict(r.value) if r else {}
    if not _live(v): raise HTTPException(409, "No walk is running")
    if v.get("alarmed") and v.get("lock") and not b.lock: raise HTTPException(409, "After an alarm only a phone with the lock of the app can take it over")
    now = M.now_ms(); out = []
    if v.get("dev", "") != dev: v.update(dev=dev, lock=bool(v.get("lock") or b.lock), beat=now, hold=False, rest=now + v["restS"] * 1000)
    out = _tick(db, u, r.key, v, _BORN); r.value = v; db.flush(); ans = {"walk": _view(db, u, r, dev)}; db.commit(); _send(out); return ans

class Off(BaseModel): id: str = Field(max_length=60)
@router.post("/me/walk-home/off")
def take_off(b: Off, dev: str = Depends(_dev), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One friend sees nothing any more and is told nothing."""
    r, v = _own(db, u, dev)
    if not _live(v) or b.id not in v["friends"]: raise HTTPException(404, "Not found")
    if v.get("alarmed"): raise HTTPException(409, "After an alarm nobody is taken off. End the walk and start again")
    r.value = {**v, "friends": {i: y for i, y in v["friends"].items() if i != b.id}, "off": [*v.get("off", []), b.id]}; db.flush(); ans = {"walk": _view(db, u, r, dev)}; db.commit(); return ans

class Stop(By): home: bool = False
@router.post("/me/walk-home/stop")
def stop(b: Stop = Stop(), dev: str = Depends(_dev), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """With the second PIN it is over on the phone; the friends keep the last place for an hour and hear that help is needed."""
    r, v = _own(db, u, dev, b.by)
    if _late(db, u, b, r, v, dev): return {"walk": _view(db, u, _running(db, u.id), dev)}
    if not r: return {"walk": None}
    if _quiet(db, v, b.by, True) or v.get("quiet") and b.by != "own":
        out = _help(db, u, r.key, v); v.update(hidden=True, ask=None, until=max(v["until"], M.now_ms() + ALARM_MIN * MIN))
    else: v["quiet"] = None; out = _over(db, u, r.key, v, "home" if b.home else "stop")
    r.value = v; db.commit(); _send(out); return {"walk": None}


def _asked(db: Session, wid: str, u: M.User) -> tuple[M.KV, M.User]:
    """Only a friend who was chosen and still is one; anybody else gets "not found", without a reason."""
    r = db.get(M.KV, (NS, wid), populate_existing=True); who = db.get(M.User, wid.split(":")[0]) if r and r.value else None
    if not who or u.id not in r.value["friends"] or u.id not in _with(db, who, [u.id]): raise HTTPException(404, "Not found")
    if who.suspended and (not r.value.get("end") or r.value.get("how") == "closed"):      # LoopVib ended it: the friends we asked to call may read that, without a place
        from .v2common import friends_of
        ok = who.id in friends_of(db, u.id) and not (who.settings or {}).get("deletedAt")
    else: ok = who.id in _with(db, u, [who.id], runs=not r.value.get("end"))
    if not ok: raise HTTPException(404, "Not found")
    return r, who
def _card(db: Session, r: M.KV, who: M.User, u: M.User) -> dict:
    v = r.value; yes = v["friends"][u.id]; base = {"id": r.key, "name": who.name, "userId": who.id, "yes": yes}
    if not _live(v): return {**base, "live": False, "how": v.get("how") or "time", "alarmed": bool(v.get("alarmed")) and yes is not False, "told": "help" if v.get("quiet") and yes is not False else None}
    if yes is False: return {**base, "live": True}      # they said no: left alone, also with an alarm
    from .map_shapes import map_tiles
    now = M.now_ms(); told = "help" if v.get("quiet") else v.get("told")
    out = {**base, "live": True, "leftMs": v["until"] - now, "told": told, "clock": _clock_ok(db), "wake": _wakes(db, u, v)}
    if yes is not True: return out
    see = {"lat": v["lat"], "lng": v["lng"]} if "lat" in v and _place_ok(db, who) else None
    return {**out, "alarmed": bool(v.get("alarmed")), "hold": bool(v.get("hold")), "asked": bool(v.get("ask")), "beatAgo": max(0, now - v["beat"]), "place": see, "atAgo": max(0, now - v["at"]) if see else None, "goal": (v.get("goal") or {}).get("name"), "metres": LL._left(v) if see else None, "there": bool(v.get("there")), "map": map_tiles(db) if see else None,
            "others": sum(y is True and i != u.id for i, y in v["friends"].items())}
@router.get("/walk-home/{wid}")
def look(wid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A friend who looks also makes us look: a silent phone is noticed here too."""
    r, who = _asked(db, wid, u); out: list = []
    if not r.value.get("end"):
        r = kv_lock(db, NS, wid); v = dict(r.value); out = _tick(db, who, wid, v, _BORN)
        if v.get("told") and v["friends"].get(u.id, False) is not False and v.get("seen", {}).get(u.id, 0) < v["toldAt"]: v["seen"] = {**v.get("seen", {}), u.id: M.now_ms()}
        if v != r.value: r.value = v; db.flush()
        if u.id not in v["friends"]: db.commit(); raise HTTPException(404, "Not found")
    ans = _card(db, r, who, u); db.commit(); _send(out); return ans
class Answer(BaseModel): yes: bool; rings: bool = True      # rings: may this phone show our messages, as it says itself
@router.post("/walk-home/{wid}/answer")
def answer(wid: str, b: Answer, u: M.User = Depends(write_limit("shared_board")), db: Session = Depends(get_db)):
    """Yes, no, and "I can't any more" at any time: the walker hears it at once."""
    r, who = _asked(db, wid, u); r = kv_lock(db, NS, wid)
    if not _live(r.value) or u.id not in r.value["friends"]: raise HTTPException(409, "It is over")
    was = r.value["friends"][u.id]; out: list = []; v = {**r.value, "friends": {**r.value["friends"], u.id: b.yes}, "deaf": [i for i in r.value.get("deaf", []) if i != u.id] + ([] if b.rings else [u.id])}; r.value = v
    if was is not b.yes:
        out = _me(db, who, wid, v, "answer", f"{_first(u)} {'is with you' if b.yes else 'can not be with you'}", ("They see where you are until it ends." + ("" if _wakes(db, u, v) else " But we can not wake their phone. In an alarm they see it only when they open LoopVib.")) if b.yes else "They do not see where you are.", by=u.id)
    db.flush(); ans = _card(db, r, who, u); db.commit(); _send(out); return ans
