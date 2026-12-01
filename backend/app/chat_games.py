"""R44 item 8: free mini-games inside a chat (features.chatGames, OFF by default). Original, simple games with our own names and rules,
no assets from anyone else. The server holds the state and checks every move (whose turn, version, legal), so two phones can't disagree.

Games: "line3" (2 players: three in a row on a 3×3 grid), "guess" (1 player: guess our number 1–100, told higher/lower),
"chain" (any number, teams of the chat: each word starts with the last letter of the one before, no repeats, 3–20 letters).
- POST /conv/{cid}/games {game}            a member starts one (≤ 3 open per chat); the starter is player 1
- POST /games/{gid}/join                    a member joins while seats are free (line3: 2; chain: up to 12)
- POST /games/{gid}/move {version, move}    the expected version must match (409 otherwise: someone moved first)
- POST /games/{gid}/leave                   a player leaves; a 2-player game ends
- GET  /games/{gid}, GET /conv/{cid}/games  members only
Every change is published to the chat as "game.updated" with the version. Open games expire after 24 h (hourly sweep)."""
import random
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func, update
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
from .security import current_user

router = APIRouter()
BASE["features"].setdefault("chatGames", False)
SEATS = {"line3": 2, "guess": 1, "chain": 12}        # the most who can play
MIN_PLAYERS = {"line3": 2, "guess": 1, "chain": 1}   # nobody moves until this many have joined
TTL_MS = 24 * 3600_000
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "chatGames"): raise HTTPException(403, "Games in chats aren't available right now")


def _conv(db: Session, cid: str, u: M.User) -> M.Conv:
    from .routes_chat import get_conv
    return get_conv(db, cid, u)


def game_json(g: M.GameSession, me: M.User) -> dict:
    st = dict(g.state or {}); st.pop("secret", None)          # the number to guess is the server's
    return {"id": g.id, "convId": g.conv_id, "game": g.game, "players": g.players, "turn": g.turn, "version": g.version, "status": g.status,
            "state": st, "seats": SEATS[g.game], "minPlayers": MIN_PLAYERS[g.game], "expiresAt": g.expires_at, "mine": me.id in (g.players or [])}


def _tell(db: Session, g: M.GameSession):
    from .realtime import publish
    c = db.get(M.Conv, g.conv_id)
    if c: publish(c.members, {"type": "game.updated", "gameId": g.id, "convId": g.conv_id, "version": g.version})


def _get(db: Session, gid: str, u: M.User, lock: bool = False) -> M.GameSession:
    g = db.get(M.GameSession, gid, with_for_update=lock)
    if not g: raise HTTPException(404, "Game not found")
    _conv(db, g.conv_id, u)          # members only (404 otherwise)
    if g.status == "open" and g.expires_at <= M.now_ms(): g.status = "expired"
    return g


class StartIn(BaseModel): game: Literal["line3", "guess", "chain"]


@router.post("/conv/{cid}/games")
def start(cid: str, b: StartIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = _conv(db, cid, u)
    n = db.scalar(select(func.count()).select_from(M.GameSession).where(M.GameSession.conv_id == c.id, M.GameSession.status == "open", M.GameSession.expires_at > M.now_ms())) or 0
    if n >= 3: raise HTTPException(409, "Finish a game first (3 open at most)")
    st = {"line3": {"cells": [None] * 9}, "guess": {"secret": random.randint(1, 100), "tries": [], "hint": None}, "chain": {"words": []}}[b.game]
    g = M.GameSession(conv_id=c.id, game=b.game, players=[u.id], state=st, turn=u.id, created_by=u.id, expires_at=M.now_ms() + TTL_MS)
    db.add(g); db.commit(); _tell(db, g); return game_json(g, u)


@router.post("/games/{gid}/join")
def join(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); g = _get(db, gid, u, lock=True)
    if g.status != "open": raise HTTPException(409, "This game is over")
    if u.id in g.players: raise HTTPException(409, "You're already playing")
    if len(g.players) >= SEATS[g.game]: raise HTTPException(409, "No seat left")
    g.players = [*g.players, u.id]; g.version += 1; db.commit(); _tell(db, g); return game_json(g, u)


class MoveIn(BaseModel):
    version: int = Field(ge=0); move: int | str = Field(union_mode="left_to_right")


def _line3(g: M.GameSession, uid: str, move) -> None:
    if len(g.players) < MIN_PLAYERS["line3"]: raise HTTPException(409, "Waiting for a second player")
    if not isinstance(move, int) or not 0 <= move <= 8: raise HTTPException(400, "Pick a square 0–8")
    cells = list(g.state["cells"])
    if cells[move] is not None: raise HTTPException(409, "That square is taken")
    cells[move] = g.players.index(uid)
    won = any(cells[a] is not None and cells[a] == cells[b] == cells[c] for a, b, c in LINES)
    g.state = {**g.state, "cells": cells, **({"winner": uid} if won else {})}
    if won or all(x is not None for x in cells): g.status = "done"
    g.turn = g.players[1 - g.players.index(uid)]


def _guess(g: M.GameSession, uid: str, move) -> None:
    if not isinstance(move, int) or not 1 <= move <= 100: raise HTTPException(400, "Guess a number 1–100")
    s = g.state["secret"]; tries = [*g.state["tries"], move]
    hint = "right" if move == s else "higher" if move < s else "lower"
    g.state = {**g.state, "tries": tries, "hint": hint}
    if hint == "right" or len(tries) >= 10: g.status = "done"; g.state = {**g.state, "answer": s}


def _chain(g: M.GameSession, uid: str, move) -> None:
    w = str(move).strip().lower()
    if not (3 <= len(w) <= 20 and w.isalpha()): raise HTTPException(400, "One word, 3–20 letters")
    words = g.state["words"]
    if words and w[0] != words[-1]["w"][-1]: raise HTTPException(400, f"It must start with “{words[-1]['w'][-1]}”")
    if any(x["w"] == w for x in words): raise HTTPException(409, "That word was used")
    g.state = {**g.state, "words": [*words, {"w": w, "by": uid}][-200:]}
    g.turn = g.players[(g.players.index(uid) + 1) % len(g.players)]
    if len(g.state["words"]) >= 200: g.status = "done"


@router.post("/games/{gid}/move")
def move(gid: str, b: MoveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); g = _get(db, gid, u, lock=True)
    if g.status != "open": raise HTTPException(409, "This game is over")
    if u.id not in g.players: raise HTTPException(403, "Join the game first")
    if b.version != g.version: raise HTTPException(409, "Someone moved first — here's the game now")
    if g.turn != u.id: raise HTTPException(409, "It's not your turn")
    {"line3": _line3, "guess": _guess, "chain": _chain}[g.game](g, u.id, b.move)
    g.version += 1; g.expires_at = max(g.expires_at, M.now_ms() + 3600_000)
    db.commit(); _tell(db, g); return game_json(g, u)


@router.post("/games/{gid}/leave")
def leave(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    g = _get(db, gid, u, lock=True)
    if u.id not in g.players: raise HTTPException(409, "You're not playing")
    g.players = [p for p in g.players if p != u.id]; g.version += 1
    if g.status == "open" and (SEATS[g.game] == 2 or not g.players): g.status = "done"
    elif g.turn == u.id and g.players: g.turn = g.players[0]
    db.commit(); _tell(db, g); return game_json(g, u)


@router.get("/games/{gid}")
def one(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return game_json(_get(db, gid, u), u)


@router.get("/conv/{cid}/games")
def in_chat(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _conv(db, cid, u)
    return [game_json(g, u) for g in db.scalars(select(M.GameSession).where(M.GameSession.conv_id == c.id).order_by(M.GameSession.at.desc()).limit(20))]


def sweep(db: Session) -> int:
    n = db.execute(update(M.GameSession).where(M.GameSession.status == "open", M.GameSession.expires_at <= M.now_ms()).values(status="expired")).rowcount or 0
    db.commit(); return n
