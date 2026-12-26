"""All of a person's own bookings on one page (owner 27 Dec, booking list C8; myBookings, OFF). The page for staff (bookings_all.py) has the rows and the 15 common words already;
here the same reading is asked for one person only. It only reads and keeps nothing: every booking is changed on its own page, which the row opens.

  GET /me/bookings   when: coming (the next one first) | past (the newest first) · kind (several with a comma) · q (number or store) · after"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import bookings_all as BA, models as M, models_shop as S
from .config_resolver import BASE
from .db import get_db
from .feature_center import may
from .feature_registry import META
from .security import current_user

FLAG = "myBookings"; PAGE = 20
BASE["features"].setdefault(FLAG, False); META[FLAG] = ("core", "vibeloop4", "normal", [])
router = APIRouter(tags=["my bookings"])

def door(kind: str, id: str, order: str | None = None) -> dict:
    """The page of the app where this booking is followed, changed or called off."""
    if kind in ("food", "pickup", "shop"): return {"route": "ShopOrder", "params": {"id": order or id}}
    if kind == "post": return {"route": "ShopParcel", "params": {"id": id.split(":", 1)[-1]}}
    if kind == "ownapp": return {"route": "OneTap", "params": {}}
    return {"route": {"home": "HomeBooking", "ride": "LiftOrder", "parcel": "LiftOrder", "travel": "TravelRequests"}.get(kind, "ShopBookings"), "params": {"id": id}}

@router.get("/me/bookings")
def mine(when: Literal["coming", "past"] = "coming", kind: str = Query("", max_length=80), q: str = Query("", max_length=60), after: int = Query(0, ge=0, le=100_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not may(db, u, FLAG): raise HTTPException(404, "Not found")
    asked = [x for x in kind.split(",") if x]
    if any(x not in BA.KINDS for x in asked): raise HTTPException(422, "Unknown kind")
    t = BA.table_of(list(BA.KINDS)); own = t.c.person == u.id; c = [own, t.c.word.in_(BA.OVER) if when == "past" else t.c.word.not_in(BA.OVER)]
    if asked: c.append(t.c.kind.in_(asked))
    if q := q.strip(): c.append(or_(t.c.number.icontains(q, autoescape=True), t.c.store.in_(select(S.ShopStore.id).where(S.ShopStore.name.icontains(q, autoescape=True)))))
    by = (t.c.at.desc(), t.c.id) if when == "past" else (t.c.begins.asc().nulls_last(), t.c.at, t.c.id)
    rows = db.execute(select(t).where(*c).order_by(*by).offset(after).limit(PAGE + 1)).all(); show = rows[:PAGE]
    orders = dict(db.execute(select(S.ShopOrderPart.id, S.ShopOrderPart.order_id).where(S.ShopOrderPart.id.in_([r.id for r in show if r.kind in ("food", "pickup", "shop")]))).all())
    names = dict(db.execute(select(S.ShopStore.id, S.ShopStore.name).where(S.ShopStore.id.in_({r.store for r in show if r.store}))).all())
    return {"items": [{"kind": r.kind, "id": r.id, "number": r.number, "word": r.word, "store": names.get(r.store) if r.store else None, "at": r.at, "begins": r.begins, "later": bool(r.later), "amount": r.amount, "open": door(r.kind, r.id, orders.get(r.id))} for r in show],
            "next": after + PAGE if len(rows) > PAGE else None, "kinds": [k for k in BA.KINDS if k in set(db.scalars(select(t.c.kind).where(own).distinct()))],
            "coming": db.scalar(select(func.count()).select_from(t).where(own, t.c.word.not_in(BA.OVER)))}
