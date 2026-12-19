"""Ops desk (owner 20 Dec, "do it all"; AUDIT20 A4-20, A4-21): our own staff's shifts and the time limits (SLA) for shop orders, stores and rides.
features.opsDesk, OFF: while off these routes answer 404. Reads only the state times that are already kept (shop_order_parts.state_at,
lift_orders.state_at); changes no order, ride or store. Every save needs a reason and is audited.

  GET|PUT /admin/ops/roster      {shifts: [{staff, day YYYY-MM-DD, start HH:MM, end HH:MM, role}], note, reason}   one list, kept in KV ops/roster
  GET     /admin/ops/on-duty     who is on shift now (India time), and the hand-over note
  GET|PUT /admin/ops/sla         {shop: {state: minutes}, lift: {state: minutes}, reason}   KV ops/sla; 0 or missing = no limit
  GET     /admin/ops/late        shop order parts and rides that stayed in one state longer than its limit, oldest first (up to 200)
Vendors: a store's limit is the shop "placed" state (the store has not answered yet)."""
import datetime as dt, re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

BASE["features"].setdefault("opsDesk", False); META["opsDesk"] = ("both", "vibeloop4", "normal", [])
router = APIRouter(tags=["ops-desk"])
STAFF = perm("users")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
SHOP = ("placed", "accepted", "packed", "picked_up", "came_back")
LIFT = ("asking", "paying", "booked", "here", "riding")
DEFAULT_SLA = {"shop": {"placed": 15, "accepted": 45, "packed": 60, "picked_up": 120}, "lift": {"asking": 10, "booked": 30, "here": 15}}
HM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _need(db: Session) -> None:
    from .realtime import feature
    if feature(db, None, "opsDesk") is not True: raise HTTPException(404, "Not found")

def _kv(db: Session, key: str, default):
    r = db.get(M.KV, ("ops", key)); return r.value if r and r.value is not None else default

def _put(db: Session, key: str, v) -> None:
    r = db.get(M.KV, ("ops", key))
    if r: r.value = v
    else: db.add(M.KV(ns="ops", key=key, value=v))


class Shift(BaseModel):
    staff: str = Field(min_length=1, max_length=40); day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); start: str; end: str; role: str = Field("support", max_length=30)
class RosterIn(BaseModel): shifts: list[Shift] = Field(default_factory=list, max_length=500); note: str = Field("", max_length=500); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/ops/roster")
def roster(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db); return _kv(db, "roster", {"shifts": [], "note": ""})

@router.put("/admin/ops/roster")
def put_roster(b: RosterIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db)
    from .perms import STAFF_ROLES
    for s in b.shifts:
        if not HM.match(s.start) or not HM.match(s.end): raise HTTPException(422, "Times are HH:MM")
        try: dt.date.fromisoformat(s.day)
        except ValueError: raise HTTPException(422, "Not a real day")
        u = db.get(M.User, s.staff)
        if not u or u.role not in STAFF_ROLES: raise HTTPException(422, f"{s.staff} is not a staff account")
    v = {"shifts": [s.model_dump() for s in b.shifts], "note": b.note.strip(), "by": a.handle, "at": M.now_ms()}
    _put(db, "roster", v); audit(db, a.handle, "ops.roster", f"{len(b.shifts)} shifts: {b.reason[:200]}"); db.commit(); return v

def on_duty(v: dict, now: dt.datetime) -> list[dict]:
    """Shifts running at `now` (India time). A shift whose end is before its start runs past midnight."""
    day, hm, out = now.date().isoformat(), now.strftime("%H:%M"), []
    yday = (now.date() - dt.timedelta(days=1)).isoformat()
    for s in v.get("shifts") or []:
        night = s["end"] <= s["start"]
        if (s["day"] == day and s["start"] <= hm and (night or hm < s["end"])) or (night and s["day"] == yday and hm < s["end"]): out.append(s)
    return out

@router.get("/admin/ops/on-duty")
def duty(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db); v = _kv(db, "roster", {"shifts": [], "note": ""}); now = dt.datetime.now(IST)
    ids = {s["staff"] for s in on_duty(v, now)}; names = {u.id: u.handle for u in db.scalars(select(M.User).where(M.User.id.in_(ids))).all()} if ids else {}
    return {"now": now.strftime("%Y-%m-%d %H:%M"), "onDuty": [{**s, "handle": names.get(s["staff"])} for s in on_duty(v, now)], "note": v.get("note", "")}


class SlaIn(BaseModel): shop: dict[str, int] = Field(default_factory=dict); lift: dict[str, int] = Field(default_factory=dict); reason: str = Field(min_length=5, max_length=300)

def sla(db: Session) -> dict: return _kv(db, "sla", DEFAULT_SLA)

@router.get("/admin/ops/sla")
def get_sla(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db); return {**sla(db), "states": {"shop": SHOP, "lift": LIFT}}

@router.put("/admin/ops/sla")
def put_sla(b: SlaIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db)
    for kind, known in (("shop", SHOP), ("lift", LIFT)):
        for k, m in getattr(b, kind).items():
            if k not in known: raise HTTPException(422, f"Unknown {kind} state {k}")
            if not 0 <= m <= 7 * 24 * 60: raise HTTPException(422, "Minutes are 0 to one week")
    v = {"shop": {k: m for k, m in b.shop.items() if m}, "lift": {k: m for k, m in b.lift.items() if m}}
    _put(db, "sla", v); audit(db, a.handle, "ops.sla", f"{v}: {b.reason[:200]}"); db.commit(); return v

@router.get("/admin/ops/late")
def late(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db); from . import models_lift as L, models_shop as S
    rules, now, out = sla(db), M.now_ms(), []
    for st, mins in (rules.get("shop") or {}).items():
        for p in db.scalars(select(S.ShopOrderPart).where(S.ShopOrderPart.state == st, S.ShopOrderPart.state_at < now - mins * 60_000).order_by(S.ShopOrderPart.state_at).limit(200)).all():
            out.append({"kind": "store" if st == "placed" else "shop", "id": p.id, "order": p.order_id, "store": p.store_id, "state": st, "since": p.state_at, "lateMin": (now - p.state_at) // 60_000 - mins})
    for st, mins in (rules.get("lift") or {}).items():
        for o in db.scalars(select(L.LiftOrder).where(L.LiftOrder.state == st, L.LiftOrder.state_at < now - mins * 60_000).order_by(L.LiftOrder.state_at).limit(200)).all():
            out.append({"kind": "ride", "id": o.id, "number": o.number, "state": st, "since": o.state_at, "lateMin": (now - o.state_at) // 60_000 - mins})
    out.sort(key=lambda x: -x["lateMin"]); return {"late": out[:200], "count": len(out)}
