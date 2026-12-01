"""R71 area 6 (vibeloop2): "people you may know" for /onboarding/suggestions — friend-graph scoring, no text. OFF by default
(features.ai_suggest); OFF = the suggestions exactly as before (interests, then popular creators).
While ON:
- Candidates also include people followed by the people you follow (friend of a friend), counted as mutuals. The reason says only
  "Followed by people you follow" — never who.
- Never suggested: yourself, people you follow, blocked either way, suspended, leaving, hidden profiles (same checks as before), and
  across the teen/adult line (a minor is suggested only minors; an adult only adults).
- Order: score = w_mutual·log1p(mutuals) + w_interest·interest + w_popular·popular. The rule weights are fixed; the model learns them
  from what was suggested (KV suggestlog "{uid}:{target}", 14 days, erased with the person) and whether a follow followed.
- Hush: not involved (Glow follows only)."""
from __future__ import annotations
import json, math, random
from sqlalchemy import BigInteger, cast, delete, func, select
from sqlalchemy.orm import Session
from . import models as M, ai

NAME, NS, DAY = "suggest", "suggestlog", 86_400_000
RULE_W = {"mutual": 1.0, "interest": 0.6, "popular": 0.3}


def rule(x: dict) -> dict: return dict(RULE_W)


def fof(db: Session, u: M.User, following: set[str], limit: int = 200) -> dict[str, int]:
    """People followed by people you follow, with how many of them follow each (bounded query)."""
    if not following: return {}
    rows = db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.user_id.in_(list(following)[:500]))
                      .group_by(M.Edge.target).order_by(func.count().desc()).limit(limit)).all()
    return {t: int(n) for t, n in rows if t != u.id and t not in following}


def feats(mut: int, interest: bool, popular: float) -> dict:
    return {"mutual": round(math.log1p(mut), 4), "interest": 1.0 if interest else 0.0, "popular": round(min(1.0, popular), 4)}


def weights(db: Session, u: M.User) -> dict:
    try: return {**RULE_W, **(ai.answer(db, NAME, "glow", {}, u) or {})}
    except Exception: return dict(RULE_W)


def log(db: Session, u: M.User, shown: list[tuple[str, dict]]):
    now = M.now_ms()
    for t, f in shown: db.merge(M.KV(ns=NS, key=f"{u.id}:{t}"[:120], value={"f": f, "at": now}))


def sweep(db: Session) -> int:
    n = db.execute(delete(M.KV).where(M.KV.ns == NS, cast(M.KV.value["at"].as_string(), BigInteger) < M.now_ms() - 14 * DAY)).rowcount or 0
    db.commit(); return n


def build(db: Session) -> tuple[list, list]:
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, cast(M.KV.value["at"].as_string(), BigInteger) < M.now_ms() - 2 * DAY).limit(50000)).all()
    pairs = [(r.key.split(":", 1), r.value) for r in rows if ":" in r.key]
    us = list({a for (a, _), _ in pairs}) or [""]
    fol = set(db.execute(select(M.Edge.user_id, M.Edge.target).where(M.Edge.kind == "follow", M.Edge.user_id.in_(us))).all())
    out = [{"source": "glow_follow_graph", "module": "glow", "f": v["f"], "y": int((a, t) in fol), "h": int(__import__("hashlib").sha256(t.encode()).hexdigest(), 16) % 5} for (a, t), v in pairs]
    ai.no_hush(out)
    return [r for r in out if r["h"]], [r for r in out if not r["h"]]


def train(rows: list) -> bytes:
    pos = sum(r["y"] for r in rows)
    if pos < 30 or len(rows) - pos < 30: raise ValueError("not enough suggestions with and without a follow yet (30 of each)")
    w = {k: 0.0 for k in RULE_W}; b = 0.0; rnd = random.Random(5)
    for _ in range(300):
        rnd.shuffle(rows)
        for r in rows[:2000]:
            z = b + sum(w[k] * r["f"][k] for k in w); p = 1 / (1 + math.exp(-max(-30, min(30, z)))); g = p - r["y"]
            b -= 0.1 * g
            for k in w: w[k] -= 0.1 * (g * r["f"][k] + 0.001 * w[k])
    return json.dumps({"v": 1, "w": {k: round(max(0.0, min(5.0, v)), 3) for k, v in w.items()}}, separators=(",", ":")).encode()


def predict(blob: bytes, x: dict) -> dict: return json.loads(blob)["w"]


def score(blob: bytes, held: list) -> float:
    import bisect
    w = predict(blob, {}); s = lambda r: sum(w[k] * r["f"][k] for k in w)   # noqa: E731
    pos = [s(r) for r in held if r["y"]]; neg = sorted(s(r) for r in held if not r["y"])
    if not pos or not neg: return 0.0
    return round(sum(bisect.bisect_left(neg, p) + 0.5 * (bisect.bisect_right(neg, p) - bisect.bisect_left(neg, p)) for p in pos) / (len(pos) * len(neg)), 3)


ai.register(ai.Spec(NAME, ("glow",), 0.55, rule, build, train, predict, score))


def on(db: Session, u: M.User) -> bool:
    try: return ai.on(db, u, NAME, "glow")
    except Exception: return False
