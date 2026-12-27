"""Orders that ring (owner 16 Dec 2026): the one shared ringing part, for drivers (shop_drivers) and stores (vibeloop10). features.shopRing under shop, OFF.

  ring.start(db, rid, uids, what, route, params, seconds)    in your own transaction: each of them is rung after your commit, until somebody answers or the time is over
  ring.stop(db, rid, uid=None)                               somebody answered (all phones of everybody stop) · uid: only that person's phones ("Not now")
  GET /me/rings                                              what rings for me now; the app asks when it opens
  POST /me/rings/{rid}/quiet                                 Not now: only my phones

what: "order" (a store), "job" (a driver), "lift" (a driver; features.liftRing under lift, OFF, without the shop) or "call" (a 1:1 call to a phone that is away: calls.py; features.callRinging under calls, OFF, and the person's own switch). Nothing of the order leaves with the push: no name, no address, no amount; the app fetches the rest after it is opened. Quiet hours, the notification
switches and a pause of the person hold (push._gate): then it doesn't ring. Android: plugins/withOrderRing (full screen when the person allowed it, else a loud notice that repeats its sound).
iPhone: a loud notice with a long tone, sent again every half minute until the end. A phone with an older app gets one usual notice."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META

from .ratelimit import write_limit
from .security import current_user

BASE["features"].setdefault("shopRing", False); META.setdefault("shopRing", ("glow", "vibeloop6", "normal", ["shop"]))
router = APIRouter(tags=["ring"])
NS, WHAT, LONGEST, AGAIN = "ring", {"order": "store_order", "job": "driver_job", "lift": "driver_job", "call": "call_invite"}, 900, 30_000      # what -> the kind of the push

BASE["features"].setdefault("liftRing", False); META.setdefault("liftRing", ("core", "vibeloop6", "normal", ["lift"]))
def on(db: Session, u: M.User | None, what: str = "job") -> bool:
    if what == "call":
        from .call_parts import on as part
        return u is not None and part(db, u, "callRinging")
    from .realtime import feature
    a, b = ("lift", "liftRing") if what == "lift" else ("shop", "shopRing"); return feature(db, u, a) is True and feature(db, u, b) is True

def _rows(db: Session, rid: str): return db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.endswith(f":{rid}", autoescape=True)))
def _data(rid: str, v: dict) -> dict: return {"kind": WHAT[v["what"]], "route": v["route"], "params": v["params"], "ringId": rid, "ringSecs": max(1, (v["until"] - M.now_ms()) // 1000)}
def view(rid: str, v: dict) -> dict: return {"id": rid, "what": v["what"], "route": v["route"], "params": v["params"], "until": v["until"]}

def start(db: Session, rid: str, uids: list[str], what: str, route: str, params: dict, seconds: int, words: tuple[str, str] = ("LoopVib", "")) -> int:
    """How many people are rung. The same ring again: nobody is rung twice. The caller commits; closed stores and quiet stores are the caller's question.
    words: the usual notice of a phone that can't ring; never kept here."""
    from .session_end import after_commit
    if what not in WHAT or ":" in rid: raise ValueError("what or rid")
    now = M.now_ms(); n = 0
    for uid in dict.fromkeys(uids[:200]):
        if not on(db, db.get(M.User, uid), what) or db.get(M.KV, (NS, f"{uid}:{rid}")): continue
        v = {"what": what, "route": route, "params": params, "at": now, "sent": now, "until": now + min(max(seconds, 5), LONGEST) * 1000}
        db.add(M.KV(ns=NS, key=f"{uid}:{rid}", value=v)); after_commit(db, _go, uid, rid, v, False, words); n += 1
    return n

def _go(uid: str, rid: str, v: dict, again: bool = False, words: tuple[str, str] = ("LoopVib", "")):
    from . import push
    from .realtime import publish
    if not again: publish([uid], {"type": "ring.start", "ring": view(rid, v)})
    push.queue(uid, WHAT[v["what"]], words[0], words[1] or ("Incoming call" if v["what"] == "call" else ""), {**_data(rid, v), **({"ringAgain": True} if again else {})})

def _over(uids: list[str], rid: str):
    from . import push
    from .realtime import publish
    publish(uids, {"type": "ring.stop", "id": rid}); push._submit(push.ring_stop, uids, rid)

def stop(db: Session, rid: str, uid: str | None = None):
    from .session_end import after_commit
    rows = [r for r in _rows(db, rid) if uid is None or r.key == f"{uid}:{rid}"]; ids = [r.key.split(":", 1)[0] for r in rows]
    for r in rows: db.delete(r)
    if ids: after_commit(db, _over, ids, rid)

@router.get("/me/rings")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    now = M.now_ms(); rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{u.id}:", autoescape=True))) if (can := {w for w in WHAT if on(db, u, w)}) else []
    return {"items": sorted((view(r.key.split(":", 1)[1], r.value) for r in rows if r.value["until"] > now and r.value["what"] in can), key=lambda x: x["until"])}

@router.post("/me/rings/{rid}/quiet")
def quiet(rid: str, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    if not db.get(M.KV, (NS, f"{u.id}:{rid}")): return {"ok": True}      # over already
    stop(db, rid, u.id); db.commit(); return {"ok": True}

def sweep(db: Session) -> int:
    """Every few seconds (chat_due): the time is over: it stops; still on: an iPhone is told again."""
    now = M.now_ms(); n = 0
    for k in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS))):
        r = db.get(M.KV, (NS, k), with_for_update=True, populate_existing=True)
        if not r: continue
        uid, rid = k.split(":", 1)
        if r.value["until"] <= now: v = None; db.delete(r); n += 1; db.commit(); _over([uid], rid)
        elif now - r.value["sent"] >= AGAIN: v = {**r.value, "sent": now}; r.value = v; db.commit(); _go(uid, rid, v, True)
        else: db.rollback()
    return n
