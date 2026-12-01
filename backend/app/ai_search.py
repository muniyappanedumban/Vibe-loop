"""R71 area 7 (vibeloop2): click-trained order for Glow search (/search/v3), our own model, OFF by default (features.ai_search).
- It only re-orders results INSIDE one match level: an exact match always stays above a prefix, a prefix above a typo (search_v3's
  ladder is never broken), and nothing is added or removed: visibility rules stay search_v3's.
- Signal: POST /search/click {q, type, id, pos} from Glow search, recorded only while the switch is ON. Stored as counts per
  (normalised query, result) — no user id. One count per person per query+result per day, kept as a salted hash that expires.
  Position bias is corrected (a click at place 5 counts more than at place 1).
- Counts roll weekly: "c" = this week, "p" = before. The model learns from "p" and is tested on "c" (does this week's most-clicked
  result rank in the top 3 for its query?), so the gate never tests on what it learned from.
- Hush: no mode. No message or chat content; Glow public results only."""
from __future__ import annotations
import hashlib, json, math
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, ai
from .security import current_user

router = APIRouter()
NAME, NS, SEEN, DAY, WEEK = "search", "sclick", "sclickd", 86_400_000, 7 * 86_400_000
MAX_ITEMS, MAX_ROWS = 50, 20000


def qkey(nq: str) -> str: return hashlib.sha256(nq.encode()).hexdigest()[:24]


def rule(x: dict) -> dict: return {}          # no learned order: search_v3's own order stands


def _roll(v: dict, now: int) -> dict:
    """The week turns over: this week's counts join the earlier ones."""
    if now - int(v.get("week", 0)) < WEEK: return v
    p = dict(v.get("p") or {})
    for k, c in (v.get("c") or {}).items(): p[k] = round(p.get(k, 0) + c, 3)
    p = dict(sorted(p.items(), key=lambda kv: -kv[1])[:MAX_ITEMS])
    return {**v, "p": p, "c": {}, "week": now}


class ClickIn(BaseModel):
    q: str = Field(min_length=1, max_length=60); type: Literal["people", "posts", "tags", "loops"]; id: str = Field(min_length=1, max_length=80)
    pos: int = Field(ge=0, le=200)


@router.post("/search/click")
def click(b: ClickIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    from .search_v3 import n3
    from .config import JWT_SECRET
    enforce_write("search", u.id, client_ip(req))
    if not ai.on(db, u, NAME, "glow"): return {"ok": False}             # OFF: nothing is recorded
    nq = n3(b.q); now = M.now_ms(); item = f"{b.type}:{b.id}"
    seen = hashlib.sha256(f"{JWT_SECRET}|{u.id}|{nq}|{item}|{now // DAY}".encode()).hexdigest()[:32]   # no user id is kept
    if db.get(M.KV, (SEEN, seen)): return {"ok": True}
    db.merge(M.KV(ns=SEEN, key=seen, value={"at": now}))
    k = qkey(nq); r = db.get(M.KV, (NS, k), with_for_update=True)
    v = _roll(dict(r.value) if r and r.value else {"q": nq, "week": now, "c": {}, "p": {}}, now)
    c = dict(v.get("c") or {}); c[item] = round(c.get(item, 0) + math.log2(2 + b.pos), 3)   # position-bias weight
    v["c"] = dict(sorted(c.items(), key=lambda kv: -kv[1])[:MAX_ITEMS])
    db.merge(M.KV(ns=NS, key=k, value=v)); db.commit(); return {"ok": True}


def sweep(db: Session) -> int:
    """Daily: the per-person day marks go after 2 days."""
    from sqlalchemy import delete
    n = db.execute(delete(M.KV).where(M.KV.ns == SEEN, M.KV.value["at"].as_integer() < M.now_ms() - 2 * DAY)).rowcount or 0
    db.commit(); return n


def build(db: Session) -> tuple[list, list]:
    now = M.now_ms(); rows, held = [], []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(MAX_ROWS)):
        v = _roll(dict(r.value or {}), now) if now - int((r.value or {}).get("week", 0)) >= 2 * WEEK else dict(r.value or {})
        if v.get("p"): rows.append({"source": "search_click", "module": "glow", "q": v["q"], "w": v["p"]})
        if v.get("c"): held.append({"source": "search_click", "module": "glow", "q": v["q"], "best": max(v["c"], key=v["c"].get)})
    ai.no_hush(rows); ai.no_hush(held)
    return rows, held


def train(rows: list) -> bytes:
    if len(rows) < 20: raise ValueError("not enough searches with clicks to learn from yet (20 queries)")
    out = {}
    for r in rows:
        tot = sum(r["w"].values()) or 1
        out[r["q"]] = {k: round(c / tot, 4) for k, c in sorted(r["w"].items(), key=lambda kv: -kv[1])[:MAX_ITEMS]}
    return json.dumps({"v": 1, "q": out}, separators=(",", ":"), ensure_ascii=False).encode()


def predict(blob: bytes, x: dict) -> dict:
    """{"type:id": weight} for the query (empty when the model never saw it)."""
    return json.loads(blob)["q"].get(x.get("q") or "", {})


def score(blob: bytes, held: list) -> float:
    seen = [h for h in held if predict(blob, {"q": h["q"]})]
    if not seen: return 0.0
    hit = sum(1 for h in seen if h["best"] in sorted(predict(blob, {"q": h["q"]}), key=predict(blob, {"q": h["q"]}).get, reverse=True)[:3])
    return round(hit / len(seen), 3)


ai.register(ai.Spec(NAME, ("glow",), 0.5, rule, build, train, predict, score))


def reorder(db: Session, u: M.User, nq: str, items: list[dict], rank: dict, types: list) -> list[dict]:
    """search_v3 calls this. OFF / unseen query / any error → the order it had."""
    try:
        if not ai.on(db, u, NAME, "glow"): return items
        w = ai.answer(db, NAME, "glow", {"q": nq}, u) or {}
        if not w: return items
        return sorted(items, key=lambda x: (rank[x["match"]], -w.get(f'{x["type"]}:{x["id"]}', 0), types.index(x["type"])))
    except Exception as e:
        ai.log.warning("search order skipped: %s", type(e).__name__); return items
