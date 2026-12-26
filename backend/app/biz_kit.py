"""Business kit, ideas 3, 8, 9, 10 of the 45 (vibeloop4, 22 Dec 2026). Each has its own switch, all OFF, under loopvibBusiness:
  bizReorder     what runs low (our places and the shop) next to the supplier that brings it, with a message the owner sends himself
  bizHealth      a plain check of the business: what is filled in, what waits for an answer, what runs low; no score from outside
  bizSeasonTips  this month's tips the admin wrote (festival, weather, season); the admin keeps the list
  bizCardKit     name, phone, address and a link for a visiting card; the phone draws the QR code
Ideas 2 (shifts: employees.py), 6 (review answers: business_more.py) and 7 (places: biz_extra.py) already exist and are not built again.
Nothing here orders, pays, sends or moves stock. Seen by the owner and admins of the business only.

  GET /org/reorder   GET /org/health   GET /org/season-tips   GET /org/card-kit   GET/PUT /admin/biz/season-tips
KV, no migration: biztips/all = {months: {"1": [tip, ...], ...}}."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .biz_extra import PLACE, SUP, _org, _rows
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .perms import perm
from .security import audit, current_user

KEYS = ("bizReorder", "bizHealth", "bizSeasonTips", "bizCardKit")
for _k in KEYS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("business", "vibeloop4", "normal", ["loopvibBusiness"]))
router = APIRouter(tags=["business"])
TIPS = ("biztips", "all")


def _low(db: Session, adv) -> list[dict]:
    out = [{"name": x["name"], "left": x["qty"], "at": p["name"]} for p in _rows(db, PLACE, adv.id) for x in p.get("stock", []) if x["low"] and x["qty"] <= x["low"]]
    from . import models_shop as S
    q = (select(M.Product.title, S.ShopStock.on_hand, S.ShopStore.name).join(S.ShopStore, S.ShopStore.id == S.ShopStock.store_id).join(M.Product, M.Product.id == S.ShopStock.product_id)
         .where(S.ShopStore.owner_id == adv.owner_id, S.ShopStock.low_at.is_not(None), S.ShopStock.on_hand <= S.ShopStock.low_at).limit(200))
    try: out += [{"name": t, "left": n, "at": s} for t, n, s in db.execute(q)]
    except Exception: db.rollback()
    return out


@router.get("/org/reorder")
def reorder(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _org(db, u, "bizReorder"); sups = _rows(db, SUP, adv.id); out = []
    for x in _low(db, adv):
        n = x["name"].lower(); s = next((s for s in sups if n in s.get("brings", "").lower()), None)
        msg = f"Hello{' ' + s['person'] if s and s.get('person') else ''}, please send {x['name']} for {adv.business_name}. Only {x['left']} left at {x['at']}."
        out.append({**x, "supplier": {"id": s["id"], "name": s["name"], "phone": s.get("phone", "")} if s else None, "message": msg})
    return {"items": out, "note": "Nothing is ordered for you. Send the message yourself."}


@router.get("/org/health")
def health(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _org(db, u, "bizHealth")
    revs = db.scalars(select(M.Review.id).where(M.Review.type == "business", M.Review.target_id == adv.id).limit(500)).all()
    open_ = sum(1 for r in revs if not db.get(M.KV, ("bizrev_reply", r)))
    low = len(_low(db, adv))
    checks = [("phone", bool(adv.phone), "Add a phone number"), ("address", bool(adv.address), "Add your address"), ("website", bool(adv.website), "Add a website or page link"),
              ("gst", bool(adv.tax_id), "Add your GSTIN if you have one"), ("suppliers", bool(_rows(db, SUP, adv.id)), "Add the suppliers you buy from"),
              ("reviews", open_ == 0, f"{open_} reviews wait for your answer"), ("stock", low == 0, f"{low} things run low")]
    return {"checks": [{"key": k, "ok": ok, "todo": None if ok else t} for k, ok, t in checks], "done": sum(ok for _, ok, _ in checks), "of": len(checks)}


def _tips(db: Session) -> dict:
    r = db.get(M.KV, TIPS); return (r.value if r else {}).get("months", {})


@router.get("/org/season-tips")
def season_tips(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _org(db, u, "bizSeasonTips"); m = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).month
    return {"month": m, "tips": _tips(db).get(str(m), [])}


class TipsIn(BaseModel): months: dict[str, list[str]] = Field(default_factory=dict)


@router.get("/admin/biz/season-tips")
def admin_tips(u: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)):
    return {"months": _tips(db)}


@router.put("/admin/biz/season-tips")
def admin_tips_put(b: TipsIn, u: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    if any(k not in {str(i) for i in range(1, 13)} for k in b.months): raise HTTPException(422, "Months are 1 to 12")
    if any(len(v) > 20 or any(not 2 <= len(t.strip()) <= 200 for t in v) for v in b.months.values()): raise HTTPException(422, "Up to 20 tips a month, each 2 to 200 letters")
    kv_put(db, *TIPS, {"months": {k: [t.strip() for t in v] for k, v in b.months.items()}}); audit(db, u.handle, "biz.season_tips", str(len(b.months))); db.commit()
    return {"months": _tips(db)}


@router.get("/org/card-kit")
def card_kit(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _org(db, u, "bizCardKit")
    from .public_site import site_base
    base = site_base() or "https://loopvib.com"
    return {"name": adv.business_name, "phone": adv.phone, "email": adv.email, "address": adv.address, "website": adv.website, "link": adv.website or f"{base}/b/{adv.id}"}
