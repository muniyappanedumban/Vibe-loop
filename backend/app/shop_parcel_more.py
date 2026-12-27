"""More for parcels (owner 19 Dec, gap parts 2-4; all OFF, a place and a person may be switched on). Extends shop_parcels.py and shop_drivers.py, never a second parcel.

parcelProof   a pick-up code the sender says to the driver; the driver's photo at pick-up and at the door; the name (and drawn signature) of who took it.
              GET /shop/parcels/{id} shows the sender the pick-up code. POST /shop-jobs/{jid}/parcel-proof {stage, photo?, takenBy?, signature?}
parcelSize    the declared value (most: the admin's parcelValueMax), things the admin forbids, the admin's extra price per size.
              GET /shop/parcel-rules; GET/PUT /admin/shop/parcel-rules (config.read / config.write)
parcelReturns nobody took it: try again on another day (most: parcelTries), or it comes back (shop_drivers "going_back").
              POST /shop/parcels/{id}/again {day}; a claim when it was lost or broken: POST /shop/parcels/{id}/claim {what, text, media}
              The admin answers on the Parcels desk (yes with an amount up to the declared value, or no). No money moves here: a yes is written down for staff.
"""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, object_session
from . import models as M, shop_admin as SA, shop_base as B, shop_drivers as D, shop_order_times as OT, shop_parcels as P
from .db import get_db
from .kvutil import kv_lock
from .models_shop_drivers import ShopJob
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop-parcels"]); RULES = "shopparcelrules"; WRITE = write_limit("shop")
B.NUMBERS.update({"parcelValueMax": (50_000, 0, 1_000_000, "Parcels: the most a sender may declare, in rupees"), "parcelTries": (2, 1, 5, "Parcels: how many times a driver tries before it comes back"),
                  "parcelDropPhoto": (0, 0, 1, "Parcels: 1 = a photo at the door is needed"), "parcelClaimDays": (7, 1, 60, "Parcels: days to claim for a lost or broken parcel")})
SIZES = P.SIZES


def _on(db: Session, u: M.User | None, part: str, place: list | tuple | None) -> bool:
    return bool(u) and SA.on(db, u, part, state=place[0] if place else None, district=place[1] if place else None)
def _g(db: Session, u: M.User, part: str, g) -> bool: return SA.on(db, u, part, state=g.state_code, district=g.district_id)


# ---------------------------------------------------------------- the admin's rules (no price is ever invented: empty until the admin writes one)
def rules(db: Session) -> dict:
    r = db.get(M.KV, ("config", RULES)); v = r.value if r else {}
    return {"forbidden": [str(x) for x in v.get("forbidden") or []][:100], "sizePaise": {k: int(x) for k, x in (v.get("sizePaise") or {}).items() if k in SIZES and isinstance(x, int) and x >= 0}}

class RulesIn(BaseModel): forbidden: list[str] = Field(default_factory=list, max_length=100); sizePaise: dict[str, int] = Field(default_factory=dict)
@router.get("/admin/shop/parcel-rules")
def get_rules(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return rules(db)
@router.put("/admin/shop/parcel-rules")
def put_rules(b: RulesIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    if any(k not in SIZES or not 0 <= x <= 10_000_000 for k, x in b.sizePaise.items()): raise HTTPException(422, "Sizes: letter, small, medium, large; a price from 0")
    words = sorted({w.strip().lower()[:40] for w in b.forbidden if w.strip()})
    r = kv_lock(db, "config", RULES); r.value = {"forbidden": words, "sizePaise": dict(b.sizePaise)}; audit(db, a.handle, "shop.parcel_rules", f"{len(words)} words, {len(b.sizePaise)} sizes"); db.commit(); return rules(db)

@router.get("/shop/parcel-rules")
def read_rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the screen says before booking. Prices per size only when the admin set them."""
    if not SA.on(db, u, "parcelSize"): return {"on": False}
    x = rules(db); return {"on": True, "forbidden": x["forbidden"], "sizePaise": x["sizePaise"], "valueMaxPaise": B.rule(db, "parcelValueMax") * 100}

def _extra(db: Session, u: M.User, g, size: str) -> int: return rules(db)["sizePaise"].get(size, 0) if _g(db, u, "parcelSize", g) else 0
def _check(db: Session, u: M.User, g, b) -> None:
    if not _g(db, u, "parcelSize", g): return
    what = b.what.lower(); bad = next((w for w in rules(db)["forbidden"] if w in what), None)
    if bad: raise HTTPException(422, f"\"{bad}\" can't be sent as a parcel")
    most = B.rule(db, "parcelValueMax", place={"state": g.state_code, "district": g.district_id}) * 100
    if b.valuePaise is not None and b.valuePaise > most: raise HTTPException(422, f"Declare at most ₹{most // 100:,}")
def _booked(db: Session, u: M.User, g, b, v: dict) -> dict:
    out = {}
    if _g(db, u, "parcelSize", g) and b.valuePaise is not None: out["value"] = b.valuePaise
    if _g(db, u, "parcelProof", g) and not v["courier"] or _g(db, u, "parcelProof", g) and b.pickUp: out["pick"] = B.seal({"code": f"{secrets.randbelow(10_000):04d}"})
    return out
def _show(db: Session, v: dict) -> dict:
    return {"valuePaise": v.get("value"), "pickCode": B.unseal(v["pick"]).get("code") if v.get("pick") and v["state"] == "booked" else None, "proof": [{"stage": x["stage"], "at": x["at"], "takenBy": x.get("takenBy")} for x in v.get("proof") or []],
            "tries": v.get("tries", 0), "canAgain2": v["state"] == "back" and bool(v.get("failed")) and bool(v.get("body")), "claim": v.get("claim")}
for _l, _f in ((P.EXTRA, _extra), (P.CHECK, _check), (P.BOOKED, _booked), (P.SHOW, _show)):
    if _f not in _l: _l.append(_f)


# ---------------------------------------------------------------- proof: the pick-up code, photos, who took it
def _row(db: Session, j: ShopJob) -> M.KV | None:
    return kv_lock(db, P.NS, f"{j.buyer_id}:{j.order_ref}") if j.work == "parcels" and j.buyer_id and db.get(M.KV, (P.NS, f"{j.buyer_id}:{j.order_ref}")) else None

def _before_pick(db: Session, j: ShopJob, code: str | None) -> None:
    r = _row(db, j)
    if not r or not r.value.get("pick"): return
    if not code or not secrets.compare_digest(code, B.unseal(r.value["pick"]).get("code", "")): raise HTTPException(400, "Ask the sender for the pick-up code")
def _before_drop(db: Session, j: ShopJob, u: M.User) -> None:
    r = _row(db, j)
    if not r or not _on(db, db.get(M.User, j.buyer_id), "parcelProof", r.value.get("place")): return
    if B.rule(db, "parcelDropPhoto", place={"state": r.value["place"][0], "district": r.value["place"][1]}) == 1 and not any(x["stage"] == "drop" and x.get("photo") for x in r.value.get("proof") or []):
        raise HTTPException(422, "Take a photo of the hand-over first")
def _for_driver(j: ShopJob) -> dict:
    """What the driver's page asks for: the sender's code at pick-up, and the proof of this parcel. Without it the page never asked and the parcel could not leave."""
    db = object_session(j); r = db.get(M.KV, (P.NS, f"{j.buyer_id}:{j.order_ref}")) if db and j.work == "parcels" and j.buyer_id else None
    if not r: return {}
    v = r.value; out = {"needs": {"handover": True, "door": not OT.no_code(j), "collect": False}} if v.get("pick") else {}
    if _on(db, db.get(M.User, j.buyer_id), "parcelProof", v.get("place")):
        out["proof"] = {"photo": B.rule(db, "parcelDropPhoto", place={"state": v["place"][0], "district": v["place"][1]}) == 1, "done": [x["stage"] for x in v.get("proof") or [] if x.get("photo")], "takenBy": next((x["takenBy"] for x in v.get("proof") or [] if x.get("takenBy")), None)}
    return out
if _for_driver not in D.MORE: D.MORE.append(_for_driver)      # after shop_order_times, whose "needs" it answers for a parcel
if _before_pick not in D.BEFORE_PICK: D.BEFORE_PICK.append(_before_pick)
if _before_drop not in D.BEFORE_DROP: D.BEFORE_DROP.append(_before_drop)

class ProofIn(BaseModel): stage: Literal["pick", "drop"]; photo: str | None = Field(None, min_length=8, max_length=200); takenBy: str = Field("", max_length=60); signature: str | None = Field(None, min_length=8, max_length=200)
@router.post("/shop-jobs/{jid}/parcel-proof")
def proof(jid: str, b: ProofIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    j = db.get(ShopJob, jid[:40], with_for_update=True)
    if not j or j.driver_id != u.id or j.work != "parcels": raise HTTPException(404, "Not found")
    r = _row(db, j)
    if not r or not _on(db, db.get(M.User, j.buyer_id), "parcelProof", r.value.get("place")): raise HTTPException(404, "Not found")
    if (b.stage == "pick") != (j.state == "taken") or b.stage == "drop" and j.state != "at_door": raise HTTPException(409, "Not now")
    if not (b.photo or b.signature or b.takenBy.strip()): raise HTTPException(422, "A photo, a signature or a name")
    files = [x for x in (b.photo, b.signature) if x]
    if files: B.private_files(db, u, files, 2, j.order_ref)
    l = list(r.value.get("proof") or [])
    if len(l) >= 6: raise HTTPException(409, "This parcel has all the proof it can hold")
    l.append({"stage": b.stage, "at": M.now_ms(), "photo": b.photo, "signature": b.signature, "takenBy": b.takenBy.strip() or None, "by": u.id}); r.value = {**r.value, "proof": l}
    audit(db, u.handle, f"shop.parcel.proof.{b.stage}", j.order_ref); db.commit(); return {"ok": True, "stage": b.stage}


# ---------------------------------------------------------------- returns: another day, back to the sender, a claim
def _failed(db: Session, j: ShopJob, old: str) -> None:
    """Nobody took it at the door: the parcel remembers it was a failed try (shop_drivers sends it back)."""
    if j.state == "going_back" and old == "at_door" and (r := _row(db, j)): r.value = {**r.value, "failed": True, "tries": r.value.get("tries", 0) + 1}; db.flush()
if _failed not in D.ON_STEP: D.ON_STEP.append(_failed)

class AgainIn(BaseModel): day: int = Field(ge=0, le=14)      # days from today
@router.post("/shop/parcels/{pid}/again")
def again(pid: str, b: AgainIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = P._mine(db, u, pid, True); v = r.value
    if not _on(db, u, "parcelReturns", v.get("place")): raise HTTPException(404, "Not available")
    if v["state"] != "back" or not v.get("failed") or not v.get("body"): raise HTTPException(409, "Only a parcel that came back because nobody took it")
    if v.get("tries", 0) >= B.rule(db, "parcelTries", place={"state": v["place"][0], "district": v["place"][1]}): raise HTTPException(409, "It was tried as often as the rules allow")
    old = P.job_of(db, pid)
    if not old: raise HTTPException(409, "This parcel had no driver")
    k = f"{pid}-{v.get('tries', 0)}"; due = M.now_ms() + b.day * B.DAY
    _again_job(db, old, due)
    r.value = {**P._to(v, "booked"), "failed": False, "againAt": due}; r.value.pop("overAt", None); audit(db, u.handle, "shop.parcel.again", k); db.flush(); out = P.view(db, r); db.commit(); return out

def _again_job(db: Session, j: ShopJob, due: int) -> None:
    """The same job opens again for another day: same places, same pay, no new price (coming back cost nothing more)."""
    j.state = "open"; j.driver_id = None; j.due_at = due; j.over_at = None if hasattr(j, "over_at") else None; j.cash_paise = 0; j.cash_taken = None; j.home = {}; j.tries = 0
    j.steps = [*(j.steps or []), {"to": "open", "at": M.now_ms(), "by": "sender"}]; db.flush()

class ClaimIn(BaseModel): what: Literal["lost", "broken"]; text: str = Field("", max_length=1000); media: list[str] = Field(default_factory=list, max_length=6)
@router.post("/shop/parcels/{pid}/claim")
def claim(pid: str, b: ClaimIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = P._mine(db, u, pid, True); v = r.value
    if not _on(db, u, "parcelReturns", v.get("place")): raise HTTPException(404, "Not available")
    if v.get("claim"): return P.view(db, r)
    if v["courier"]: raise HTTPException(409, "Claim with the courier company: their number is on the slip")
    if b.what == "broken" and v["state"] != "got" or b.what == "lost" and v["state"] not in ("way", "booked", "back", "got"): raise HTTPException(409, "This can't be claimed now")
    if M.now_ms() > v["steps"][-1]["at"] + B.rule(db, "parcelClaimDays", place={"state": v["place"][0], "district": v["place"][1]}) * B.DAY: raise HTTPException(409, "The days to claim have passed")
    if b.media: B.private_files(db, u, b.media, 6, pid)
    r.value = {**v, "claim": {"what": b.what, "text": b.text.strip(), "media": b.media, "at": M.now_ms(), "state": "open", "upToPaise": v.get("value")}}
    audit(db, u.handle, "shop.parcel.claim", pid); db.flush(); out = P.view(db, r); db.commit(); return out

def _claim_desk(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict | None:
    """Parcels desk: claim_yes {paise} (up to the declared value) or claim_no. Written down for staff; no money moves here."""
    if action not in ("claim_yes", "claim_no"): return None
    r = kv_lock(db, P.NS, rid); c = (r.value or {}).get("claim")
    if not c or c["state"] != "open": raise HTTPException(409, "No open claim")
    n = int(values.get("paise") or 0) if action == "claim_yes" else 0
    if action == "claim_yes" and not 0 < n <= (c.get("upToPaise") or 0): raise HTTPException(422, "Up to the declared value")
    r.value = {**r.value, "claim": {**c, "state": "yes" if n else "no", "paise": n or None, "answer": reason[:300], "by": a.id, "decidedAt": M.now_ms()}}
    B.tell(db, rid.split(":", 1)[0], "Your parcel claim was answered", reason[:200] or ("Yes" if n else "No"), "ShopParcel", rid.split(":", 1)[1]); audit(db, a.handle, f"shop.parcel.{action}", rid); return {"said": "Answered"}
if _claim_desk not in P.DESK_MORE: P.DESK_MORE.append(_claim_desk)
