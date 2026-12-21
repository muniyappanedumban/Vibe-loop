"""Reel to shopping list (owner via vibeloop4, 21 Dec; features.rajiReelCart OFF). RAJI reads a reel's caption and captions, finds the
grocery words it knows (English, Hindi and Tamil names, no model), and suggests one matching Shop product each. Nothing is added to the
cart until the person confirms; it then uses the Shop's own cart (shop_cart.put_line), so prices, stock and every Shop rule stay the Shop's."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("rajiReelCart", False); META["rajiReelCart"] = ("core", "vibeloop10", "normal", ["rji"])
router = APIRouter(tags=["rji"])
# word said in the reel -> the word searched in the Shop
GROCERY = {w: s for s, ws in {
    "onion": "onion pyaz pyaaz vengayam", "tomato": "tomato tamatar thakkali", "potato": "potato aloo urulaikizhangu", "garlic": "garlic lahsun poondu",
    "ginger": "ginger adrak inji", "chilli": "chilli chili mirchi milagai", "rice": "rice chawal arisi basmati", "dal": "dal daal paruppu lentils",
    "atta": "atta flour maida", "milk": "milk doodh paal", "curd": "curd dahi thayir yogurt", "paneer": "paneer", "ghee": "ghee nei",
    "oil": "oil tel ennai", "butter": "butter makhan", "egg": "egg eggs anda muttai", "chicken": "chicken kozhi", "salt": "salt namak uppu",
    "sugar": "sugar cheeni sakkarai", "turmeric": "turmeric haldi manjal", "coriander": "coriander dhania kothamalli cilantro",
    "cumin": "cumin jeera seeragam", "mustard": "mustard rai kadugu", "curry leaves": "curry kariveppilai", "coconut": "coconut nariyal thengai",
    "lemon": "lemon nimbu elumichai", "banana": "banana kela vazhaipazham", "spinach": "spinach palak keerai", "peas": "peas matar pattani",
    "masala": "masala garam", "bread": "bread", "tea": "tea chai", "coffee": "coffee kaapi"}.items() for w in ws.split()}
_W = re.compile(r"[^\W\d_]+", re.U)


def items_in(text: str) -> list[str]:
    """Pure, for tests: Shop search words found in the text, in the order first said, without repeats."""
    return list(dict.fromkeys(GROCERY[w] for w in _W.findall(text.lower()) if w in GROCERY))[:20]


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rajiReelCart") is not True: raise HTTPException(404, "Not available")


@router.get("/rji/reel-list/{pid}")
def suggest(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from . import models_shop as S, shop_base as B, shop_view as V
    from .routes_feed import viewable_post
    from .routes_shop import _cards, _look
    B.need(db, u); p = viewable_post(db, pid, u)
    text = " ".join([p.text or "", *[c.get("text", "") for c in ((p.edit or {}).get("captions") or [])]])
    L, _a = _look(db, u); out = []
    for w in items_in(text):
        rows = [tuple(r) for r in db.execute(V.base().where(*V.visible(u), S.ShopItem.find.like(f"%{w}%")).order_by(S.ShopItem.product_id).limit(1))]
        card = (_cards(db, L, rows) or [None])[0]
        out.append({"item": w, "product": card})
    return {"items": out, "say": f"I found {len(out)} things in this reel. Check them, then add to your cart." if out else "I could not find groceries in this reel.", "addsNothing": True}


class Line(BaseModel): productId: str = Field(min_length=3, max_length=40); qty: int = Field(1, ge=1, le=20)
class AddIn(BaseModel): confirm: bool = False; lines: list[Line] = Field(min_length=1, max_length=20)


@router.post("/rji/reel-list/add")
def add(b: AddIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if b.confirm is not True: raise HTTPException(409, "Please confirm first. RAJI adds to your cart only after you say yes.")
    from . import shop_base as B, shop_cart as C
    B.need(db, u)
    for x in b.lines: C.put_line(db, u, x.productId, "", x.qty, None, None)
    out = C.view(db, u)[0]; db.commit(); return {"cart": out, "say": "Added to your cart. Nothing is ordered or paid until you check out."}
