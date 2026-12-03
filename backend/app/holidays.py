"""C/8: the Indian holidays staff keep under Support hours (the one list, no dates in the code), for anyone choosing a date: campaigns now, post times later.
  GET /holidays -> {items: [{date, name, kind}]}   from today (India), at most 13 months ahead; 404 while features.holidayDates is OFF"""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .realtime import feature
from .security import current_user

router = APIRouter(tags=["holidays"])
BASE["features"].setdefault("holidayDates", False); META["holidayDates"] = ("both", "vibeloop3", "normal", [])
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

def upcoming(rows, today: dt.date) -> list[dict]:
    """One row per date and name, in order. A row staff typed wrongly (no name, no such day) is left out, never guessed."""
    out = {}
    for x in rows if isinstance(rows, list) else []:
        if not isinstance(x, dict) or not isinstance(x.get("name"), str) or not (name := x["name"].strip()[:80]): continue
        try: d = dt.date.fromisoformat(str(x.get("date")))
        except ValueError: continue
        if today <= d <= today + dt.timedelta(days=400): out[(d, name)] = {"date": d.isoformat(), "name": name, "kind": "festival" if x.get("kind") == "festival" else "public"}
    return [out[k] for k in sorted(out)]

@router.get("/holidays")
def holidays(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not feature(db, u, "holidayDates"): raise HTTPException(404, "Not available")
    from .help_center import hours
    return {"items": upcoming(hours(db).get("holidays"), dt.datetime.now(IST).date())}
