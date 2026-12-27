"""Gap part 9 quickStore (owner OK 19 Dec): when a store can't find a line of an accepted order, it says so, and the buyer's own choice at
checkout (shopIfMissing: similar / call / remove) decides what happens. features.quickStore (OFF, admin, by place).
- similar: the store offers one of its own live products at the same or a higher list price; the buyer says yes or no. Yes = it is packed
  for the price already paid (no money moves). No = the line is missing.
- call / remove, or a no: the line is marked missing and goes on the staff's list of problems for money back, the existing way
  (ShopProblem, want "money"). Nothing is paid back by itself here, and no price is changed.
Stock of each outlet is the existing ShopStock (shopBranches). The marks live in the part's quote ("missing"), so no table changes."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from . import models as M, models_shop as S, shop_base as B
from .db import get_db
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop"]); WRITE = write_limit("shop"); P, O, LN = S.ShopOrderPart, S.ShopOrder, S.ShopOrderLine

def marks(p: P) -> dict: return dict((p.quote or {}).get("missing") or {})
def waiting(p: P) -> bool:
    """A swap the buyer hasn't answered: the store waits before packing."""
    return any(v.get("swap", {}).get("state") == "asked" for v in marks(p).values())

def _put(p: P, line: str, v: dict) -> None: p.quote = {**(p.quote or {}), "missing": {**marks(p), line: v}}; flag_modified(p, "quote")

def _ticket(db: Session, p: P, o: O, ln: LN, why: str) -> None:
    db.add(S.ShopProblem(part_id=p.id, line_id=ln.id, buyer_id=o.buyer_id, what="missing", text=f"{ln.name} × {ln.qty}: {why}"[:1000], want="money", state="staff"))

class MissIn(BaseModel): swapId: str | None = Field(None, max_length=40)

@router.post("/shop/stores/{sid}/orders/{pid}/lines/{lid}/missing", dependencies=[Depends(WRITE)])
def missing(sid: str, pid: str, lid: str, b: MissIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "orders"); B.need(db, u, "quickStore", s); p = db.get(P, pid, with_for_update=True, populate_existing=True); o = db.get(O, p.order_id) if p else None
    ln = db.get(LN, lid)
    if not p or not o or p.store_id != s.id or not ln or ln.part_id != p.id: raise HTTPException(404, "Not found")
    if p.state != "accepted": raise HTTPException(409, "Only before it is packed")
    if lid in marks(p): raise HTTPException(409, "Already said")
    choice = (p.quote or {}).get("ifMissing")
    if b.swapId:
        if choice != "similar": raise HTTPException(409, "The buyer didn't ask for something similar")
        it = db.scalar(select(S.ShopItem).where(S.ShopItem.product_id == b.swapId, S.ShopItem.store_id == s.id, S.ShopItem.state == "live")); pr = db.get(M.Product, b.swapId)
        if not it or not pr or b.swapId == ln.product_id: raise HTTPException(422, "Choose another product of this store")
        if pr.price < ln.price: raise HTTPException(422, "Only something at the same price or dearer, for the price already paid")
        _put(p, lid, {"swap": {"id": pr.id, "name": pr.title, "state": "asked"}, "at": M.now_ms()})
        B.tell(db, o.buyer_id, "Something similar?", f"{ln.name} isn't there. {s.name} offers {pr.title} for the same price", "ShopOrder", o.id)
    else:
        _put(p, lid, {"gone": True, "at": M.now_ms()}); _ticket(db, p, o, ln, "the store didn't have it")
        B.tell(db, o.buyer_id, "Something is missing", f"{ln.name}: {s.name} will call you" if choice == "call" else f"{ln.name} isn't there; the money for it comes back", "ShopOrder", o.id)
    db.commit(); return {"missing": marks(p)}

@router.post("/shop/parts/{pid}/lines/{lid}/swap/{answer}", dependencies=[Depends(WRITE)])
def swap(pid: str, lid: str, answer: Literal["yes", "no"], u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    p = db.get(P, pid, with_for_update=True, populate_existing=True); o = db.get(O, p.order_id) if p else None; ln = db.get(LN, lid)
    if not p or not o or o.buyer_id != u.id or not ln or ln.part_id != p.id: raise HTTPException(404, "Not found")
    v = marks(p).get(lid) or {}
    if (v.get("swap") or {}).get("state") != "asked": raise HTTPException(409, "Already answered")
    if answer == "yes": _put(p, lid, {**v, "swap": {**v["swap"], "state": "yes"}})
    else: _put(p, lid, {**v, "swap": {**v["swap"], "state": "no"}, "gone": True}); _ticket(db, p, o, ln, "the buyer said no to the one offered")
    s = db.get(S.ShopStore, p.store_id); B.tell(db, s.owner_id if s else None, "Swap answered", f"{ln.name}: {'yes' if answer == 'yes' else 'no'}", "ShopStoreOrders", p.store_id)
    db.commit(); return {"missing": marks(p)}
