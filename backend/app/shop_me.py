"""The shop: what one person wants to see of it (owner 16 Dec: people add only what they like; the simple look comes first).

  GET /shop/me   {simple, parts: {near: {allowed, on}, …}}     allowed = admin has the part on for this person; on = the person kept it
  PUT /shop/me   {simple?, parts?: {near: bool, …}}            a part that is not allowed can't be chosen (404)

Search, prices, the cart, my orders, bills, help and money back are not in the list: they can't be taken away. Kept in the person's settings, so it
goes with the account. Four switches are named here because nobody else has them: shopNear, shopVideos, shopPriceDrop, shopBack; all need `shop`, all OFF."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .private_account import fresh_settings
from .security import current_user
from .ratelimit import write_limit

router = APIRouter(tags=["shop"])
OPT_IN = {"cartRemind"}      # off for a person until they turn it on (owner 19 Dec: the cart reminder only for who asked)
PARTS = {"cartRemind": "shopCartRemind", "near": "shopNear", "offers": "shopOffers", "rewards": "shopRewards", "wishes": "shopWishes", "compare": "shopCompare", "videos": "shopVideos", "raji": "shopRaji", "priceDrop": "shopPriceDrop", "back": "shopBack", "ask": "shopReviewAsk", "games": "shopGames"}
for _k in ("shopNear", "shopVideos", "shopPriceDrop", "shopBack"): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop8", "normal", ["shop"]))


def _allowed(db: Session, u: M.User, part: str) -> bool:
    from .realtime import feature
    return feature(db, u, "shop") is True and feature(db, u, PARTS[part]) is True

def _need(db: Session, u: M.User) -> None:
    from .realtime import feature
    if feature(db, u, "shop") is not True: raise HTTPException(404, "Not available")

def mine(db: Session, u: M.User) -> dict:
    s = (u.settings or {}).get("shop") or {}; off = s.get("off") or []
    yes = s.get("on") or []
    return {"simple": s.get("simple") is not False, "parts": {p: {"allowed": _allowed(db, u, p), "on": p in yes if p in OPT_IN else p not in off} for p in PARTS}}

def wants(db: Session, u: M.User, part: str) -> bool:
    """For the other shop files: admin has it on for this person and the person didn't turn it off."""
    s = (u.settings or {}).get("shop") or {}
    return _allowed(db, u, part) and (part in (s.get("on") or []) if part in OPT_IN else part not in (s.get("off") or []))


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    simple: StrictBool | None = None
    parts: dict[str, StrictBool] = {}


@router.get("/shop/me")
def get_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); return mine(db, u)


@router.put("/shop/me")
def put_mine(b: Choice, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    _need(db, u)
    for p in b.parts:
        if p not in PARTS: raise HTTPException(422, "Unknown part")
        if not _allowed(db, u, p): raise HTTPException(404, "Not available")
    fresh_settings(db, u); s = dict((u.settings or {}).get("shop") or {}); off = set(s.get("off") or [])
    yes = set(s.get("on") or [])
    for p, on in b.parts.items(): (yes.add if on else yes.discard)(p) if p in OPT_IN else (off.discard if on else off.add)(p)
    if b.simple is not None: s["simple"] = b.simple
    u.settings = {**(u.settings or {}), "shop": {**s, "off": sorted(off), "on": sorted(yes)}}; flag_modified(u, "settings"); db.commit()
    return mine(db, u)
