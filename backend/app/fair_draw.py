"""Fair draw (features.fairDraw, OFF; owner yes 26 Dec 2026, engine 31): a creator gives something away under a post, and anyone can check that nobody chose the winner.

How it stays fair: at the start the server makes a secret and shows only its code, sha256(secret). Everybody who enters adds a random word made on their own phone; each word goes
into a running chain that begins with that code. At the end the secret is shown, and the winning number is sha256(secret:chain:try) mod entries + 1. The person who gives the prize
sees neither the secret nor the chain before the end, and nobody who enters knows the secret, so neither can steer it. The app checks all of it again on the phone (engines/draw.ts).

  PUT    /posts/{pid}/draw {prize, ends, most, free}   the post's own author (18+); once people entered it can only be called off
  DELETE /posts/{pid}/draw                             called off, before the end
  GET    /posts/{pid}/draw                             everybody who may see the post; the first look after the end makes the draw (the clock does too)
  POST   /posts/{pid}/draw/enter {word} · DELETE       18+, free, once; leaving is always possible
  GET    /posts/{pid}/draw/words?after=                after the end: every number with its word, no names
  POST   /posts/{pid}/draw/claim {showName}            the winner; POST /posts/{pid}/draw/next: the author, when nobody claimed it in time
  Staff (moderation): GET /admin/draws · POST /admin/draws/{pid}/stop {reason}
Entering is free, always: a draw behind a payment or a purchase is a lottery, which most states forbid. LoopVib holds no prize and no money.
KV fairdraw {pid} {by, prize, ends, most, open (encrypted), code, chain, n, state, out}; fairdrawno {pid}:{number} {w} (no person in it); fairdrawin {pid}:{uid} {n, at}."""
import hashlib, re, secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .crypto_store import decrypt, encrypt
from .db import get_db
from .kvutil import kv_lock, kv_ms
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

KEY, NS, NO, IN = "fairDraw", "fairdraw", "fairdrawno", "fairdrawin"
PAID = re.compile(r"\b(entry fees?|joining fees?|ticket price|pay(?:ment)? (?:to|for|of)|purchase|(?:must|have to|need to|only if you) (?:buy|order|pay)|buy (?:one|any|a|an|to|and|from)|deposit|lottery|betting?|gambl\w*)\b", re.I)
router = APIRouter(tags=["fair-draw"])
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()


def number_of(secret: str, chain: str, turn: int, n: int) -> int:
    """The number the draw gives on this turn: 1..n. The same line stands in the app (engines/draw.ts)."""
    return int(sha(f"{secret}:{chain}:{turn}"), 16) % n + 1

def _post(db: Session, pid: str, u: M.User) -> M.Post:
    from .routes_feed import viewable_post
    return viewable_post(db, pid[:40], u)

def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = _post(db, pid, u)
    if p.author_id != u.id: raise HTTPException(403, "Only the person who posted this can do that")
    return p

def _in(db: Session, pid: str, uid: str) -> dict: return N.get(db, IN, f"{pid}:{uid}")
def _holder(db: Session, pid: str, number: int) -> str | None:
    r = db.scalar(select(M.KV).where(M.KV.ns == IN, M.KV.key.startswith(f"{pid}:", autoescape=True), M.KV.value["n"].as_string() == str(number)).limit(1)); return r.key.split(":", 1)[1] if r else None

def _still(db: Session, author: str, uid: str | None) -> bool:
    """May this person still win: here, adult, not suspended or leaving, and no block between them and the giver."""
    from .adult import is_known_adult
    from .leaving import blocked_between, gone_for
    o = db.get(M.User, uid) if uid else None; a = db.get(M.User, author)
    return bool(o and a) and not o.suspended and is_known_adult(o) and not gone_for(a, o) and not blocked_between(db, author, o.id)

def _pick(db: Session, pid: str, v: dict, out: dict) -> dict:
    """Goes on from out['tries'] until a number belongs to somebody who still takes part. Every number that was passed over stays in the list with its reason."""
    n, tries = v["n"], list(out.get("tries") or []); gone = {t["number"] for t in tries}; secret = decrypt(v["open"]) or ""; k = out.get("turn", 0)
    while len(gone) < n:
        no = number_of(secret, v["chain"], k, n); k += 1
        if no in gone: continue
        if _still(db, v["by"], _holder(db, pid, no)): return {"number": no, "turn": k - 1, "tries": tries, "at": M.now_ms(), "claimBy": M.now_ms() + 3 * N.DAY, "claimed": False, "show": False}
        gone.add(no); tries.append({"number": no, "turn": k - 1, "why": "left"})
    return {"number": None, "turn": k, "tries": tries, "at": M.now_ms(), "claimBy": 0, "claimed": False, "show": False}

def finish(db: Session, pid: str) -> bool:
    """Makes the draw when its time is over. True when this call made it. The row is locked, so two looks at once make one draw."""
    r = db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.key == pid).with_for_update().execution_options(populate_existing=True))
    if not r or r.value.get("state") != "open" or r.value["ends"] > M.now_ms(): return False
    v = dict(r.value); out = _pick(db, pid, v, {}); r.value = {**v, "state": "done", "out": out}; db.commit()
    if out["number"]: N.tell(_holder(db, pid, out["number"]) or "", "You won the draw", v["prize"], "FairDraw", {"id": pid})
    N.tell(v["by"], "Your draw is over", f"Number {out['number']} won: {v['prize']}" if out["number"] else "Nobody who took part can get it any more", "FairDraw", {"id": pid})
    return True

def show(db: Session, pid: str, u: M.User) -> dict:
    v = N.get(db, NS, pid)
    if v and v["state"] == "open" and v["ends"] <= M.now_ms(): finish(db, pid); db.expire_all(); v = N.get(db, NS, pid)
    if not v: return {"draw": None}
    me, own = _in(db, pid, u.id), v["by"] == u.id; o = v.get("out") or {}; done = v["state"] == "done"; won = done and bool(me) and me.get("n") == o.get("number")
    win = _holder(db, pid, o["number"]) if done and o.get("number") and (own or o.get("show")) else None
    from .leaving import gone_for
    if win and gone_for(u, db.get(M.User, win)): win = None
    return {"draw": {"id": pid, "prize": v["prize"], "ends": v["ends"], "most": v["most"], "n": v["n"], "state": v["state"], "code": v["code"], "mine": own, "stopped": v.get("why") if v["state"] == "off" else None,
                     "me": {"number": me["n"], "word": N.get(db, NO, f"{pid}:{me['n']}").get("w")} if me else None,
                     **({"secret": decrypt(v["open"]), "chain": v["chain"], "number": o.get("number"), "turn": o.get("turn"), "tries": o.get("tries") or [], "claimBy": o.get("claimBy"), "claimed": bool(o.get("claimed")), "won": won,
                         "winner": N.person(db, win) if win else None} if done else {})}}


class DrawIn(BaseModel):
    prize: str = Field(min_length=2, max_length=120); ends: int; most: int | None = Field(None, ge=2, le=1_000_000); free: bool = False

@router.put("/posts/{pid}/draw")
def start(pid: str, b: DrawIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    N.need(db, u, KEY); N.adult(u, "A draw"); p = _mine(db, pid, u); now = M.now_ms(); prize = N.words(b.prize, 2)
    if not b.free: raise HTTPException(422, "Say yes first that entering is free and nobody has to buy anything")
    if PAID.search(prize): raise HTTPException(422, "Entering is always free. Take out the words about paying or buying")
    days, top = N.count(db, u, "limits.fairDrawDays", 14, 1, 60), N.count(db, u, "limits.fairDrawMost", 5000, 10, 100_000)
    if b.ends < now + 10 * 60_000 or b.ends > now + days * N.DAY: raise HTTPException(422, f"Choose an end between 10 minutes and {days} days from now")
    if p.publish_at or p.hidden: raise HTTPException(409, "Post it first, then start the draw")
    from .safety_rules import check
    check(db, u, "glow", prize, [], "post"); db.get(M.User, u.id, with_for_update=True); r = kv_lock(db, NS, p.id, {})
    if r.value and (r.value["state"] != "open" or r.value["n"]): raise HTTPException(409, "This post already has a draw. People took part, so it can't be changed")
    live = sum(1 for x in N.rows(db, NS, "by", u.id) if x.key != p.id and x.value.get("state") == "open")
    if live >= (few := N.count(db, u, "limits.fairDrawOpen", 2, 1, 20)): raise HTTPException(409, f"You can run {few} draws at one time")
    secret = secrets.token_hex(32); code = sha(secret)
    r.value = {"by": u.id, "prize": prize, "ends": b.ends, "most": min(b.most or top, top), "open": encrypt(secret), "code": code, "chain": code, "n": 0, "state": "open", "at": now}
    audit(db, u.handle, "draw.start", p.id); db.commit(); return show(db, p.id, u)

@router.delete("/posts/{pid}/draw")
def call_off(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _mine(db, pid, u); r = kv_lock(db, NS, p.id, {})
    if not r.value or r.value["state"] != "open" or r.value["ends"] <= M.now_ms(): raise HTTPException(409, "Only a draw that still runs can be called off")
    if r.value["n"]: r.value = {**r.value, "state": "off", "why": "Called off by the person who posted it"}
    else: db.delete(r)
    audit(db, u.handle, "draw.off", p.id); db.commit(); return show(db, p.id, u)

@router.get("/posts/{pid}/draw")
def look(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, KEY); return show(db, _post(db, pid, u).id, u)


class EnterIn(BaseModel): word: str = Field(pattern=r"^[0-9a-f]{32}$")

@router.post("/posts/{pid}/draw/enter")
def enter(pid: str, b: EnterIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    N.need(db, u, KEY); N.adult(u, "A draw"); p = _post(db, pid, u); r = kv_lock(db, NS, p.id, {}); v = dict(r.value or {})
    if not v: raise HTTPException(404, "Not found")
    if v["state"] != "open" or v["ends"] <= M.now_ms(): raise HTTPException(409, "This draw is over")
    if v["by"] == u.id: raise HTTPException(403, "You give the prize, so you can't take part")
    if _in(db, p.id, u.id): return show(db, p.id, u)
    if v["n"] >= v["most"]: raise HTTPException(409, "All places are taken")
    n = v["n"] + 1; db.add(M.KV(ns=NO, key=f"{p.id}:{n}", value={"w": b.word})); db.add(M.KV(ns=IN, key=f"{p.id}:{u.id}", value={"n": n, "at": M.now_ms()}))
    r.value = {**v, "n": n, "chain": sha(f"{v['chain']}:{b.word}")}; db.commit(); return show(db, p.id, u)

@router.delete("/posts/{pid}/draw/enter")
def leave(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Works with the switch off too. The number stays in the chain and can win no more."""
    if r := db.get(M.KV, (IN, f"{pid[:40]}:{u.id}")): db.delete(r); db.commit()
    return {"ok": True}

@router.get("/posts/{pid}/draw/words")
def words(pid: str, after: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, KEY); p = _post(db, pid, u); v = N.get(db, NS, p.id)
    if not v or v["state"] != "done": raise HTTPException(409, "The list opens when the draw is over")
    keys = [f"{p.id}:{i}" for i in range(after + 1, min(v["n"], after + 1000) + 1)]; rows = {r.key: r.value.get("w") for r in db.scalars(select(M.KV).where(M.KV.ns == NO, M.KV.key.in_(keys)))} if keys else {}
    return {"n": v["n"], "words": [rows.get(k) or "" for k in keys], "next": after + 1000 if after + 1000 < v["n"] else None}


class ClaimIn(BaseModel): showName: bool = False

@router.post("/posts/{pid}/draw/claim")
def claim(pid: str, b: ClaimIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    p = _post(db, pid, u); r = kv_lock(db, NS, p.id, {}); v = dict(r.value or {}); o = v.get("out") or {}; me = _in(db, p.id, u.id)
    if v.get("state") != "done" or not me or me.get("n") != o.get("number"): raise HTTPException(403, "This number did not win")
    first = not o.get("claimed"); r.value = {**v, "out": {**o, "claimed": True, "show": b.showName}}; db.commit()
    if first: N.tell(v["by"], "The winner said yes", f"{u.name} waits for: {v['prize']}", "FairDraw", {"id": p.id})
    return show(db, p.id, u)

@router.post("/posts/{pid}/draw/next")
def next_one(pid: str, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    p = _mine(db, pid, u); r = kv_lock(db, NS, p.id, {}); v = dict(r.value or {}); o = v.get("out") or {}
    if v.get("state") != "done" or not o.get("number"): raise HTTPException(409, "There is no winner to replace")
    if o["claimed"] or (o["claimBy"] > M.now_ms() and _still(db, v["by"], _holder(db, p.id, o["number"]))): raise HTTPException(409, "The winner has three days to answer")
    out = _pick(db, p.id, v, {"turn": o["turn"] + 1, "tries": [*o["tries"], {"number": o["number"], "turn": o["turn"], "why": "no answer"}]}); r.value = {**v, "out": out}; audit(db, u.handle, "draw.next", p.id); db.commit()
    if out["number"]: N.tell(_holder(db, p.id, out["number"]) or "", "You won the draw", v["prize"], "FairDraw", {"id": p.id})
    return show(db, p.id, u)


def cards(db: Session, ids: list[str], me: M.User | None) -> dict[str, dict]:
    """{post id: what the card under the post says}. One read for a page; none while the switch is off."""
    from .realtime import feature
    if not ids or me is None or not feature(db, me, KEY): return {}
    return {r.key: {"prize": r.value["prize"], "ends": r.value["ends"], "n": r.value["n"], "state": r.value["state"], "number": (r.value.get("out") or {}).get("number")} for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids))) if r.value}

def sweep(db: Session) -> int:
    """The clock: draws whose time is over are made even when nobody looks."""
    ids = list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["state"].as_string() == "open", kv_ms("ends") <= M.now_ms()).limit(200))); return sum(finish(db, i) for i in ids)


# ---------------------------------------------------------------- staff
class StopIn(BaseModel): reason: str = Field(min_length=5, max_length=200)

@router.get("/admin/draws")
def admin_list(state: str = Query("open", pattern="^(open|done|off)$"), a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    from .routes_addons import who
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == state).order_by(kv_ms("ends").desc()).limit(200))
    return {"items": [{"id": r.key, "by": who(db, r.value["by"]), "prize": r.value["prize"], "ends": r.value["ends"], "n": r.value["n"], "state": r.value["state"], "number": (r.value.get("out") or {}).get("number"), "why": r.value.get("why")} for r in rows]}

@router.post("/admin/draws/{pid}/stop")
def admin_stop(pid: str, b: StopIn, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, pid[:40], {})
    if not r.value or r.value["state"] == "off": db.rollback(); raise HTTPException(404, "Not found")
    v = r.value; r.value = {**v, "state": "off", "why": "Stopped by LoopVib"}; audit(db, a.handle, "draw.stop", f"{pid[:40]}: {b.reason}"); db.commit()
    N.tell(v["by"], "Your draw was stopped", b.reason, "FairDraw", {"id": pid[:40]}); return {"ok": True}
