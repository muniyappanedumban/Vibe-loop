"""Live train status (PNR) and fares, and the booking provider (owner 20 Dec: the owner brings the status/fares key; the booking key later).
Extends the admin Plugs page: the Trains key that was already there (R154) now drives status and fares; "travelBooking" is the booking key: keys are typed there, kept encrypted, never shown
back, never written to files or logs. Switches (OFF, each also per person): travelPnr (status and fares), travelBooking.
No key, a key switched off or no answer: the app keeps its info pages and says "Live status is not connected yet"; never an error page.
The provider is not fixed in code: staff give its address with {pnr} (and {from}, {to}, {date} for fares) and the header the key goes in."""
import re
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from . import models as M
from . import travel as T
from .db import get_db
from .security import current_user

NOT_YET, BOOK_LATER = "Live status is not connected yet", "Booking opens after the key is added and the owner switches it on"
router = APIRouter(tags=["travel"])


def _cfg(db: Session, name: str) -> dict | None:
    from .routes_integrations import get_config
    c = get_config(db, name)
    return c if c and str(c.get("enabled", "")).lower() in ("true", "1", "on", "yes") else None


def _ask(c: dict, url: str) -> dict | None:
    try:
        r = httpx.get(url, headers={(c.get("keyHeader") or "Authorization"): (c.get("keyPrefix") or "") + c["apiKey"]}, timeout=8)
        return r.json() if r.status_code == 200 else None
    except Exception: return None     # the key and the address never reach a log


def _fill(tpl: str, **v) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: httpx.QueryParams({"v": v.get(m.group(1), "")})["v"].replace(" ", "%20"), tpl)


@router.get("/travel/pnr/{pnr}")
def pnr(pnr: str, side: str = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not T.may(db, u, "travelPnr", side): raise HTTPException(404, "Not found")
    if not re.fullmatch(r"\d{10}", pnr): raise HTTPException(400, "A PNR has 10 digits")
    c = _cfg(db, "trains"); j = _ask(c, _fill(c["apiUrl"], pnr=pnr)) if c and c.get("apiUrl") else None
    return {"live": True, "data": j} if isinstance(j, dict) else {"live": False, "says": NOT_YET}


@router.get("/travel/fares")
def fares(frm: str = Query(..., min_length=2, max_length=40), to: str = Query(..., min_length=2, max_length=40), date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
          side: str = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not T.may(db, u, "travelPnr", side): raise HTTPException(404, "Not found")
    c = _cfg(db, "trains"); j = _ask(c, _fill(c["faresUrl"], **{"from": frm, "to": to, "date": date})) if c and c.get("faresUrl") else None
    return {"live": True, "data": j} if isinstance(j, dict) else {"live": False, "says": NOT_YET}


@router.get("/travel/booking")
def booking(side: str = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Whether booking is open. Opening it needs the key AND the owner's switch-on; until then the app shows how to book on official sites."""
    if not T.may(db, u, "travelBooking", side) or not _cfg(db, "travelBooking"): return {"open": False, "says": BOOK_LATER}
    return {"open": True}
