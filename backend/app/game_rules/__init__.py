"""R77 server game rules and anti-cheat (vibeloop6). Pure functions, no DB writes, JSON-safe state.

Contract (agreed with vibeloop2, who calls it from chat_games):
  module.start(players: list[str], rng) -> state
  module.check(state, by, move) -> (new_state, next_turn | None, result | None); raises Illegal("plain words")
  module.public(state, me) -> dict   (optional: hides what a player must not see)
Dice are rolled ONLY here, with the server RNG passed in (a `secrets`-based random.Random-like object); a client never sends
dice values or scores. Every state carries "v" (rules version) so a game started under one version keeps its rules.
"""
import hashlib
import hmac
import json
import secrets



class Illegal(ValueError):
    """An illegal move, explained in plain words for the player."""


class ServerRNG:
    """Dice from the operating system's cryptographic source. Tests pass their own seeded random.Random instead."""
    def randint(self, a: int, b: int) -> int:
        return a + secrets.randbelow(b - a + 1)


RNG = ServerRNG()


KEEP = 200   # recent rolls/log entries kept in the state; older ones live in the caller's audit chain


def roll(state: dict, sides: int = 6, rng=None) -> int:
    """Roll one die on the server. The last KEEP rolls stay in state["rolls"]; state["rolls_n"] counts them all."""
    r = (rng or RNG).randint(1, sides)
    state["rolls"] = (state.get("rolls") or [])[-(KEEP - 1):] + [r]
    state["rolls_n"] = int(state.get("rolls_n") or 0) + 1
    return r


def log(state: dict, entry: dict):
    """Append to the move log, keeping only the last KEEP entries; state["log_n"] counts them all."""
    state["log"] = (state.get("log") or [])[-(KEEP - 1):] + [entry]
    state["log_n"] = int(state.get("log_n") or 0) + 1


def _canon(gid: str, version: int, result: dict) -> bytes:
    body = {"gid": gid, "v": int(version), "winner": result.get("winner"), "draw": bool(result.get("draw")),
            "scores": result.get("scores") or {}}
    return ("vl-game-result:v1:" + json.dumps(body, sort_keys=True, separators=(",", ":"))).encode()


def sign_result(gid: str, version: int, result: dict) -> str:
    """HMAC over the canonical result, domain-separated from login tokens that use the same secret."""
    from ..hmac_keys import mac
    return mac("game.result", _canon(gid, version, result))


def verify_result(gid: str, version: int, result: dict, sig: str) -> bool:
    from ..hmac_keys import legacy_ok, legacy_secret
    s = str(sig or "")
    return hmac.compare_digest(sign_result(gid, version, result), s) or (
        legacy_ok() and hmac.compare_digest(hmac.new(legacy_secret(), _canon(gid, version, result), hashlib.sha256).hexdigest(), s))


def state_hash(state: dict) -> str:
    """For audit rows: a stable hash of the state after a move (prev_hash chaining is the caller's)."""
    return hashlib.sha256(json.dumps(state, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def need_turn(state: dict, by: str):
    if state.get("result"):
        raise Illegal("This game is over")
    if by not in state["players"]:
        raise Illegal("You're not playing in this game")
    if state["turn"] != by:
        raise Illegal("It's not your turn")


from . import chess, ludo, mokshapatam, carrom, football, cricket  # noqa: E402

RULES = {"chess": chess, "ludo": ludo, "mokshapatam": mokshapatam, "snakeladder": mokshapatam, "carrom": carrom, "football": football, "cricket": cricket}
