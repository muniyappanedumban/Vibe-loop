"""The three small games played alone (owner, 16 Dec 2026): Highway Dash (game_roadrace), Signal Express (game_railyard), Akhada Bout (game_akhada). All OFF.
They are rows of the games list like every other game (data/games16.json), so their switches, modes and each person's own choice are the ones that exist.
Added here: minutes a day for these three together, and "18 and over" for each. Both are the admin's; nothing is set until then. No money, no prizes, no score table.
  GET /games/arcade/{gid}                          {open, why: off | age | null, minutesADay}. The phone counts the minutes of the day; the server keeps no record of play
  GET /admin/games/arcade (config)   PUT /admin/games/arcade (config.write) {minutesADay?, adultsOnly, reason}"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .adult import is_known_adult
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["games"]); GAMES = ("roadrace", "railyard", "akhada"); NS, KEY = "games", "arcade"


def rules(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); v = (r.value if r else None) or {}
    return {"minutesADay": v.get("minutesADay"), "adultsOnly": [g for g in GAMES if g in (v.get("adultsOnly") or [])]}

def age_ok(db: Session, u: M.User, gid: str) -> bool:
    """chat_games.game_open asks this for every game; only these three can be closed by it. An age we don't know counts as under 18."""
    return gid not in GAMES or gid not in rules(db)["adultsOnly"] or is_known_adult(u)


@router.get("/games/arcade/{gid}")
def may(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .chat_games import game_open
    from .realtime import feature
    if gid not in GAMES: raise HTTPException(404, "No such game")
    old = age_ok(db, u, gid); on = bool(feature(db, u, "chatGames")) and game_open(db, u, gid)
    return {"open": on, "why": None if on else "off" if old else "age", "minutesADay": rules(db)["minutesADay"]}


class ArcadeIn(BaseModel):
    minutesADay: int | None = Field(None, ge=5, le=240); adultsOnly: list[str] = Field(default_factory=list, max_length=3); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/games/arcade")
def get_rules(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return rules(db)

@router.put("/admin/games/arcade")
def put_rules(b: ArcadeIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    if set(b.adultsOnly) - set(GAMES): raise HTTPException(422, "Unknown game")
    if len(b.reason.strip()) < 5: raise HTTPException(422, "Write a reason")
    r = kv_lock(db, NS, KEY, {}); old = rules(db); r.value = {"minutesADay": b.minutesADay, "adultsOnly": sorted(set(b.adultsOnly))}
    audit(db, a.handle, "games.arcade", f"{old} -> {r.value} ({b.reason.strip()[:120]})"); db.commit(); return rules(db)
