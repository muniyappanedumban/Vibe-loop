"""R79 (owner, 2 Dec): admin-only difficulty tuning per game. Strength (1–5) and the computer's time budget per move (200–2000 ms).
Not part of the config layers, and resolve() never sees it. Where the computer plays on the phone, the app gets one number, how much
easier than the hardest (GET /games/{game}/computer), and shows nobody a level. Every change
needs a reason and is audited. The game server (vibeloop2's chat_games / chess_ai) reads tuning(db, game_id); unset = the game's
own defaults (None). The time budget is also a hard cap the server must honour, so tuning can never make a request run long.
  GET /admin/games/tuning              (config)        → {items:{gameId:{strength, timeBudgetMs, by, at, reason}}, limits}
  PUT /admin/games/tuning/{gameId}     (config.write)  {strength?, timeBudgetMs?, reason}   null clears a value
  POST /admin/games/tuning/{gameId}/reset (config.write) {reason}   back to the game's defaults"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["games-tuning"])
ON_PHONE = ("badminton", "volleyball", "carrom", "ludo")   # their computer players run in the app and read the strength
USED = {"chess": ["strength", "timeBudgetMs"], **{g: ["strength"] for g in ON_PHONE}}   # what the admin page offers: a control that does nothing is not shown
LIMITS = {"strength": (1, 5), "timeBudgetMs": (200, 2000)}
NS, KEY = "games", "tuning"


def _all(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); return dict((r.value if r else None) or {})


def tuning(db: Session, game_id: str) -> dict | None:
    """For the game server: {strength, timeBudgetMs} or None (use the game's defaults)."""
    v = _all(db).get(game_id)
    return {"strength": v.get("strength"), "timeBudgetMs": v.get("timeBudgetMs")} if v else None


def _known(db: Session, gid: str) -> bool:
    from .chat_games import REGISTRY
    return any(g.get("id") == gid for g in REGISTRY)


class TuneIn(BaseModel):
    strength: int | None = Field(None, ge=1, le=5)
    timeBudgetMs: int | None = Field(None, ge=200, le=2000)
    reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/games/tuning")
def get_tuning(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    return {"items": _all(db), "limits": LIMITS, "used": USED}


@router.get("/games/{game}/computer")
def computer(game: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """0 = the hardest, as the owner wants it unless staff made this game easier."""
    from . import chat_games as G
    if game not in ON_PHONE: raise HTTPException(404, "No such game")
    G._on(db, u); G._game_on(db, u, game)
    return {"ease": 5 - ((tuning(db, game) or {}).get("strength") or 5)}


@router.put("/admin/games/tuning/{gid}")
def put_tuning(gid: str, b: TuneIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    if not _known(db, gid): raise HTTPException(404, "No such game")
    if b.strength is None and b.timeBudgetMs is None: raise HTTPException(400, "Set a strength or a time budget, or reset to the defaults")
    items = _all(db); old = items.get(gid) or {}
    items[gid] = {"strength": b.strength, "timeBudgetMs": b.timeBudgetMs, "by": a.handle, "at": M.now_ms(), "reason": b.reason.strip()}
    db.merge(M.KV(ns=NS, key=KEY, value=items))
    audit(db, a.handle, "games.tuning", f"{gid} strength {old.get('strength')}→{b.strength} time {old.get('timeBudgetMs')}→{b.timeBudgetMs} ({b.reason.strip()[:120]})")
    db.commit(); return items[gid]


class ResetIn(BaseModel): reason: str = Field(min_length=5, max_length=300)


@router.post("/admin/games/tuning/{gid}/reset")
def reset_tuning(gid: str, b: ResetIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    reason = b.reason; items = _all(db)
    if gid not in items: return {"reset": False}
    old = items.pop(gid); db.merge(M.KV(ns=NS, key=KEY, value=items))
    audit(db, a.handle, "games.tuning.reset", f"{gid} was strength {old.get('strength')} time {old.get('timeBudgetMs')} ({reason.strip()[:120]})")
    db.commit(); return {"reset": True}
