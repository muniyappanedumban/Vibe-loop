"""R71 area 7 (vibeloop2): click-trained order for Glow search (/search/v3), our own model, OFF by default (features.ai_search).
- It only re-orders results INSIDE one match level: an exact match always stays above a prefix, a prefix above a typo (search_v3's
  ladder is never broken), and nothing is added or removed: visibility rules stay search_v3's.
- Signal: POST /search/click {token, pos} from Glow search, recorded only while the switch is ON. The token is signed by /search/v3 and
  lists what was SHOWN, at which place, to whom, for 10 minutes: only a shown result at its real place counts (vibeloop5 B3).
  Stored as counts per HMAC(query) — no user id and no query text, not in the model either (B1). One count per person per
  query+result per day (insert-ignore salted day mark, B4); accounts younger than 7 days don't count; 30 clicks a day per person
  (bucket search_click); at most 20 000 query rows, idle ones (8 weeks) swept (B2). Position bias corrected (log2(2+place)).
- Counts roll weekly: "c" = this week, "p" = before. The model learns from "p" and is tested on "c" (does this week's most-clicked
  result rank in the top 3 for its query?), so the gate never tests on what it learned from.
- Hush: no mode. No message or chat content; Glow public results only."""
from __future__ import annotations
import hashlib, json, math
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, ai
from .security import current_user

router = APIRouter()
NAME, NS, SEEN, DAY, WEEK = "search", "sclick", "sclickd", 86_400_000, 7 * 86_400_000
MAX_ITEMS, MAX_ROWS = 50, 20000


def qkey(nq: str) -> str:
    """A keyed hash of the normalised query: the query text itself is never stored."""
    import hmac
    from .config import AI_HASH_KEY
    return hmac.new(f"vl-search-q:{AI_HASH_KEY}".encode(), nq.encode(), hashlib.sha256).hexdigest()[:32]


TOKEN_MS, MAX_QUERIES, MIN_AGE_MS = 600_000, 20_000, 7 * 86_400_000


def token(u: M.User, nq: str, items: list[dict]) -> str:
    """Signed by /search/v3: who searched, the query's key, and the results in the order shown."""
    import base64, hmac
    from .config import AI_HASH_KEY
    body = json.dumps({"u": u.id, "k": qkey(nq), "i": [f'{x["type"]}:{x["id"]}' for x in items][:60], "e": M.now_ms() + TOKEN_MS}, separators=(",", ":"))
    b = base64.urlsafe_b64encode(body.encode()).decode().rstrip("=")
    return b + "." + hmac.new(f"vl-search-click:{AI_HASH_KEY}".encode(), b.encode(), hashlib.sha256).hexdigest()[:32]


def _read(tok: str, u: M.User) -> dict:
    import base64, hmac
    from .config import AI_HASH_KEY
    b, _, sig = (tok or "").partition(".")
    if not hmac.compare_digest(sig.encode("utf-8", "replace"), hmac.new(f"vl-search-click:{AI_HASH_KEY}".encode(), b.encode(), hashlib.sha256).hexdigest()[:32].encode()):
        raise HTTPException(400, "Not a search result")
    v = json.loads(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)))
    if v.get("u") != u.id or int(v.get("e", 0)) < M.now_ms(): raise HTTPException(400, "Not a search result")
    return v


def rule(x: dict) -> dict: return {}          # no learned order: search_v3's own order stands


def _roll(v: dict, now: int) -> dict:
    """The week turns over: this week's counts join the earlier ones."""
    if now - int(v.get("week", 0)) < WEEK: return v
    p = dict(v.get("p") or {})
    for k, c in (v.get("c") or {}).items(): p[k] = round(p.get(k, 0) + c, 3)
    p = dict(sorted(p.items(), key=lambda kv: -kv[1])[:MAX_ITEMS])
    return {**v, "p": p, "c": {}, "week": now}


class ClickIn(BaseModel): token: str = Field(min_length=10, max_length=8000); pos: int = Field(ge=0, le=59)


@router.post("/search/click")
def click(b: ClickIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    from .config import AI_HASH_KEY
    from .search_v3 import _insert_ignore
    enforce_write("search_click", u.id, client_ip(req))
    if not ai.on(db, u, NAME, "glow") or not ai.agrees(u): return {"ok": False}             # OFF, or not theirs to learn from: nothing is recorded
    t = _read(b.token, u)
    if b.pos >= len(t["i"]): raise HTTPException(400, "Not a search result")
    item = t["i"][b.pos]; k = t["k"]; now = M.now_ms()
    if now - int(u.created_at or now) < MIN_AGE_MS: return {"ok": True}  # new accounts don't steer the order
    seen = hashlib.sha256(f"{AI_HASH_KEY}|{u.id}|{k}|{item}|{now // DAY}".encode()).hexdigest()[:32]   # no user id is kept
    if not _insert_ignore(db, SEEN, seen, {"at": now}): db.commit(); return {"ok": True}           # counted already today
    r = db.get(M.KV, (NS, k), with_for_update=True)
    if not r and (db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS)) or 0) >= MAX_QUERIES:
        db.commit(); return {"ok": True}                                                              # full: only known queries learn
    v = _roll(dict(r.value) if r and r.value else {"week": now, "c": {}, "p": {}}, now)
    c = dict(v.get("c") or {}); c[item] = round(c.get(item, 0) + math.log2(2 + b.pos), 3)
    v["c"] = dict(sorted(c.items(), key=lambda kv: -kv[1])[:MAX_ITEMS]); v["seen"] = now
    db.merge(M.KV(ns=NS, key=k, value=v)); db.commit(); return {"ok": True}


def _num(key: str):
    from sqlalchemy import BigInteger, cast
    return cast(M.KV.value[key].as_string(), BigInteger)   # milliseconds: BIGINT, never INTEGER


def sweep(db: Session) -> int:
    """From the purge loop: day marks after 2 days; query rows nobody clicked for 8 weeks."""
    from sqlalchemy import delete
    now = M.now_ms()
    n = db.execute(delete(M.KV).where(M.KV.ns == SEEN, _num("at") < now - 2 * DAY)).rowcount or 0
    n += db.execute(delete(M.KV).where(M.KV.ns == NS, (_num("seen") < now - 8 * WEEK) | _num("seen").is_(None))).rowcount or 0   # also the early rows (query text, no "seen")
    db.commit(); return n


def build(db: Session) -> tuple[list, list]:
    now = M.now_ms(); rows, held = [], []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(MAX_ROWS)):
        v = _roll(dict(r.value or {}), now) if now - int((r.value or {}).get("week", 0)) >= 2 * WEEK else dict(r.value or {})
        if v.get("p"): rows.append({"source": "search_click", "module": "glow", "q": r.key, "w": v["p"]})
        if v.get("c"): held.append({"source": "search_click", "module": "glow", "q": r.key, "best": max(v["c"], key=v["c"].get)})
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
    """{"type:id": weight} for the query key (qkey; empty when the model never saw it)."""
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
        w = ai.answer(db, NAME, "glow", {"q": qkey(nq)}, u) or {}
        if not w: return items
        return sorted(items, key=lambda x: (rank[x["match"]], -w.get(f'{x["type"]}:{x["id"]}', 0), types.index(x["type"])))
    except Exception as e:
        ai.log.warning("search order skipped: %s", type(e).__name__); return items
