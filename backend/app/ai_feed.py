"""R71 area 5 (vibeloop2): learned weights for the ONE Glow ranking engine (ranking.score) — OFF by default (features.ai_feed).
- The model is 8 numbers: how much each existing signal (recency, relationship, interaction, engagement, completion, category,
  search, skip) predicts that a person engages (reacts, comments or saves) with a post they were shown. It replaces only those
  weights, each kept within the admin's 0–5 bounds; "location" is never learned (stays the admin's, R53). The Feed Dial, cold start,
  safety holds, diversity caps, seen penalty and the organic ≠ paid rule (spark_boost) are untouched.
- Data: while ON, ~1 in 20 served For You items is logged as (person, post, signal values, time) in KV feedlog "{uid}:{pid}" for
  7 days (erased with the person; swept). Labels are read later from the existing reactions / comments / saves. No text, no Hush.
- Logistic regression trained here (a few hundred steps of gradient descent on CPU); held-out = by post id hash."""
from __future__ import annotations
import hashlib, json, math, random
from sqlalchemy import BigInteger, cast, delete, select
from sqlalchemy.orm import Session
from . import models as M, ai

NAME, NS, DAY, SAMPLE = "feed", "feedlog", 86_400_000, 20
SIG = ("recency", "relationship", "interaction", "engagement", "completion", "category", "search", "skip")


def rule(x: dict) -> dict: return {}       # no learned weights: the admin's stand


def log(db: Session, u: M.User, page: list, feats: dict):
    """From the For You route: a small sample of what was shown (only while ON). Never raises."""
    try:
        if not ai.on(db, u, NAME, "glow"): return
        now = M.now_ms()
        for p in page:
            if int(hashlib.sha256(f"{u.id}|{p.id}|{now // DAY}".encode()).hexdigest(), 16) % SAMPLE: continue
            f = feats.get(p.id)
            if f: db.merge(M.KV(ns=NS, key=f"{u.id}:{p.id}"[:120], value={"f": {k: round(float(f.get(k, 0)), 4) for k in SIG}, "at": now}))
        db.commit()
    except Exception as e:
        db.rollback(); ai.log.warning("feed log skipped: %s", type(e).__name__)


def sweep(db: Session) -> int:
    n = db.execute(delete(M.KV).where(M.KV.ns == NS, cast(M.KV.value["at"].as_string(), BigInteger) < M.now_ms() - 7 * DAY)).rowcount or 0
    db.commit(); return n


def build(db: Session) -> tuple[list, list]:
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, cast(M.KV.value["at"].as_string(), BigInteger) < M.now_ms() - DAY).limit(50000)).all()
    pairs = [(r.key.split(":", 1), r.value) for r in rows if ":" in r.key]
    pids = list({p for (_, p), _ in pairs}) or [""]
    react = set(db.execute(select(M.PostReaction.user_id, M.PostReaction.post_id).where(M.PostReaction.post_id.in_(pids))).all())
    comm = set(db.execute(select(M.Comment.by, M.Comment.post_id).where(M.Comment.post_id.in_(pids))).all())
    save = set(db.execute(select(M.Edge.user_id, M.Edge.target).where(M.Edge.kind == "save", M.Edge.target.in_(pids))).all())
    out = [{"source": "glow_feed_signals", "module": "glow", "f": v["f"], "y": int((u, p) in react or (u, p) in comm or (u, p) in save),
            "h": int(hashlib.sha256(p.encode()).hexdigest(), 16) % 5} for (u, p), v in pairs]
    ai.no_hush(out)
    return [r for r in out if r["h"]], [r for r in out if not r["h"]]


def train(rows: list) -> bytes:
    pos = sum(r["y"] for r in rows)
    if pos < 50 or len(rows) - pos < 50: raise ValueError("not enough shown posts with and without engagement yet (50 of each)")
    w = {k: 0.0 for k in SIG}; b = 0.0; rnd = random.Random(7); lr = 0.1
    for _ in range(300):
        rnd.shuffle(rows)
        for r in rows[:2000]:
            z = b + sum(w[k] * r["f"][k] for k in SIG); p = 1 / (1 + math.exp(-max(-30, min(30, z)))); g = p - r["y"]
            b -= lr * g
            for k in SIG: w[k] -= lr * (g * r["f"][k] + 0.001 * w[k])
    sign = {k: (-1 if k == "skip" else 1) for k in SIG}                     # ranking.score subtracts skip: store it as a positive weight
    weights = {k: round(max(0.0, min(5.0, sign[k] * w[k])), 3) for k in SIG}
    return json.dumps({"v": 1, "weights": weights, "bias": round(b, 4)}, separators=(",", ":")).encode()


def predict(blob: bytes, x: dict) -> dict: return json.loads(blob)["weights"]


def score(blob: bytes, held: list) -> float:
    """AUC on held-out posts: how often an engaged item outscores a not-engaged one."""
    w = predict(blob, {}); s = lambda r: sum(w[k] * r["f"][k] for k in SIG if k != "skip") - w["skip"] * r["f"]["skip"]   # noqa: E731
    pos = [s(r) for r in held if r["y"]]; neg = [s(r) for r in held if not r["y"]]
    if not pos or not neg: return 0.0
    neg.sort(); import bisect
    return round(sum(bisect.bisect_left(neg, p) + 0.5 * (bisect.bisect_right(neg, p) - bisect.bisect_left(neg, p)) for p in pos) / (len(pos) * len(neg)), 3)


ai.register(ai.Spec(NAME, ("glow",), 0.55, rule, build, train, predict, score))


def weights(db: Session, u: M.User, cfg: dict) -> dict:
    """The config with learned weights for this ranking (OFF / no model / error → the config as it was)."""
    try:
        if not ai.on(db, u, NAME, "glow"): return cfg
        w = ai.answer(db, NAME, "glow", {}, u) or {}
        if not w: return cfg
        return {**cfg, "weights": {**cfg["weights"], **{k: max(0.0, min(5.0, float(v))) for k, v in w.items() if k in SIG}}}
    except Exception as e:
        ai.log.warning("feed weights skipped: %s", type(e).__name__); return cfg
