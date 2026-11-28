"""Professional service offerings (EM-21-013, folded into HGV2-03 profile + HGV2-21 meetings by agreement with vibeloop1).

A verified professional (or a verified organisation) lists services — title, description, duration, price — and people book
them as official meeting requests. Price is in paise; 0 = free. Paid bookings need checkout from the price book (#157,
vibeloop3) and are refused until it exists rather than faked. State: kv ns "pro_services" (key = owner user id).

  GET/PUT /me/services                         [{id?, title, description, durationMin, pricePaise, mode, active}]  (≤ 20)
  GET     /users/{handle}/services             active offerings (verified providers only)
  POST    /users/{handle}/services/{sid}/book  {startsAt, note?}  → meeting request (provider must accept)
"""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit

router = APIRouter()
NS = "pro_services"


class ServiceIn(BaseModel):
    id: str | None = Field(default=None, max_length=20); title: str = Field(min_length=3, max_length=100); description: str = Field(default="", max_length=2000)
    durationMin: int = Field(default=30, ge=10, le=480); pricePaise: int = Field(default=0, ge=0, le=10_000_000)
    mode: str = Field(default="video", pattern="^(video|in_person|phone)$"); active: bool = True
    category: str = Field(default="general", pattern=r"^[a-z][a-z0-9_]{1,30}$")   # owner decision P-07: admin price range per category

NO_BOOK = object()

def price_range(db: Session, category: str):
    """Admin-set allowed range for this category from the ONE price book (#318 range slabs): {min, max}, None when no range
    is set (paid prices then fail closed), or NO_BOOK on a server without the range helper (nothing to check against)."""
    try: from .price_book import range_of
    except ImportError: return NO_BOOK
    return range_of(db, f"service_range.{category}")

def _verified_provider(db: Session, u: M.User) -> bool:
    from .routes_hiring import poster_org
    v = db.get(M.KV, ("pro_verify", u.id))
    return bool((v and (v.value or {}).get("status") == "verified") or poster_org(db, u))

def _list(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, (NS, uid)); return list((r.value or {}).get("items", [])) if r else []

@router.get("/me/services")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    items = _list(db, u.id)
    cats = sorted({i.get("category", "general") for i in items} | {"general"})
    return {"eligible": _verified_provider(db, u), "items": items, "ranges": {c: (None if (r := price_range(db, c)) is NO_BOOK else r) for c in cats}}

@router.put("/me/services")
def put_mine(items: list[ServiceIn], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _verified_provider(db, u): raise HTTPException(403, "Offering services needs a verified professional profile or organisation")
    if len(items) > 20: raise HTTPException(400, "Up to 20 services")
    for i in items:                     # P-07: free services are always allowed; paid prices must sit inside the admin range
        if not i.pricePaise: continue
        r = price_range(db, i.category)
        if r is NO_BOOK: continue
        if r is None: raise HTTPException(409, f"'{i.title}': paid prices open once VibeLoop sets the price range for '{i.category}' — offer it free for now")
        if not (r["min"] <= i.pricePaise <= r["max"]):
            raise HTTPException(400, f"'{i.title}': price must be between ₹{r['min'] // 100:,} and ₹{r['max'] // 100:,} for this category")
    out = [{**i.model_dump(), "id": i.id or "svc_" + secrets.token_hex(4)} for i in items]
    from .kvutil import kv_put
    kv_put(db, NS, u.id, {"items": out})   # race-safe
    audit(db, u.handle, "services.save", f"{len(out)} offerings"); db.commit()
    return mine(u, db)

@router.get("/users/{handle}/services")
def theirs(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import find_by_handle
    t = find_by_handle(db, handle)
    if not t or t.suspended or not _verified_provider(db, t): raise HTTPException(404, "No services")
    return {"provider": {"handle": t.handle, "name": t.name, "verified": True}, "items": [i for i in _list(db, t.id) if i.get("active")]}

class BookIn(BaseModel): startsAt: int; note: str = Field(default="", max_length=500)

@router.post("/users/{handle}/services/{sid}/book")
def book(handle: str, sid: str, b: BookIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import find_by_handle
    from . import models_hiring as H
    from .routes_meetings import _code
    t = find_by_handle(db, handle)
    if not t or t.suspended or t.id == u.id or not _verified_provider(db, t): raise HTTPException(404, "No such service")
    svc = next((i for i in _list(db, t.id) if i["id"] == sid and i.get("active")), None)
    if not svc: raise HTTPException(404, "No such service")
    if svc["pricePaise"]: raise HTTPException(409, "Paid bookings open with checkout — not available yet")
    if b.startsAt < M.now_ms() + 30 * 60_000: raise HTTPException(400, "Pick a time at least 30 minutes from now")
    m = H.Meeting(code=_code(), host_id=t.id, kind="business", title=svc["title"][:120], agenda=(b.note or "")[:4000], starts_at=b.startsAt,
                  duration_min=svc["durationMin"], mode=svc["mode"], place="")
    db.add(m); db.flush()
    db.add(H.MeetingParticipant(meeting_id=m.id, user_id=t.id, role="host", response="pending"))   # the provider must accept
    db.add(H.MeetingParticipant(meeting_id=m.id, user_id=u.id, role="guest", response="accepted"))
    db.add(M.Notice(user_id=t.id, kind="meeting", title=f"Booking request: {svc['title']}", body=f"{u.name} asked for {m.code}", route="Meeting", params={"meetingId": m.id}))
    audit(db, u.handle, "services.book", f"{t.handle} {sid} {m.code}"); db.commit()
    return {"meetingId": m.id, "code": m.code, "status": m.status}
