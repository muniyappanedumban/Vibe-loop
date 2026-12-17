"""Ad pictures of many products at once (owner's shop page, version 23). It grows from the ad picture maker (ad_pictures.py, maker.py): the same layouts, the same free ones, the same limits.
  GET  /shop/stores/{sid}/many-pictures                       how many at once, and how many the person has left
  POST /shop/stores/{sid}/many-pictures {products, idem}      counts one picture for each product and gives its name, price and photo as they are in the shop now
Name, price and photo come from here, never from the phone, so a picture can't show a price that the shop doesn't have. Nothing is paid here: when the free ones are not enough it says how many are left.
Switches: shop + shopManyPictures + adPictures (all OFF). The number at once is the admin's (desk Orders, "Ad pictures made at once")."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import maker, models as M, models_shop as S, shop_base as B
from .db import get_db
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop"]); PART, TOOL = "shopManyPictures", "adpic"
B.NUMBERS.update({"picturesMost": (12, 2, 50, "Ad pictures made at once")})


def _store(db: Session, u: M.User, sid: str) -> S.ShopStore:
    s = B.store_of(db, u, sid, "products"); B.need(db, u, PART, s)
    if not maker.tool_on(db, u, TOOL): raise HTTPException(404, "Not available")
    return s

def _state(db: Session, u: M.User) -> dict: return {"most": B.setting(db, "picturesMost"), "left": maker.status(db, u, TOOL, M.now_ms())["freeLeft"]}


@router.get("/shop/stores/{sid}/many-pictures")
def may(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): _store(db, u, sid); return _state(db, u)


class ManyIn(BaseModel): products: list[str] = Field(min_length=1, max_length=50); idem: str = Field(min_length=8, max_length=60)

@router.post("/shop/stores/{sid}/many-pictures")
def make(sid: str, b: ManyIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    s = _store(db, u, sid); ids = list(dict.fromkeys(b.products)); most = B.setting(db, "picturesMost")
    if len(ids) > most: raise HTTPException(400, f"Up to {most} at once")
    I = S.ShopItem; rows = {p.id: (p, i) for p, i in db.execute(select(M.Product, I).join(I, I.product_id == M.Product.id).where(I.store_id == s.id, I.product_id.in_(ids), I.state == "live")).all()}
    if len(rows) != len(ids): raise HTTPException(409, "One of them is not in the shop now. Please choose again")
    if any(not i.pictures for _, i in rows.values()): raise HTTPException(400, "Each product needs a photo")
    now = M.now_ms(); day = kv_lock(db, "maker_use", maker._key(u.id, TOOL, now), {"n": 0}); month = kv_lock(db, "maker_use", maker._month(u.id, TOOL, now), {"n": 0}); done = day.value.get("many") or {}
    if b.idem not in done:      # the same tap twice counts once
        left = maker.status(db, u, TOOL, now)["freeLeft"]
        if left is not None and left < len(ids): raise HTTPException(429, f"You have {left} left now. Choose fewer, or make one by one" if left else "The free ones are used. More tomorrow")
        day.value = {**day.value, "n": int(day.value.get("n", 0)) + len(ids), "many": {**done, b.idem: sorted(ids)}}; month.value = {**month.value, "n": int(month.value.get("n", 0)) + len(ids)}; db.commit()
    elif done[b.idem] != sorted(ids): raise HTTPException(409, "Please start again")
    return {**_state(db, u), "shop": s.name, "items": [{"id": k, "name": rows[k][0].title, "price": rows[k][0].price or None, "unit": rows[k][1].unit or "", "photo": rows[k][1].pictures[0]} for k in ids]}
