"""Playable ad (live27/shop.py: playableAd, OFF): the advertiser puts a small game on the picture of one ad. The game goes through the same staff review as the rest of the ad:
a new or another game sends an approved ad back to draft, and only a game staff said yes to is delivered. It changes no price, no event and no reward.
  GET|PUT /business/creatives/{id}/game   {game: cold | wipe | null}   (404 while the switch is OFF for the advertiser)
KV playableAd, key = creative id: {game, ok}."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import audit, current_user

router = APIRouter(tags=["ads"])
NS = "playableAd"; GAMES = ("cold", "wipe"); SEES = ("image", "click_to_chat", "lead_form", "event", "group_invite", "banner_ad", "job_ad", "service_ad")      # the kinds with one picture of their own in the feed card


def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return bool(feature(db, u, "playableAd"))


def fits(db: Session, cr) -> bool:
    if cr.format not in SEES: return False
    return any((f := db.get(M.MediaFile, (m or {}).get("mediaId") or "")) and f.kind == "image" for m in cr.media or [])


def of(db: Session, crid: str) -> str | None:
    r = db.get(M.KV, (NS, crid)); return r.value.get("game") if r and isinstance(r.value, dict) else None


class GameIn(BaseModel):
    game: Literal["cold", "wipe"] | None = None


def _json(db: Session, cr) -> dict: return {"game": of(db, cr.id), "status": cr.status, "fits": fits(db, cr)}


@router.get("/business/creatives/{crid}/game")
def get_game(crid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_ad_creatives import _own_creative
    if not _on(db, u): raise HTTPException(404, "Not available")
    return _json(db, _own_creative(db, u, crid)[2])


@router.put("/business/creatives/{crid}/game")
def put_game(crid: str, b: GameIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_ad_creatives import AdCreative, _own_creative
    if not _on(db, u): raise HTTPException(404, "Not available")
    _own_creative(db, u, crid); cr = db.get(AdCreative, crid, with_for_update=True, populate_existing=True)
    if b.game == of(db, crid): return _json(db, cr)
    if cr.status == "pending": raise HTTPException(409, "Staff are looking at this ad now. Change the game after their answer")
    r = db.get(M.KV, (NS, crid))
    if b.game is None: db.delete(r)      # less than staff said yes to: the ad stays as it is
    else:
        if not fits(db, cr): raise HTTPException(400, "A game needs an ad with a picture")
        db.merge(M.KV(ns=NS, key=crid, value={"game": b.game, "ok": False}))
        if cr.status == "approved": cr.status, cr.review_note = "draft", ""
    audit(db, u.handle, "creative.game", f"{crid} {b.game}"); db.commit()
    return _json(db, cr)


def reviewed(db: Session, crid: str, yes: bool) -> None:
    """Called by the staff review of the ad; the caller commits."""
    r = db.get(M.KV, (NS, crid))
    if r and isinstance(r.value, dict): r.value = {**r.value, "ok": yes}


def copied(db: Session, u: M.User, src, new) -> dict:
    """A copy of the ad takes the game along, not yet looked at by staff; where it cannot, the answer says so. The caller commits."""
    g = of(db, src.id)
    if not g: return {}
    if not _on(db, u) or not fits(db, new): return {"gameLeftOut": True}
    db.merge(M.KV(ns=NS, key=new.id, value={"game": g, "ok": False})); return {"game": g}


def gone(db: Session, crid: str) -> None:
    if r := db.get(M.KV, (NS, crid)): db.delete(r)


def for_ad(db: Session, u: M.User, cr) -> str | None:
    """The game of the delivered ad for this viewer: approved with it, its picture still there, the switch on for them, and they are known to be 18."""
    if not cr or not (r := db.get(M.KV, (NS, cr.id))) or not isinstance(r.value, dict) or r.value.get("ok") is not True or r.value.get("game") not in GAMES or not fits(db, cr): return None
    from .ads_auction import known_adult
    return r.value["game"] if known_adult(u) and _on(db, u) else None
