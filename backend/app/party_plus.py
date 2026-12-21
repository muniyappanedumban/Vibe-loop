"""Party (owner approved the preview, 15 Dec): today's watch-party in a Hush chat, extended. Every part is OFF; `watchParty` stays the main switch.
  partyJoin    a code, link or QR; asking to join waits for the host, who lets in, removes, mutes or locks
  partyInvite  invite a contact or a mobile number. A number reaches only an existing account that allows it, which must accept;
               the answer is always "sent", so nobody learns who owns a number
  partyTalk    words beside the video: passed on to the people in the party and never kept; people who blocked each other don't see each other's
  partyWindow  the party goes on in a small window over other pages (app only; a locked chat's party never does)
  partyRaji    RAJI on the party page (the app opens RajiAsk; no model words anywhere)
People choose who may invite them (everyone, contacts, nobody). The admin sets the most people in one party and the most parties at once.
  POST /conv/{cid}/party/code · POST /party/join {code} · GET /conv/{cid}/party/waiting · POST /conv/{cid}/party/{admit|remove|mute|lock}
  GET /conv/{cid}/party/people · POST /conv/{cid}/party/{leave|mute-all|control}
  POST /conv/{cid}/party/invite {userId | phone} · GET /me/party/invites · POST /me/party/invites/{cid} {yes}
  GET/PUT /me/party/prefs · GET/PUT /admin/party/limits"""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["party"])
PARTS = ("partyJoin", "partyInvite", "partyRaji", "partyTalk", "partyWindow")
for _k in PARTS: BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop7", "normal", ["watchParty"])
NS, CODES, INV, PREFS, LIM, CACHE_KEY = "party", "partycode", "partyinv", "partypref", "partylim", "party:limits"
LIVE_MS = 6 * 3_600_000
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # no 0/O or 1/I


class Limits(BaseModel):
    maxPeople: int = Field(default=8, ge=2, le=50)
    maxParties: int = Field(default=2000, ge=1, le=1_000_000)

class LimitsIn(BaseModel):
    limits: Limits; was: Limits; reason: str = Field(min_length=5, max_length=300)

def limits(db: Session) -> dict:
    def read():
        r = db.get(M.KV, (LIM, "limits")); return Limits(**((r.value if r else None) or {})).model_dump()
    return cache.get_or_set(CACHE_KEY, 30, read)


def on(db: Session, u: M.User, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, "watchParty") is True and feature(db, u, key) is True

def need(db: Session, u: M.User, key: str):
    if not on(db, u, key): raise HTTPException(404, "Not found")

def live(db: Session, cid: str) -> M.KV | None:
    r = db.get(M.KV, (NS, str(cid)[:40]))
    return r if r and r.value and M.now_ms() - r.value.get("updatedAt", 0) < LIVE_MS else None

def any_on(db: Session, u: M.User):
    if not any(on(db, u, k) for k in PARTS): raise HTTPException(404, "Not found")

def shown(st: dict) -> dict:
    """The party as people get it: the position is where the video is now, not where it was at the last play or pause."""
    at = st.get("at")
    return {**st, "pos": round(st.get("pos", 0.0) + max(0, M.now_ms() - at) / 1000, 2)} if at and st.get("playing") else st

def members(db: Session, c: M.Conv, st: dict | None) -> list[str]:
    """Everyone in the party: the chat's members and the guests let in."""
    return list(dict.fromkeys([*c.members, *((st or {}).get("guests") or [])]))

def may_see(db: Session, u: M.User, c: M.Conv) -> bool:
    r = live(db, c.id); return u.id in c.members or (bool(r) and u.id in (r.value.get("guests") or []))

def busy(db: Session) -> int:
    """Parties going now (for the admin's most-at-once)."""
    return db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS, M.KV.value["updatedAt"].as_float() > M.now_ms() - LIVE_MS)) or 0

def full(db: Session, c: M.Conv, st: dict) -> bool:
    return len(members(db, c, st)) >= limits(db)["maxPeople"]


def _host(db: Session, u: M.User, cid: str) -> tuple[M.Conv, M.KV]:
    c = db.get(M.Conv, str(cid)[:40]); r = live(db, cid)
    if not c or not r: raise HTTPException(404, "No watch-party in this chat")
    if r.value.get("host") != u.id: raise HTTPException(403, "Only the host can do that")
    return c, r

def _set(db: Session, r: M.KV, **kv) -> dict:
    r.value = {**r.value, **kv, "updatedAt": M.now_ms()}; db.commit(); return r.value

def _tell(db: Session, c: M.Conv, st: dict, evt: dict, also: list[str] = ()):
    from .realtime import publish
    publish(list(dict.fromkeys([*members(db, c, st), *also])), evt)


@router.post("/conv/{cid}/party/code")
def make_code(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyJoin"); c, r = _host(db, u, cid)
    code = r.value.get("code")
    if not code:
        code = "".join(secrets.choice(ALPHABET) for _ in range(7))
        db.add(M.KV(ns=CODES, key=code, value={"conv": c.id})); _set(db, r, code=code)
    return {"code": code, "link": f"loopvib://open/PartyJoin?code={code}"}

class JoinIn(BaseModel):
    code: str = Field(min_length=4, max_length=12)

@router.post("/party/join")
def join(b: JoinIn, u: M.User = Depends(write_limit("party_join")), db: Session = Depends(get_db)):
    need(db, u, "partyJoin")
    from .v2common import blocked_between
    k = db.get(M.KV, (CODES, b.code.strip().upper().replace("-", "")[:12]))
    c = db.get(M.Conv, (k.value or {}).get("conv", "")) if k else None; r = live(db, c.id) if c else None
    if not c or not r or blocked_between(db, u.id, r.value.get("host", "")): raise HTTPException(404, "That party code isn't valid any more")
    if u.id in members(db, c, r.value): return {"state": "in", "convId": c.id}
    if r.value.get("locked"): raise HTTPException(403, "The host has locked this party")
    if full(db, c, r.value): raise HTTPException(409, "This party is full")
    wait = [x for x in (r.value.get("waiting") or []) if x != u.id][-49:] + [u.id]
    st = _set(db, r, waiting=wait)
    from .realtime import publish
    publish([st["host"]], {"type": "party.waiting", "convId": c.id, "count": len(wait)})
    return {"state": "waiting", "convId": c.id}

@router.get("/conv/{cid}/party/waiting")
def waiting(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyJoin"); c, r = _host(db, u, cid)
    from .leaving import gone_for
    from .v2common import user_json
    ppl = [db.get(M.User, x) for x in (r.value.get("waiting") or [])]
    return {"waiting": [user_json(p) for p in ppl if not gone_for(u, p)], "guests": r.value.get("guests") or [], "muted": r.value.get("muted") or [], "locked": bool(r.value.get("locked"))}

class WhoIn(BaseModel):
    userId: str = Field(max_length=40); yes: bool = True

@router.post("/conv/{cid}/party/admit")
def admit(cid: str, b: WhoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyJoin"); c, r = _host(db, u, cid)
    wait = [x for x in (r.value.get("waiting") or []) if x != b.userId]
    if b.yes and b.userId in (r.value.get("waiting") or []):
        if full(db, c, r.value): raise HTTPException(409, "This party is full")
        st = _set(db, r, waiting=wait, guests=[*(r.value.get("guests") or []), b.userId])
        _tell(db, c, st, {"type": "party.admitted", "convId": c.id, "userId": b.userId, "state": shown(st)})
    else: st = _set(db, r, waiting=wait)
    return {"ok": True}

@router.post("/conv/{cid}/party/remove")
def remove(cid: str, b: WhoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    any_on(db, u); c, r = _host(db, u, cid)
    if b.userId in c.members: raise HTTPException(400, "People in the chat leave the party themselves")
    st = _set(db, r, guests=[x for x in (r.value.get("guests") or []) if x != b.userId])
    _tell(db, c, st, {"type": "party.removed", "convId": c.id, "userId": b.userId}, [b.userId]); return {"ok": True}

@router.post("/conv/{cid}/party/mute")
def mute(cid: str, b: WhoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    any_on(db, u); c, r = _host(db, u, cid)
    m = [x for x in (r.value.get("muted") or []) if x != b.userId] + ([b.userId] if b.yes else [])
    st = _set(db, r, muted=m); _tell(db, c, st, {"type": "party.sync", "convId": c.id, "state": shown(st)}); return {"ok": True}

@router.get("/conv/{cid}/party/people")
def people(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    any_on(db, u); c = db.get(M.Conv, str(cid)[:40]); r = live(db, cid)
    if not c or not r or not may_see(db, u, c): raise HTTPException(404, "No watch-party in this chat")
    from .leaving import gone_for
    from .v2common import user_json
    st, ids = r.value, members(db, c, r.value)[:200]
    ppl = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_(ids)))}
    return {"people": [{**user_json(ppl[i]), "host": i == st.get("host"), "guest": i not in c.members, "muted": i in (st.get("muted") or [])} for i in ids if not gone_for(u, ppl.get(i))]}

@router.post("/conv/{cid}/party/leave")
def leave(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A guest goes: always allowed, whatever is switched off. People of the chat simply close the page."""
    c = db.get(M.Conv, str(cid)[:40]); r = live(db, cid)
    if c and r and u.id in (r.value.get("guests") or []):
        st = _set(db, r, guests=[x for x in r.value["guests"] if x != u.id]); _tell(db, c, st, {"type": "party.sync", "convId": c.id, "state": shown(st)})
    return {"ok": True}

class LockIn(BaseModel):
    on: bool

@router.post("/conv/{cid}/party/lock")
def lock(cid: str, b: LockIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyJoin"); c, r = _host(db, u, cid)
    st = _set(db, r, locked=b.on); _tell(db, c, st, {"type": "party.sync", "convId": c.id, "state": shown(st)}); return {"ok": True}


@router.post("/conv/{cid}/party/mute-all")
def mute_all(cid: str, b: LockIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    any_on(db, u); c, r = _host(db, u, cid)
    st = _set(db, r, muted=[x for x in members(db, c, r.value) if x != u.id] if b.on else [])
    _tell(db, c, st, {"type": "party.sync", "convId": c.id, "state": shown(st)}); return {"ok": True}

@router.post("/conv/{cid}/party/control")
def control(cid: str, b: LockIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The host lets everyone play and pause (on), or only the host (off)."""
    need(db, u, "partyHost"); c, r = _host(db, u, cid)
    st = _set(db, r, open=b.on); _tell(db, c, st, {"type": "party.sync", "convId": c.id, "state": shown(st)}); return {"ok": True}

class BreakIn(BaseModel):
    minutes: int = Field(ge=0, le=15)

@router.post("/conv/{cid}/party/break")
def take_break(cid: str, b: BreakIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """vl6 preview idea 23 (partyBreak, OFF): the host pauses for a break; 0 ends it. Everyone gets breakUntil in the party state."""
    if not on(db, u, "partyBreak"): raise HTTPException(404, "Not found")
    c, r = _host(db, u, cid)
    st = _set(db, r, breakUntil=M.now_ms() + b.minutes * 60_000 if b.minutes else 0, **({"playing": False, "pos": shown(r.value).get("pos", 0.0)} if b.minutes else {}))
    _tell(db, c, st, {"type": "party.sync", "convId": c.id, "state": shown(st)}); return {"ok": True, "breakUntil": st["breakUntil"]}

def say(db: Session, u: M.User, c: M.Conv, st: dict, msg: dict) -> tuple[list[str], dict] | str:
    """Words in the party: who gets them and the frame, or why not. Nothing is stored."""
    if u.id in (st.get("muted") or []): return "The host has muted you in this party"
    text = str(msg.get("text") or "").strip()[:500]
    if not text: return "Write something first"
    from .ratelimit import limiter
    if limiter.hit(f"partysay:{u.id}", 20, 30): return "Slow down a little"
    from .v2common import blocked_ids
    blocked = blocked_ids(db, u.id); re = msg.get("re"); re = {k: str(re.get(k) or "")[:120] for k in ("name", "text")} if isinstance(re, dict) else None
    return [m for m in members(db, c, st) if m != u.id and m not in blocked], {"type": "party.say", "convId": c.id, "id": secrets.token_hex(6), "userId": u.id, "name": u.name, "text": text, "re": re, "at": M.now_ms()}


# ---------- invites ----------
class InviteIn(BaseModel):
    userId: str | None = Field(default=None, max_length=40); phone: str | None = Field(default=None, max_length=20)

def pref(db: Session, uid: str) -> str:
    r = db.get(M.KV, (PREFS, uid)); return ((r.value if r else None) or {}).get("invite", "contacts")

@router.post("/conv/{cid}/party/invite")
def invite(cid: str, b: InviteIn, u: M.User = Depends(write_limit("party_invite")), db: Session = Depends(get_db)):
    """Always {"sent": true}: whether a number belongs to anybody is never told."""
    need(db, u, "partyInvite")
    c = db.get(M.Conv, str(cid)[:40]); r = live(db, cid)
    if not c or not r or not may_see(db, u, c): raise HTTPException(404, "No watch-party in this chat")
    from .v2common import are_friends, blocked_between
    t = db.get(M.User, b.userId) if b.userId else None
    if not t and b.phone:
        from .pii import phone_is
        t = db.scalars(select(M.User).where(phone_is(db, b.phone))).first()
    ok = t and t.id != u.id and not t.suspended and not blocked_between(db, u.id, t.id) and t.id not in members(db, c, r.value) \
        and (p := pref(db, t.id)) != "nobody" and (p == "everyone" or are_friends(db, u.id, t.id))
    if ok:
        from .kvutil import kv_lock
        row = kv_lock(db, INV, t.id, {}); inv = {k: v for k, v in (row.value or {}).items() if M.now_ms() - v.get("at", 0) < LIVE_MS}
        inv[c.id] = {"from": u.id, "title": r.value.get("title", ""), "at": M.now_ms()}; row.value = dict(list(inv.items())[-20:]); db.commit()
        from .realtime import publish
        publish([t.id], {"type": "party.invite", "convId": c.id})
    return {"sent": True}

@router.get("/me/party/invites")
def my_invites(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u, "partyInvite"): return {"invites": []}
    from .leaving import gone_for
    from .v2common import user_json
    r = db.get(M.KV, (INV, u.id)); out = []
    for cid, v in ((r.value if r else None) or {}).items():
        f = db.get(M.User, v.get("from", ""))
        if not gone_for(u, f) and live(db, cid) and M.now_ms() - v.get("at", 0) < LIVE_MS: out.append({"convId": cid, "title": v.get("title", ""), "from": user_json(f)})
    return {"invites": out}

class AnswerIn(BaseModel):
    yes: bool

@router.post("/me/party/invites/{cid}")
def answer(cid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyInvite")
    from .kvutil import kv_lock
    row = kv_lock(db, INV, u.id, {}); inv = dict(row.value or {}); got = inv.pop(str(cid)[:40], None); row.value = inv; db.commit()
    if not got or not b.yes: return {"ok": True}
    c = db.get(M.Conv, str(cid)[:40]); r = live(db, cid)
    if not c or not r: raise HTTPException(404, "This party has ended")
    if full(db, c, r.value): raise HTTPException(409, "This party is full")
    st = _set(db, r, guests=list(dict.fromkeys([*(r.value.get("guests") or []), u.id])))
    _tell(db, c, st, {"type": "party.admitted", "convId": c.id, "userId": u.id, "state": shown(st)}); return {"ok": True, "convId": c.id}

class PrefIn(BaseModel):
    invite: Literal["everyone", "contacts", "nobody"]

@router.get("/me/party/prefs")
def get_pref(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return {"invite": pref(db, u.id)}

@router.put("/me/party/prefs")
def put_pref(b: PrefIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    kv_lock(db, PREFS, u.id, {}).value = {"invite": b.invite}; db.commit(); return {"invite": b.invite}


@router.get("/admin/party/limits")
def get_limits(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"limits": limits(db)}

@router.put("/admin/party/limits")
def put_limits(b: LimitsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    r = kv_lock(db, LIM, "limits", {}); now, new = Limits(**(r.value or {})).model_dump(), b.limits.model_dump()
    if now != b.was.model_dump(): db.rollback(); raise HTTPException(409, "Somebody changed this since. Load the page again")
    diff = [k for k in new if new[k] != now[k]]
    if not diff: db.rollback(); return {"limits": now}
    r.value = new; audit(db, a.handle, "party.limits", f"({b.reason}): " + "; ".join(f"{k}: {now[k]} → {new[k]}" for k in diff)); db.commit(); cache.delete(CACHE_KEY)
    return {"limits": new}


# NP 60 Party sing-along (features.partyKaraoke, next_phase.py, OFF; admin + per person + per state through the Feature Center).
# The host types or pastes the words (optional [mm:ss] at a line's start); they live only in today's party and go with it. No song catalogue,
# nothing fetched. Everyone in the party gets the lines and which one is now, from the party's own video position.
import re as _re
_TS = _re.compile(r"^\s*\[(\d{1,2}):(\d{2})(?:\.(\d{1,2}))?\]\s*")

class LyricsIn(BaseModel):
    title: str = Field("", max_length=80)
    text: str = Field(..., min_length=1, max_length=12000)

def lyric_lines(text: str) -> list[dict]:
    out = []
    for raw in text.splitlines()[:300]:
        m = _TS.match(raw); t = None
        if m: t = int(m[1]) * 60 + int(m[2]) + (int(m[3]) / (10 ** len(m[3])) if m[3] else 0); raw = raw[m.end():]
        w = raw.strip()[:120]
        if w: out.append({"t": t, "words": w})
    return out

def now_line(lines: list[dict], pos: float) -> int | None:
    i = None
    for n, x in enumerate(lines):
        if x["t"] is not None and x["t"] <= pos: i = n
    return i

@router.put("/conv/{cid}/party/lyrics")
def set_lyrics(cid: str, b: LyricsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyKaraoke"); c, r = _host(db, u, cid)
    lines = lyric_lines(b.text)
    if not lines: raise HTTPException(400, "Add some words")
    st = _set(db, r, sing={"title": b.title.strip(), "lines": lines})
    _tell(db, c, st, {"type": "party.sing", "convId": c.id}); return {"ok": True, "lines": len(lines)}

@router.delete("/conv/{cid}/party/lyrics")
def clear_lyrics(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyKaraoke"); c, r = _host(db, u, cid)
    st = _set(db, r, sing=None); _tell(db, c, st, {"type": "party.sing", "convId": c.id}); return {"ok": True}

@router.get("/conv/{cid}/party/lyrics")
def get_lyrics(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyKaraoke")
    c = db.get(M.Conv, str(cid)[:40]); r = live(db, cid)
    if not c or not r or not may_see(db, u, c): raise HTTPException(404, "No watch-party in this chat")
    sing = r.value.get("sing")
    if not sing: return {"title": "", "lines": [], "now": None}
    return {**sing, "now": now_line(sing["lines"], shown(r.value).get("pos", 0.0))}


# ---------- idea 22 (owner yes 21 Dec): RAJI quiz host. In a party, RAJI makes a quiz from the video's captions ----------
# No model and no spend: each question is a caption line with one word taken out, and the choices are that word plus three
# other words from the same captions. Gated by partyJoin and the host's RAJI (rji, the person's own switch); nothing new to switch.
import random as _rnd
import re as _re
_WORD = _re.compile(r"[^\W\d_]{4,}", _re.U)


def quiz_from(caps: list[dict], count: int = 5, seed: int | None = None) -> list[dict]:
    """Pure, for tests. Questions only from lines with a long enough word; fewer when the captions are short."""
    rnd = _rnd.Random(seed); lines = [c.get("text", "") for c in caps if len(_WORD.findall(c.get("text", ""))) >= 2]
    pool = list(dict.fromkeys(w for t in lines for w in _WORD.findall(t)))
    out = []
    for t in rnd.sample(lines, min(count, len(lines))):
        ans = max(_WORD.findall(t), key=len); others = [w for w in pool if w.lower() != ans.lower()]
        if len(others) < 3: continue
        opts = rnd.sample(others, 3) + [ans]; rnd.shuffle(opts)
        out.append({"q": t.replace(ans, "____", 1)[:200], "options": opts, "right": opts.index(ans)})
    return out


class QuizIn(BaseModel): postId: str = Field(min_length=3, max_length=40); count: int = Field(5, ge=1, le=10)
class AnswerIn(BaseModel): q: int = Field(ge=0, le=9); option: int = Field(ge=0, le=3)


def _quiz_on(db: Session, u: M.User) -> None:
    from .rji_ai import on_for
    need(db, u, "partyJoin")
    if not on_for(db, u): raise HTTPException(404, "RAJI is off")


@router.post("/conv/{cid}/party/quiz")
def make_quiz(cid: str, b: QuizIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _quiz_on(db, u); c, r = _host(db, u, cid)
    from .captions import _video_post
    caps = (_video_post(db, b.postId, u).edit or {}).get("captions") or []
    qs = quiz_from(caps, b.count)
    if not qs: raise HTTPException(422, "This video has too few captions for a quiz. Add captions first.")
    st = _set(db, r, quiz={"post": b.postId, "qs": qs, "answers": {}})
    _tell(db, c, st, {"type": "party.quiz", "convId": c.id, "questions": [{"q": x["q"], "options": x["options"]} for x in qs]})
    return {"questions": len(qs), "by": "RAJI"}


@router.post("/conv/{cid}/party/quiz/answer")
def answer_quiz(cid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyJoin"); c = db.get(M.Conv, str(cid)[:40]); r = live(db, cid)
    if not c or not r or u.id not in members(db, c, r.value): raise HTTPException(404, "No watch-party in this chat")
    qz = r.value.get("quiz") or {}
    if b.q >= len(qz.get("qs") or []): raise HTTPException(404, "No such question")
    mine = dict((qz.get("answers") or {}).get(u.id) or {})
    if str(b.q) in mine: raise HTTPException(409, "You already answered")
    mine[str(b.q)] = b.option; qz = {**qz, "answers": {**(qz.get("answers") or {}), u.id: mine}}; _set(db, r, quiz=qz)
    return {"right": qz["qs"][b.q]["right"] == b.option}


@router.get("/conv/{cid}/party/quiz/scores")
def quiz_scores(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "partyJoin"); c = db.get(M.Conv, str(cid)[:40]); r = live(db, cid)
    if not c or not r or u.id not in members(db, c, r.value): raise HTTPException(404, "No watch-party in this chat")
    qz = r.value.get("quiz") or {}; qs = qz.get("qs") or []
    pts = {uid: sum(1 for k, v in a.items() if int(k) < len(qs) and qs[int(k)]["right"] == v) for uid, a in (qz.get("answers") or {}).items()}
    return {"questions": len(qs), "scores": sorted(({"userId": k, "points": v} for k, v in pts.items()), key=lambda x: -x["points"])}
