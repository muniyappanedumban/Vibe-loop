"""Growth view of a business (owner, 27 Dec 2026: where customers come from and what is working). features.growthView, OFF; Feature Center adds per
person and per state. Counts from real rows only (owner rule: no fake analytics): nothing is estimated, and a part that is off shows nothing, not a guess.
  GET /me/biz-growth?days=7|30|90   (/me/growth is the creator insights of post_insights.py)
    doors     per door (lead_doors): chats begun (first doors in the days), orders and sales of this business's own stores (parts that weren't
              refused or cancelled), and orders per 100 chats where both are counted. Without leadDoors every order counts as "store".
    best      the door with the most orders; quiet: the door with the most chats and no order yet. Both are read from the same counts.
    answered  biz_tools stats (bizStats on): chats, messages, how many chats got an answer, over 7 or 30 days
    forms     the answers to this business's own lead forms, per placement kind (leadForms on)
Never a person's name, words or answers: only counts of the business's own chats, orders and forms."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import lead_doors as LD, models as M, models_shop as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

router = APIRouter(tags=["growth-view"])
PART, DAY = "growthView", 86_400_000
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("leads", "vibeloop-shop", "normal", []))


def _may(db: Session, u: M.User, key: str) -> bool:
    from .feature_center import may
    return may(db, u, key)

def doors(db: Session, u: M.User, since: int) -> list[dict]:
    seen = {d: {"chats": 0, "orders": 0, "sales": 0} for d in LD.DOORS}; doors_on = LD.on(db, u)
    if doors_on:
        for v in db.scalars(select(M.KV.value).where(M.KV.ns == LD.NS, M.KV.key.like(f"{u.id}:%"))):
            if v and v.get("door") in seen and v.get("at", 0) >= since: seen[v["door"]]["chats"] += 1
    stores = {s.id: s for s in db.scalars(select(S.ShopStore).where(S.ShopStore.owner_id == u.id))}
    if stores:
        q = (select(S.ShopOrderPart, S.ShopOrder).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id)
             .where(S.ShopOrderPart.store_id.in_(list(stores)), S.ShopOrderPart.at >= since, S.ShopOrderPart.state.notin_(("refused", "cancelled"))))
        for p, o in db.execute(q):
            d = LD.door_of_order(db, o, stores[p.store_id]) if doors_on else "store"
            seen[d]["orders"] += 1; seen[d]["sales"] += p.total or 0
    rows = [{"door": d, **x, "per100": round(100 * x["orders"] / x["chats"]) if x["chats"] else None} for d, x in seen.items() if x["chats"] or x["orders"]]
    return sorted(rows, key=lambda r: (-r["orders"], -r["chats"], r["door"]))

def forms(db: Session, u: M.User, since: int) -> dict | None:
    if not _may(db, u, "leadForms"): return None
    from .routes_leadforms import LeadForm as F, LeadPlacement as P, LeadResponse as R
    q = (select(P.kind, func.count(R.id)).join(R, R.placement_id == P.id).join(F, F.id == P.form_id)
         .where(F.owner_id == u.id, R.at >= since).group_by(P.kind))
    return {k: int(n) for k, n in db.execute(q)}

def answered(db: Session, u: M.User, days: int) -> dict | None:
    from . import biz_tools as BT
    try: return BT.stats(days=7 if days == 7 else 30, u=u, db=db)
    except HTTPException: return None      # bizStats is off for this business: nothing instead of a guess

@router.get("/me/biz-growth")
def growth(days: int = Query(30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _may(db, u, PART): raise HTTPException(404, "Not available")
    if days not in (7, 30, 90): raise HTTPException(422, "days is 7, 30 or 90")
    since = M.now_ms() - days * DAY; rows = doors(db, u, since)
    best = next((r["door"] for r in rows if r["orders"]), None)
    quiet = next((r["door"] for r in sorted(rows, key=lambda r: -r["chats"]) if r["chats"] and not r["orders"]), None)
    total = {"chats": sum(r["chats"] for r in rows), "orders": sum(r["orders"] for r in rows), "sales": sum(r["sales"] for r in rows)}
    return {"days": days, "since": since, "doors": rows, "total": total, "best": best, "quiet": quiet, "doorsOn": LD.on(db, u),
            "answered": answered(db, u, days), "forms": forms(db, u, since), "note": "Counts of this business's own chats, orders and forms. Nothing is estimated."}
