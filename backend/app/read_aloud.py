"""A new order is read aloud (owner yes 16 Dec 2026; features.readAloud, OFF; each person turns it on themselves on their phone).

  GET /me/rings/{rid}/words     what rings for me, in parts: {what, service, seats, from, to, km, amount, offer, at, items}. The phone makes the sentence in the person's own language and speaks it itself.

Only while it rings, and only for who it rings. Never a name, a phone number or a door: somebody may stand beside the phone."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, ring
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("readAloud", False); META.setdefault("readAloud", ("core", "vibeloop10", "normal", []))
router = APIRouter(tags=["ring"])

@router.get("/me/rings/{rid}/words")
def words(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "readAloud") is not True: raise HTTPException(404, "Not available")
    r = db.get(M.KV, (ring.NS, f"{u.id}:{rid}"))
    if not r or r.value["until"] <= M.now_ms(): raise HTTPException(404, "Not found")
    route, p = r.value["route"], r.value["params"]; out = {"what": "other", "service": None, "seats": None, "from": None, "to": None, "km": None, "amount": None, "offer": False, "at": None, "items": None}
    if route == "LiftWork":
        from .lift import work
        a = next((x for x in work(u, db)["asked"] if x["id"] == p.get("id")), None)
        if a: out |= {"what": "lift", "service": a["service"], "seats": a["seats"], "from": a["from"], "to": a["to"], "km": a["km"], "amount": a["offer"] if a["offer"] is not None else a["suggest"], "offer": a["offer"] is not None, "at": a["laterAt"]}
    elif route == "DriverWork":
        from .models_shop_drivers import ShopJob
        j = db.get(ShopJob, str(p.get("id") or ""))
        if j and j.state == "open": out |= {"what": "job", "from": j.from_name or None, "to": j.to_area or None, "items": j.packets}
    elif route == "ShopStoreOrder":
        from . import models_shop as S, shop_base as B
        s = B.store_of(db, u, str(p.get("id") or ""), "orders"); o = db.get(S.ShopOrderPart, str(p.get("part") or ""))
        if o and o.store_id == s.id and o.state == "placed": out |= {"what": "order", "amount": o.total, "items": int(db.scalar(select(func.coalesce(func.sum(S.ShopOrderLine.qty), 0)).where(S.ShopOrderLine.part_id == o.id)) or 0)}
    return out
