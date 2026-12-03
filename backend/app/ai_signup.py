"""R71 Sign-up model (vibeloop2): a spam/bot score for a NEW account's handle and name. It never decides: above the bar the account
goes to the moderation team's review list; nothing is blocked, hidden or sent to the person.
- Inputs: the handle and display name only (no email, phone, IP, device or messages).
- Training (ai.train_candidate): accounts staff suspended (positive) vs accounts in good standing for 30+ days (negative). Rows carry
  source="decision", so ai.no_hush lets them through; no Hush content exists in them.
- Model: hashed character 3-grams, naive Bayes, stored as JSON (a few KB), < 1 ms per answer. OFF / missing / broken → the rules.
- Switch: features.ai_signup (OFF). Staff: GET /admin/signup/reviews, POST /admin/signup/reviews/{uid} {outcome, note} (moderation)."""
from __future__ import annotations
import json, math, re, zlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, ai
from .perms import perm
from .security import audit

router = APIRouter()
MOD = perm("moderation")
NAME, NS, BAR, BUCKETS, DAY = "signup", "signupReview", 0.8, 4096, 86_400_000
SPAMMY = ("free", "followers", "crypto", "earn", "loan", "promo", "offer", "deal", "bitcoin", "casino", "bet", "xxx", "giveaway", "cash")


SPAM_RE = re.compile(r"(?<![a-z])(" + "|".join(SPAMMY) + r")(?![a-z])")   # whole words: "bet" isn't Elizabeth, "earn" isn't learning


def text(x: dict) -> str: return f"{x.get('handle') or ''} {x.get('name') or ''}".lower()[:200]


def grams(s: str) -> list[int]:
    s = f"^{s}$"; return [zlib.crc32(s[i:i + 3].encode()) % BUCKETS for i in range(max(0, len(s) - 2))]


def rule(x: dict) -> dict:
    """Plain signs, each one named so staff see why."""
    h = str(x.get("handle") or "").lower(); s = text(x); why = []; sc = 0.0
    for hit, w, words in ((re.search(r"\d{5,}", h), 0.3, "a long number in the handle"),
                          (re.search(r"[bcdfghjklmnpqrstvwxz]{8,}", h), 0.3, "a run of letters that isn't a word"),
                          (SPAM_RE.search(s), 0.4, "a promotion word"),
                          (re.search(r"(https?:|www\.|\.com|t\.me|wa\.me)", s), 0.4, "a link in the name")):
        if hit: why.append(words); sc += w
    return {"score": round(min(1.0, sc), 2), "why": why, "by": "rules"}


def build(db: Session) -> tuple[list, list]:
    cut = M.now_ms() - 30 * DAY
    bad = db.execute(select(M.User.id, M.User.handle, M.User.name).where(M.User.suspended == True).limit(5000)).all()   # noqa: E712
    good = db.execute(select(M.User.id, M.User.handle, M.User.name).where(M.User.suspended == False, M.User.created_at < cut).limit(20000)).all()   # noqa: E712
    ok = ai.agreeing(db, [i for i, _, _ in (*bad, *good)])
    rows = [{"source": "decision", "x": {"handle": h, "name": n}, "y": y} for y, rs in ((1, bad), (0, good)) for i, h, n in rs if i in ok]
    ai.no_hush(rows)
    rows.sort(key=lambda r: zlib.crc32(text(r["x"]).encode()))   # a fixed split: the same account is always on the same side
    held = [r for i, r in enumerate(rows) if i % 5 == 0]; train_rows = [r for i, r in enumerate(rows) if i % 5]
    return train_rows, held


def train(rows: list) -> bytes:
    n = [sum(1 for r in rows if r["y"] == k) for k in (0, 1)]
    if min(n) < 20: raise ValueError("not enough decided accounts to learn from yet (20 of each kind)")
    c = [[1] * BUCKETS, [1] * BUCKETS]
    for r in rows:
        for g in grams(text(r["x"])): c[r["y"]][g] += 1
    tot = [sum(c[0]), sum(c[1])]
    w = [round(math.log(c[1][i] / tot[1]) - math.log(c[0][i] / tot[0]), 4) for i in range(BUCKETS)]
    return json.dumps({"v": 1, "prior": round(math.log(n[1] / n[0]), 4), "w": w}, separators=(",", ":")).encode()


_PARSED: dict = {}


def _model(blob: bytes) -> dict:
    """Parsed once per blob (a blob is immutable; keyed by its hash), not on every answer."""
    k = (id(blob), len(blob))                              # the same bytes object comes back from ai._cache: no hashing per answer
    hit = _PARSED.get(k)
    if hit is None or hit[0] is not blob:                  # the blob itself is kept, so a reused id can't serve a stale model
        if len(_PARSED) > 16: _PARSED.clear()
        hit = _PARSED[k] = (blob, json.loads(blob))
    return hit[1]


def prob(blob: bytes, s: str) -> float:
    """The shared tiny classifier: probability of the positive class for a piece of text (also used by ai_spam, ai_abuse)."""
    m = _model(blob); z = m["prior"] + sum(m["w"][g] for g in grams(s))
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


def predict(blob: bytes, x: dict) -> dict:
    p = prob(blob, text(x))
    r = rule(x); return {"score": round(max(p, r["score"]), 2), "why": r["why"] or (["looks like accounts staff suspended"] if p >= BAR else []), "by": "model"}


def score(blob: bytes, held: list) -> float:
    """Balanced accuracy at the bar: a model that calls everyone fine can't pass the gate."""
    if not held: return 0.0
    hit = [[0, 0], [0, 0]]
    for r in held: hit[r["y"]][int(predict(blob, r["x"])["score"] >= BAR) == r["y"]] += 1
    return round(sum(hit[k][1] / max(1, sum(hit[k])) for k in (0, 1)) / 2, 3)


ai.register(ai.Spec(NAME, ("glow",), 0.7, rule, build, train, predict, score))


def assess(db: Session, u: M.User):
    """After a sign-up (same transaction). Only while features.ai_signup is ON; never blocks; never raises."""
    try:
        with db.begin_nested():    # a savepoint: a database error in here is rolled back alone, the sign-up's transaction stays usable
            if not ai.on(db, u, NAME, "glow"): return
            a = ai.answer(db, NAME, "glow", {"handle": u.handle, "name": u.name}, u)
            if a["score"] >= BAR:
                db.merge(M.KV(ns=NS, key=u.id, value={"state": "open", "score": a["score"], "why": a["why"], "by": a["by"], "at": M.now_ms()}))
                db.flush()
    except Exception as e: ai.log.warning("signup assess skipped: %s", type(e).__name__)


@router.get("/admin/signup/reviews")
def reviews(state: Literal["open", "closed"] = "open", a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == state).limit(200)).all()
    us = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([r.key for r in rows])))}
    return [{"userId": r.key, "handle": us[r.key].handle, "name": us[r.key].name, **{k: r.value.get(k) for k in ("score", "why", "by", "at", "outcome", "note")}}
            for r in sorted(rows, key=lambda r: -float(r.value.get("score", 0))) if r.key in us]


class CloseIn(BaseModel): outcome: Literal["fine", "watch", "suspended"]; note: str = Field(default="", max_length=300)


@router.post("/admin/signup/reviews/{uid}")
def close(uid: str, b: CloseIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    """Staff record what they decided. Suspending is done with the existing account tools, never from here."""
    r = db.get(M.KV, (NS, uid[:40]))
    if not r: raise HTTPException(404, "Not found")
    r.value = {**r.value, "state": "closed", "outcome": b.outcome, "note": b.note, "closedBy": a.handle, "closedAt": M.now_ms()}
    audit(db, a.handle, "signup.review", f"{uid} {b.outcome}"); db.commit(); return {"ok": True}
