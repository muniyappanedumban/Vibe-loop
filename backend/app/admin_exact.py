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
FIND: list = []      # (right, page, fn(db, q) -> [(id, title, sub, owner's user id or None)]): asked only for somebody who has the right of that page
def finder(right: str, page: str):
    """For the owner of a page: one whole number finds one record. The page asks for its right again."""
    def add(f): FIND.append((right, page, f)); return f
    return add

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
    if re.fullmatch(r"sbk_\w{4,36}", q): return [x] if (x := _desk(db, a, "home-visits", q)) else []      # a visit at home; the desk is there when Home services is
    m = NUMBER.fullmatch(q.upper())
    if not m: return []
    n = f"{m[1]}-{m[2]}-{m[3]}"
    if m[1] == "LF": key, ids = "lift-now", db.scalars(select(L.LiftOrder.id).where(L.LiftOrder.number == n)).all()
    else: key, ids = "orders", db.scalars(select(S.ShopOrderPart.id).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(S.ShopOrder.number == n).order_by(S.ShopOrderPart.id)).all()      # a part for each store
    return [x for i in ids if (x := _desk(db, a, key, i))]


@finder("finance.read", "money")
def _payment(db: Session, q: str) -> list:
    O = M.Order; return [(o.id, "Payment", o.status, o.user_id) for o in db.scalars(select(O).where((O.id == q) | (O.provider_ref == q)).limit(5))]
@finder("finance.read", "subsdesk")
def _plan_of(db: Session, q: str) -> list:
    s = db.get(M.Subscription, q); return [(s.id, "Plan of a person", s.status, s.user_id)] if s else []
@finder("marketing.read", "adsdesk")
def _campaign(db: Session, q: str) -> list:
    from .models_ads import Advertiser, Campaign
    c = db.get(Campaign, q); return [(c.id, c.name, "Ad campaign", db.scalar(select(Advertiser.owner_id).where(Advertiser.id == c.advertiser_id)))] if c else []
@finder("finance.read", "taxdesk")
def _bill(db: Session, q: str) -> list:
    from .models_ads import Advertiser
    from .routes_ad_billing import AdInvoice as I
    return [(i.id, i.number, "Bill for ads", db.scalar(select(Advertiser.owner_id).where(Advertiser.id == i.advertiser_id))) for i in db.scalars(select(I).where(func.upper(I.number) == q.upper()))]

@finder("finance.read", "coupons")
def _coupon(db: Session, q: str) -> list:
    from .coupons import ADNS, NS
    return [(r.key, r.key, "Coupon code" if r.ns == NS else "Code for ad credit", None) for r in db.scalars(select(M.KV).where(M.KV.ns.in_((NS, ADNS)), M.KV.key == q.upper()))]

@finder("staff_people.read", "team")
def _employee(db: Session, q: str) -> list:
    from .employees import Employee as E
    return [(e.id, f"{n} ({e.number})", "Works for us", e.user_id) for e, n in db.execute(select(E, M.User.name).join(M.User, M.User.id == E.user_id).where((E.id == q) | (E.number == q), E.state != "taken_back").limit(5))]      # a number is one person's in one brand
@finder("content.read", "campus")
def _college(db: Session, q: str) -> list:
    from .institutions import KINDS, NS
    r = db.get(M.KV, (NS, q)); return [(r.key, f"{r.value['name']}, {r.value['city']}", KINDS[r.value["kind"]], r.value.get("asker"))] if r else []

def _record(db: Session, a: M.User, q: str) -> list[dict]:
    from .staff_security import outside_zones, staff_zones
    have, z, out = user_perms(db, a), staff_zones(db, a), []
    for right, page, f in FIND:
        if right not in have: continue
        out += [{"kind": "record", "id": i, "desk": page, "title": t, "sub": s} for i, t, s, who in f(db, q) if not z or who and not outside_zones(db, z, who)]
    return out


@router.get("/admin/exact")
def exact(q: str = Query(min_length=2, max_length=80), a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, None, "adminFindById") is not True: raise HTTPException(404, "Not found")
    q = q.strip(); items = _order(db, a, q) or _account(db, a, q) or _record(db, a, q)
    if items: audit(db, a.handle, "find.by_id", ", ".join(f"{x['kind']} {x['id']}" for x in items)[:300]); db.commit()
    return {"items": items}
