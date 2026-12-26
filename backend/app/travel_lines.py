"""Metro and bus lines on VibeMap (owner 16 Dec 2026: "admin panel control, show only now, API key is optional"). Three switches of Places and travel, all OFF:
travelLines      the lines near the middle of the map with their stops in order, from files the staff load (scripts/transit_lines.py)
travelLive       the next metro or bus at a stop: only for a city whose live feed (GTFS Realtime) and key the staff typed. No feed, an old feed or no answer = "no live times"; nothing is guessed
travelBookLinks  the official sites of trains, buses and flights. People see no booking and no ticket button or link at all while it is off (owner 16 Dec)
Nothing about a person is sent to a feed or kept. A feed's key is encrypted and never given back.

  GET  /travel/lines?lat=&lng=&layer=travelMetro|travelBus     GET /travel/lines/{set}/{line}     GET /travel/lines/{set}/{line}/times?stop=
  GET, POST /admin/travel/lines     DELETE /admin/travel/lines/{set}     PUT, DELETE /admin/travel/lines/{set}/feed     POST /admin/travel/lines/{set}/feed/test"""
import re, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, travel as T
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .map_shapes import shown_credit
from .security import audit, current_user

router = APIRouter(tags=["travel"]); READ = perm("config"); WRITE = perm("config")
NS, FEED, INDEX = "transit", "transitfeed", "_index"
MODES = {"travelMetro": ("metro", "rail"), "travelBus": ("bus",)}; LAYER_OF = {m: k for k, ms in MODES.items() for m in ms}
REACH, SHOWN, SETS = 10.0, 40, 400      # km from the middle of the map; lines in one answer; files in all
OLD, WAIT, MOST = 300, 20, 5_000_000      # a feed older than 5 minutes isn't live; asked again after 20 seconds; bytes
NO_LIVE = "No live times here"
CITY = r"^[a-z0-9-]{1,40}$"

# ---------------------------------------------------------------- what is kept
class Stop(BaseModel): name: str = Field(min_length=1, max_length=80); lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98); gid: str = Field("", max_length=60)
class Line(BaseModel):
    id: str = Field(pattern=r"^\w{1,12}$"); mode: Literal["metro", "rail", "bus"]; ref: str = Field("", max_length=20); name: str = Field(min_length=1, max_length=100); company: str = Field("", max_length=80)
    colour: str = Field("", pattern=r"^(#[0-9A-F]{6})?$"); gid: str = Field("", max_length=60); stops: list[Stop] = Field(min_length=2, max_length=200)
class SetIn(BaseModel):
    """One city or one company. credit: the source line people see; the open data may only be used with it."""
    name: str = Field(min_length=2, max_length=60); credit: str = Field(min_length=5, max_length=160); date: str = Field("", pattern=r"^(20\d\d-\d\d-\d\d)?$"); lines: list[Line] = Field(min_length=1, max_length=400)

def _index(db: Session) -> dict:
    r = db.get(M.KV, (NS, INDEX)); return r.value if r is not None and isinstance(r.value, dict) else {}
_seen: dict = {}
def _lines(db: Session, sid: str, at: int) -> list[dict]:
    """A file's lines, read once and kept in memory until the file changes."""
    if (k := (sid, at)) not in _seen:
        r = db.get(M.KV, (NS, sid)); v = (r.value or {}).get("lines") or [] if r else []
        if len(_seen) >= 12: _seen.pop(next(iter(_seen)), None)
        _seen[k] = v
    return _seen[k]
def _one(db: Session, u: M.User, sid: str, lid: str, side: str) -> tuple[dict, dict]:
    T._need(db, u, "travelMap", side); T._need(db, u, "travelLines", side); s = _index(db).get(sid); x = next((x for x in _lines(db, sid, s["at"]) if x["id"] == lid), None) if s else None
    if not x: raise HTTPException(404, "This line isn't on the map")
    T._need(db, u, LAYER_OF[x["mode"]], side); return s, x
_head = lambda x: {k: x[k] for k in ("id", "mode", "ref", "name", "company", "colour")}  # noqa: E731

# ---------------------------------------------------------------- for people
@router.get("/travel/lines")
def near_lines(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), layer: Literal["travelMetro", "travelBus"] = "travelMetro", side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Lines with a stop within 10 km of the middle of the map, the nearest first. The point is used for this answer only."""
    T._need(db, u, "travelMap", side); T._need(db, u, "travelLines", side); T._need(db, u, layer, side); out = []; pad = REACH / 100
    for sid, s in _index(db).items():
        a, b, c, d = s["box"]
        if not (a - pad <= lat <= b + pad and c - pad <= lng <= d + pad): continue
        for x in _lines(db, sid, s["at"]):
            if x["mode"] not in MODES[layer]: continue
            k, st = min(((T.km(lat, lng, p["lat"], p["lng"]), p["name"]) for p in x["stops"]), key=lambda t: t[0])
            if k <= REACH: out.append({"set": sid, **_head(x), "stops": len(x["stops"]), "near": {"name": st, "km": round(k, 1)}, "credit": shown_credit(s["credit"])})
    out.sort(key=lambda x: (x["near"]["km"], x["ref"], x["name"])); got = out[:SHOWN]; cs = list(dict.fromkeys(x.pop("credit") for x in out))
    return {"lines": got, "more": len(out) - len(got), "live": False, "credit": " · ".join(cs)}

@router.get("/travel/lines/{sid}/{lid}")
def line(sid: str, lid: str, side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, x = _one(db, u, sid, lid, side); live = bool(_feed(db, sid, x["mode"])) and T.may(db, u, "travelLive", side)
    return {**_head(x), "set": sid, "stops": [{"name": p["name"], "lat": p["lat"], "lng": p["lng"], "live": p["gid"] if live and p["gid"] else None} for p in x["stops"]], "credit": shown_credit(s["credit"]), "date": s["date"], "live": live, "says": "" if live else NO_LIVE}

@router.get("/travel/lines/{sid}/{lid}/times")
def times(sid: str, lid: str, stop: str = Query(min_length=1, max_length=60), side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The next ones at a stop, only as the feed says them. Anything wrong with the feed: no live times, never a guess."""
    _, x = _one(db, u, sid, lid, side); f = _feed(db, sid, x["mode"]) if T.may(db, u, "travelLive", side) else None; none = {"live": False, "times": [], "says": NO_LIVE}
    if not f or not any(p["gid"] == stop for p in x["stops"]): return none
    db.commit()      # no connection is held while the feed answers
    try: got = ask(sid, f)
    except ValueError: return none
    now = int(time.time()); ts = sorted(t for rid, st, t in got["times"] if st == stop and (not x["gid"] or not rid or rid == x["gid"]) and now - 30 <= t <= now + 7200)[:3]
    return {"live": True, "times": [max(0, (t - now) // 60) for t in ts], "at": got["at"] * 1000, "says": "" if ts else "The feed names none in the next two hours", "credit": shown_credit(f["credit"])}

# ---------------------------------------------------------------- a live feed (GTFS Realtime, trip updates)
def _feed(db: Session, sid: str, mode: str | None = None) -> dict | None:
    r = db.get(M.KV, (FEED, sid)); v = r.value if r is not None and isinstance(r.value, dict) else None
    return v if v and v.get("on") and (mode is None or mode in v["modes"]) else None

def _fields(b: bytes):
    """(number, value) of one protobuf message: numbers and byte strings only, which is all that is read here."""
    i, n = 0, len(b)
    def num(i: int) -> tuple[int, int]:
        v = s = 0
        while True:
            if i >= n or s > 63: raise ValueError("cut short")
            c = b[i]; i += 1; v |= (c & 127) << s; s += 7
            if c < 128: return v, i
    while i < n:
        k, i = num(i); w = k & 7
        if w == 0: v, i = num(i)
        elif w in (1, 5): z = 8 if w == 1 else 4; v = b[i:i + z]; i += z
        elif w == 2:
            z, i = num(i); v = b[i:i + z]; i += z
        else: raise ValueError("not a feed")
        if i > n: raise ValueError("cut short")
        yield k >> 3, v
_bytes = lambda v: v if isinstance(v, bytes) else (_ for _ in ()).throw(ValueError("not a feed"))  # noqa: E731
_text = lambda v: _bytes(v).decode("utf-8", "replace")  # noqa: E731

def read_feed(b: bytes) -> dict:
    """{at, times: [(route, stop, second)]}. Only times the feed states; a delay without a time is left out, for we keep no timetable. Cancelled trips and skipped stops are left out."""
    at, out = 0, []
    for f, v in _fields(b):
        if f == 1: at = next((x for k, x in _fields(_bytes(v)) if k == 3 and isinstance(x, int)), 0)
        if f != 2: continue
        for k, tu in _fields(_bytes(v)):
            if k != 3: continue
            route, off, rows = "", False, []
            for k2, x in _fields(_bytes(tu)):
                if k2 == 1:
                    t = dict(_fields(_bytes(x))); route = _text(t[5]) if 5 in t else ""; off = t.get(4) in (3, 7)
                elif k2 == 2:
                    s = dict(_fields(_bytes(x)))
                    if 4 not in s or s.get(5) in (1, 2): continue
                    when = next((w for e in (2, 3) if e in s for w in [dict(_fields(_bytes(s[e]))).get(2)] if isinstance(w, int)), None)
                    if when: rows.append((_text(s[4]), when))
            if not off: out += [(route, st, w) for st, w in rows]
    if not at: raise ValueError("not a feed")
    return {"at": at, "times": out}

_kept: dict = {}
WHY = {w: w for w in ("no answer", "not a feed", "cut short", "too big", "address", "The feed is old")}      # only our own words reach the page: the text of any other error could hold the key
def ask(sid: str, f: dict) -> dict:
    """The feed, at most once in 20 seconds for everybody. Only the key goes there: no person, no place. ValueError: no live times."""
    import httpx
    from . import crypto_store as C
    from .safe_links import outbound_problem
    now = time.time(); had = _kept.get(sid)
    if had and had[0] > now - WAIT and had[2] == f["saved"]:
        if had[1] is None: raise ValueError("no answer")
        return had[1]
    got = None
    try:
        if outbound_problem(f["url"]): raise ValueError("address")
        key = C.decrypt(f.get("key")) if f.get("key") else None; send = {} if not key else {"params": {f["keyName"]: key}} if f["keyIn"] == "query" else {"headers": {f["keyName"]: key}}; body = b""
        with httpx.stream("GET", f["url"], timeout=8, follow_redirects=False, **send) as r:
            if r.status_code != 200: raise ValueError(f"answered {r.status_code}")
            for part in r.iter_bytes():
                body += part
                if len(body) > MOST: raise ValueError("too big")
        got = read_feed(body)
        if got["at"] < now - OLD: got = None; raise ValueError("The feed is old")
    except httpx.HTTPError: raise ValueError("no answer") from None      # the text of the error could hold the key
    finally: _kept[sid] = (now, got, f["saved"])
    return got

# ---------------------------------------------------------------- for staff
def _admin(db: Session) -> dict:
    ix = _index(db); fs = {r.key: r.value for r in db.query(M.KV).filter(M.KV.ns == FEED)}
    return {"sets": [{"id": k, **{x: v[x] for x in ("name", "credit", "date", "at", "count", "stops")}, "stopNumbers": v["gids"], "feed": ({x: f[x] for x in ("url", "keyIn", "keyName", "modes", "credit", "on")} | {"keySet": bool(f.get("key"))}) if (f := fs.get(k)) else None} for k, v in sorted(ix.items(), key=lambda t: t[1]["name"])],
            "flights": "Waits for a source whose terms allow an app like ours. Airports show on the map; there are no live flight times."}

@router.get("/admin/travel/lines")
def admin_lines(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _admin(db)

@router.post("/admin/travel/lines")
def load(b: SetIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """One file of scripts/transit_lines.py. The same name again takes the place of the old file; its live feed stays."""
    sid = re.sub(r"[^a-z0-9]+", "-", b.name.lower()).strip("-")[:40]
    if not sid: raise HTTPException(422, "Give the name in English letters")
    if len({x.id for x in b.lines}) != len(b.lines): raise HTTPException(422, "Two lines have the same number")
    ix = kv_lock(db, NS, INDEX); v = dict(ix.value or {})
    if sid in v and v[sid]["name"] != b.name: raise HTTPException(409, f"This name is too close to {v[sid]['name']}")
    if sid not in v and len(v) >= SETS: raise HTTPException(409, f"At most {SETS} files")
    ps = [p for x in b.lines for p in x.stops]; la, lo = [p.lat for p in ps], [p.lng for p in ps]
    ix.value = {**v, sid: {"name": b.name, "credit": b.credit, "date": b.date, "at": M.now_ms(), "box": [min(la), max(la), min(lo), max(lo)], "count": {m: n for m in ("metro", "rail", "bus") if (n := sum(x.mode == m for x in b.lines))}, "stops": len(ps), "gids": any(p.gid for p in ps)}}
    kv_lock(db, NS, sid).value = {"lines": [x.model_dump() for x in b.lines]}; audit(db, a.handle, "travel.lines", f"{b.name}: {len(b.lines)} lines"); db.commit(); return _admin(db)

def _known(db: Session, sid: str) -> dict:
    if not (s := _index(db).get(sid)): raise HTTPException(404, "No such file")
    return s

@router.delete("/admin/travel/lines/{sid}")
def drop(sid: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    ix = kv_lock(db, NS, INDEX); s = _known(db, sid); ix.value = {k: v for k, v in ix.value.items() if k != sid}
    for ns in (NS, FEED):
        if r := db.get(M.KV, (ns, sid)): db.delete(r)
    audit(db, a.handle, "travel.lines", f"{s['name']} removed"); db.commit(); return _admin(db)

class FeedIn(BaseModel):
    """key: None keeps the old one, "" takes it away. credit and allowed: the feed's own terms, read by a person."""
    url: str = Field(max_length=300, pattern=r"^https://[^\s<>\"'\\@]+$"); keyIn: Literal["header", "query"] = "header"; keyName: str = Field("x-api-key", pattern=r"^[A-Za-z0-9_-]{1,40}$"); key: str | None = Field(None, max_length=300, pattern=r"^[\x21-\x7e]*$")
    modes: list[Literal["metro", "rail", "bus"]] = Field(min_length=1, max_length=3); credit: str = Field(min_length=5, max_length=160); allowed: bool; on: bool = True

@router.put("/admin/travel/lines/{sid}/feed")
def set_feed(sid: str, b: FeedIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from . import crypto_store as C
    from .safe_links import outbound_problem
    s = _known(db, sid)
    if not b.allowed: raise HTTPException(422, "Read the feed's terms first: they must allow use in an app like ours")
    if not s["gids"]: raise HTTPException(409, "The stops of this file have no numbers, so a feed can't be matched to them. Load the company's own timetable file first (scripts/transit_lines.py gtfs)")
    if no := outbound_problem(b.url): raise HTTPException(422, no)
    r = kv_lock(db, FEED, sid); old = r.value or {}; same = old.get("url", "").split("/")[2:3] == b.url.split("/")[2:3]
    if b.key is None and old.get("key") and not same: raise HTTPException(422, "This is another address. Type its key again, or leave it without one")      # a key never goes to a place it wasn't typed for
    r.value = {"url": b.url, "keyIn": b.keyIn, "keyName": b.keyName, "modes": sorted(set(b.modes)), "credit": b.credit, "on": b.on, "by": a.handle, "saved": M.now_ms(), "key": old.get("key") if b.key is None else C.encrypt(b.key) if b.key else None}
    audit(db, a.handle, "travel.lines.feed", f"{s['name']}: {'on' if b.on else 'off'}, key {'kept' if b.key is None else 'set' if b.key else 'none'}"); db.commit(); return _admin(db)

@router.delete("/admin/travel/lines/{sid}/feed")
def drop_feed(sid: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _known(db, sid)
    if r := db.get(M.KV, (FEED, sid)): db.delete(r); audit(db, a.handle, "travel.lines.feed", f"{s['name']}: removed"); db.commit()
    return _admin(db)

@router.post("/admin/travel/lines/{sid}/feed/test")
def test_feed(sid: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _known(db, sid); r = db.get(M.KV, (FEED, sid))
    if not r: raise HTTPException(404, "No live feed is set for this file")
    f = dict(r.value); known = {p["gid"] for x in _lines(db, sid, s["at"]) for p in x["stops"] if p["gid"]}; db.commit(); _kept.pop(sid, None)
    try: got = ask(sid, f)
    except ValueError as e:
        t = str(e); code = next((c for c in range(100, 600) if t == f"answered {c}"), None)
        return {"ok": False, "says": f"No live times: answered {code}" if code else f"No live times: {WHY.get(t, 'the feed could not be read')}"}
    hit = len({st for _, st, _ in got["times"]} & known); return {"ok": hit > 0, "says": f"The feed answers. {hit} of our stops are named in it now"}
