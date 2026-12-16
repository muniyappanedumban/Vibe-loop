"""A new order rings in the store (owner 16 Dec, release 23; shop + shopRing, OFF) with the one ringing part (ring.py): all phones of the people who are told, until one of them answers the order or the time is over.
  GET /shop/stores/{id}/alerts                for who works with the orders: on, the quiet hours, who is told
  PUT /shop/stores/{id}/alerts                owner and managers: on or off for the store, quiet hours, each person · everybody else: only themselves
Not rung: a closed or paused store, inside the quiet hours, who switched it off. The ordinary notice of the order comes in every case. How long it rings is an admin number (Orders desk, ringSec).
Kept: the store's part in its settings ("alerts"), a person's "off" as KV shopquiet/<person>:<store>."""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, ring, shop_base as B, shop_orders as O
from .db import get_db
from .kvutil import insert_once
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop-alerts"]); OFF, TIME = "shopquiet", r"^([01]\d|2[0-3]):[0-5]\d$"

def rules(s: S.ShopStore) -> dict:
    v = (s.settings or {}).get("alerts") or {}; return {"on": v.get("on") is not False, "from": v.get("from"), "to": v.get("to")}
def quiet(v: dict, at: int) -> bool:
    """Inside the quiet hours, in India's time; "22:00 to 07:00" goes over midnight."""
    if not v["from"] or not v["to"] or v["from"] == v["to"]: return False
    n = f"{datetime.fromtimestamp(at / 1000, B.IST):%H:%M}"; return v["from"] <= n < v["to"] if v["from"] < v["to"] else n >= v["from"] or n < v["to"]
def muted(db: Session, sid: str, uid: str) -> bool: return db.get(M.KV, (OFF, f"{uid}:{sid}")) is not None

def rid(part_id: str) -> str: return f"order-{part_id}"
def on_move(db: Session, o, p, was: str, to: str) -> None:
    """shop_orders.ON_MOVE. A new order rings; the first answer, by whom and how ever, stops it everywhere."""
    if to != "placed": return ring.stop(db, rid(p.id)) if was == "placed" else None
    s = db.get(S.ShopStore, p.store_id); now = M.now_ms(); v = rules(s)
    if not v["on"] or not B.open_now(s, now)["open"] or quiet(v, now): return
    who = [i for i in B.people_of(db, s, "orders") if not muted(db, s.id, i)]; left = int(((p.answer_by or now) - now) / 1000)
    if who and left > 0: ring.start(db, rid(p.id), who, "order", "ShopStoreOrder", {"id": s.id, "part": p.id}, min(left, B.rule(db, "ringSec", s)))
O.ON_MOVE.append(on_move)

def _view(db: Session, u: M.User, s: S.ShopStore) -> dict:
    ids = B.people_of(db, s, "orders"); boss = _boss(db, u, s); seen = ids if boss else [i for i in ids if i == u.id]; names = {x.id: x.name for x in (db.get(M.User, i) for i in seen) if x}
    return {**rules(s), "mayChange": boss, "seconds": B.rule(db, "ringSec", s), "people": [{"id": i, "name": names.get(i, ""), "me": i == u.id, "on": not muted(db, s.id, i)} for i in seen if i in names]}
def _boss(db: Session, u: M.User, s: S.ShopStore) -> bool:
    if s.owner_id == u.id: return True
    r = db.get(S.ShopStaff, (s.id, u.id)); return bool(r and r.role == "manager")

def _store(db: Session, u: M.User, sid: str) -> S.ShopStore:
    s = B.store_of(db, u, sid, "orders")
    if not ring.on(db, u): raise HTTPException(404, "Not available")
    return s
@router.get("/shop/stores/{sid}/alerts")
def alerts(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _view(db, u, _store(db, u, sid))

class AlertIn(BaseModel):
    on: bool | None = None; from_: str | None = Field(None, alias="from", pattern=TIME); to: str | None = Field(None, pattern=TIME); noQuiet: bool = False; person: str | None = Field(None, max_length=40); personOn: bool | None = None

@router.put("/shop/stores/{sid}/alerts")
def set_alerts(sid: str, b: AlertIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = db.get(S.ShopStore, _store(db, u, sid).id, with_for_update=True, populate_existing=True); boss = _boss(db, u, s)
    if not boss and (b.on is not None or b.from_ or b.to or b.noQuiet or (b.person or u.id) != u.id): raise HTTPException(403, "Only the owner or a manager changes this")
    if bool(b.from_) != bool(b.to): raise HTTPException(422, "Quiet hours need both times")
    v = rules(s)
    if b.on is not None: v["on"] = b.on
    if b.from_: v["from"], v["to"] = b.from_, b.to
    if b.noQuiet: v["from"] = v["to"] = None
    if v != rules(s): s.settings = {**(s.settings or {}), "alerts": v}
    if b.personOn is not None:
        i = b.person or u.id
        if i not in B.people_of(db, s, "orders"): raise HTTPException(404, "Not found")
        if b.personOn: db.execute(delete(M.KV).where(M.KV.ns == OFF, M.KV.key == f"{i}:{s.id}"))
        else: insert_once(db, M.KV, ns=OFF, key=f"{i}:{s.id}", value={"at": M.now_ms()})
    db.flush(); out = _view(db, u, s); db.commit(); return out
