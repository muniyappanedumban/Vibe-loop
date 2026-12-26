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
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func, update
from sqlalchemy.orm import Session
from .db import get_db
from . import live_games as LG, models as M
from .config_resolver import BASE
from .security import current_user

router = APIRouter()
BASE["features"].setdefault("chatGames", False); BASE["features"].setdefault("gameSounds", False); BASE["features"].setdefault("gameComputer", False)
# R51: the 30-game registry. ONE list: app/data/games30.json is a copy of the app's mobile/src/lib/games30.json (a test keeps them equal).
import logging, json as _json, os as _os, hashlib as _hl
with open(_os.path.join(_os.path.dirname(__file__), "data", "games30.json"), encoding="utf-8") as _f: REGISTRY: list[dict] = _json.load(_f)
# R77: the owner's new 16 (vibeloop4's list, same shape + "play": turn|realtime) join the registry; the old 30 stay registered and OFF.
_G16 = _os.path.join(_os.path.dirname(__file__), "data", "games16.json")
if _os.path.exists(_G16):
    _old = {g["id"] for g in REGISTRY}
    with open(_G16, encoding="utf-8") as _f: REGISTRY = REGISTRY + [g for g in _json.load(_f) if g["id"] not in _old]   # old ids stay as they were (vibeloop4 names new ones apart)
def _modes(g: dict) -> list[str]:
    """The R77 rows came without the "modes" list every other row has (the app maps over it: J1 crash). Worked out from min/max, as the 30 have it."""
    def n(k):
        try: return int(g.get(k) or 1)
        except (TypeError, ValueError): return 1      # a bad number never takes the whole registry down (vibeloop5)
    lo, hi = n("min"), n("max")
    return [m for m, ok in (("solo", lo <= 1), ("duo", lo <= 2 <= hi), ("group", hi > 2)) if ok] or ["duo"]
def _shape(g: dict) -> dict:
    """What the app maps over: a list `modes` and a list of string `rules` on every row (the data files stay exactly as the app's copies)."""
    out = dict(g)
    if not isinstance(out.get("modes"), list): out["modes"] = _modes(out)
    if not isinstance(out.get("rules"), list):
        r = out.get("rules"); out["rulesDetail"] = r; out["rules"] = [str(x) for x in (r.values() if isinstance(r, dict) else [])]
    if "built" not in out and out.get("group") == "r77": out["built"] = out["id"] not in RETIRED   # J1v2: the R77 games ship their app screens; retired ones never
    return out
REG = {g["id"]: g for g in REGISTRY}
for _g in REGISTRY: BASE["features"].setdefault(f"game_{_g['id']}", False)     # each game OFF until the admin says exactly true
from .feature_registry import META as _META      # each game listed for the admin: Glow games lane; no dependsOn (the game screens open outside chats too, so chatGames OFF must not switch them off)
for _g in REGISTRY: _META.setdefault(f"game_{_g['id']}", ("glow", "vibeloop9", "normal", []))
SAME_SWITCH = {"badminton4": "badminton", "volleyball4": "volleyball"}         # four phones, two against two: the same game and the same admin switch
for _k, _of in SAME_SWITCH.items():
    if _of in REG: REG[_k] = {**REG[_of], "id": _k, "min": 4, "max": 4}
# D3 (owner, 5 Dec): Snakes & Ladders and Moksha Patam are one game behind one switch, game_snakeladder. The old name game_mokshapatam is
# kept as an alias (feature_registry.ALIASES; config_resolver.OLD_SWITCH_NAMES reads an old saved value as the new name, layer by layer).
ALIAS = {"mokshapatam": "snakeladder"}
ALIAS_OF = {v: k for k, v in ALIAS.items()}
ENGINE = {"tictactoe": "line3", "wordchain": "chain"}                          # registry games the server already judges; the rest are relayed
def rules_version(gid: str) -> str: return _hl.sha256(_json.dumps(REG[gid]["rules"], ensure_ascii=False).encode()).hexdigest()[:12]
SEATS = {"line3": 2, "guess": 1, "chain": 12, "finish": 12, "four": 2, **{k: v[0] for k, v in LG.KINDS.items()}}        # the most who can play
MIN_PLAYERS = {"line3": 2, "guess": 1, "chain": 1, "finish": 1, "four": 2, **{k: v[1] for k, v in LG.KINDS.items()}}
BASE["features"].setdefault("finishMyLine", False)      # R164 L1267 Finish My Line: its own switch, OFF, on top of chatGames
__import__("app.feature_registry", fromlist=["META"]).META["finishMyLine"] = ("hush", "vibeloop2", "normal", ["chatGames"])
LINE_PARTS, LINE_PART = 30, 40   # Finish My Line: parts per sentence, characters per part
TTL_MS = 24 * 3600_000
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "chatGames"): raise HTTPException(403, "Games in chats aren't available right now")


# R77: server rules + anti-cheat are vibeloop6's package app/game_rules (start/check/public/roll, sign_result). Until it lands, nothing is judged by it.
try:
    from . import game_rules as _GR
    RULES = dict(getattr(_GR, "RULES", {}))
except ImportError:
    _GR, RULES = None, {}


def judged(game: str) -> bool: return game in RULES


# Played live between two phones; in a competition every shot and point passes a referee first, or the server plays the match itself (game_play.tick).
try:
    from .game_rules import badminton_ref as _BR, football_ref as _FR, volleyball_ref as _VR
    REFEREES = {"badminton": _BR, "footballmatch": _FR, "volleyball": _VR}
except ImportError: REFEREES = {}


def refereed(g) -> bool: return g.game in REFEREES and g.conv_id.startswith("comp:")


def play(game: str) -> str: return "realtime" if game in LG.KINDS else (REG.get(game) or {}).get("play", "turn")   # realtime → live ticks allowed (a judged one still moves in turns)   # R77: "realtime" games take ticks, no turn order


def engine(game: str) -> str: return game if game in SEATS else "rules" if game in RULES else ENGINE.get(game, "relay")
def seats(game: str) -> int: return SEATS[game] if game in SEATS else int(REG[game]["max"])
def min_players(game: str) -> int: return MIN_PLAYERS[game] if game in SEATS else int(REG[game]["min"])


RETIRED = {"kabaddi", "gillidanda", "kabaddi2", "gillidanda2"}   # owner R79: kept in the registry, closed whatever the switch says


def game_open(db: Session, u: M.User, game: str) -> bool:
    """R51: a registry game needs the chats master, its own switch (exactly true) and the person not having turned it off."""
    if game == "finish":
        from .realtime import feature
        return bool(feature(db, u, "finishMyLine"))
    if game == "four":      # the chat game of the social engines page: its own switch
        from .realtime import feature
        return bool(feature(db, u, "fourInRow"))
    if game in LG.KINDS:      # the light games: the switch has the game's own name
        from .realtime import feature
        return bool(feature(db, u, game))
    if game in SEATS: return True
    game = ALIAS.get(SAME_SWITCH.get(game, game), SAME_SWITCH.get(game, game))
    if game in RETIRED: return False
    from .arcade import age_ok
    if not age_ok(db, u, game): return False      # "18 and over", set by the admin for the three small games
    from . import config_resolver as R
    from .feature_registry import asked
    ck = ("vl_features", u.id if u else None)                                  # the same per-request cache as realtime.feature
    if ck not in db.info: db.info[ck] = R.resolve(db, u)["features"]
    on = asked(db.info[ck], f"game_{game}") is True                            # holds and modes apply as for every switch; keys all known (test_r51_games)
    old = ALIAS_OF.get(game)                                                    # D3: an old saved name is read as the new one per layer (config_resolver.OLD_SWITCH_NAMES)
    off = set(((u.settings or {}).get("gamesOff") or []))
    return on and game not in off and not (old and old in off)


def _game_on(db: Session, u: M.User, game: str):
    if game not in SEATS and game not in REG: raise HTTPException(404, "No such game")
    if not game_open(db, u, game): raise HTTPException(403, "That game isn't available")


def _conv(db: Session, cid: str, u: M.User) -> M.Conv:
    from .routes_chat import get_conv
    from .private_chats import reading
    c = get_conv(db, cid, u); reading(db, u, c); return c


def game_json(g: M.GameSession, me: M.User) -> dict:
    st = dict(g.state or {}); st.pop("secret", None)          # the number to guess is the server's
    st.pop("_moved", None); st.pop("_again", None)
    if g.game in LG.KINDS: st = LG.public(g, st, me.id)
    if judged(g.game) and hasattr(RULES[g.game], "public"): st = RULES[g.game].public(st, me.id)   # what this player may see
    return {"id": g.id, "convId": g.conv_id, "game": g.game, "players": g.players, "turn": g.turn, "version": g.version, "status": g.status,
            "state": st, "seats": seats(g.game), "minPlayers": min_players(g.game), "expiresAt": g.expires_at, "mine": me.id in (g.players or []), "again": (g.state or {}).get("_again"),
            **({"rulesVersion": rules_version(g.game), "minutes": REG[g.game]["minutes"], "judged": engine(g.game) != "relay"} if g.game in REG else {})}


MATCH = "match:"   # R77: a session made by matchmaking has no chat; its players are its members
SOLO = "solo:"     # R77: a game against the computer (seat "computer:<level>"); no chat either
CPU = "computer:"


def db_of(g):
    from sqlalchemy.orm import object_session
    return object_session(g)


def cpu_reply(gid: str) -> None:
    """R77 vs computer, AFTER the person's move is committed: the search runs on a copy with no lock held (time budget admin-set),
    then the row is locked again and the answer applied only if nobody changed the game meanwhile. Always the hardest level (owner)."""
    from .db import SessionLocal
    from .game_rules import chess_ai
    import secrets as _s
    with SessionLocal() as db:
        g = db.get(M.GameSession, gid)
        if not g or g.status != "open" or g.turn != CPU.rstrip(":"): return
        v, st = g.version, dict(g.state or {})
        try:
            from .games_tuning import tuning                            # vibeloop5's admin-only store (never in /app-config)
            t = tuning(db, "chess") or {}
        except ImportError: t = {}
        ms, lv = t.get("timeBudgetMs"), t.get("strength")
        lv = lv if isinstance(lv, int) and not isinstance(lv, bool) and 1 <= lv <= 5 else 5   # owner: the hardest unless staff tune it
        db.rollback()                                                   # nothing held while it thinks
        ms = ms if isinstance(ms, int) and not isinstance(ms, bool) and 200 <= ms <= 3000 else 900
        m = chess_ai.best_move(st, lv, _s.SystemRandom(), ms)
        g = db.get(M.GameSession, gid, with_for_update=True, populate_existing=True)
        if not g or g.version != v or g.status != "open" or g.turn != CPU.rstrip(":"): db.rollback(); return
        new, nxt, result = RULES[g.game].check(dict(g.state), CPU.rstrip(":"), {"uci": m})
        g.state = {**new, "_moved": True}; g.version += 1
        if nxt in g.players: g.turn = nxt
        if result:
            g.status = "done"; g.state = {**g.state, "result": {**result, "sig": _GR.sign_result(g.id, g.version, result)}}
            from . import game_history; game_history.note(db, g)
        db.commit(); _tell(db, g)


def chatless(g) -> bool: return g.conv_id.startswith((MATCH, SOLO, "comp:"))   # R78: competition matches have no chat either
def humans(g) -> list[str]: return [p for p in (g.players or []) if p != CPU.rstrip(":") and not p.startswith(CPU)]


def _tell(db: Session, g: M.GameSession):
    from .realtime import publish
    if chatless(g): publish(humans(g), {"type": "game.updated", "gameId": g.id, "convId": None, "version": g.version}); return
    c = db.get(M.Conv, g.conv_id)
    if c: publish(c.members, {"type": "game.updated", "gameId": g.id, "convId": g.conv_id, "version": g.version})


def _get(db: Session, gid: str, u: M.User, lock: bool = False) -> M.GameSession:
    g = db.get(M.GameSession, gid, with_for_update=lock)
    if not g: raise HTTPException(404, "Game not found")
    if chatless(g):
        if u.id not in (g.players or []) and u.id not in (g.state or {}).get("seated", []): raise HTTPException(404, "Game not found")
    else: _conv(db, g.conv_id, u)          # members only (404 otherwise)
    if g.status == "open" and g.expires_at <= M.now_ms(): g.status = "expired"
    return g


class StartIn(BaseModel): game: str = Field(min_length=2, max_length=30)   # line3 | guess | chain, or a registry id (R51)


@router.post("/conv/{cid}/games")
def start(cid: str, b: StartIn, u: M.User = Depends(current_user), db: Session = Depends(get_db), req: Request = None):
    from .ratelimit import enforce_write, client_ip; enforce_write("game_match", u.id, client_ip(req) if req else "", db, u)   # sweep: starts/joins are limited per person (no game spam across many chats)
    _on(db, u); c = _conv(db, cid, u); _game_on(db, u, b.game)
    from .routes_groups import can_post
    if not can_post(c, u.id, db): raise HTTPException(403, "Only admins can post in this group")      # a game is a card in the chat; anybody may join one
    now = M.now_ms(); open_ = db.execute(select(M.GameSession.game, M.GameSession.players).where(M.GameSession.conv_id == c.id, M.GameSession.status == "open", M.GameSession.expires_at > now)).all()
    if b.game in LG.SIDE:
        same = [p for k, p in open_ if k == b.game]
        if len(same) >= 3 or any(u.id in (p or []) for p in same): raise HTTPException(409, f"{LG.NAMES[b.game]} is open in this chat already")
    elif sum(k not in LG.SIDE for k, _ in open_) >= 3: raise HTTPException(409, "Finish a game first (3 open at most)")
    st = new_state(b.game, [u.id]) if judged(b.game) else LG.start(b.game) if b.game in LG.KINDS else {"line3": {"cells": [None] * 9}, "guess": {"secret": (__import__('secrets').randbelow(100) + 1), "tries": [], "hint": None}, "chain": {"words": []}, "finish": {"line": []}, "four": {"cells": [None] * 42}, "relay": {"log": []}}[engine(b.game)]
    g = M.GameSession(conv_id=c.id, game=b.game, players=[u.id], state=st, turn=u.id, created_by=u.id, expires_at=LG.until(b.game, now) or now + TTL_MS)
    db.add(g); db.commit(); _tell(db, g); return game_json(g, u)


@router.post("/games/{gid}/join")
def join(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db), req: Request = None):
    from .ratelimit import enforce_write, client_ip; enforce_write("game_match", u.id, client_ip(req) if req else "", db, u)   # sweep: starts/joins are limited per person (no game spam across many chats)
    _on(db, u); g = _get(db, gid, u, lock=True); _game_on(db, u, g.game)
    if g.status != "open": raise HTTPException(409, "This game is over")
    if u.id in g.players: raise HTTPException(409, "You're already playing")
    if len(g.players) >= seats(g.game): raise HTTPException(409, "No seat left")
    from .v2common import blocked_between
    from .leaving import gone_for
    if any(blocked_between(db, u.id, p) or gone_for(u, db.get(M.User, p)) for p in g.players): raise HTTPException(403, "You can't join this game")   # never across a block, nor with somebody gone
    if judged(g.game):                                  # R77: the rules seat players at the start; nobody joins a game already under way
        if (g.state or {}).get("_moved"): raise HTTPException(409, "This game has started")
        st = new_state(g.game, [*g.players, u.id])
        if st.get("_wait") and len(g.players) + 1 >= seats(g.game): raise HTTPException(409, st["_wait"])   # these seats can never suit the rules
        g.state = st
    g.players = [*g.players, u.id]; g.version += 1; db.commit(); _tell(db, g); return game_json(g, u)


class MoveIn(BaseModel):
    version: int = Field(ge=0); move: int | str | dict = Field(union_mode="left_to_right")


def _line3(g: M.GameSession, uid: str, move) -> None:
    if len(g.players) < min_players(g.game): raise HTTPException(409, "Waiting for a second player")
    if not isinstance(move, int) or not 0 <= move <= 8: raise HTTPException(400, "Pick a square 0–8")
    cells = list(g.state["cells"])
    if cells[move] is not None: raise HTTPException(409, "That square is taken")
    cells[move] = g.players.index(uid)
    won = any(cells[a] is not None and cells[a] == cells[b] == cells[c] for a, b, c in LINES)
    g.state = {**g.state, "cells": cells, **({"winner": uid} if won else {})}
    if won or all(x is not None for x in cells): g.status = "done"
    g.turn = g.players[1 - g.players.index(uid)]


def four_of(cells: list) -> list | None:
    """The four cells that won: 42 from the top left, seven in a row."""
    for y in range(6):
        for x in range(7):
            p = cells[y * 7 + x]
            if p is None: continue
            for a, b in ((1, 0), (0, 1), (1, 1), (1, -1)):
                if x + a * 3 > 6 or not 0 <= y + b * 3 <= 5: continue
                line = [(y + b * k) * 7 + x + a * k for k in range(4)]
                if all(cells[i] == p for i in line): return line
    return None


def _four(g: M.GameSession, uid: str, move) -> None:
    """Four in a row: a disc falls to the lowest free place of its column."""
    if len(g.players) < min_players(g.game): raise HTTPException(409, "Waiting for a second player")
    if not isinstance(move, int) or isinstance(move, bool) or not 0 <= move <= 6: raise HTTPException(400, "Pick a column")
    cells = list(g.state["cells"]); at = next((y * 7 + move for y in range(5, -1, -1) if cells[y * 7 + move] is None), None)
    if at is None: raise HTTPException(409, "That column is full")
    cells[at] = g.players.index(uid); line = four_of(cells)
    g.state = {**g.state, "cells": cells, **({"winner": uid, "line": line} if line else {})}
    if line or all(x is not None for x in cells): g.status = "done"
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


def _finish(g: M.GameSession, uid: str, move, db: Session | None = None) -> None:
    """R164 L1267 Finish My Line: each in turn adds a few words to one sentence (1–40 characters); it ends with . ! or ?, or after 30 parts.
    Words go through the chat's own message filters, as a message would."""
    t = " ".join(str(move).split())
    if not 1 <= len(t) <= LINE_PART: raise HTTPException(400, f"Add 1–{LINE_PART} characters")
    if db is not None:
        from .routes_trust import check_message
        check_message(db, db.get(M.User, uid), db.get(M.Conv, g.conv_id), t)
    line = [*g.state["line"], {"t": t, "by": uid}]
    g.state = {**g.state, "line": line}
    g.turn = g.players[(g.players.index(uid) + 1) % len(g.players)]
    if t[-1] in ".!?" or len(line) >= LINE_PARTS: g.status = "done"; g.state = {**g.state, "sentence": " ".join(x["t"] for x in line)}


LOG_KEEP, LOG_BYTES = 200, 64_000
_KEY = __import__("re").compile(r"^[a-z][a-zA-Z0-9]{0,15}$")
TEXT_KEYS = {"text", "word", "answer", "guess", "clue", "title"}


def clean_move(move) -> dict:
    """A relayed move is a small flat object: ≤ 8 keys named like `pit` or `cardA`; values are true/false, numbers (±1e6), short text
    (≤ 80) or a list of ≤ 64 small numbers. Anything else is refused, so nothing big or odd is stored and sent to the chat."""
    if not isinstance(move, dict) or not 0 < len(move) <= 8: raise HTTPException(400, "A move is a small object")
    out = {}
    for k, v in move.items():
        if not isinstance(k, str) or not _KEY.match(k): raise HTTPException(400, "A move's names are short words")
        if isinstance(v, bool) or v is None: out[k] = v
        elif isinstance(v, (int, float)) and abs(v) <= 1_000_000: out[k] = v
        elif isinstance(v, str) and len(v) <= 80: out[k] = " ".join(v.split())
        elif isinstance(v, list) and len(v) <= 64 and all(isinstance(x, int) and not isinstance(x, bool) and abs(x) <= 1_000_000 for x in v): out[k] = v
        else: raise HTTPException(400, "A move holds yes/no, numbers, short text or a short list of numbers")
    return out


def new_state(game: str, players: list[str]) -> dict:
    """The rules' starting state; while the seats don't suit the rules yet (e.g. 1 of 2–4), a waiting state that join() replaces."""
    try: return RULES[game].start(list(players), getattr(_GR, "RNG", None))
    except _GR.Illegal as e: return {"_wait": str(e)[:120]}


def _rules(g: M.GameSession, uid: str, move) -> None:
    """R77: a judged game — vibeloop6's rules check the move under the row lock; the server rolls any dice; a result is signed."""
    if len(g.players) < min_players(g.game): raise HTTPException(409, "Waiting for more players")
    if not isinstance(move, dict): raise HTTPException(400, "A move is a small object")
    st = dict(g.state or {})
    if st.get("_wait"): raise HTTPException(409, f"Waiting for more players: {st['_wait']}")
    if g.game in ("football", "cricket") and "players" not in st: raise HTTPException(409, "This game began on an older version. Please start a new one")
    try: new, nxt, result = RULES[g.game].check(st, uid, clean_move(move))
    except _GR.Illegal as e: raise HTTPException(400, str(e)[:200] or "That move isn't allowed")
    g.state = {**new, "_moved": True}
    if nxt in g.players: g.turn = nxt
    elif not result: _pass(g)
    if result:
        g.status = "done"
        g.state = {**new, "result": {**result, "sig": _GR.sign_result(g.id, g.version + 1, result)}}


def _pass(g: M.GameSession) -> None:
    """The turn goes past whoever left. They keep their seat in the rules' state: a seat decides the start square."""
    st = dict(g.state or {}); ps, t = st.get("players") or [], st.get("turn"); gone = st.get("gone") or []
    for _ in ps:
        if t not in gone: break
        t = ps[(ps.index(t) + 1) % len(ps)]
    if t in g.players: g.state = {**st, "turn": t}; g.turn = t


def left(g: M.GameSession, uid: str) -> None:
    """Somebody left an open game (they are out of g.players, the version is counted): it goes on without them, or ends. Leaving a judged game under way loses it."""
    if g.game in LG.KINDS: LG.left(g, uid); return
    st = dict(g.state or {}); stay = humans(g)
    if seats(g.game) == 2 or not g.players or len(g.players) == min_players(g.game) - 1:      # fewer than that: still gathering players, the others go on waiting
        g.status = "done"
        if judged(g.game) and st.get("_moved") and len(stay) == len(g.players) == 1:
            res = {"winner": stay[0], "draw": False, "scores": {stay[0]: 1, uid: 0}, "reason": "left"}
            g.state = {**st, "result": {**res, "sig": _GR.sign_result(g.id, g.version, res)}}
    elif judged(g.game) and not st.get("_moved"): g.state = new_state(g.game, g.players); g.turn = g.players[0]
    elif judged(g.game):
        st["gone"] = [*(st.get("gone") or []), uid]
        if st.get("turn") == uid: st.update({k: v for k, v in (("pending", None), ("sixes", 0)) if k in st})      # their roll isn't played by the next one
        g.state = st; _pass(g)
    elif g.turn == uid: g.turn = g.players[0]


def scrub(g: M.GameSession, uid: str) -> None:
    """Nothing of this person stays in this game: not their seat, not their moves, not their name. An open one goes on without them, or ends."""
    st = dict(g.state or {})
    if "log" in st: st["log"] = [{"by": "gone", "m": {}, "at": x.get("at")} if x.get("by") == uid else x for x in (st["log"] or [])]
    if "words" in st: st["words"] = [{**w, "by": "gone"} if w.get("by") == uid else w for w in (st["words"] or [])]
    if st.get("winner") == uid: st.pop("winner")
    if uid in ((st.get("claim") or {}).get("by"), (st.get("claim") or {}).get("winner")): st.pop("claim", None)
    was = uid in (g.players or []); g.players = [p for p in (g.players or []) if p != uid]; g.state = st; g.version += 1
    if g.game in LG.KINDS or (was and g.status == "open"): left(g, uid)
    elif g.turn == uid: g.turn = g.players[0] if g.players else None
    if f'"{uid}"' in (raw := _json.dumps(g.state)):      # a judged game names its players all over its state (seats, scores, result): the seat stays, the person doesn't
        seats_ = (g.state or {}).get("players") or [uid]; seat = seats_.index(uid) if uid in seats_ else 0
        g.state = _json.loads(raw.replace(f'"{uid}"', f'"gone{seat}"'))


def left_chat(db: Session, cid: str, uid: str) -> None:
    """Somebody left a group or was removed from it (routes_groups._drop): they leave its games too, in the same commit. The rows are locked as in a join, so a
    join at the same moment is either seen here or finds them gone from the group."""
    from .session_end import after_commit
    for g in db.scalars(select(M.GameSession).where(M.GameSession.conv_id == cid).order_by(M.GameSession.id).with_for_update().execution_options(populate_existing=True)).all():
        if uid not in (g.players or []) and f'"{uid}"' not in _json.dumps(g.state or {}): continue
        scrub(g, uid); after_commit(db, _tell_later, g.id)


def _tell_later(gid: str) -> None:
    from .db import SessionLocal
    with SessionLocal() as db:
        if g := db.get(M.GameSession, gid): _tell(db, g)


def outdated(g: M.GameSession) -> bool:
    """A carrom match from before the server played the shots: its state can't be played on."""
    return g.game == "carrom" and judged("carrom") and (g.state or {}).get("v", 2) < RULES["carrom"].V


def overdue(g: M.GameSession) -> str | None:
    """Who loses a competition match whose time ran out: whoever had to move; played live, the one who never came (the referee says). None: staff decide."""
    if outdated(g): return None
    if judged(g.game): return g.turn
    absent = getattr(globals().get("REFEREES", {}).get(g.game), "absent", None)
    return absent(g.state or {}) if absent else None


def _relay(g: M.GameSession, uid: str, move) -> None:
    """A registry game the server doesn't judge yet: moves are kept in order (turn and version checked); the players' phones play it.
    {"end": true, "winner"?: a player} ends it. Nothing is claimed about who won unless the move says so."""
    if len(g.players) < min_players(g.game): raise HTTPException(409, "Waiting for more players")
    move = clean_move(move)
    log = [*(g.state.get("log") or []), {"by": uid, "m": move, "at": M.now_ms()}][-LOG_KEEP:]
    while len(log) > 1 and len(_json.dumps(log)) > LOG_BYTES: log = log[1:]
    g.state = {**g.state, "log": log}
    if move.get("end") is True:
        g.status = "done"     # a relayed game's result is the claim of whoever ended it, never the server's word
        if move.get("winner") in g.players: g.state = {**g.state, "claim": {"by": uid, "winner": move["winner"]}}
    g.turn = g.players[(g.players.index(uid) + 1) % len(g.players)]


@router.post("/games/{gid}/move")
def move(gid: str, b: MoveIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    enforce_write("game_move", u.id, client_ip(req))
    _on(db, u); g = _get(db, gid, u, lock=True); _game_on(db, u, g.game)
    was = g.status
    if was != "open" and not LG.takes_back(g, b.move): raise HTTPException(409, "This game is over")
    if u.id not in g.players: raise HTTPException(403, "Join the game first")
    if refereed(g): raise HTTPException(409, "The server keeps the score of this match")
    if b.version != g.version and g.game not in LG.KINDS: raise HTTPException(409, "Someone moved first — here's the game now")
    if g.turn != u.id and (play(g.game) == "turn" or judged(g.game)): raise HTTPException(409, "It's not your turn")
    words = [] if judged(g.game) else [b.move] if isinstance(b.move, str) else [v for v in b.move.values() if isinstance(v, str)] if isinstance(b.move, dict) else []
    if words:
        from .routes_trust import check_message
        if chatless(g): raise HTTPException(400, "Matched games carry no words")   # strangers: no free text between them
        check_message(db, u, db.get(M.Conv, g.conv_id), " ".join(words)[:400])     # the chat's own content rules for any words in a move
    if engine(g.game) == "finish": _finish(g, u.id, b.move, db)
    else: {"line3": _line3, "four": _four, "guess": _guess, "chain": _chain, "relay": _relay, "rules": _rules, **{k: LG.move for k in LG.KINDS}}[engine(g.game)](g, u.id, b.move)
    g.version += 1; g.expires_at = g.expires_at if g.game in LG.SIDE else max(g.expires_at, M.now_ms() + (TTL_MS if g.conv_id.startswith("comp:") else 3600_000))      # a competition: silence loses, so the other one has a day
    if g.status == "done" and was == "open":
        from . import game_history; game_history.note(db, g)
    if g.status == "done" and g.conv_id.startswith("comp:"):
        from . import competitions; competitions.on_result(db, g)          # R78: the signed result moves the bracket on, same transaction
    db.commit(); _tell(db, g)
    if g.turn == CPU.rstrip(":") and g.status == "open":
        cpu_reply(g.id); db.refresh(g)                                  # the person's move is saved first; the answer comes outside the lock
    return game_json(g, u)


@router.post("/games/{gid}/again")
def again(gid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Play again with the same person: the first to ask opens the new game, the other one's ask seats them in it. Nobody is put in a game they didn't ask for."""
    from .ratelimit import enforce_write, client_ip
    enforce_write("game_match", u.id, client_ip(req))
    _on(db, u); old = _get(db, gid, u, lock=True); _game_on(db, u, old.game)
    if old.conv_id.startswith(("comp:", SOLO)) or engine(old.game) not in ("rules", "relay"): raise HTTPException(409, "This match isn't played again from here")
    if old.status == "open": raise HTTPException(409, "Finish this game first")
    if u.id not in (old.players or []): raise HTTPException(403, "You didn't play in this game")
    if old.conv_id.startswith(MATCH):
        from .realtime import feature
        if not feature(db, u, "gameMatch"): raise HTTPException(403, "Finding a player isn't available right now")
    from .v2common import blocked_between
    from .leaving import gone_for
    others = [p for p in old.players if p != u.id]
    if not others: raise HTTPException(409, "The other player has left")
    if any(blocked_between(db, u.id, p) or gone_for(u, db.get(M.User, p)) for p in others): raise HTTPException(403, "You can't play this person again")   # before they are told that you asked
    new = db.get(M.GameSession, (old.state or {}).get("_again") or "", with_for_update=True)
    if new and new.status == "open" and new.expires_at > M.now_ms():
        if u.id in new.players: db.commit(); return game_json(new, u)
        if any(blocked_between(db, u.id, p) or gone_for(u, db.get(M.User, p)) for p in new.players): raise HTTPException(403, "You can't join this game")
        if len(new.players) >= seats(new.game) or (new.state or {}).get("_moved"): raise HTTPException(409, "This game has started")
        new.players = [*new.players, u.id]; new.version += 1
        if judged(new.game): new.state = new_state(new.game, new.players)
    else:
        if not old.conv_id.startswith(MATCH):
            n = db.scalar(select(func.count()).select_from(M.GameSession).where(M.GameSession.conv_id == old.conv_id, M.GameSession.game.not_in(LG.SIDE), M.GameSession.status == "open", M.GameSession.expires_at > M.now_ms())) or 0
            if n >= 3: raise HTTPException(409, "Finish a game first (3 open at most)")
        new = M.GameSession(conv_id=f"{MATCH}{M.nid('mq')}"[:40] if old.conv_id.startswith(MATCH) else old.conv_id, game=old.game, players=[u.id], turn=u.id, created_by=u.id,
                            state=new_state(old.game, [u.id]) if judged(old.game) else {"log": []}, expires_at=M.now_ms() + (2 * 3600_000 if old.conv_id.startswith(MATCH) else TTL_MS))
        db.add(new); db.flush(); old.state = {**(old.state or {}), "_again": new.id}
    if new.conv_id.startswith(MATCH):
        from .game_play import FOUND                                        # "Go on with your game" finds this one too
        db.merge(M.KV(ns=FOUND, key=f"{u.id}:{new.game}", value={"gid": new.id, "at": M.now_ms()}))
    db.commit(); _tell(db, new); _tell(db, old); return game_json(new, u)


@router.post("/games/{gid}/leave")
def leave(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    g = _get(db, gid, u, lock=True)
    if u.id not in g.players: raise HTTPException(409, "You're not playing")
    loser = u.id if g.status == "open" else overdue(g)      # its time ran out: not whoever tidies up
    g.players = [p for p in g.players if p != u.id]; g.version += 1
    if g.status == "open" or g.game in LG.KINDS: left(g, u.id)
    if g.conv_id.startswith("comp:"):
        from . import competitions; loser and competitions.forfeit(db, g, loser)      # R78: leaving a competition game hands the match to the other side
    db.commit(); _tell(db, g); return game_json(g, u)


@router.get("/games/registry")   # before /games/{gid}, which would otherwise take "registry" as a game id
def registry(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The 30 games as this person may see them: each with its rules version and whether it is open to them (admin switch AND theirs)."""
    off = set(((u.settings or {}).get("gamesOff") or []))
    return [{**_shape(g), "rulesVersion": rules_version(g["id"]), "open": game_open(db, u, g["id"]), "mine": g["id"] not in off, "judged": engine(g["id"]) != "relay", "retired": g["id"] in RETIRED, "hidden": g["id"] in RETIRED or g["id"] in ALIAS, "aliasOf": ALIAS.get(g["id"])} for g in REGISTRY]


@router.get("/games/{gid}")
def one(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); g = _get(db, gid, u); _game_on(db, u, g.game)       # OFF (admin or the person's own): not readable either
    if g.status == "open" and g.conv_id.startswith("comp:") and outdated(g):      # a competition match that began before the server played the shots starts again
        db.refresh(g, with_for_update=True)
        if g.status == "open" and outdated(g): g.state = new_state(g.game, g.players); g.turn = g.players[0]; g.version += 1; g.expires_at = max(g.expires_at, M.now_ms() + TTL_MS)
        db.commit(); _tell(db, g)
    return game_json(g, u)


@router.get("/conv/{cid}/games")
def in_chat(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = _conv(db, cid, u)
    now = M.now_ms()
    return [{**game_json(g, u), **({"status": "expired"} if g.status == "open" and g.expires_at <= now else {})}      # over at midnight, not only when the sweep comes by
            for g in db.scalars(select(M.GameSession).where(M.GameSession.conv_id == c.id).order_by(M.GameSession.at.desc()).limit(20)) if game_open(db, u, g.game)]


def sweep(db: Session) -> int:
    now = M.now_ms()
    from . import competitions
    for gid in db.scalars(select(M.GameSession.id).where(M.GameSession.conv_id.startswith("comp:"), M.GameSession.status == "open", M.GameSession.expires_at <= now).order_by(M.GameSession.expires_at).limit(500)).all():
        try:      # one at a time: no lock is held from match to match, and one that fails stops no other
            g = db.get(M.GameSession, gid, with_for_update={"skip_locked": True}, populate_existing=True)
            if g and g.status == "open" and g.expires_at <= now:
                g.status = "expired"
                if who := overdue(g): competitions.forfeit(db, g, who)
            db.commit()
        except Exception: db.rollback(); logging.getLogger("vibeloop").exception("competition match %s could not be closed", gid)
    n = db.execute(update(M.GameSession).where(M.GameSession.status == "open", M.GameSession.expires_at <= now, ~M.GameSession.conv_id.startswith("comp:")).values(status="expired")).rowcount or 0
    from sqlalchemy import delete
    db.execute(delete(M.GameSession).where(M.GameSession.expires_at <= now - 7 * 86_400_000))   # a game is kept a week after its end, then goes (erasure scans that week)
    db.commit(); return n



class MineIn(BaseModel): on: bool


@router.put("/me/games/{game}")
def my_game(game: str, b: MineIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The person's own ON/OFF for one game (R51). Turning it off always works; on counts only where the admin has it on."""
    game = SAME_SWITCH.get(game, game); game = ALIAS.get(game, game)
    if game not in REG: raise HTTPException(404, "No such game")
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = dict(u.settings or {}); off = [x for x in (s.get("gamesOff") or []) if x in REG and x != game]
    if not b.on: off.append(game)
    s["gamesOff"] = off; u.settings = s; db.commit()
    return {"game": game, "mine": b.on, "open": game_open(db, u, game)}
# Admin-switch audit (vibeloop7, 5 Dec): each game's own switch gets a registry row (owner, module) so the Switch Desk shows it. Defaults unchanged (OFF);
# no dependsOn on purpose: a parent that is OFF would switch these OFF in resolve, which would change what people get today.
__import__("app.feature_registry", fromlist=["META"]).META.update({f"game_{_g['id']}": ("hush", "vibeloop6", "normal", []) for _g in REGISTRY})
