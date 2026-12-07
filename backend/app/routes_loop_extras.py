"""Loop extras (Creator PRD, vlq #224): features on top of the existing server Loops (models.Loop, main.py /loops).
Switch features.loopExtras (OFF by default). No migration: everything lives in KV ns "loopx", keyed per Loop.

  PRD-019 private Q&A on a draft
    POST /loops/{id}/questions {version, text}        a member asks (max 20 open per member per Loop)
    GET  /loops/{id}/questions                         owner: all · member: their own + answered ones (asker hidden)
    POST /loops/{id}/questions/{qid}/answer {text}     owner
  PRD-028 a member's private note on a draft (only that member can ever read it; the owner never sees it)
    GET/PUT /loops/{id}/my-note {text}
  PRD-033 exit interview: a member leaves, optionally saying why
    POST /loops/{id}/leave {reason, note}              reason ∈ EXIT_REASONS; the owner sees only counts + notes, no names
    GET  /loops/{id}/exits                             owner
  PRD-032 thank specific fans later
    POST /loops/{id}/thanks {memberIds, message}       owner → a notice to each current member named (≤ 50 a day)
  PRD-012 private insights report        GET /loops/{id}/report[?format=csv]   owner
  PRD-021 member activity heatmap        GET /loops/{id}/heatmap               owner; reactions by IST weekday × hour
  PRD-008 persona cards (rules) · PRD-014 kudos (no money value) · PRD-022 resend improved version · PRD-027 highlights ·
  PRD-034 reactions by writing system — see part 2 below.
  PRD-036 request to join themed Loops
    PUT  /loops/{id}/join {open, theme}                owner opens/closes requests
    GET  /loops-open?theme=                            open Loops with room left (title, theme, owner handle)
    POST /loops/{id}/join-requests {note}              one pending request per person; not blocked users, not teens
    GET  /loops/{id}/join-requests                     owner
    POST /loops/{id}/join-requests/{uid} {approve}     owner; approving adds the member if the Loop has room"""
import csv, io, time
from fastapi import APIRouter, Depends, HTTPException, Body, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .ratelimit import write_limit
from .security import current_user, audit

BASE["features"].setdefault("loopExtras", False)
router = APIRouter()
EXIT_REASONS = ("too_many", "not_relevant", "no_time", "privacy", "other")
IST = 19800


def _gate(db, u):
    from .realtime import feature
    if not feature(db, u, "loopExtras"): raise HTTPException(404, "Not available")


def _kv(db, kind, lid, default):
    r = db.get(M.KV, ("loopx", f"{kind}:{lid}"))
    return r.value if r and r.value is not None else default


def _locked_kv(db, kind, lid, default):
    """For whoever writes it back: the row's lock, read again (an erasure takes people out of it). After the people and the Loop."""
    r = db.get(M.KV, ("loopx", f"{kind}:{lid}"), with_for_update=True, populate_existing=True)
    return r.value if r and r.value is not None else default

def _put(db, kind, lid, value):
    r = db.get(M.KV, ("loopx", f"{kind}:{lid}"))
    if r: r.value = value
    else: db.add(M.KV(ns="loopx", key=f"{kind}:{lid}", value=value))
    db.flush()


def live_members(l: M.Loop) -> list:
    """Whoever is in it now. PRD-025: a gift whose time is up is left out wherever the members are read; the row itself is cleaned by the next writer, under its lock."""
    now = M.now_ms(); return [m for m in (l.members or []) if not m.get("giftUntil") or m["giftUntil"] > now]

def people_first(db, *people: str) -> None:
    """Their rows before the Loop's and before any row that names them, and read again: one of them may have been erased while this waited."""
    if ids := sorted({x for x in people if x}): db.scalars(select(M.User).where(M.User.id.in_(ids)).order_by(M.User.id).with_for_update(read=True, key_share=True).execution_options(populate_existing=True)).all()

def lock_loop(db, l: M.Loop, *people: str) -> M.Loop:
    """members is one JSON, written whole: whoever changes it holds the Loop's row and has read it again. What is pending on the session is written first.
    people: whoever gets a Notice while the Loop is held: their rows first (an erasure holds the person and then wants what is theirs)."""
    db.flush(); people_first(db, *people); db.refresh(l, with_for_update=True)
    if len(now := live_members(l)) != len(l.members or []): l.members = now
    return l

AGE = "Loops are for people aged 18 and over"
def why_not_join(db, l: M.Loop, x: M.User | None) -> str | None:
    """ONE rule for every way into a Loop (code, request, gift): None, or a word for the code that asks (never shown as it is: it would say who blocked whom)."""
    from .adult import is_known_adult, is_minor
    from .v2common import blocked_between
    o = db.get(M.User, l.owner_id)
    from .leaving import gone_for
    if gone_for(None, o) or gone_for(None, x): return "gone"
    if x.id == l.owner_id: return "owner"
    if blocked_between(db, x.id, o.id): return "blocked"
    if is_minor(x): return "minor"
    if l.status != "testing": return "closed"
    if x.id in _members(l): return "member"
    if len(live_members(l)) >= l.size_limit: return "full"
    return None if is_known_adult(x) else "age"      # nobody knows it: the last question, and only for who comes new. Members stay.

def add_member(l: M.Loop, x: M.User, **more) -> None: l.members = [*(l.members or []), {"id": x.id, "name": x.name, "hue": x.hue, "joinedAt": M.now_ms(), **more}]


def forget_member(db, uid: str) -> None:
    """An erasure (the person is held): their seat, with the copied name, goes from every Loop, one after the other in the order of the ids, each taken and read again."""
    from sqlalchemy import String, cast
    for i in sorted(db.scalars(select(M.Loop.id).where(cast(M.Loop.members, String).contains(uid, autoescape=True)))):
        l = db.get(M.Loop, i)
        if not l: continue
        lock_loop(db, l); now = [m for m in l.members or [] if not (isinstance(m, dict) and m.get("id") == uid)]
        if now != (l.members or []): l.members = now

def _loop(db, lid) -> M.Loop:
    l = db.get(M.Loop, lid)
    if not l: raise HTTPException(404, "Loop not found")
    return l


def _members(l): return [m["id"] for m in live_members(l)]
def inside(db, l, uid: str) -> bool:
    """A member who may still use this Loop: nobody has blocked the other since. (Leaving always works.)"""
    from .v2common import blocked_between
    return uid in _members(l) and not blocked_between(db, uid, l.owner_id)


def _owner(db, u, lid):
    _gate(db, u); l = _loop(db, lid)
    if l.owner_id != u.id: raise HTTPException(404, "Loop not found")
    return l


def _member(db, u, lid):
    _gate(db, u); l = _loop(db, lid)
    if not inside(db, l, u.id): raise HTTPException(403, "Only Loop members can do this")
    return l


def _clean(t, lo, hi, what):
    t = (t or "").strip()
    if not lo <= len(t) <= hi: raise HTTPException(400, f"{what} must be {lo}–{hi} characters")
    return t


def _said(db, u, *texts):
    """What another person will read: the same safety rules as a post. Before any lock, because a refusal ends the transaction."""
    from .safety_rules import check
    check(db, u, "glow", " ".join(str(t) for t in texts if t))


def _held_member(db, u, l: M.Loop, *people: str) -> None:
    """Takes the Loop and asks again: one may have left, or been erased, while this waited."""
    lock_loop(db, l, *people)
    if u.id not in _members(l): raise HTTPException(403, "Only Loop members can do this")


def _notice(db, uid, title, body, lid):
    db.add(M.Notice(user_id=uid, kind="loop", title=title, body=body, route="LoopDetail", params={"id": lid}))


# ---- PRD-019 private Q&A ----
@router.post("/loops/{lid}/questions")
def ask(lid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = _member(db, u, lid); _said(db, u, b.get("text")); _held_member(db, u, l, u.id, l.owner_id); qs = _locked_kv(db, "qa", lid, {"items": []})["items"]
    v = str(b.get("version") or "A")
    if v not in [d.get("version") for d in l.drafts]: raise HTTPException(400, "Unknown version")
    if sum(1 for q in qs if q["by"] == u.id and not q.get("answer")) >= 20: raise HTTPException(429, "You have 20 open questions on this Loop")
    q = {"id": M.nid("lq"), "by": u.id, "version": v, "text": _clean(b.get("text"), 3, 500, "Question"), "at": M.now_ms(), "answer": None}
    _put(db, "qa", lid, {"items": [*qs, q][-500:]})
    if not l.silent: _notice(db, l.owner_id, "New question on your Loop", q["text"][:120], lid)
    db.commit(); return q


@router.get("/loops/{lid}/questions")
def questions(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); l = _loop(db, lid); qs = _kv(db, "qa", lid, {"items": []})["items"]
    if l.owner_id == u.id: return {"items": qs}
    if not inside(db, l, u.id): raise HTTPException(404, "Loop not found")
    return {"items": [{**q, "by": "me" if q["by"] == u.id else None} for q in qs if q["by"] == u.id or q.get("answer")]}


@router.post("/loops/{lid}/questions/{qid}/answer")
def answer(lid: str, qid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = _owner(db, u, lid); _said(db, u, b.get("text")); lock_loop(db, l, u.id, *(q["by"] for q in _kv(db, "qa", lid, {"items": []})["items"] if q["id"] == qid))
    qs = [dict(q) for q in _locked_kv(db, "qa", lid, {"items": []})["items"]]
    q = next((q for q in qs if q["id"] == qid), None)
    if not q: raise HTTPException(404, "Question not found")
    q["answer"] = _clean(b.get("text"), 1, 1000, "Answer"); q["answeredAt"] = M.now_ms()
    _put(db, "qa", lid, {"items": qs})
    if q["by"] in _members(l): _notice(db, q["by"], "The creator answered your question", q["answer"][:120], lid)
    db.commit(); return q


# ---- PRD-028 private member note ----
@router.get("/loops/{lid}/my-note")
def my_note(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _member(db, u, lid); return _kv(db, "note", f"{lid}:{u.id}", {"text": "", "at": None})


@router.put("/loops/{lid}/my-note")
def put_note(lid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _member(db, u, lid); t = (b.get("text") or "").strip()[:2000]
    v = {"text": t, "at": M.now_ms()}; _put(db, "note", f"{lid}:{u.id}", v); db.commit(); return v


# ---- PRD-033 exit interview ----
@router.post("/loops/{lid}/leave")
def leave(lid: str, b: dict = Body(default={}), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); l = _loop(db, lid)
    if u.id not in _members(l): raise HTTPException(403, "Only Loop members can do this")      # also across a block
    if l.owner_id == u.id: raise HTTPException(400, "The creator can't leave their own Loop")
    reason = b.get("reason"); _said(db, u, b.get("note") if reason else None); lock_loop(db, l)   # without a reason the note isn't kept
    if reason is not None and reason not in EXIT_REASONS: raise HTTPException(400, "Unknown reason")
    l.members = [m for m in l.members if m["id"] != u.id]
    if reason:
        ex = _locked_kv(db, "exits", lid, {"items": []})["items"]
        _put(db, "exits", lid, {"items": [*ex, {"reason": reason, "note": (b.get("note") or "").strip()[:300], "at": M.now_ms()}][-500:]})
    audit(db, u.handle, "loop.leave", lid); db.commit(); return {"ok": True}


@router.get("/loops/{lid}/exits")
def exits(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _owner(db, u, lid); ex = _kv(db, "exits", lid, {"items": []})["items"]
    return {"counts": {r: sum(1 for e in ex if e["reason"] == r) for r in EXIT_REASONS}, "notes": [e["note"] for e in ex if e["note"]][-50:]}


# ---- PRD-032 thank fans ----
@router.post("/loops/{lid}/thanks")
def thanks(lid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = _owner(db, u, lid); msg = _clean(b.get("message"), 2, 300, "Message"); _said(db, u, msg)
    ids = [i for i in dict.fromkeys(b.get("memberIds") or []) if i != u.id and inside(db, l, i)]
    lock_loop(db, l, u.id, *ids); ids = [i for i in ids if i in _members(l)]
    if not ids: raise HTTPException(400, "Pick at least one current member")
    day = time.strftime("%Y%m%d", time.gmtime(time.time() + IST)); cnt = _locked_kv(db, "thanks", f"{u.id}:{day}", {"n": 0})
    if cnt["n"] + len(ids) > 50: raise HTTPException(429, "You can thank up to 50 people a day")
    for i in ids: _notice(db, i, f"{u.name or u.handle} thanked you", msg, lid)
    _put(db, "thanks", f"{u.id}:{day}", {"n": cnt["n"] + len(ids)}); audit(db, u.handle, "loop.thanks", f"{lid} {len(ids)}"); db.commit()
    return {"sent": len(ids)}


# ---- PRD-012 report / PRD-021 heatmap ----
def _by_words(items): return sorted(items, key=lambda x: (x["version"], x["kind"], x["text"]))   # not in the order they came: that would tell who wrote an anonymous one

def _reactions(db, lid): return db.scalars(select(M.Reaction).where(M.Reaction.loop_id == lid)).all()


@router.get("/loops/{lid}/report")
def report(lid: str, format: str = Query("json", pattern="^(json|csv)$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = _owner(db, u, lid); rs = _reactions(db, lid)
    from .score import loop_score
    by = {}
    for r in rs: by.setdefault(r.version, {}).setdefault(r.kind, 0); by[r.version][r.kind] += 1
    out = {"loop": {"id": l.id, "title": l.title, "status": l.status, "members": len(live_members(l))},
           "score": loop_score(l, rs), "versions": {d.get("version"): {"title": d.get("title"), "reactions": by.get(d.get("version"), {}),
                                                                      "score": loop_score(l, rs, d.get("version"))} for d in l.drafts},
           "comments": _by_words([{"version": r.version, "kind": r.kind, "text": r.text} for r in rs if r.text])[:200],
           "questions": len(_kv(db, "qa", lid, {"items": []})["items"]), "exits": exits(lid, u, db)["counts"]}
    if format == "json": return out
    s = io.StringIO(); w = csv.writer(s); w.writerow(["version", "kind", "count"])
    for v, ks in by.items():
        for k, n in ks.items(): w.writerow([v, k, n])
    return PlainTextResponse(s.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="loop-{l.id}.csv"'})


@router.get("/loops/{lid}/heatmap")
def heatmap(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _owner(db, u, lid); grid = [[0] * 24 for _ in range(7)]
    for r in _reactions(db, lid):
        if r.anonymous: continue   # its hour would tell whose it is
        t = time.gmtime(r.at / 1000 + IST); grid[t.tm_wday][t.tm_hour] += 1
    return {"timezone": "Asia/Kolkata", "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "grid": grid}


# ---- PRD-036 request to join ----
@router.put("/loops/{lid}/join")
def set_join(lid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    lock_loop(db, _owner(db, u, lid)); cur = _locked_kv(db, "join", lid, {"open": False, "theme": "", "requests": []})
    cur = {**cur, "open": bool(b.get("open")), "theme": (b.get("theme") or "").strip()[:40]}
    _put(db, "join", lid, cur); db.commit(); return {"open": cur["open"], "theme": cur["theme"]}


@router.get("/loops-open")  # not /loops/open: main.py's /loops/{loop_id} would catch it
def open_loops(theme: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    _gate(db, u); out = []
    rows = db.execute(select(M.KV.value, M.Loop, M.User).join(M.Loop, M.Loop.id == func.substr(M.KV.key, 6)).outerjoin(M.User, M.User.id == M.Loop.owner_id)
                      .where(M.KV.ns == "loopx", M.KV.key.like("join:%"), M.KV.value["open"].as_string().in_(("true", "1")), M.Loop.status == "testing"))      # "1": SQLite's true
    for v, l, o in rows:
        if len(out) == 100: break
        if theme and theme.lower() not in (v.get("theme") or "").lower(): continue
        if len(live_members(l)) >= l.size_limit or gone_for(u, o): continue
        out.append({"id": l.id, "title": l.title, "theme": v.get("theme"), "owner": o.handle if o else None, "room": l.size_limit - len(live_members(l))})
    return {"items": out}


@router.post("/loops/{lid}/join-requests")
def request_join(lid: str, b: dict = Body(default={}), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); l = _loop(db, lid); _said(db, u, b.get("note")); people_first(db, u.id, l.owner_id); cur = _locked_kv(db, "join", lid, {"open": False, "theme": "", "requests": []})
    if u.suspended or (u.settings or {}).get("deletedAt"): db.rollback(); raise HTTPException(401, "This account has been deleted")
    if not cur.get("open") or l.status != "testing": raise HTTPException(409, "This Loop isn't taking requests")
    if u.id == l.owner_id or u.id in _members(l): raise HTTPException(409, "You're already in this Loop")
    from .routes_trust import is_teen
    if is_teen(u): raise HTTPException(403, "Not available for teen accounts")
    from .v2common import blocked_between
    if blocked_between(db, u.id, l.owner_id): raise HTTPException(404, "Loop not found")
    from .adult import need_adult; need_adult(u, AGE)
    if any(r["uid"] == u.id and r["status"] == "pending" for r in cur["requests"]): raise HTTPException(409, "You already asked to join")
    cur = {**cur, "requests": [*cur["requests"], {"uid": u.id, "note": (b.get("note") or "").strip()[:200], "status": "pending", "at": M.now_ms()}][-300:]}
    _put(db, "join", lid, cur); _notice(db, l.owner_id, "Someone asked to join your Loop", f"@{u.handle}", lid); db.commit()
    return {"status": "pending"}


@router.get("/loops/{lid}/join-requests")
def join_requests(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import hidden_from
    _owner(db, u, lid); cur = _kv(db, "join", lid, {"requests": []}); out = []
    for r in cur.get("requests", []):
        x = db.get(M.User, r["uid"])
        if hidden_from(u, x): continue
        out.append({**r, "handle": x.handle if x else None, "name": x.name if x else None})
    return {"items": out, "open": bool(cur.get("open")), "theme": cur.get("theme") or ""}


@router.post("/loops/{lid}/join-requests/{uid}")
def decide(lid: str, uid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = lock_loop(db, _owner(db, u, lid), u.id, uid); cur = _locked_kv(db, "join", lid, {"open": False, "theme": "", "requests": []})
    reqs = [dict(r) for r in cur["requests"]]; r = next((r for r in reqs if r["uid"] == uid and r["status"] == "pending"), None)
    if not r: raise HTTPException(404, "No pending request")
    ok = bool(b.get("approve"))
    if ok:
        x = db.get(M.User, uid); why = why_not_join(db, l, x)
        if why == "full": raise HTTPException(409, "This Loop is full")
        if why == "closed": raise HTTPException(409, "This Loop isn't taking members")
        if why not in (None, "member"): raise HTTPException(404, "User not found")   # gone, blocked or otherwise not possible since they asked
        if why is None: add_member(l, x)
    r["status"] = "approved" if ok else "declined"; _put(db, "join", lid, {**cur, "requests": reqs})
    _notice(db, uid, "You're in the Loop" if ok else "Your request to join wasn't accepted", l.title if ok else "", lid)
    audit(db, u.handle, "loop.join." + r["status"], f"{lid} {uid}"); db.commit(); return {"status": r["status"]}


# ================= part 2 (PRD-008 / 014 / 022 / 027 / 034) =================
from .text_script import script_lang  # noqa: E402,F401  (shared with creator tools)


def _names(db, l):
    from .leaving import Leaving
    ms = live_members(l); away = Leaving(db).load(m["id"] for m in ms); return {m["id"]: m.get("name") for m in ms if m["id"] not in away}


# PRD-008 fan persona cards — from what members actually did in this Loop (rules shown, not a model)
@router.get("/loops/{lid}/personas")
def personas(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = _owner(db, u, lid); rs = _reactions(db, lid); names = _names(db, l); out = []
    for mid, name in names.items():
        mine = [r for r in rs if r.member_id == mid and not r.anonymous];   # what was said without a name isn't put beside one
        kinds = {k: sum(1 for r in mine if r.kind == k) for k in ("share", "work", "forme", "skip")}
        words = sum(len((r.text or "").split()) for r in mine)
        if not mine: p, why = "Quiet", "no reaction with their name yet"
        elif words >= 12 * len(mine): p, why = "Thoughtful critic", "writes detailed notes"
        elif kinds["share"] + kinds["forme"] >= max(1, len(mine)) * 0.7: p, why = "Champion", "mostly shares or says it's for them"
        elif kinds["skip"] >= len(mine) * 0.5: p, why = "Tough crowd", "skips half or more"
        else: p, why = "Fixer", "asks for changes"
        out.append({"memberId": mid, "name": name, "persona": p, "because": why, "reactions": len(mine), "kinds": kinds})
    return {"items": out, "method": "rules on this Loop's reactions only"}


# PRD-014 reward helpful feedback — kudos points, not money (no wallet, no payout)
@router.post("/loops/{lid}/kudos")
def kudos(lid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = _owner(db, u, lid); rid = str(b.get("reactionId") or "")
    r = db.get(M.Reaction, rid)
    if not r or r.loop_id != lid: raise HTTPException(404, "Reaction not found")
    lock_loop(db, l, u.id, r.member_id); r = db.get(M.Reaction, rid, populate_existing=True)   # asked after the wait: the member may have left or been erased
    if not r or (r.member_id not in _members(l) and not r.anonymous): raise HTTPException(404, "Reaction not found")
    gone = not inside(db, l, r.member_id)   # an anonymous one is answered the same: a 404 after somebody left would tell whose it was
    given = _locked_kv(db, "kudos", lid, {"reactions": []})
    if rid in given["reactions"]: raise HTTPException(409, "Already given")
    _put(db, "kudos", lid, {"reactions": [*given["reactions"], rid][-1000:]})
    if gone: db.commit(); return {"ok": True}
    tot = _locked_kv(db, "kudosu", r.member_id, {"points": 0}); _put(db, "kudosu", r.member_id, {"points": tot["points"] + 1})
    _notice(db, r.member_id, "Your feedback helped", f"{u.name or u.handle} gave you kudos for your note on “{l.title}”", lid)
    db.commit(); return {"points": tot["points"] + 1} if not r.anonymous else {"ok": True}   # a person's total would tell who it is


@router.get("/me/loop-kudos")
def my_kudos(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); return {"points": _kv(db, "kudosu", u.id, {"points": 0})["points"], "note": "Kudos are thanks from creators — they have no money value"}


# PRD-022 one-click resend of an improved version: replace a version's draft, clear its reactions (kept in history), tell members
@router.post("/loops/{lid}/resend")
def resend(lid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = _owner(db, u, lid); v = str(b.get("version") or "")
    if l.status != "testing": raise HTTPException(409, "Reopen the Loop for testing first")
    if v not in [d.get("version") for d in l.drafts]: raise HTTPException(400, "Unknown version")
    draft = b.get("draft") or {}
    if not isinstance(draft, dict) or len(str(draft)) > 4000: raise HTTPException(400, "Draft too large")
    _said(db, u, *(draft.get(k) for k in ("title", "hook", "caption")), b.get("note"))
    lock_loop(db, l, u.id, *(r.member_id for r in _reactions(db, lid) if r.version == v))
    if l.status != "testing": raise HTTPException(409, "Reopen the Loop for testing first")
    from .serial import reactor, said_at
    old = [r for r in _reactions(db, lid) if r.version == v]
    hist = _locked_kv(db, "resends", lid, {"items": []})["items"]
    hist = [*hist, {"version": v, "at": M.now_ms(), "note": (b.get("note") or "").strip()[:300],
                    "previous": next((d for d in l.drafts if d.get("version") == v), {}),
                    "reactions": [{"memberId": reactor(r), "kind": r.kind, "text": r.text, "at": said_at(l, r)} for r in old]}][-50:]
    _put(db, "resends", lid, {"items": hist})
    for r in old: db.delete(r)
    allowed = {k: draft[k] for k in ("title", "hook", "caption", "hue", "durationSec", "synthetic") if k in draft}
    l.drafts = [({**d, **allowed} if d.get("version") == v else d) for d in l.drafts]
    for mid in {r.member_id for r in old}: _notice(db, mid, f"Version {v} was improved", (b.get("note") or "Take another look")[:120], lid)
    audit(db, u.handle, "loop.resend", f"{lid} {v}"); db.commit()
    return {"version": v, "cleared": len(old), "round": sum(1 for h in hist if h["version"] == v) + 1}


# PRD-027 private highlight reel of the best reactions (owner only; anonymous ones stay anonymous)
@router.get("/loops/{lid}/highlights")
def highlights(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = _owner(db, u, lid); names = _names(db, l); rank = {"forme": 3, "share": 2, "work": 1, "skip": 0}
    rs = sorted([r for r in _reactions(db, lid) if (r.text or "").strip()], key=lambda r: (rank.get(r.kind, 0), len(r.text), r.text), reverse=True)[:12]
    return {"items": [{"version": r.version, "kind": r.kind, "text": r.text, "by": None if r.anonymous else names.get(r.member_id), "at": None if r.anonymous else r.at} for r in rs], "kudos": _kv(db, "kudos", lid, {"reactions": []})["reactions"]}


# PRD-034 reactions in many languages inside one Loop: counts per script + filter
@router.get("/loops/{lid}/languages")
def languages(lid: str, lang: str = Query("", max_length=8), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _owner(db, u, lid); rs = [r for r in _reactions(db, lid) if (r.text or "").strip()]; counts = {}
    for r in rs: k = script_lang(r.text); counts[k] = counts.get(k, 0) + 1
    items = [{"version": r.version, "kind": r.kind, "text": r.text, "lang": script_lang(r.text)} for r in rs if not lang or script_lang(r.text) == lang]
    return {"counts": counts, "items": _by_words(items)[:200], "method": "writing system of each note (no translation)"}



# ================= part 3 (PRD-025 gift access, PRD-053 thumbnail test) =================
#   POST /loops/{id}/gift {handle, hours: 24|72|168}   owner; OFFERS temporary access (7 days to answer). Nobody is put into a Loop:
#   GET  /me/loop-offers                          the offers waiting for me
#   POST /loops/{id}/gift/accept · /gift/decline       the person offered it; from accepting on the hours count, and they end by themselves
#   POST /loops/{id}/thumbnails {urls: [2–3 own /media images]}   owner; replaces the current test
#   POST /loops/{id}/thumbnails/vote {index}           a member, once per test
#   GET  /loops/{id}/thumbnails                        everyone in the Loop sees options; the owner also sees votes
OFFER_MS, QUIET_MS = 7 * 86_400_000, 14 * 86_400_000      # a week to answer; after a no or a silence nothing is offered again for a while
def _offers(db, lid, lock: bool = False) -> list: return [o for o in (_locked_kv if lock else _kv)(db, "gifts", lid, {"items": []}).get("items", []) if isinstance(o, dict) and o.get("at", 0) > M.now_ms() - QUIET_MS]

def my_offers(db, uid: str) -> list[dict]:
    """For one's own export."""
    return [{"loop": k.key[6:], "hours": o.get("hours"), "at": o.get("at"), "declined": bool(o.get("no"))} for k in db.scalars(select(M.KV).where(M.KV.ns == "loopx", M.KV.key.like("gifts:%"))) for o in ((k.value or {}).get("items") or []) if isinstance(o, dict) and o.get("uid") == uid] + [{"loop": k.key[8:], "supporter": True, "until": k.value[uid]} for k in db.scalars(select(M.KV).where(M.KV.ns == "creator", M.KV.key.like("loopinv:%"))) if isinstance(k.value, dict) and uid in k.value]

@router.get("/me/loop-offers")
def offers_for_me(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Offers waiting for my answer: the person offered one isn't in the Loop yet, so they can't open it to answer."""
    from sqlalchemy import String, cast
    _gate(db, u); out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == "loopx", M.KV.key.like("gifts:%"), cast(M.KV.value, String).contains(u.id, autoescape=True))):
        o = next((o for o in (r.value or {}).get("items") or [] if isinstance(o, dict) and o.get("uid") == u.id and not o.get("no") and o.get("at", 0) > M.now_ms() - OFFER_MS), None)
        l = db.get(M.Loop, r.key[6:]) if o else None
        if not l or why_not_join(db, l, u) not in (None, "full"): continue
        x = db.get(M.User, l.owner_id); out.append({"id": l.id, "title": l.title, "hours": o["hours"], "from": {"handle": x.handle, "name": x.name}})
    return {"items": out}

@router.post("/loops/{lid}/gift")
def gift(lid: str, b: dict = Body(...), u: M.User = Depends(write_limit("friend_request")), db: Session = Depends(get_db)):
    l = _owner(db, u, lid); hrs = b.get("hours", 24)
    if hrs not in (24, 72, 168): raise HTTPException(400, "hours: 24, 72 or 168")
    h = str(b.get("handle", "")).strip(); h = h if h.startswith("@") else "@" + h
    x = db.scalar(select(M.User).where(M.User.handle == h)); lock_loop(db, l, u.id, x.id if x else ""); why = why_not_join(db, l, x)
    if why == "member": raise HTTPException(409, "Already in this Loop")
    if why == "full": raise HTTPException(409, "This Loop is full")
    if why == "closed": raise HTTPException(409, "This Loop isn't taking members")
    if why: raise HTTPException(404, "User not found")
    items = _offers(db, lid, True)
    if not any(o["uid"] == x.id for o in items):   # offered already, said no or said nothing: for two weeks no second notice, and the same answer (nobody has to explain a no)
        if len(items) >= 50: raise HTTPException(409, "Too many open offers. Wait for answers first.")
        _put(db, "gifts", lid, {"items": [*items, {"uid": x.id, "hours": hrs, "at": M.now_ms()}]})
        _notice(db, x.id, f"{u.name or u.handle} offers you access to a Loop", f"For {hrs} hours from when you accept. You can say no; you are not in it yet.", lid)
        audit(db, u.handle, "loop.gift", f"{lid} {x.handle} {hrs}h")
    db.commit(); return {"offered": True, "hours": hrs}

@router.post("/loops/{lid}/gift/{answer}")
def gift_answer(lid: str, answer: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if answer not in ("accept", "decline"): raise HTTPException(404, "Not found")
    _gate(db, u); l = _loop(db, lid); lock_loop(db, l, u.id, l.owner_id); items = _offers(db, lid, True); o = next((x for x in items if x["uid"] == u.id and not x.get("no") and x["at"] > M.now_ms() - OFFER_MS), None); why = why_not_join(db, l, u)
    if o and answer == "accept" and why == "age": db.rollback(); from .adult import need_adult; need_adult(u, AGE)
    if not o or (answer == "accept" and why not in (None, "full")): db.rollback(); raise HTTPException(404, "This offer isn't valid any more")
    if answer == "accept":
        if why == "full": raise HTTPException(409, "This Loop is full")
        add_member(l, u, giftUntil=M.now_ms() + o["hours"] * 3_600_000); _notice(db, l.owner_id, "Someone accepted your Loop gift", u.handle, lid)
    _put(db, "gifts", lid, {"items": [x for x in items if x["uid"] != u.id] + ([{"uid": u.id, "at": M.now_ms(), "no": True}] if answer == "decline" else [])}); audit(db, u.handle, f"loop.gift_{answer}", lid); db.commit()
    return {"joined": answer == "accept"}


@router.post("/loops/{lid}/thumbnails")
def thumb_test(lid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = _owner(db, u, lid); urls = b.get("urls") or []
    if not isinstance(urls, list) or not 2 <= len(urls) <= 3: raise HTTPException(400, "Give 2 or 3 thumbnails")
    for x in urls:
        mf = db.get(M.MediaFile, str(x)[7:].split(".")[0]) if str(x).startswith("/media/") else None
        if not mf or mf.owner_id != u.id: raise HTTPException(400, "Use your own uploaded images")
    t = {"id": M.nid("th"), "urls": urls, "votes": {}, "at": M.now_ms()}; _put(db, "thumb", lid, t); db.commit(); return {"id": t["id"], "urls": urls}


@router.post("/loops/{lid}/thumbnails/vote")
def thumb_vote(lid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _held_member(db, u, _member(db, u, lid), u.id); t = _locked_kv(db, "thumb", lid, None)
    if not t: raise HTTPException(404, "No thumbnail test")
    i = b.get("index")
    if not isinstance(i, int) or not 0 <= i < len(t["urls"]): raise HTTPException(400, "Pick one of the options")
    if u.id in t["votes"]: raise HTTPException(409, "You already voted")
    t = {**t, "votes": {**t["votes"], u.id: i}}; _put(db, "thumb", lid, t); db.commit(); return {"ok": True}


@router.get("/loops/{lid}/thumbnails")
def thumbs(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); l = _loop(db, lid)
    if u.id != l.owner_id and u.id not in _members(l): raise HTTPException(404, "Loop not found")
    t = _kv(db, "thumb", lid, None)
    if not t: return {"test": None}
    from .media_links import links
    out = {"id": t["id"], "urls": links(db, t["urls"], l.owner_id), "myVote": t["votes"].get(u.id)}
    if u.id == l.owner_id: out["votes"] = [sum(1 for v in t["votes"].values() if v == i) for i in range(len(t["urls"]))]
    return {"test": out}
