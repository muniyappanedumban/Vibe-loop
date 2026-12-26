"""Handy answers (owner's yes, 26 Dec 2026; vibeloop4; every switch OFF, every answer OFF). 240 small answers for every part of LoopVib. They are worked out in the
app and in the admin panel (mobile/src/handy/lib); what a person types never comes here. The server only knows WHO sees WHICH answer.
  GET  /handy                          the answers this person sees now, what they hid, their favourites, and how often a counted one may still be used today
  PUT  /handy/{id}/mine {off, fav, ok, num, quiet}   their own choice. ok: "my friends may see this about me" (only for SHARED); num: their own number (OWN_NUM);
                                       quiet: the kinds of notices that shall not ring (set-learns-what-you-ignore)
  POST /handy/{id}/use                 one use of an answer that the admin counts by day; 429 when today's are used up
  GET  /admin/handy                    every answer with its rules, which ones wait and why, the last changes
  PUT  /admin/handy/{id}               the rules of one answer: on, share of people, states, kind of account, plan, app or web, uses a day, own switch, end, second person, its number.
                                       was: the rules the page showed; when somebody changed them meanwhile the answer is 409 and nothing is written over
  POST /admin/handy/all {sec, on}      all answers of one part, or of all parts
  POST /admin/handy/{id}/second        the second person's yes or no to what waits; never the one who asked
  POST /admin/handy/undo {id}          takes the last change back: the one the page shows on top, no other
  GET  /admin/handy/person?q=          why somebody sees an answer or not
What works by itself inside the server is in handy_live.py; the real numbers behind the staff answers are in handy_real.py.
An answer is shown when the main switch, the switch of its part (both in the Feature Center) and its own rules all say yes. KV: appcfg/handy {id: rules},
appcfg/handyLog {items}, handyme/<person> {off, fav, ok, num, quiet, day, used}.
"A second person must say yes" (two): what an admin changes then is only written down as `next`; what is in force stays until somebody else says yes. Switching off never waits."""
import json
import zlib
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .handy_keys import ALSO, KEY, MAIN, NUM, OWN_NUM, PLACE, SAME, WAITS
from .india_states import hit
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["handy"])
BOOK = json.loads((Path(__file__).parent / "data" / "handy.json").read_text(encoding="utf-8"))
ITEMS: dict[str, dict] = {x["id"]: x for x in BOOK["items"]}
CFG, LOG, ME, KEEP = ("appcfg", "handy"), ("appcfg", "handyLog"), "handyme", 60
SHARED = ("chat-reply-rhythm", "chat-let-them-sleep")      # they tell a friend something about the person: only after that person's own yes
KINDS = ("general", "professional", "organisation")
EVERY = {"share": 100, "states": [], "kinds": [], "paid": False, "places": []}      # everybody
NEW = {"on": False, **EVERY, "limit": 0, "own": True, "days": 0, "two": False, "num": 0, "since": 0, "by": "", "second": "", "next": None}      # num 0: the usual number
PLAIN = ("on", *EVERY, "limit", "own", "days", "two", "num")      # what an admin chooses; since (when it started), by (who asked), second (who said yes) and next (what waits) are kept here
QUIETER = "set-learns-what-you-ignore"


# ---------------------------------------------------------------- who sees what
def rules(db: Session) -> dict[str, dict]:
    """The rules of every answer an admin has touched; the others are NEW (off). Shared for half a minute; a change of this process is seen at once."""
    from .cache import cache
    if db.info.get("handy_dirty"): return dict((db.get(M.KV, CFG) or M.KV(value={})).value or {})
    return cache.get_or_set("handy:rules", 30, lambda: dict((db.get(M.KV, CFG) or M.KV(value={})).value or {})) or {}

def of(r: dict, i: str) -> dict:
    """A rule of the ad place itself has no rule about people: it is on for everybody or for nobody, on the server and on the phone."""
    return {**NEW, **(r.get(i) or {}), **({"own": False} if i in SAME else {}), **(EVERY if i in PLACE else {})}

def ended(s: dict, now: int) -> bool: return bool(s["on"] and s["days"] and now > s["since"] + s["days"] * N.DAY)

def number(s: dict, i: str, m: dict | None = None) -> int:
    """The number of an answer: the person's own where they may choose, else the admin's, else the usual one."""
    own = (m or {}).get("num", {}).get(i) if i in OWN_NUM else None; return int(own or s["num"] or NUM[i][1])

def share(i: str, uid: str) -> int: return zlib.crc32(f"{i}:{uid}".encode()) % 100      # the same person stays inside when the share grows

def mine(db: Session, uid: str) -> dict:
    v = N.get(db, ME, uid); return {"off": list(v.get("off") or []), "fav": list(v.get("fav") or []), "ok": list(v.get("ok") or []), "num": dict(v.get("num") or {}), "quiet": list(v.get("quiet") or []), "used": dict(v.get("used") or {}) if v.get("day") == N.today() else {}}

def person(db: Session, u: M.User, place: str | None = None) -> dict:
    """What the rules ask about somebody: state, kind of account, paid plan, app or web. Nothing else is looked at."""
    from .config_resolver import plan_of
    from .feature_registry import CLIENT
    from .routes_account_mode import account_mode
    return {"id": u.id, "state": (u.state or "").upper(), "kind": account_mode(db, u) or "general", "paid": bool(plan_of(db, u)), "place": place or ("web" if (CLIENT.get() or {}).get("platform") == "web" else "app")}

def reason(i: str, s: dict, p: dict, m: dict, now: int) -> str:
    """"" = shown. Otherwise the first rule that says no; the admin page has a sentence for each word."""
    if i in WAITS: return "waits"
    if not s["on"]: return "two" if (s["next"] or {}).get("on") else "off"
    if ended(s, now): return "ended"
    if s["states"] and not hit(p["state"], s["states"]): return "state"
    if s["kinds"] and p["kind"] not in s["kinds"]: return "kind"
    if s["paid"] and not p["paid"]: return "plan"
    if s["places"] and p["place"] not in s["places"]: return "place"
    if share(i, p["id"]) >= s["share"]: return "share"
    if s["own"] and i in m["off"]: return "mine"
    if s["limit"] and m["used"].get(i, 0) >= s["limit"]: return "limit"
    return ""

def parts(db: Session, u: M.User, at: str | None = None) -> dict[str, bool]:
    """The two switches above an answer, from the Feature Center: the main one and the one of its part. at: as an Android phone, an iPhone or a browser of this person gets them,
    when staff ask; that is not counted as if the person had used something."""
    from .realtime import feature
    if at:
        from . import config_resolver as R
        from .feature_registry import asked
        f = R.features_of(db, u, client={"platform": at}); return {k: asked(f, MAIN) and asked(f, x) for k, x in KEY.items()}
    if not feature(db, u, MAIN): return {k: False for k in KEY}
    return {k: bool(feature(db, u, f)) for k, f in KEY.items()}

def having(db: Session, u: M.User | None, *ids: str) -> dict[str, int]:
    """For a part of the server that works by itself (a notice, the feed): which of these answers this person has now, each with its number (0: it has none).
    The switches are asked first, so while they are off this is one look and nothing is read."""
    from .realtime import feature
    if u is None or not feature(db, u, MAIN): return {}
    r = rules(db); want = [i for i in ids if (r.get(i) or {}).get("on") and feature(db, u, KEY[ITEMS[i]["sec"]])]
    if not want: return {}
    p, m, now = person(db, u), mine(db, u.id), M.now_ms()
    return {i: number(of(r, i), i, m) if i in NUM else 0 for i in want if not reason(i, of(r, i), p, m, now)}

def shown(db: Session, u: M.User | None, i: str) -> bool: return i in having(db, u, i)

def everywhere(db: Session, i: str) -> bool:
    """For work that belongs to nobody in particular (which ad place is kept): on for everybody, without a rule about people."""
    from .config_resolver import resolve
    f = resolve(db, None)["features"]
    return f.get(MAIN) is True and f.get(KEY[ITEMS[i]["sec"]]) is True and not reason(i, {**of(rules(db), i), **EVERY}, {"id": ""}, {"off": [], "used": {}}, M.now_ms())

def _known(i: str) -> dict:
    if i not in ITEMS: raise HTTPException(404, "Not available")
    return ITEMS[i]


# ---------------------------------------------------------------- people
def view(db: Session, u: M.User) -> dict:
    on, r, p, m, now = parts(db, u), rules(db), person(db, u), mine(db, u.id), M.now_ms(); items = {}; hid = []
    for i, x in ITEMS.items():
        if x["how"] == "staff" or not on[x["sec"]] or i not in r: continue
        s = of(r, i); why = reason(i, s, p, m, now)
        if why == "mine": hid.append(i)
        elif why in ("", "limit"): items[i] = {"own": s["own"], **({"left": max(0, s["limit"] - m["used"].get(i, 0))} if s["limit"] else {}), **({"num": number(s, i, m)} if i in NUM else {})}
    return {"items": items, "off": hid, "fav": [i for i in m["fav"] if i in items or i in hid], "ok": [i for i in m["ok"] if i in SHARED], "quiet": m["quiet"], "lim": {i: NUM[i][2:] for i in OWN_NUM if i in items}}

@router.get("/handy")
def my_handy(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, MAIN); return view(db, u)

class MineIn(BaseModel):
    off: bool | None = None; fav: bool | None = None; ok: bool | None = None; num: int | None = Field(None, ge=0, le=100_000); quiet: list[str] | None = Field(None, max_length=60)

def _may_be_quiet(kinds: list[str]) -> list[str]:
    """Calls, safety, money and account notices always ring as they are."""
    from .push import CATEGORY
    if bad := [k for k in kinds if CATEGORY.get(k) not in ("social", "messages") or k in ("message", "mention", "ping")]: raise HTTPException(422, f"This one always rings: {bad[0][:20]}")
    return sorted(set(kinds))

@router.put("/handy/{hid}/mine")
def my_choice(hid: str, b: MineIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    N.need(db, u, MAIN); x = _known(hid)
    if x["how"] == "staff": raise HTTPException(404, "Not available")
    if b.off and not of(rules(db), hid)["own"]: raise HTTPException(409, "This one is the same for everybody and can't be hidden")
    if b.ok is not None and hid not in SHARED: raise HTTPException(422, "There is nothing to share here")
    if b.num is not None and hid not in OWN_NUM: raise HTTPException(422, "This one has no number of your own")
    if b.num and not NUM[hid][2] <= b.num <= NUM[hid][3]: raise HTTPException(422, f"From {NUM[hid][2]} to {NUM[hid][3]}")
    if b.quiet is not None and hid != QUIETER: raise HTTPException(422, "This one has no list of your own")
    quiet = _may_be_quiet(b.quiet) if b.quiet is not None else None
    r = kv_lock(db, ME, u.id, {}); v = dict(r.value or {})
    for k, w in (("off", b.off), ("fav", b.fav), ("ok", b.ok)):
        if w is not None: v[k] = sorted({*(v.get(k) or []), hid} if w else {*(v.get(k) or [])} - {hid})
    if b.num is not None: v["num"] = {**{k: n for k, n in (v.get("num") or {}).items() if k != hid}, **({hid: b.num} if b.num else {})}      # 0: the usual number again
    if quiet is not None: v["quiet"] = quiet
    r.value = v; db.commit(); return view(db, u)

@router.post("/handy/{hid}/use")
def use(hid: str, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """Counted only when the admin set a number a day. The row is locked, so two presses at once count twice."""
    N.need(db, u, MAIN); x = _known(hid); s = of(rules(db), hid)
    if x["how"] == "staff" or not parts(db, u)[x["sec"]]: raise HTTPException(404, "Not available")
    r = kv_lock(db, ME, u.id, {}); why = reason(hid, s, person(db, u), mine(db, u.id), M.now_ms())
    if why == "limit": db.rollback(); raise HTTPException(429, "That is all for today. It is back tomorrow")
    if why: db.rollback(); raise HTTPException(404, "Not available")
    if not s["limit"]: db.rollback(); return {"left": None}
    v = dict(r.value or {}); d = N.today(); used = dict(v.get("used") or {}) if v.get("day") == d else {}; used[hid] = used.get(hid, 0) + 1
    r.value = {**v, "day": d, "used": used}; db.commit(); return {"left": max(0, s["limit"] - used[hid])}


# ---------------------------------------------------------------- staff
class RulesIn(BaseModel):
    on: bool; share: int = Field(100, ge=0, le=100); states: list[str] = Field(default_factory=list, max_length=40); kinds: list[Literal["general", "professional", "organisation"]] = Field(default_factory=list, max_length=3)
    paid: bool = False; places: list[Literal["app", "web"]] = Field(default_factory=list, max_length=2); limit: int = Field(0, ge=0, le=1000); own: bool = True; days: int = Field(0, ge=0, le=365); two: bool = False; num: int = Field(0, ge=0, le=100_000)
    reason: str = Field(min_length=5, max_length=300); was: dict | None = None

class AllIn(BaseModel): sec: str | None = Field(None, max_length=20); on: bool; reason: str = Field(min_length=5, max_length=300)
class WhyIn(BaseModel): reason: str = Field(min_length=5, max_length=300)
class SecondIn(WhyIn): yes: bool = True; was: dict | None = None
class UndoIn(WhyIn): id: str | None = Field(None, max_length=40)

def _states() -> list[dict]:
    from .geo_india import STATES
    return [{"code": c, "name": n} for c, n, *_ in STATES]

def _write(db: Session, a: M.User, change: dict[str, dict], what: str, why: str) -> None:
    """One change of one or many answers: kept with what was there before, so that it can be taken back, and written in the activity record."""
    r = kv_lock(db, *CFG, {}); now = dict(r.value or {}); before = {i: now.get(i) for i in change}; now.update(change); r.value = now
    log = kv_lock(db, *LOG, {}); items = list((log.value or {}).get("items") or [])
    log.value = {"items": [{"id": M.nid("hc"), "at": M.now_ms(), "by": a.id, "name": a.name, "what": what, "why": why, "before": before}, *items][:KEEP]}
    audit(db, a.handle, "handy.change", f"{what} ({why})"); _done(db)

def _done(db: Session) -> None:
    from .cache import cache
    db.info["handy_dirty"] = True; db.commit(); cache.delete("handy:rules")

OFF = {"on": False, "since": 0, "by": "", "second": "", "next": None}

def _now(db: Session) -> dict:
    """The rules under the lock, not the copy of half a minute: two admins at once don't write over each other."""
    return dict(kv_lock(db, *CFG, {}).value or {})

def _still(db: Session, hid: str, old: dict, was: dict | None) -> None:
    if was is None or of({hid: {k: v for k, v in was.items() if k in NEW}}, hid) == old: return
    db.rollback(); raise HTTPException(409, "Somebody changed this answer meanwhile. Look at it again")

def _started(old: dict, n: dict, who: str) -> dict:
    """Who switched it on and when. The days run from there, and again from now when their number changes or when they were over."""
    now = M.now_ms(); return {} if old["on"] and not ended(old, now) and n["days"] == old["days"] else {"since": now, "by": who, "second": ""}

@router.get("/admin/handy")
def desk(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .config_resolver import resolve
    from .feature_center import inventory, switch_lines
    from .cache import cache
    from .handy_real import may
    r = rules(db); log = N.get(db, *LOG).get("items") or []; f = resolve(db, None)["features"]; V = M.KV.value; some = lambda k: func.json_array_length(V[k]) > 0      # noqa: E731
    name = lambda k: (inventory().get(k) or switch_lines().get(k) or {}).get("name") or k      # noqa: E731
    also = {i: [name(k) for k in q if f.get(k) is not True] for i, q in ALSO.items()}
    return {"rules": {i: of(r, i) for i in r if i in ITEMS}, "waits": WAITS, "also": {i: q for i, q in also.items() if q}, "same": SAME, "place": PLACE, "nums": {i: dict(zip(("label", "usual", "least", "most"), n)) for i, n in NUM.items()}, "real": may(db, a), "states": _states(), "log": [{k: x.get(k) for k in ("id", "at", "name", "what", "why")} for x in log[:20]], "undo": bool(log), "me": a.id,
            "people": cache.get_or_set("handy:people", 60, lambda: db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == ME, or_(some("off"), some("fav"), some("ok"), some("quiet"), V["num"].as_string() != "{}"))) or 0)}

@router.put("/admin/handy/{hid}")
def one(hid: str, b: RulesIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    x = _known(hid)
    if b.on and hid in WAITS: raise HTTPException(409, f"This one waits. {WAITS[hid]}")
    if bad := [s for s in b.states if s not in {q["code"] for q in _states()}]: raise HTTPException(422, f"No state has the code {bad[0]}")
    if b.num and (hid not in NUM or not NUM[hid][2] <= b.num <= NUM[hid][3]): raise HTTPException(422, f"From {NUM[hid][2]} to {NUM[hid][3]}" if hid in NUM else "This answer has no number")
    r = _now(db); old = of(r, hid); _still(db, hid, old, b.was); staff = x["how"] == "staff"      # a staff answer has no rule about people
    n = of({hid: {k: v for k, v in b.model_dump().items() if k in PLAIN and (not staff or k in ("on", "days", "two"))}}, hid); n = {k: n[k] for k in PLAIN}
    base = {**old, **OFF} if old["on"] and not n["on"] else old; rest = {k for k in PLAIN if n[k] != base[k]}      # switching off happens now, whatever else is asked
    if n["on"] and ended(old, M.now_ms()): rest.add("on")      # its days are over: it starts again
    if not rest and base == old:
        if not old["next"]: db.rollback(); raise HTTPException(409, "Nothing is different")
        s, word = {**old, "next": None}, "what waited was taken back"
    elif rest and (old["two"] or n["two"] and n["on"] and rest != {"two"}): s, word = {**base, "two": True, "next": n, "by": a.id}, "waits for a second yes"
    else: s, word = {**base, **n, "next": None, **(_started(base, n, a.id) if n["on"] else {})}, "switched on" if n["on"] and not old["on"] else "switched off" if old["on"] and not n["on"] else "changed"
    _write(db, a, {hid: s}, f"{x['name']}: {word}", b.reason); return desk(a, db)

@router.post("/admin/handy/all")
def every(b: AllIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    names = {x["id"]: x["name"] for x in BOOK["sections"]}
    if b.sec is not None and b.sec not in names: raise HTTPException(404, "Not available")
    r, now, change, wait = _now(db), M.now_ms(), {}, 0
    for i, x in ITEMS.items():
        old = of(r, i)
        if b.sec not in (None, x["sec"]) or i in WAITS: continue
        if not b.on:
            if old["on"] or old["next"]: change[i] = {**old, **OFF}
        elif old["on"] and not ended(old, now) or (old["next"] or {}).get("on"): continue      # it runs, or it is asked for already
        elif old["two"]: change[i] = {**old, "next": {**{k: old[k] for k in PLAIN}, "on": True}, "by": a.id}; wait += 1
        else: change[i] = {**old, "on": True, "next": None, **_started({**old, "on": False}, old, a.id)}
    if not change: db.rollback(); raise HTTPException(409, "Nothing is different")
    _write(db, a, change, f"{len(change)} answers of {names[b.sec] if b.sec else 'every part'}: switched {'on' if b.on else 'off'}" + (f"; {wait} of them wait for a second yes" if wait else ""), b.reason); return desk(a, db)

@router.post("/admin/handy/undo")
def undo(b: UndoIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    r = kv_lock(db, *CFG, {}); log = kv_lock(db, *LOG, {}); items = list((log.value or {}).get("items") or [])
    if not items: db.rollback(); raise HTTPException(409, "There is nothing to take back")
    if b.id and items[0].get("id") != b.id: db.rollback(); raise HTTPException(409, "There is a newer change by now. Look at the list again")
    x, now = items[0], dict(r.value or {})
    for i, s in x["before"].items():
        if s is None: now.pop(i, None)
        else: now[i] = s
    r.value = now; log.value = {"items": items[1:]}; audit(db, a.handle, "handy.undo", f"Taken back: {x['what']} ({b.reason})"); _done(db); return desk(a, db)

@router.post("/admin/handy/{hid}/second")
def second(hid: str, b: SecondIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """A no may come from both of them; the yes only from somebody else than the one who asked, and only to what the page showed."""
    x = _known(hid); s = of(_now(db), hid); _still(db, hid, s, b.was); n = s["next"]
    if not n: db.rollback(); raise HTTPException(409, "It is not waiting for a second person")
    if not b.yes: _write(db, a, {hid: {**s, "next": None}}, f"{x['name']}: a no to what waited", b.reason); return desk(a, db)
    if s["by"] == a.id: db.rollback(); raise HTTPException(403, "Somebody else must say yes: you asked for it")
    _write(db, a, {hid: {**s, **n, "next": None, **(_started(s, n, s["by"]) if n["on"] else {}), "second": a.id}}, f"{x['name']}: second yes", b.reason); return desk(a, db)

@router.get("/admin/handy/person")
def why_person(q: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """The answer to "why does she not see it": the same rules, for a named person, in the app and on the web."""
    t = q.strip().lstrip("@").lower()
    u = db.get(M.User, q.strip()) or db.scalar(select(M.User).where(func.lower(M.User.handle).in_([t, "@" + t])))
    if u is None: raise HTTPException(404, "Nobody has this name")
    r, m, now = rules(db), mine(db, u.id), M.now_ms(); out, open_ = {}, {}
    for at in ("android", "ios", "web"):
        on, p = parts(db, u, at), person(db, u, "web" if at == "web" else "app"); open_[at] = [k for k, v in on.items() if v]
        out[at] = {i: "staff" if x["how"] == "staff" else "part" if not on[x["sec"]] else reason(i, of(r, i), p, m, now) for i, x in ITEMS.items()}
    audit(db, a.handle, "handy.look", f"Why {u.handle} sees an answer or not"); db.commit()
    p = person(db, u); return {"person": {"id": u.id, "name": u.name, "handle": u.handle, "state": p["state"], "kind": p["kind"], "paid": p["paid"]}, "parts": open_, "why": out}
