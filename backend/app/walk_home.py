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

The clock is the server's: a phone that is off, broken or without net is noticed here, and the friends hear what we know and what we don't. We never say that a way is safe, nor that somebody is home
because of a place: only the person says that. Newest place only, never a trail, gone at the end. KV ns "walkhome", key "{uid}:{random}"; the row goes a day after the end, and with the account."""
import secrets, time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import live_location as LL, models as M
from .db import get_db
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

NAME, NS, MIN, DAY, LOUD_PER_HOUR = "walkHome", "walkhome", 60_000, 86_400_000, 5
ALARM_MIN = 60      # after an alarm the friends see the last place for at least so long
router = APIRouter(tags=["walk-home"])

def _open(db: Session, u: M.User) -> bool:
    """The walker's side: this switch, their own one, and everything "on my way" asks for."""
    return not u.suspended and _on(db, u) and LL.way_on(db, u) and LL._why_not(db, u) is None
def _on(db: Session, u: M.User) -> bool:
    from . import feature_center as FC
    from .realtime import feature
    return feature(db, u, NAME) is True and FC.may(db, u, NAME)
def _num(db: Session, u: M.User, name: str, otherwise: int, lo: int, hi: int) -> int:
    from .user_app import setting
    v = setting(db, "defaults.social." + name, u); return min(hi, max(lo, v)) if isinstance(v, int) and not isinstance(v, bool) else otherwise
def _live(v: dict) -> bool: return bool(v) and not v.get("end") and v.get("until", 0) > M.now_ms()
def _first(u: M.User) -> str: return (u.name or "").split(" ")[0][:40] or "Your friend"

def _with(db: Session, u: M.User, ids) -> dict[str, M.User]:
    """Of these, who is still a friend: nobody blocked, gone, suspended or under age."""
    from .adult import is_known_adult
    from .leaving import gone_for
    from .v2common import friends_of
    ids = set(ids) & set(friends_of(db, u.id))
    return {o.id: o for o in db.scalars(select(M.User).where(M.User.id.in_(list(ids) or [""]), M.User.suspended.is_(False))) if not gone_for(u, o) and is_known_adult(o)}
def _watch(db: Session, u: M.User, v: dict) -> dict[str, M.User]:
    """The friends of this walk who may be told now. Who said no is left alone."""
    return _with(db, u, [i for i, yes in v["friends"].items() if yes is not False])

def _rows(db: Session, uid: str) -> list[M.KV]: return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(uid + ":", autoescape=True))))
def _running(db: Session, uid: str) -> M.KV | None:
    r = next((r for r in _rows(db, uid) if not r.value.get("end")), None); return kv_lock(db, NS, r.key) if r else None

# ---------------------------------------------------------------- telling
def _say(db: Session, u: M.User, key: str, v: dict, kind: str, title: str, body: str, to, alarm: bool = False) -> list:
    """In the app for each, and what goes to the phones after the commit: an alarm as a letter that is tried again while it is true, the rest as an ordinary push."""
    to = list(to); p = {"id": key, "walk": True}
    for i in to: db.add(M.Notice(user_id=i, kind="safety", title=title, body=body, route="HelpNow", params=p))
    if not alarm: return [("push", i, title, body, p, i == u.id and kind != "answer") for i in to]      # the question to the walker comes through quiet hours too
    from .deadletter import duty
    hour = M.now_ms() - 60 * MIN; before = [a for r in _rows(db, u.id) for a in r.value.get("alarms", []) if a["at"] > hour]; at = M.now_ms()
    v["alarms"] = [*v.get("alarms", []), {"at": at, "to": to}][-20:]; v["say"] = f"{kind}{at}"
    return [("letters", duty(db, u.id, f"walk:{key.split(':')[-1]}", "HelpNow", to, title, body, lambda i: sum(i in a["to"] for a in before) < LOUD_PER_HOUR, {**p, "say": v["say"]}))]
def _send(out: list) -> None:
    from . import deadletter, push
    for o in out:
        if o[0] == "letters": push._submit(deadletter.now, o[1])
        else: push.queue(o[1], "addon", o[2], o[3], {"route": "HelpNow", "params": o[4], "must": True}, force=o[5])
def still(db: Session, params: dict, uid: str) -> bool:
    """Before each later try of a letter: this very alarm is still true, and nobody blocked the other or left since."""
    r = db.get(M.KV, (NS, str(params.get("id"))), populate_existing=True); v = (r.value if r else None) or {}; u = db.get(M.User, r.key.split(":")[0]) if r else None
    return bool(u and v.get("say") and v["say"] == params.get("say") and (_live(v) or v.get("end", 0) > M.now_ms() - 60 * MIN) and uid in _watch(db, u, v))

# ---------------------------------------------------------------- the clock
def _over(db: Session, u: M.User, key: str, v: dict, how: str) -> list:
    """The place goes first of all. how: home, stop (their own press), time, closed (a switch)."""
    to = _watch(db, u, v); first = _first(u); keep = {k: v[k] for k in ("from", "start", "until", "friends", "alarms") if k in v}
    late = how == "time" and v["until"] or None; v.clear(); v.update(keep, end=late or M.now_ms(), how=how)
    title, body = {"home": (f"{first} says: I am home", "They ended it on their phone. Their place is no longer shared."),
                   "stop": (f"{first} ended the walk", "They ended it on their phone. Their place is no longer shared."),
                   "time": (f"{first}: the time is over", "They did not say that they are home, and we do not know. Call them. Their place is no longer shared."),
                   "closed": (f"{first}: the walk has ended", "It was switched off. We do not know if they are home. Their place is no longer shared.")}[how]
    out = _say(db, u, key, v, how, title, body, to, alarm=how == "time")
    if how in ("time", "closed"): out += _say(db, u, key, v, "ended", "The walk has ended", "The time is over and your friends were told so. Your place is no longer shared." if how == "time" else "It was switched off and your friends were told so. Your place is no longer shared.", [u.id])
    return out

def _tick(db: Session, u: M.User, key: str, v: dict, seen_since: int = 0) -> list:
    """What the time has done to this walk. Changes v, answers what is to be sent. seen_since: when this server began to listen without a break; before that a silence may be ours."""
    now = M.now_ms(); first = _first(u)
    if v.get("end"): return []
    if now >= v["until"]: return _over(db, u, key, v, "time")
    if not _open(db, u): return _over(db, u, key, v, "closed")
    if v.get("told") is None:
        def tell(kind: str, title: str, body: str) -> list:
            v.update(told=kind, toldAt=now, until=max(v["until"], now + ALARM_MIN * MIN)); to = _watch(db, u, v); v["heard"] = len(to)
            return _say(db, u, key, v, kind, title, body, to, alarm=True)
        if v.get("ask") and now >= v["ask"]: v["ask"] = None; return tell("letgo", f"{first} let go of the button", f"We asked, and got no answer for {v['askS']} seconds. We do not know why. Call them now. In danger, call 112.")
        if now - max(v["beat"], seen_since) >= v["lostS"] * 1000: return tell("lost", f"We lost touch with {first}'s phone", "It may have no net or no battery. We do not know more than that. Call them now. In danger, call 112.")
        if not v.get("hold") and not v.get("ask") and now >= v.get("rest", 0): v["ask"] = now + v["askS"] * 1000; return _say(db, u, key, v, "ask", "Are you all right?", f"Open LoopVib and hold the button, or say you are fine. Else your friends are told in {v['askS']} seconds.", [u.id])
    if not v.get("soon") and v["until"] - now <= 5 * MIN: v["soon"] = True; return _say(db, u, key, v, "soon", "Five minutes are left", "Say that you are home, or add time. Else your friends are told that the time is over.", [u.id])
    return []

_clock = {"at": 0.0, "since": 0}
def sweep(db: Session) -> int:
    """Every ten seconds (chat_due). After a restart or a break of ours, everybody's silence counts from now."""
    t = time.monotonic(); now = M.now_ms(); n = 0
    if not _clock["at"] or t - _clock["at"] > 60: _clock["since"] = now
    _clock["at"] = t
    due = [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if not r.value or not r.value.get("end") or r.value["end"] <= now - DAY]; db.commit()
    for k in due:
        try:
            r = kv_lock(db, NS, k); v = dict(r.value or {}); u = db.get(M.User, k.split(":")[0], populate_existing=True); out: list = []
            if not v or not u or (v.get("end") or now) <= now - DAY: db.delete(r)
            elif not v.get("end"):
                out = _tick(db, u, k, v, _clock["since"])
                if v != r.value: r.value = v
                n += bool(out)
            db.commit(); _send(out)
        except Exception:      # one walk's trouble silences no other
            db.rollback(); import logging; logging.getLogger("vibeloop.walk_home").exception("a walk's clock failed")
    return n

# ---------------------------------------------------------------- what is shown
def _view(db: Session, u: M.User, r: M.KV | None) -> dict | None:
    if not r or not r.value or r.value.get("end"): return None
    v = r.value; now = M.now_ms(); who = _with(db, u, v["friends"]); name = lambda i: who[i].name
    return {"id": r.key, "leftMs": max(0, v["until"] - now), "hold": bool(v.get("hold")), "n": v.get("n", 0), "askMs": max(0, v["ask"] - now) if v.get("ask") else None, "restMs": max(0, v.get("rest", 0) - now), "told": v.get("told"), "heard": v.get("heard") if v.get("told") else None,
            "place": "lat" in v, "placeAt": v.get("at"), "goal": (v.get("goal") or {}).get("name"), "metres": LL._left(v) if "lat" in v else None, "there": bool(v.get("there")),
            "friends": [{"id": i, "name": name(i), "yes": yes} for i, yes in v["friends"].items() if i in who]}
def _asks(db: Session, u: M.User) -> list[dict]:
    """Walks that run now and name me; only the friends' rows are looked at."""
    from .v2common import friends_of
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, func.split_part(M.KV.key, ":", 1).in_(friends_of(db, u.id) or [""]))) if _live(r.value) and u.id in r.value["friends"]]
    who = _with(db, u, [r.key.split(":")[0] for r in rows]); return [{"id": r.key, "name": who[i].name, "yes": r.value["friends"][u.id]} for r in rows if (i := r.key.split(":")[0]) in who]

@router.get("/me/walk-home")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import friends_of
    ok = _open(db, u); r = _running(db, u.id); out: list = []
    if r:
        v = dict(r.value); out = _tick(db, u, r.key, v, M.now_ms())
        if v != r.value: r.value = v; db.flush()
    can = [o for o in sorted(_with(db, u, friends_of(db, u.id)).values(), key=lambda o: o.name.lower())[:100] if _on(db, o)] if ok and not (r and not r.value.get("end")) else []
    # a friend's side needs no switch here: what they were asked still opens
    ans = {"available": ok, "most": _num(db, u, "walkFriends", 4, 2, 5), "longest": LL.longest(db, u), "askSecs": _num(db, u, "walkAskSecs", 15, 10, 60), "lostSecs": _num(db, u, "walkLostSecs", 90, 60, 300), "restSecs": _num(db, u, "walkRestSecs", 120, 30, 600),
           "people": [{"id": o.id, "name": o.name} for o in can], "walk": _view(db, u, r), "last": next((v["how"] for v in (q.value for q in _rows(db, u.id)) if v.get("how") in ("time", "closed") and v["end"] > M.now_ms() - 60 * MIN), None) if not r or r.value.get("end") else None, "asks": _asks(db, u) if _on(db, u) else []}
    db.commit(); _send(out); return ans

class Place(BaseModel): lat: float | None = Field(None, ge=-90, le=90, allow_inf_nan=False); lng: float | None = Field(None, ge=-180, le=180, allow_inf_nan=False)
class Start(Place): to: list[str] = Field(min_length=1, max_length=5); minutes: int = Field(ge=LL.SHORT, le=LL.LONG); goal: LL.Goal | None = None
def _at(b: Place) -> dict: return {"lat": round(b.lat, 5), "lng": round(b.lng, 5), "at": M.now_ms()} if b.lat is not None and b.lng is not None else {}

@router.post("/me/walk-home")
def start(b: Start, u: M.User = Depends(write_limit("live_location")), db: Session = Depends(get_db)):
    if not _open(db, u): raise HTTPException(404, "Not available")
    ids = list(dict.fromkeys(b.to)); most = _num(db, u, "walkFriends", 4, 2, 5)
    if len(ids) > most: raise HTTPException(400, f"You can ask up to {most} friends")
    if b.minutes > (m := LL.longest(db, u)): raise HTTPException(400, f"At most {m} minutes")
    who = _with(db, u, ids)
    if len(who) != len(ids) or not all(_on(db, o) for o in who.values()): raise HTTPException(404, "One of them can't be asked now")
    db.execute(select(M.User.id).where(M.User.id == u.id).with_for_update())      # two taps at once: one walk
    if old := _running(db, u.id):
        if _live(old.value): raise HTTPException(409, "A walk is running already")
        v = dict(old.value); _send(_over(db, u, old.key, v, "time")); old.value = v
    now = M.now_ms(); key = f"{u.id}:{secrets.token_hex(8)}"; rest = _num(db, u, "walkRestSecs", 120, 30, 600)
    v = {"from": u.id, "start": now, "until": now + b.minutes * MIN, "friends": {i: None for i in ids}, "beat": now, "hold": False, "rest": now + rest * 1000, "ask": None, "told": None, "n": 0,
         "askS": _num(db, u, "walkAskSecs", 15, 10, 60), "lostS": _num(db, u, "walkLostSecs", 90, 60, 300), "restS": rest, **_at(b)}      # the seconds stay as the person saw them at the start
    if b.goal and b.goal.name.strip(): v["goal"] = {"name": b.goal.name.strip(), "lat": round(b.goal.lat, 5), "lng": round(b.goal.lng, 5)}
    r = M.KV(ns=NS, key=key, value=v); db.add(r); out = _say(db, u, key, v, "please", f"{_first(u)}: stay with me on my way?", "Say yes or no. You see where they are only after your yes, and only until it ends.", ids)
    db.flush(); ans = _view(db, u, r); db.commit(); _send(out); return ans

class Beat(Place): hold: bool; n: int = Field(ge=0, le=2 ** 53)
@router.put("/me/walk-home")
def beat(b: Beat, u: M.User = Depends(write_limit("walk_beat")), db: Session = Depends(get_db)):
    """An older message that comes late still says that the phone lives, but never takes a let-go back."""
    r = _running(db, u.id)
    if not r: return {"walk": None}
    v = dict(r.value); now = M.now_ms(); out: list = []; first = _first(u)
    if _live(v) and _open(db, u):
        v["beat"] = now; fresh = b.n > v.get("n", 0)
        if fresh:
            v["n"] = b.n; was = v.get("told"); v.update(_at(b))
            if (m := LL._left(v) if "lat" in v else None) is not None: v["there"] = m <= LL.THERE_M
            if b.hold:
                v.update(hold=True, ask=None, rest=0)
                if was: v.update(told=None, say=None); out += _say(db, u, r.key, v, "back", f"{first} holds the button again", "Their phone answers. Ask them if all is well.", _watch(db, u, v))
            else:
                if v.get("hold"): v.update(hold=False, rest=0)      # let go just now: the question starts at once
                if was == "lost": v.update(told=None, say=None, rest=0); out += _say(db, u, r.key, v, "back", f"{first}'s phone is back", "It has net again. Nobody holds the button yet, so we ask them now.", _watch(db, u, v))
    out += _tick(db, u, r.key, v, now)
    r.value = v; db.flush(); ans = {"walk": _view(db, u, r)}; db.commit(); _send(out); return ans

@router.post("/me/walk-home/fine")
def fine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _running(db, u.id)
    if not r: return {"walk": None}
    v = dict(r.value); now = M.now_ms(); out: list = []
    if _live(v):
        was = v.get("told"); v.update(beat=now, ask=None, told=None, say=None, rest=now + v["restS"] * 1000)
        if was: out = _say(db, u, r.key, v, "fine", f"{_first(u)} says: I am fine", "The walk goes on. Ask them if you want to be sure.", _watch(db, u, v))
    out += _tick(db, u, r.key, v, now); r.value = v; db.flush(); ans = {"walk": _view(db, u, r)}; db.commit(); _send(out); return ans

@router.post("/me/walk-home/more")
def more(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _running(db, u.id); v = dict(r.value) if r else {}
    if not _live(v) or not _open(db, u): raise HTTPException(409, "No walk is running")
    top = max(v["until"], v["start"] + LL.longest(db, u) * MIN); new = min(top, v["until"] + 15 * MIN)
    if new <= v["until"]: raise HTTPException(409, "This is the longest time. End it and start again")
    r.value = {**v, "until": new, "soon": False}; db.flush(); ans = {"walk": _view(db, u, r)}; db.commit(); return ans

class Stop(BaseModel): home: bool = False
@router.post("/me/walk-home/stop")
def stop(b: Stop = Stop(), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if (r := _running(db, u.id)): v = dict(r.value); out = _over(db, u, r.key, v, "home" if b.home else "stop"); r.value = v; db.commit(); _send(out)
    return {"walk": None}


def _asked(db: Session, wid: str, u: M.User) -> tuple[M.KV, M.User]:
    """Only a friend who was chosen and still is one; anybody else gets "not found", without a reason."""
    r = db.get(M.KV, (NS, wid), populate_existing=True); who = db.get(M.User, wid.split(":")[0]) if r and r.value else None
    if not who or u.id not in r.value["friends"] or u.id not in _with(db, who, [u.id]) or who.id not in _with(db, u, [who.id]): raise HTTPException(404, "Not found")
    return r, who
def _card(db: Session, r: M.KV, who: M.User, u: M.User) -> dict:
    v = r.value; yes = v["friends"][u.id]; base = {"id": r.key, "name": who.name, "userId": who.id, "yes": yes}
    if not _live(v) or not _open(db, who): return {**base, "live": False, "how": v.get("how") or ("closed" if _live(v) else "time")}
    from .map_shapes import map_tiles
    now = M.now_ms(); out = {**base, "live": True, "leftMs": v["until"] - now, "told": v.get("told"), "toldAt": v.get("toldAt") if v.get("told") else None}
    if yes is not True: return out
    see = {"lat": v["lat"], "lng": v["lng"]} if "lat" in v else None
    return {**out, "hold": bool(v.get("hold")), "asked": bool(v.get("ask")), "beatAgo": max(0, now - v["beat"]), "place": see, "at": v.get("at"), "goal": (v.get("goal") or {}).get("name"), "metres": LL._left(v) if see else None, "there": bool(v.get("there")), "map": map_tiles(db) if see else None,
            "others": sum(y is True and i != u.id for i, y in v["friends"].items())}
@router.get("/walk-home/{wid}")
def look(wid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _card(db, *_asked(db, wid, u), u)
class Answer(BaseModel): yes: bool
@router.post("/walk-home/{wid}/answer")
def answer(wid: str, b: Answer, u: M.User = Depends(write_limit("shared_board")), db: Session = Depends(get_db)):
    """Yes, no, and "I can't any more" at any time: the walker hears it at once."""
    r, who = _asked(db, wid, u); r = kv_lock(db, NS, wid)
    if not _live(r.value) or not _open(db, who): raise HTTPException(409, "It is over")
    if b.yes and not _on(db, u): raise HTTPException(404, "Not available")
    was = r.value["friends"][u.id]; out: list = []
    if was is not b.yes:
        v = {**r.value, "friends": {**r.value["friends"], u.id: b.yes}}; r.value = v
        out = _say(db, who, wid, v, "answer", f"{_first(u)} {'is with you' if b.yes else 'can not be with you'}", "They see where you are until it ends." if b.yes else "They do not see where you are.", [who.id])
    db.flush(); ans = _card(db, r, who, u); db.commit(); _send(out); return ans
