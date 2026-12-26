"""Help in danger, and a bike that broke down (owner 16 Dec, the page about our other apps; features.helpNow OFF). For everybody in LoopVib, riders and delivery people.

  GET|PUT /me/help-now                 who is told (trusted, near, team), whether delivery people nearby may ask me, my trusted people, who asked me
  POST /me/help-now/trusted {handle}   ask somebody to be a trusted person (at most 3). They say yes first and can stop
  DELETE /me/help-now/trusted/{uid}    POST /help-now/asks/{uid} {yes}
  POST /me/help-now/start {kind, lat, lng}    a person held the button for 3 seconds. Once while one runs
  PUT  /me/help-now/place    POST /me/help-now/stop
  GET  /help-now/{id}        POST /help-now/{id}/come      only who was told, only while it runs

LoopVib never calls 112: that is the person's own press in the app. The place is only kept while it runs, newest point only; it goes at the end and after the admin's time (helpMin).
Delivery people nearby are on duty, said yes before, and see the area only, about a kilometre; the exact place when they say "I am coming". A breakdown goes to them only, never to the team.
KV: helpset {uid}, helpcall {uid}:{random}."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .leaving import gone_for
from .models_shop_drivers import ShopDriver
from .ratelimit import write_limit
from .security import current_user

NAME, SET, CALL, TRUSTED = "helpNow", "helpset", "helpcall", 3
BASE["features"].setdefault(NAME, False); META.setdefault(NAME, ("hush", "vibeloop6", "safety", []))
B.NUMBERS.update({"helpKm": (3, 1, 20, "Help in danger: delivery people up to so many km away are asked"), "helpMin": (60, 10, 480, "Help in danger: ends by itself after so many minutes")})
router = APIRouter(tags=["help-now"]); WRITE = write_limit("live_location")
WHO = {"trusted": True, "near": True, "team": True}

def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, NAME) is True
def _need(db: Session, u: M.User) -> None:
    if not on(db, u): raise HTTPException(404, "Not available")
def _set(db: Session, uid: str) -> dict: r = db.get(M.KV, (SET, uid)); return {"trusted": [], "nearOk": False, "who": WHO, "asks": [], **((r.value or {}) if r else {})}
def _live(v: dict) -> bool: return not v.get("end") and v.get("until", 0) > M.now_ms()
def _running(db: Session, uid: str) -> M.KV | None: return next((r for r in db.scalars(select(M.KV).where(M.KV.ns == CALL, M.KV.key.startswith(uid + ":", autoescape=True))) if _live(r.value)), None)
def _names(db: Session, ids) -> dict[str, M.User]:
    """For staff: also somebody who is leaving. In danger is in danger."""
    return {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_(list(ids) or [""]), M.User.suspended.is_(False)))}
def _seen(db: Session, u: M.User, ids) -> dict[str, M.User]: return {i: x for i, x in _names(db, ids).items() if not gone_for(u, x)}
def _apart(db: Session, a: str, b: str) -> bool:
    from .v2common import blocked_between
    return bool(blocked_between(db, a, b))
def _place(db: Session, u: M.User, lat, lng) -> dict:
    """Nothing is kept when places are closed for this person; help is still asked."""
    from .location_gate import allowed
    return {"lat": round(lat, 5), "lng": round(lng, 5), "at": M.now_ms()} if lat is not None and lng is not None and allowed(db, u) else {}
def _tell(db: Session, uid: str, title: str, body: str, ref: str | None = None) -> None: db.add(M.Notice(user_id=uid, kind="safety", title=title, body=body, route="HelpNow", params={"id": ref} if ref else {}))

LOUD_PER_HOUR = 5      # as in Silent Check: the first five in an hour go past every switch, later ones are ordinary pushes
def _hour(db: Session, uid: str) -> list[dict]: return [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == CALL, M.KV.key.startswith(uid + ":", autoescape=True))) if r.value["from"] > M.now_ms() - 3_600_000]
def _alarm(db: Session, u: M.User, key: str, who: list[str], title: str, body: str, before: list[dict]) -> list[int]:
    """In the app, and on the phone past quiet hours and Focus, tried again while it runs."""
    from .deadletter import duty
    for i in who: _tell(db, i, title, body, key)
    return duty(db, u.id, key, "HelpNow", who, title, body, lambda i: sum(i in v["told"] for v in before) < LOUD_PER_HOUR, {"id": key})
def still(db: Session, key: str, uid: str) -> bool:
    """Asked before each later try: it runs, this person was told, and nobody blocked the other since."""
    r = db.get(M.KV, (CALL, key), populate_existing=True); return bool(r and _live(r.value) and uid in r.value["told"] and not _apart(db, uid, key.split(":")[0]))
def tell_staff(ids, title: str, body: str, loud: bool) -> None:
    """Staff at work: a private block between them and the one who asks hides no call for help. The words name nobody."""
    from .push import queue
    for i in ids: queue(i, "addon", title, body, {"route": "Notifications", "params": {}, "must": True, "staff": True}, force=loud)

def _push(uid: str, title: str, body: str, loud: bool = False, route: str = "HelpNow") -> None:
    from .push import queue
    queue(uid, "addon", title, body, {"route": route, "params": {}, "must": True}, force=loud)

def view(db: Session, u: M.User) -> dict:
    s = _set(db, u.id); who = _seen(db, u, [t["id"] for t in s["trusted"]] + s["asks"]); r = _running(db, u.id); d = db.get(ShopDriver, u.id)
    return {"trusted": [{"id": t["id"], "name": who[t["id"]].name, "ok": t["ok"]} for t in s["trusted"] if t["id"] in who], "asks": [{"id": i, "name": who[i].name} for i in s["asks"] if i in who and not _apart(db, u.id, i)], "nearOk": s["nearOk"], "who": {**WHO, **s["who"]}, "driver": bool(d and d.state == "open"),
            "running": {"id": r.key, "kind": r.value["kind"], "until": r.value["until"], "told": len(r.value["told"]), "coming": [x.name.split(" ")[0] for x in _seen(db, u, r.value["coming"]).values()], "team": r.value["team"], "place": "lat" in r.value} if r else None}

@router.get("/me/help-now")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _need(db, u); return view(db, u)
class SetIn(BaseModel): nearOk: bool | None = None; who: dict[Literal["trusted", "near", "team"], bool] | None = None
@router.put("/me/help-now")
def put(b: SetIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _need(db, u); r = kv_lock(db, SET, u.id); s = _set(db, u.id)
    r.value = {**s, **({"nearOk": b.nearOk} if b.nearOk is not None else {}), **({"who": {**WHO, **s["who"], **b.who}} if b.who else {})}; db.flush(); out = view(db, u); db.commit(); return out

def _two(db: Session, a: str, b: str):
    """Both rows, always in the same order."""
    rows = {k: kv_lock(db, SET, k) for k in sorted((a, b))}; return rows[a], rows[b]
class AskIn(BaseModel): handle: str = Field(min_length=2, max_length=40)
@router.post("/me/help-now/trusted")
def ask(b: AskIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _need(db, u); h = b.handle.strip().lstrip("@").lower(); o = db.scalar(select(M.User).where(M.User.handle.in_((h, "@" + h)), M.User.suspended.is_(False)))
    if o is None or gone_for(u, o) or o.id == u.id or _apart(db, u.id, o.id) or not on(db, o): raise HTTPException(404, "We can't find that person")
    a, c = _two(db, u.id, o.id); s, t = _set(db, u.id), _set(db, o.id)
    if all(x["id"] != o.id for x in s["trusted"]):
        if len(s["trusted"]) >= TRUSTED: raise HTTPException(409, f"At most {TRUSTED} people")
        a.value = {**s, "trusted": [*s["trusted"], {"id": o.id, "ok": False}]}; c.value = {**t, "asks": [*[i for i in t["asks"] if i != u.id], u.id][-50:]}
        _tell(db, o.id, "Can I tell you in danger?", f"{u.name} wants you as a trusted person. You say yes or no.")
    db.flush(); out = view(db, u); db.commit(); _push(o.id, "Can I tell you in danger?", "Open it to say yes or no"); return out
@router.delete("/me/help-now/trusted/{uid}")
def remove(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always, also with the switch OFF: mine goes, or I stop being somebody's."""
    a, c = _two(db, u.id, uid) if uid != u.id else (None, None)
    if not a: raise HTTPException(404, "Not found")
    s, t = _set(db, u.id), _set(db, uid); a.value = {**s, "trusted": [x for x in s["trusted"] if x["id"] != uid], "asks": [i for i in s["asks"] if i != uid]}; c.value = {**t, "trusted": [x for x in t["trusted"] if x["id"] != u.id], "asks": [i for i in t["asks"] if i != u.id]}
    db.flush(); out = view(db, u); db.commit(); return out
class YesIn(BaseModel): yes: bool
@router.post("/help-now/asks/{uid}")
def answer(uid: str, b: YesIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _need(db, u)
    if u.id == uid: raise HTTPException(404, "Not found")
    a, c = _two(db, u.id, uid); s, t = _set(db, u.id), _set(db, uid)
    if uid not in s["asks"] or all(x["id"] != u.id for x in t["trusted"]): raise HTTPException(404, "Not found")
    a.value = {**s, "asks": [i for i in s["asks"] if i != uid]}; c.value = {**t, "trusted": [{**x, "ok": True} if x["id"] == u.id else x for x in t["trusted"] if b.yes or x["id"] != u.id]}
    _tell(db, uid, f"{u.name} said {'yes' if b.yes else 'no'}", "Trusted people are told when you ask for help."); db.flush(); out = view(db, u); db.commit(); return out


# ---------------------------------------------------------------- asking for help
def _near(db: Session, u: M.User, at: dict) -> list[str]:
    from .shop_drivers import metres
    if "lat" not in at: return []
    km = B.rule(db, "helpKm"); box = km / 100; rows = db.scalars(select(ShopDriver).where(ShopDriver.on_since.is_not(None), ShopDriver.state == "open", ShopDriver.user_id != u.id, ShopDriver.lat.between(at["lat"] - box, at["lat"] + box), ShopDriver.lng.between(at["lng"] - box, at["lng"] + box)).limit(300))
    near = sorted((metres(d.lat, d.lng, at["lat"], at["lng"]), d.user_id) for d in rows); ok = _seen(db, u, [i for m, i in near if m <= km * 1000])
    return [i for m, i in near if m <= km * 1000 and i in ok and on(db, ok[i]) and _set(db, i)["nearOk"] and not _apart(db, u.id, i)][:10]

class StartIn(BaseModel): kind: Literal["danger", "breakdown"] = "danger"; lat: float | None = Field(None, ge=-90, le=90); lng: float | None = Field(None, ge=-180, le=180)
@router.post("/me/help-now/start")
def start(b: StartIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); db.execute(select(M.User.id).where(M.User.id == u.id).with_for_update())      # two presses at once: one call
    old = _running(db, u.id); s = _set(db, u.id); who = {**WHO, **s["who"]}
    if old and (old.value["kind"] == b.kind or b.kind == "breakdown"): return view(db, u)
    if old: _end(old)      # a breakdown turned into danger: the bigger one goes out
    at = _place(db, u, b.lat, b.lng); first = u.name.split(" ")[0]; danger = b.kind == "danger"
    if not danger and "lat" not in at: raise HTTPException(409, "We need your place to find somebody near you")
    trusted = [i for i in _seen(db, u, [t["id"] for t in s["trusted"] if t["ok"]]) if not _apart(db, u.id, i)] if danger and who["trusted"] else []
    near = [i for i in (_near(db, u, at) if who["near"] or not danger else []) if i not in trusted]; team = danger and who["team"]
    before = _hour(db, u.id); key = f"{u.id}:{secrets.token_hex(8)}"; db.add(M.KV(ns=CALL, key=key, value={"kind": b.kind, "from": M.now_ms(), "until": M.now_ms() + B.rule(db, "helpMin") * B.MIN, "told": {**{i: "trusted" for i in trusted}, **{i: "near" for i in near}}, "coming": [], "team": team, **at}))
    letters = _alarm(db, u, key, trusted, f"{u.name[:60]} needs help", "Open it to see where they are. In danger, call 112.", before) + _alarm(db, u, key, near, "Somebody near you needs help", f"{first}: {'in danger' if danger else 'the bike broke down'}. Can you come?", before)
    from .perms import staff_with
    staff = [x.id for x in staff_with(db, "shop_help.write", "support.write")] if team else []
    for i in staff: db.add(M.Notice(user_id=i, kind="safety", title="Somebody asked for help", body="Open Shop, Help in danger, in the admin", route="Notifications"))
    db.flush(); out = view(db, u); db.commit()
    from . import deadletter, push
    push._submit(deadletter.now, letters)
    tell_staff(staff, "Somebody asked for help", "Open Shop, Help in danger, in the admin", len(before) < LOUD_PER_HOUR)
    return out
def _end(r: M.KV) -> None: r.value = {k: r.value[k] for k in ("kind", "from", "until", "told", "coming", "team")} | {"end": M.now_ms()}

class At(BaseModel): lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180)
@router.put("/me/help-now/place")
def place(b: At, u: M.User = Depends(write_limit("live_location_move")), db: Session = Depends(get_db)):
    r = _running(db, u.id)
    if not r: return {"live": False}
    r = kv_lock(db, CALL, r.key)
    if not _live(r.value): return {"live": False}
    at = _place(db, u, b.lat, b.lng); r.value = {k: v for k, v in r.value.items() if k not in ("lat", "lng", "at")} | at; db.commit(); return {"live": bool(at)}
@router.post("/me/help-now/stop")
def stop(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always, also with the switch OFF. It is taken back as loudly as it came."""
    told: list[str] = []; first = u.name.split(' ')[0]; calls = _hour(db, u.id)
    if r := _running(db, u.id):
        r = kv_lock(db, CALL, r.key); told = list(r.value["told"]); _end(r)
        for i in told: _tell(db, i, f"{first} is fine now", "They ended the call for help.")
    db.commit()
    for i in told: _push(i, f"{first} is fine now", "They ended the call for help.", sum(i in v["told"] for v in calls) <= LOUD_PER_HOUR)
    return {"running": None}

def _told(db: Session, hid: str, u: M.User) -> tuple[M.KV, M.User]:
    r = db.get(M.KV, (CALL, hid)); who = db.get(M.User, hid.split(":")[0]) if r else None
    if not r or not who or u.id not in r.value["told"] or _apart(db, u.id, who.id): raise HTTPException(404, "Not found")
    if not _live(r.value) and gone_for(u, who): raise HTTPException(404, "Not found")      # while it runs, the one who asked is always shown
    return r, who
def card(db: Session, r: M.KV, who: M.User, u: M.User) -> dict:
    v = r.value
    if not _live(v): return {"id": r.key, "live": False, "kind": v["kind"], "name": who.name.split(" ")[0]}
    from .map_shapes import map_tiles
    near = v["told"][u.id] == "near"; come = u.id in v["coming"]; exact = come or not near; at = {"lat": v["lat"], "lng": v["lng"]} if "lat" in v else None
    return {"id": r.key, "live": True, "kind": v["kind"], "name": who.name if not near else who.name.split(" ")[0], "until": v["until"], "at": v.get("at"), "place": at if exact or not at else {k: round(x, 2) for k, x in at.items()}, "exact": exact and bool(at), "coming": come, "others": len([x for x in v["coming"] if x != u.id]), "map": map_tiles(db) if at else None}
@router.get("/help-now/{hid}")
def look(hid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return card(db, *_told(db, hid, u), u)
@router.post("/help-now/{hid}/come")
def come(hid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, who = _told(db, hid, u); r = kv_lock(db, CALL, hid)
    if not _live(r.value): raise HTTPException(409, "It is over. They are fine, or the time has ended")
    new = u.id not in r.value["coming"]
    if new: r.value = {**r.value, "coming": [*r.value["coming"], u.id]}; _tell(db, who.id, f"{u.name.split(' ')[0]} is coming", "They see where you are now."); db.flush()
    out = card(db, r, who, u); db.commit()
    if new: _push(who.id, "New message", "Open LoopVib to see it")      # whoever stands next to them may read their locked screen: nothing about help
    return out

def sweep(db: Session) -> int:
    """The time is over: the place goes. A month later the row does."""
    n = 0; now = M.now_ms()
    for k in [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == CALL)) if (not r.value.get("end") and r.value["until"] <= now) or (r.value.get("end") or now) < now - 30 * B.DAY]:
        r = kv_lock(db, CALL, k)
        if r.value.get("end"): db.delete(r)
        else: _end(r); n += 1
    db.commit(); return n


# ---------------------------------------------------------------- the safety team
def _open(db: Session) -> list[M.KV]: return [r for r in db.scalars(select(M.KV).where(M.KV.ns == CALL)) if r.value.get("team") and _live(r.value)]
@SA.desk("help-now", "Help in danger", area="shop_help", group="Delivery people", by_place=False, busy=lambda db: bool(_open(db)))
def desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    rows = sorted(_open(db), key=lambda r: r.value["from"]); who = _names(db, [r.key.split(":")[0] for r in rows])
    return {"head": ["Who", "Since", "Told", "Coming"], "rows": [{"id": r.key, "cells": [who[i].name, {"at": r.value["from"]}, len(r.value["told"]), len(r.value["coming"])]} for r in rows[:q.limit] if (i := r.key.split(":")[0]) in who], "next": None}
@SA.one("help-now")
def desk_one(db: Session, a: M.User, rid: str) -> dict | None:
    r = db.get(M.KV, (CALL, rid)); u = db.get(M.User, rid.split(":")[0]) if r else None; v = r.value if r else {}
    if not u or not v.get("team"): return None
    return {"title": f"{u.name} needs help", "tags": ["Open" if _live(v) else "Over"], "place": {}, "facts": [["Place", "only while it runs", f"{v['lat']}, {v['lng']}" if _live(v) and "lat" in v else "Not given"], ["Told", "", len(v["told"])], ["Coming", "", ", ".join(x.name for x in _names(db, v["coming"]).values()) or "Nobody yet"]], "actions": []}
