"""Parcels with people on the way (owner yes 16 Dec 2026; lift + liftParcels, OFF): what may be sent, and the photos. Extends lift.py (orders, codes, steps).
  GET /lift/parcels/rules          sizes with their highest weight, and what is never carried
  GET /lift/orders/{oid}/parcel    the two of that order: what it is, its photos, and if the next step needs one
Must have, no switch: the photo when it is sent, at the pick up and at the door, next to the two codes of lift.py. Only the sender and the chosen driver open the photos; they are deleted after the admin's days.
The one at the door is asked for by first name. No phone number is taken: the driver calls the sender through LoopVib.
Sizes have no weight until the admin sets one, and without one nothing can be sent. The desk (vibeloop2) draws fields(db) and calls save(db, values)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import lift as X, models as M, models_lift as L, shop_base as B
from .db import get_db
from .kvutil import kv_lock
from .security import current_user
from .shop_times import TIMES, rule

router = APIRouter(tags=["lift"]); NS, KEY = "lift", "parcels"
SIZES = {"small": ("Small", "Fits in a hand bag"), "medium": ("Medium", "Fits in a travel bag"), "large": ("Large", "Needs both arms")}
NEVER = "Money, gold and personal papers. Alcohol, tobacco and drugs. Weapons, fireworks, gas and petrol. Living animals. Food that spoils on the way. Anything the law forbids."
PHOTO_AT = ("riding", "done")      # given to the driver, given at the door
TIMES.setdefault("liftPhotosDays", (30, 1, 365, "days", "Photos of a parcel are kept", "Lift"))


def rules(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); v = r.value if r and isinstance(r.value, dict) else {}
    return {"sizes": [{"key": k, "name": n, "note": s, "kg": v[k]} for k, (n, s) in SIZES.items() if v.get(k)], "never": v.get("never") or NEVER}
def ready(db: Session) -> bool: return bool(rules(db)["sizes"])
def fields(db: Session) -> list[dict]:
    """For the admin desk: the rows it draws. Empty = that size isn't offered."""
    have = {s["key"]: s["kg"] for s in rules(db)["sizes"]}
    return [*({"key": k, "name": f"{n} parcel, highest weight in kg", "note": f"{s}. Empty: not offered", "kind": "number", "value": have.get(k)} for k, (n, s) in SIZES.items()),
            {"key": "never", "name": "Never in a parcel", "note": "The sender says yes to this each time", "kind": "text", "value": rules(db)["never"]}]
def save(db: Session, values: dict) -> None:
    """Rights, reason, history and commit are the desk's."""
    out = {}
    for k, x in values.items():
        if k in SIZES:
            if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x != int(x) or not 1 <= x <= 1000): raise HTTPException(422, f"{SIZES[k][0]}: whole kg, from 1 to 1000, or empty")
            out[k] = None if x is None else int(x)
        elif k == "never":
            if len(str(x or "").strip()) < 10: raise HTTPException(422, "Say what is never carried")
            out[k] = str(x).strip()[:500]
        else: raise HTTPException(422, "Unknown rule")
    r = kv_lock(db, NS, KEY); r.value = {k: x for k, x in {**(r.value or {}), **out}.items() if x is not None}


class ParcelIn(BaseModel):
    size: str = Field(max_length=10); kg: int = Field(ge=1, le=1000); what: str = Field(min_length=2, max_length=80); to: str = Field(min_length=2, max_length=40); photo: str = Field(pattern=r"^/media/[\w.-]{5,80}$"); allowed: bool
def check(db: Session, u: M.User, p: dict) -> dict:
    """What was written about a parcel, or why it can't be sent. Kept with the order."""
    from .routes_meetings import check_words
    r = rules(db)
    if not r["sizes"]: raise HTTPException(409, "Parcels aren't set up yet")
    try: b = ParcelIn(**p)
    except (ValidationError, TypeError): raise HTTPException(422, "Say the size, the weight, what it is, who gets it, and add a photo") from None
    s = next((s for s in r["sizes"] if s["key"] == b.size), None)
    if not s: raise HTTPException(422, "Choose a size")
    if b.kg > s["kg"]: raise HTTPException(422, f"{s['name']}: at most {s['kg']} kg")
    if not b.allowed: raise HTTPException(422, "Say that nothing forbidden is inside")
    what, to = b.what.strip(), b.to.strip()
    if min(len(what), len(to)) < 2: raise HTTPException(422, "Say what it is and who gets it")
    check_words(loose=(what, to)); _own(db, u, b.photo)
    return {"size": b.size, "kg": b.kg, "what": what, "to": to, "photo": b.photo, "rules": r["never"]}      # what the sender said yes to, as it was then

def _own(db: Session, u: M.User, url: str) -> M.MediaFile:
    f = db.get(M.MediaFile, url[7:].split(".")[0])
    if not f or f.owner_id != u.id or f.kind != "image" or f.view_once or f.scan_status == "blocked": raise HTTPException(422, "Add a photo of your own")
    if f.public or db.scalar(select(M.MediaUse.media_id).where(M.MediaUse.media_id == f.id).limit(1)): raise HTTPException(409, "Take a new photo for this parcel")
    return f
def _keep(db: Session, o: L.LiftOrder, u_id: str, url: str) -> None:
    """From now on only the people of this order open it, asked again at every opening (media_scope)."""
    from . import media_scope as MS
    db.flush(); db.merge(M.MediaUse(media_id=MS._mid(url), place="lift_parcel", ref_id=o.id, audience=MS.AUDIENCE, owner_id=u_id)); db.flush()
    db.get(M.MediaFile, MS._mid(url)).public = True; db.flush(); MS.recompute(db, [MS._mid(url)])      # sent, like an order's photos: a file that stays a draft opens for its owner only, so the other side saw an empty square
def may_see(db: Session, me: M.User, oid: str) -> bool:
    o = db.get(L.LiftOrder, oid); return bool(o) and (me.id == o.person_id or me.id == o.driver_id and o.state in (*L.HOLDS[1:], "done", "not_there"))

def on_new(db: Session, o: L.LiftOrder, old: str) -> None:
    if o.service == "parcel" and old == "" and (o.parcel or {}).get("photo"): _keep(db, o, o.person_id, o.parcel["photo"])
def before_step(db: Session, o: L.LiftOrder, to: str, photo: str | None) -> None:
    if o.service != "parcel" or to not in PHOTO_AT: return
    if any(s["to"] == to for s in (o.parcel or {}).get("proof") or []): return
    if not photo: raise HTTPException(409, "Take a photo of the parcel first")
    d = db.get(M.User, o.driver_id); f = _own(db, d, photo)
    if f.at < o.state_at: raise HTTPException(409, "Take a new photo for this step")
    _keep(db, o, d.id, photo); o.parcel = {**(o.parcel or {}), "proof": [*((o.parcel or {}).get("proof") or []), {"to": to, "at": M.now_ms(), "photo": photo}]}
X.PARCEL.append(check); X.ON_STEP.append(on_new); X.BEFORE_STEP.append(before_step)


@router.get("/lift/parcels/rules")
def read_rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    X.need(db, u, "liftParcels"); r = rules(db); return {**r, "ready": bool(r["sizes"])}

@router.get("/lift/orders/{oid}/parcel")
def read(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always there for a parcel that was ordered, also when the switch is off."""
    o = db.get(L.LiftOrder, oid)
    if not o or o.service != "parcel" or not may_see(db, u, oid): raise HTTPException(404, "Not found")
    p = o.parcel or {}; nxt = {"here": "riding", "riding": "done"}.get(o.state)
    def pic(x): return B.shown(db, u, x) if x and db.get(M.MediaFile, x[7:].split(".")[0]) else None
    return {"size": SIZES.get(p.get("size"), ("", ""))[0], "kg": p.get("kg"), "what": p.get("what", ""), "to": p.get("to", ""), "photo": pic(p.get("photo")), "steps": [{"to": s["to"], "at": s["at"], "photo": pic(s["photo"])} for s in p.get("proof") or []],
            "needs": nxt if u.id == o.driver_id and nxt and not any(s["to"] == nxt for s in p.get("proof") or []) else None}


def sweep(db: Session) -> int:
    """Photos of parcels that ended longer ago than the admin's days. What was sent stays written, the pictures go."""
    from .shop_print import _delete
    edge = M.now_ms() - rule(db, "liftPhotosDays") * 86_400_000; n = 0
    for oid in db.scalars(select(L.LiftOrder.id).where(L.LiftOrder.service == "parcel", L.LiftOrder.state.in_(L.OVER), L.LiftOrder.state_at < edge, L.LiftOrder.parcel["photo"].as_string().isnot(None)).limit(500)).all():
        o = X.locked(db, oid); p = dict(o.parcel or {}); gone = [x for x in [p.pop("photo", None), *(s["photo"] for s in p.pop("proof", None) or [])] if x]; o.parcel = p; files = [(f.id, f.owner_id) for x in gone if (f := db.get(M.MediaFile, x[7:].split(".")[0]))]
        for i, _ in files:      # shared with this order only: it goes with it. One that its owner has used somewhere else since then stays
            db.execute(delete(M.MediaUse).where(M.MediaUse.media_id == i, M.MediaUse.place == "lift_parcel"))
            if not db.scalar(select(M.MediaUse.media_id).where(M.MediaUse.media_id == i).limit(1)): db.get(M.MediaFile, i).public = False
        db.commit(); _delete(db, files); n += 1
    return n
