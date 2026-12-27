"""Stars after a lift or a parcel (features.lift; vibeloop8, owner yes 16 Dec 2026). Table lift_stars is vibeloop4's (models_lift.py); lift.stars_of reads the average.

  GET  /lift/orders/{id}/stars      {mine: {stars, words} or null}
  POST /lift/orders/{id}/stars      {stars 1 to 5, words, said (ready sentences about the driver, driver_stars.py; GET gives them as `choices` while driverStars is on)}: one for each side, only when it is done, never changed afterwards

The other side never sees who gave what, nor the words: those are for staff. Stays open when the part is switched off: the order was made while it was on. A tip or a price plays no part in it."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import driver_stars as DS, models as M, models_lift as L
from .db import get_db
from .lift import _of
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["lift"]); S = L.LiftStar

def _mine(db: Session, oid: str, u: M.User) -> dict:
    s = db.scalar(select(S).where(S.order_id == oid, S.by_id == u.id)); return {"mine": {"stars": s.stars, "words": s.words} if s else None}

@router.get("/lift/orders/{oid}/stars")
def stars(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = _of(db, u, oid, lock=False); return {**_mine(db, o.id, u), **({"choices": DS.choices()} if o.person_id == u.id and DS.on(db, u) else {})}

class StarsIn(BaseModel): stars: int = Field(ge=1, le=5); words: str = Field("", max_length=500); said: list[str] = Field(default_factory=list, max_length=len(DS.SAID))

@router.post("/lift/orders/{oid}/stars")
def give(oid: str, b: StarsIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    o = _of(db, u, oid)
    if o.state != "done": raise HTTPException(409, "Stars come when it is done")
    had = _mine(db, o.id, u)
    if had["mine"]: return had      # the same tap again, or a second thought: the first one stays
    about = o.driver_id if o.person_id == u.id else o.person_id
    if not about: raise HTTPException(409, "This account is gone")
    s = S(order_id=o.id, by_id=u.id, about_id=about, stars=b.stars, words=" ".join(b.words.split())); db.add(s)
    try:
        db.flush()
        if about == o.driver_id and DS.on(db, u): DS.keep(db, s.id, b.said)
        db.commit()
    except IntegrityError: db.rollback()      # pressed twice at once
    return _mine(db, oid, u)
