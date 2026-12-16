"""RAJI on a call (owner 15 Dec 2026, calls screens 18, 19, 38, 39): RAJI joins a 1:1 call only after BOTH people said yes on that call.

Firm rules (CALLS_15DEC.md):
  * both people say yes on this call; either can stop it at any moment, and then RAJI leaves for both;
  * both are known adults; a sign shows on both screens for as long as RAJI is on (state.on);
  * no sound reaches the server: each phone turns its own speech into words on the phone and sends only the words;
  * the words live only while the call is on; they are wiped when RAJI stops, when the call ends, or when the summary is made;
  * free tools only: translation is our own LibreTranslate (local_ai), the summary is drawn from the words by rules, no paid service.

Captions (callCaptions, OFF, owner 16 Dec ~21:10) are a third part under the same yes of both. They work without RAJI: what one says is shown to the other as words, nothing is stored.
A phone that can't read speech during a call says so (canHear), and both see whose words are missing. After a no, the same person can't ask for captions again on that call.

Switches, all OFF: rjiOnCall (the master of RAJI's parts), rjiCallTranslate, rjiCallSummary, callCaptions. Each person decides on every call: no answer or "no" keeps RAJI out.

  GET  /rji/call/{cid}              the state both phones draw (the sign, who said yes, which parts)
  POST /rji/call/{cid}/ask          {parts}  I say yes and ask the other person
  POST /rji/call/{cid}/answer       {yes}    the other person's answer
  POST /rji/call/{cid}/stop                  either person, any time
  POST /rji/call/{cid}/words        {text, lang}  words my phone heard from me; translated for the other person when that part is on
  POST /rji/call/{cid}/summary               points and to-dos from the words, kept for both (call_summary.keep when present); words wiped
  GET/PUT /admin/rji/call                    limits the admin sets
"""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["rji"])
NS = "rji_call"
PARTS = ("translate", "summary", "captions")
SW = {"translate": "rjiCallTranslate", "summary": "rjiCallSummary", "captions": "callCaptions"}
for k, needs in (("rjiOnCall", ["rji", "calls"]), ("rjiCallTranslate", ["rji", "rjiOnCall"]), ("rjiCallSummary", ["rji", "rjiOnCall"]), ("callCaptions", ["calls"])):
    BASE["features"].setdefault(k, False); META[k] = ("hush", "vibeloop-rji", "high", needs)
DEFAULTS = {"maxWords": 400, "maxChars": 500}


def config(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "rjiCall")); v = r.value if r and isinstance(r.value, dict) else {}
    return {**DEFAULTS, **{k: v[k] for k in DEFAULTS if type(v.get(k)) is int}}

def _feature(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def _raji(db: Session, u: M.User) -> bool:
    from .rji_ai import on_for
    return bool(on_for(db, u)) and _feature(db, u, "rjiOnCall")

def _call(db: Session, u: M.User, cid: str) -> M.Call:
    if not _raji(db, u) and not _feature(db, u, "callCaptions"): raise HTTPException(404, "Not available")
    c = db.get(M.Call, cid)
    if not c or u.id not in (c.caller_id, c.callee_id): raise HTTPException(404, "Call not found")
    return c

def _other(c: M.Call, u: M.User) -> str: return c.callee_id if u.id == c.caller_id else c.caller_id

def _row(db: Session, cid: str, lock: bool = False):
    return kv_lock(db, NS, cid, {}) if lock else db.get(M.KV, (NS, cid))

def _state(db: Session, c: M.Call, v: dict | None) -> dict:
    v = v or {}; yes = list(v.get("yes") or [])
    on = bool(v.get("on")) and c.status == "answered"
    return {"callId": c.id, "on": on, "askedBy": v.get("askedBy"), "yes": yes, "parts": list(v.get("parts") or []),
            "sign": None if not on else "Captions are on in this call. Both of you said yes. Nothing is kept." if v.get("parts") == ["captions"] else "RAJI is on this call. Both of you said yes. No sound is kept.",
            "noWords": list(v.get("noWords") or []) if on else [],
            "words": len(v.get("words") or [])}

def _send(c: M.Call, evt: dict) -> None:
    from .realtime import publish
    publish([c.caller_id, c.callee_id], {"type": "rjiCall", "callId": c.id, **evt})

def _wipe(v: dict) -> dict: return {**v, "on": False, "words": []}


@router.get("/rji/call/{cid}")
def state(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _call(db, u, cid); r = _row(db, cid)
    return _state(db, c, r.value if r else None)

class AskIn(BaseModel): parts: list[Literal["translate", "summary", "captions"]] = Field(default_factory=list, max_length=3); canHear: bool = True

def _both_ok(db: Session, c: M.Call, u: M.User) -> None:
    from .adult import is_known_adult
    if c.status != "answered": raise HTTPException(409, "RAJI can join only while the call is on")
    if c.media not in ("audio", "video"): raise HTTPException(409, "RAJI joins one-to-one calls only")
    for p in (db.get(M.User, c.caller_id), db.get(M.User, c.callee_id)):
        if not p or not is_known_adult(p): raise HTTPException(403, "RAJI joins calls only when both people are adults")

@router.post("/rji/call/{cid}/ask")
def ask(cid: str, b: AskIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _call(db, u, cid); _both_ok(db, c, u)
    raji = _raji(db, u); other = db.get(M.User, _other(c, u))
    parts = [p for p in dict.fromkeys(b.parts) if _feature(db, u, SW[p]) and (p == "captions" or raji)]
    if "captions" in parts and not _feature(db, other, "callCaptions"):
        if parts == ["captions"]: raise HTTPException(409, "They have captions switched off")
        parts.remove("captions")
    if not raji and not parts: raise HTTPException(404, "Not available")
    r = _row(db, cid, lock=True); no = list((r.value or {}).get("no") or [])
    if "captions" in parts and other.id in no: db.rollback(); raise HTTPException(409, "They said no on this call")
    r.value = {"askedBy": u.id, "yes": [u.id], "parts": parts, "on": False, "words": [], "no": no, "noWords": [] if b.canHear else [u.id]}
    audit(db, u.id, "rji.call.ask", f"{cid} parts={','.join(parts) or 'none'}"); db.commit()
    s = _state(db, c, r.value); _send(c, {"kind": "asked", **s}); return s

class AnswerIn(BaseModel): yes: bool; canHear: bool = True

@router.post("/rji/call/{cid}/answer")
def answer(cid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _call(db, u, cid); r = _row(db, cid, lock=True); v = dict(r.value or {})
    if not v.get("askedBy") or v["askedBy"] == u.id: db.rollback(); raise HTTPException(409, "There is no question waiting for you")
    if b.yes:
        _both_ok(db, c, u); v["yes"] = list(dict.fromkeys([*v.get("yes", []), u.id]))
        if not b.canHear: v["noWords"] = list(dict.fromkeys([*(v.get("noWords") or []), u.id]))
        v["on"] = set(v["yes"]) >= {c.caller_id, c.callee_id}
    else: v = {**_wipe(v), "askedBy": None, "yes": [], "no": list(dict.fromkeys([*(v.get("no") or []), u.id]))}
    r.value = v; audit(db, u.id, "rji.call.answer", f"{cid} {'yes' if b.yes else 'no'}"); db.commit()
    s = _state(db, c, v); _send(c, {"kind": "on" if s["on"] else "declined", **s}); return s

@router.post("/rji/call/{cid}/stop")
def stop(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(M.Call, cid)
    if not c or u.id not in (c.caller_id, c.callee_id): raise HTTPException(404, "Call not found")
    r = _row(db, cid, lock=True); r.value = {**_wipe(dict(r.value or {})), "askedBy": None, "yes": []}
    audit(db, u.id, "rji.call.stop", cid); db.commit()
    s = _state(db, c, r.value); _send(c, {"kind": "stopped", "by": u.id, **s}); return s

def call_ended(db: Session, cid: str) -> None:
    """For calls.py when a call ends: RAJI leaves and the words go. The caller commits."""
    r = db.get(M.KV, (NS, cid))
    if r: r.value = {**_wipe(dict(r.value or {})), "askedBy": None, "yes": []}

def _live(db: Session, c: M.Call) -> tuple:
    r = _row(db, c.id, lock=True); v = dict(r.value or {})
    if not (v.get("on") and c.status == "answered"):
        if v.get("words"): r.value = _wipe(v); db.commit()       # the call ended without a stop: wipe now
        else: db.rollback()
        raise HTTPException(409, "RAJI is not on this call")
    return r, v

class WordsIn(BaseModel): text: str = Field(min_length=1, max_length=2000); lang: str = Field(default="en", max_length=8, pattern=r"^[a-z]{2,3}(-[A-Za-z]{2,4})?$")

@router.post("/rji/call/{cid}/words")
def words(cid: str, b: WordsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _call(db, u, cid); r, v = _live(db, c); cfg = config(db)
    text = " ".join(b.text.split())[: cfg["maxChars"]]
    if "summary" in v.get("parts", []): v["words"] = [*(v.get("words") or []), {"who": u.id, "text": text}][-cfg["maxWords"]:]
    r.value = v; db.commit()
    out = {"who": u.id, "text": text, "lang": b.lang}
    if "translate" in v.get("parts", []):
        from .local_ai import translate_text
        from .rji_ai import settings_of
        other = db.get(M.User, _other(c, u)); want = (settings_of(db, other).get("lang") or "en").split("-")[0]
        if want != b.lang.split("-")[0]:
            try: out["translated"] = translate_text(text, want, b.lang.split("-")[0])["text"]; out["to"] = want
            except HTTPException: out["translated"] = None; out["note"] = "Translation isn't available right now."
    _send(c, {"kind": "words", **out}); return out

TODO = re.compile(r"\b(i will|i'll|we will|we'll|let's|let us|please|remind|send|call (you|me|him|her|them)|pay|book|by (today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|tomorrow|kal|karunga|karungi|bhej)\b", re.I)

def draw(lines: list[dict], most: int = 8) -> tuple[list[str], list[dict]]:
    """Points and to-dos from the call's words, by rules (no model): a to-do is a sentence that promises or asks; points are the longest other sentences, in order."""
    sents = [(x["who"], s.strip()) for x in lines for s in re.split(r"(?<=[.!?।])\s+", x["text"]) if len(s.strip()) >= 12]
    seen, todos, rest = set(), [], []
    for who, s in sents:
        k = s.lower()
        if k in seen: continue
        seen.add(k); (todos if TODO.search(s) else rest).append((who, s))
    keep = sorted(sorted(range(len(rest)), key=lambda i: -len(rest[i][1]))[:most])
    return [rest[i][1] for i in keep], [{"who": w, "text": s} for w, s in todos[:most]]

@router.post("/rji/call/{cid}/summary")
def summary(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _call(db, u, cid); r = _row(db, cid, lock=True); v = dict(r.value or {})
    if "summary" not in (v.get("parts") or []) or not set(v.get("yes") or []) >= {c.caller_id, c.callee_id}: db.rollback(); raise HTTPException(409, "Both people did not say yes to a summary on this call")
    points, todos = draw(v.get("words") or [])
    r.value = _wipe(v)                                                           # the words go now, whatever happens next
    if not (points or todos): db.commit(); return {"points": [], "todos": [], "kept": None, "say": "Not enough was said for a summary."}
    kept = None
    try:
        import importlib; call_summary = importlib.import_module("app.call_summary")  # vibeloop5's keeper, when merged; kept for both people
        kept = call_summary.keep(db, c.id, "Call", False, c.media, c.started_at, max(0, ((c.ended_at or M.now_ms()) - (c.answered_at or c.started_at)) // 1000), [c.caller_id, c.callee_id], points, todos)
    except (ImportError, ValueError): kept = None
    audit(db, u.id, "rji.call.summary", f"{cid} points={len(points)} todos={len(todos)}"); db.commit()
    out = {"points": points, "todos": todos, "kept": kept}; _send(c, {"kind": "summary", **out}); return out


class CfgIn(BaseModel):
    maxWords: int | None = Field(default=None, ge=20, le=2000); maxChars: int | None = Field(default=None, ge=50, le=2000)

@router.get("/admin/rji/call")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    return {**config(db), "switches": {k: resolve(db)["features"].get(k) is True for k in ("rjiOnCall", "rjiCallTranslate", "rjiCallSummary", "callCaptions")},
            "note": "RAJI joins only after both people say yes on that call; adults only; no sound reaches the server; the words are wiped when RAJI stops, the call ends or the summary is made."}

@router.put("/admin/rji/call")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    row = kv_lock(db, "settings", "rjiCall", {}); v = dict(row.value or {})
    for k in DEFAULTS:
        if getattr(b, k) is not None: v[k] = getattr(b, k)
    row.value = v; audit(db, staff.handle, "rji.call.config", ",".join(f"{k}={v[k]}" for k in DEFAULTS if k in v)); db.commit(); return admin_get(db)


from . import calls as _calls  # noqa: E402  calls runs this when a call ends; calls never imports this module back
_calls.PLUGINS.setdefault("ended", []).append(call_ended)
