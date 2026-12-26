"""Four of the seven light games of 26 Dec 2026 (live engines 108, 111, 112, 114), played by the people of one chat. They are games of chat_games.py like Three in a Row: the same
sessions, the same members-only rule, the same live line (POST /games/{id}/tick) and the same week until they are gone. Each has its own switch (live27/crowd.py), OFF, on top of chatGames.
There is no stake, no prize and no coin in any of them.
  ghostRun    a member shows a run to this chat ({s, x, t}: where they stood at each gate, and when), others race it. {drop: true} or leaving takes it back. Only players see the runs
  secretDoor  2 to 4 people, four rings; each ring belongs to one player and only they turn it. {say} the words behind the door (its starter), {ring, at}. Somebody leaves: their rings go to the others
  lightHockey two people, played live between their phones; the phone that lost says so with {end: true}
  laserLine   the light puzzle of the day, sent to a chat; {turns}: this person says they solved it"""
import secrets
from fastapi import HTTPException
from . import models as M

KINDS = {"ghostRun": (12, 1), "secretDoor": (4, 2), "lightHockey": (2, 2), "laserLine": (12, 1)}      # the most and the fewest players
NAMES = {"ghostRun": "Ghost run", "secretDoor": "Secret door", "lightHockey": "Light hockey", "laserLine": "Laser line"}
GATES, RINGS, OPEN_AT, WORDS = 24, 4, 3, 26      # gates of a run; rings; degrees from the top that count as set; letters behind the door
DAY0 = 20_813      # 26 Dec 2026 is puzzle 1; the day changes at midnight in India, as on the phone (lib/live27/play.ts)
def puzzle(now_ms: int) -> int: return (now_ms + 19_800_000) // 86_400_000 - DAY0 + 1


def start(game: str) -> dict:
    if game == "ghostRun": return {"runs": []}
    if game == "secretDoor": return {"at": [(60 + secrets.randbelow(111)) * secrets.choice((1, -1)) for _ in range(RINGS)], "said": False}
    if game == "laserLine": return {"day": puzzle(M.now_ms()), "done": []}
    return {"log": []}


def public(g: M.GameSession, st: dict, uid: str) -> dict:
    """The runs are for those who play, and never cross a block (join() refuses one; this covers a block that came later)."""
    if g.game == "ghostRun":
        from sqlalchemy.orm import object_session
        from .v2common import blocked_between
        mine, runs = uid in (g.players or []), st.get("runs") or []; st["count"] = len(runs)
        st["runs"] = [r for r in runs if r["by"] == uid or not blocked_between(object_session(g), uid, r["by"])] if mine else []
    return st


def owner(g: M.GameSession, ring: int) -> str | None: return g.players[ring % len(g.players)] if g.players else None
def whole(v, lo: int, hi: int) -> bool: return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def _run(m: dict) -> dict:
    x, t = m.get("x"), m.get("t")
    if not whole(m.get("s"), 60, 160) or not isinstance(x, list) or not isinstance(t, list) or len(x) != GATES or len(t) != GATES: raise HTTPException(400, "That isn't a whole run")
    if any(not -70 <= q <= 70 for q in x) or t[0] < 20 or any(b - a < 40 for a, b in zip(t, t[1:])) or t[-1] > 60_000: raise HTTPException(400, "Nobody can run like that")      # hundredths of a second
    return {"s": m["s"], "x": x, "t": t}


def move(g: M.GameSession, uid: str, m) -> None:
    from .chat_games import clean_move
    m = clean_move(m); st = dict(g.state or {})
    if g.game == "ghostRun":
        rest = [r for r in st["runs"] if r["by"] != uid]
        st["runs"] = rest if m.get("drop") is True else [*rest, {"by": uid, "at": M.now_ms(), **_run(m)}]
    elif g.game == "laserLine":
        if not whole(m.get("turns"), 1, 999): raise HTTPException(400, "Say how many turns it took")
        if any(d["by"] == uid for d in st["done"]): raise HTTPException(409, "You solved this one already")
        st["done"] = [*st["done"], {"by": uid, "turns": m["turns"]}]
    elif g.game == "lightHockey":
        if len(g.players) < 2: raise HTTPException(409, "Waiting for a second player")
        if m.get("end") is not True: raise HTTPException(400, "This game is played live")
        st["log"] = [{"by": uid, "m": {"end": True}, "at": M.now_ms()}]; st["winner"] = next(p for p in g.players if p != uid); g.status = "done"      # only the loser can end it, so nobody can claim a win
    elif "say" in m:
        if uid != g.created_by: raise HTTPException(403, "Only the one who made the door writes what is behind it")
        t = m["say"] if isinstance(m["say"], str) else None
        if t is None or len(t) > WORDS: raise HTTPException(400, f"At most {WORDS} letters")
        st["secret"] = t; st["said"] = bool(t)
    else:
        if len(g.players) < 2 and not st.get("together"): raise HTTPException(409, "Waiting for a second player")
        if not whole(m.get("ring"), 0, RINGS - 1) or not whole(m.get("at"), -180, 180): raise HTTPException(400, "Turn one of the four rings")
        if owner(g, m["ring"]) != uid: raise HTTPException(403, "That ring belongs to somebody else")
        st["at"] = [m["at"] if i == m["ring"] else a for i, a in enumerate(st["at"])]; st["together"] = True
        if all(abs(a) <= OPEN_AT for a in st["at"]): st["open"] = True; st["found"] = st.get("secret") or ""; g.status = "done"
    g.state = st


def left(g: M.GameSession, uid: str) -> None:
    """Somebody left (they are out of g.players): what was theirs goes with them, the others play on."""
    st = dict(g.state or {})
    for k in ("runs", "done"):
        if k in st: st[k] = [r for r in st[k] if r["by"] != uid]
    g.state = st
    if not g.players or g.game == "lightHockey": g.status = "done"
    elif g.turn == uid: g.turn = g.players[0]
