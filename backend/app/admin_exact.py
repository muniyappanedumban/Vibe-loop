"""The admin search bar finds one account or one order by its ID and opens it (owner 16 Dec 2026, REST_23 P). Switch: features.adminFindById (OFF).
GET /admin/exact?q= -> {"items": [{kind, id, desk, title, sub}]}. One item: the admin page goes straight there.
Nothing new is stored and no right is new: an account needs users.read, an order the right and the place of its own desk (shop_admin.DESKS), and the desk page asks again.
Known: the account ID (5 signs, short_id.py), the inner number usr_…, the whole @name, LV-… (shop) and LF-… (Lift). Part of a number finds nothing here; the normal search does that."""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_lift as L, models_shop as S, shop_admin as SA, short_id
from .config_resolver import BASE
from .db import get_db
from .perms import perm, user_perms
from .security import audit

router = APIRouter(tags=["admin_exact"])
BASE["features"].setdefault("adminFindById", False)
NUMBER = re.compile(r"(LV|LF)[- ]?([2-9A-Z]{4})[- ]?([2-9A-Z]{4})")


def _account(db: Session, a: M.User, q: str) -> list[dict]:
    from .staff_security import outside_zones, staff_zones
    if "users.read" not in user_perms(db, a): return []
    h = q.lstrip("@").lower(); u = db.get(M.User, q) if q.startswith("usr_") else None
    u = u or short_id.find(db, q) or (db.scalar(select(M.User).where(func.lower(M.User.handle).in_((h, "@" + h)))) if h else None)
    z = staff_zones(db, a)
    if not u or z and outside_zones(db, z, u.id): return []
    return [{"kind": "account", "id": u.id, "desk": None, "title": u.name, "sub": " · ".join(x for x in (u.handle, u.short_id) if x)}]

def _desk(db: Session, a: M.User, key: str, rid: str) -> dict | None:
    """What the desk itself would show this person, or nothing."""
    d = SA.DESKS.get(key)
    if not d or not d.one or not SA._may(db, a, d.area): return None
    try: d, w = SA._find(db, key, a); r = SA._row(db, d, w, a, rid)
    except HTTPException: return None
    return {"kind": "order", "id": rid, "desk": key, "title": r["title"], "sub": d.name}

def _order(db: Session, a: M.User, q: str) -> list[dict]:
    m = NUMBER.fullmatch(q.upper())
    if not m: return []
    n = f"{m[1]}-{m[2]}-{m[3]}"
    if m[1] == "LF": key, ids = "lift-now", db.scalars(select(L.LiftOrder.id).where(L.LiftOrder.number == n)).all()
    else: key, ids = "orders", db.scalars(select(S.ShopOrderPart.id).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(S.ShopOrder.number == n).order_by(S.ShopOrderPart.id)).all()      # a part for each store
    return [x for i in ids if (x := _desk(db, a, key, i))]


@router.get("/admin/exact")
def exact(q: str = Query(min_length=2, max_length=80), a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, None, "adminFindById") is not True: raise HTTPException(404, "Not found")
    q = q.strip(); items = _order(db, a, q) or _account(db, a, q)
    if items: audit(db, a.handle, "find.by_id", ", ".join(f"{x['kind']} {x['id']}" for x in items)[:300]); db.commit()
    return {"items": items}
