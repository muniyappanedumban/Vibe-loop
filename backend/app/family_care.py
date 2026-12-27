"""Medicine and home check (ideas26 #7 elderCare, needs Elder Mode) and the Grandparents' story book (#21 storyBook). Both OFF.
  GET|PUT /me/elder/care {meds, watchers, tellLate} · POST /me/elder/took {medId, time} · POST /me/elder/home      the older person's own; only they fill it in and pick who is told
  GET /family/elders                                 what the people who picked me let me see: which hours are ticked, home or not. Never the name of a medicine
  GET|PUT /me/story {on, family} · PUT|DELETE /me/story/pages/{n} {audio?, text?}      one question a week; the answer in their own voice
  GET /story/{uid}                                   only for the family they picked; the pages in order, ready to print
  GET|PUT /admin/story-questions {items, reason}
The phone reminds by itself, also without a network. LoopVib gives no medical advice and never changes an hour. Names of medicines and written answers are kept encrypted.
KV eldercare {uid}; eldertook {uid}:{day}:{med}:{hhmm}; elderhome {uid}; storybook {uid} {on, family, start, asked}; storypage {uid}:{n}."""
import re
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .crypto_store import decrypt, encrypt
from .db import get_db
from .kvutil import insert_once, kv_lock, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

CARE, STORY, C, T, HOME, B, P = "elderCare", "storyBook", "eldercare", "eldertook", "elderhome", "storybook", "storypage"
router = APIRouter(tags=["family-care"]); WEEK = 7 * N.DAY

def _now() -> datetime: return datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)      # India


# ---------------------------------------------------------------- medicine and home
def _need(db: Session, u: M.User) -> None: N.need(db, u, "elderMode"); N.need(db, u, CARE)

def _friends(db: Session, u: M.User, ids: list[str]) -> list[str]:
    from .leaving import gone_for
    from .v2common import are_friends
    return [i for i in ids if (o := db.get(M.User, i)) and not gone_for(u, o) and are_friends(db, u.id, i)]

def _day(db: Session, uid: str, v: dict, day: str) -> list[dict]:
    took = {r.key: r.value for r in N.many(db, T, f"{uid}:{day}:")}
    return sorted(({"medId": m["id"], "time": t, "took": (took.get(f"{uid}:{day}:{m['id']}:{t.replace(':', '')}") or {}).get("at")} for m in v.get("meds") or [] for t in m["times"]), key=lambda x: x["time"])

def _home(db: Session, uid: str) -> int | None: at = N.get(db, HOME, uid).get("at"); return at if at and at > M.now_ms() - N.DAY else None

@router.get("/me/elder/care")
def care(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); v = N.get(db, C, u.id); names = {m["id"]: decrypt(m["name"]) for m in v.get("meds") or []}
    return {"meds": [{"id": m["id"], "name": names[m["id"]], "times": m["times"]} for m in v.get("meds") or []], "watchers": [N.person(db, i) for i in _friends(db, u, v.get("watchers") or [])], "tellLate": bool(v.get("tellLate")),
            "today": [{**x, "name": names[x["medId"]]} for x in _day(db, u.id, v, N.today())], "homeAt": _home(db, u.id), "lateMinutes": N.count(db, u, "limits.elderLateMinutes", 45, 10, 240)}

class Med(BaseModel): id: str | None = Field(None, max_length=40); name: str = Field(min_length=1, max_length=60); times: list[str] = Field(min_length=1, max_length=8)
class CareIn(BaseModel): meds: list[Med] | None = Field(None, max_length=20); watchers: list[str] | None = Field(None, max_length=4); tellLate: bool | None = None

@router.put("/me/elder/care")
def put_care(b: CareIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _need(db, u); r = kv_lock(db, C, u.id, {}); v = dict(r.value or {})
    if b.meds is not None:
        have = {m["id"] for m in v.get("meds") or []}
        if any(not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t) for m in b.meds for t in m.times): db.rollback(); raise HTTPException(422, "An hour looks like 08:00")
        v["meds"] = [{"id": m.id if m.id in have else M.nid("md"), "name": encrypt(N.words(m.name)), "times": sorted(set(m.times))} for m in b.meds]
    if b.watchers is not None:
        ok = _friends(db, u, b.watchers)
        if len(ok) != len(set(b.watchers)): db.rollback(); raise HTTPException(404, "Choose people from your friends")
        new = [i for i in ok if i not in (v.get("watchers") or [])]; v["watchers"] = ok
    else: new = []
    if b.tellLate is not None: v["tellLate"] = b.tellLate
    v["since"] = M.now_ms(); r.value = v; db.commit()
    for i in new: N.tell(i, f"{u.name} picked you", "You are told when they reach home, and if they ask for it, when a medicine is not ticked.", "ElderCare", {"family": True})
    return care(u, db)

class TookIn(BaseModel): medId: str = Field(max_length=40); time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$"); took: bool = True

@router.post("/me/elder/took")
def took(b: TookIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _need(db, u); v = N.get(db, C, u.id)
    if not any(m["id"] == b.medId and b.time in m["times"] for m in v.get("meds") or []): raise HTTPException(404, "Medicine not found")
    k = f"{u.id}:{N.today()}:{b.medId}:{b.time.replace(':', '')}"; r = kv_lock(db, T, k, {}); r.value = {**(r.value or {}), "at": M.now_ms() if b.took else None}; db.commit(); return care(u, db)

@router.post("/me/elder/home")
def home(u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """The person's own word. No place is read or sent."""
    _need(db, u); last = _home(db, u.id); kv_put(db, HOME, u.id, {"at": M.now_ms()}); db.commit(); whom = _friends(db, u, N.get(db, C, u.id).get("watchers") or [])
    if not last or last < M.now_ms() - 10 * 60_000:
        for i in whom: N.tell(i, f"{u.name} reached home", "They tapped: I reached home.", "ElderCare", {"family": True})
    return {"homeAt": _home(db, u.id), "told": len(whom)}

@router.get("/family/elders")
def elders(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, CARE); out = []
    from .feature_center import may
    from sqlalchemy import String, cast
    for r in db.scalars(select(M.KV).where(M.KV.ns == C, cast(M.KV.value, String).contains(u.id, autoescape=True)).limit(20)):
        o = db.get(M.User, r.key)
        if u.id not in (r.value.get("watchers") or []) or not o or not _friends(db, u, [o.id]) or not may(db, o, CARE): continue
        out.append({"person": N.person(db, o.id), "homeAt": _home(db, o.id), "today": [{"time": x["time"], "took": x["took"]} for x in _day(db, o.id, r.value, N.today())] if r.value.get("tellLate") else None})
    return {"items": out}


# ---------------------------------------------------------------- the story book
FIRST = ["What was your childhood home like?", "Who were your best friends at school?", "What games did you play as a child?", "What did your mother cook that you still remember?", "Tell me about your father's work.",
         "What was your first job, and your first pay?", "How did you meet your husband or wife?", "Tell me about your wedding day.", "Which festival did you love most, and why?", "What was the longest journey you ever made?",
         "What was your town like when you were young?", "Tell me about the day your first child was born.", "Which song brings back old days?", "What was the hardest time, and how did you get through it?", "Who helped you most in life?",
         "What is something you made with your own hands?", "What did a cinema ticket or a bus ride cost then?", "Which teacher do you remember, and why?", "What do you want your grandchildren to know?", "What makes you happy today?"]
QCFG = ("appcfg", "storyQuestions")
def questions(db: Session) -> list[str]: return N.get(db, *QCFG).get("items") or FIRST

def _due(v: dict) -> int: return int((M.now_ms() - v["start"]) // WEEK) + 1 if v.get("on") and v.get("start") else 0      # how many questions are out by now

def _pages(db: Session, uid: str) -> list[dict]:
    from .town_common import signed, visible_file
    out = []
    for r in N.many(db, P, f"{uid}:"):
        x = r.value; out.append({"n": int(r.key.split(":")[1]), "question": x["q"], "text": decrypt(x["text"]) if x.get("text") else "", "audio": (signed(x["audio"]) or {}).get("url") if x.get("audio") and visible_file(db, x["audio"]) else None, "at": x["at"]})
    return sorted(out, key=lambda x: x["n"])

@router.get("/me/story")
def my_story(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, STORY); v = N.get(db, B, u.id); qs, pages = questions(db), _pages(db, u.id); done = {p["n"] for p in pages}; due = min(_due(v), len(qs))
    books = [N.person(db, r.key) for r in _books_for(db, u)]
    return {"on": bool(v.get("on")), "family": [N.person(db, i) for i in _friends(db, u, v.get("family") or [])], "open": [{"n": n, "question": qs[n - 1]} for n in range(1, due + 1) if n not in done][-3:], "pages": pages, "of": len(qs), "books": books}

def _books_for(db: Session, u: M.User) -> list[M.KV]:
    from sqlalchemy import String, cast
    return [r for r in db.scalars(select(M.KV).where(M.KV.ns == B, cast(M.KV.value, String).contains(u.id, autoescape=True)).limit(30)) if u.id in (r.value.get("family") or []) and _friends(db, u, [r.key])]

class StoryIn(BaseModel): on: bool | None = None; family: list[str] | None = Field(None, max_length=20)

@router.put("/me/story")
def put_story(b: StoryIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    N.need(db, u, STORY); r = kv_lock(db, B, u.id, {}); v = dict(r.value or {}); new = []
    if b.family is not None:
        ok = _friends(db, u, b.family)
        if len(ok) != len(set(b.family)): db.rollback(); raise HTTPException(404, "Choose people from your friends")
        new = [i for i in ok if i not in (v.get("family") or [])]; v["family"] = ok
    if b.on is not None: v["on"] = b.on; v.setdefault("start", M.now_ms())
    r.value = v; db.commit()
    for i in new: N.tell(i, f"{u.name}'s story book", "They let you read and hear their stories.", "StoryBook", {"id": u.id})
    return my_story(u, db)

class PageIn(BaseModel): audio: str | None = Field(None, max_length=200); text: str = Field("", max_length=4000)

@router.put("/me/story/pages/{n}")
def put_page(n: int, b: PageIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    N.need(db, u, STORY); v = N.get(db, B, u.id); qs = questions(db)
    if not 1 <= n <= min(_due(v), len(qs)): raise HTTPException(404, "This question is not open yet")
    if not b.audio and not b.text.strip(): raise HTTPException(422, "Say or write something first")
    old = N.get(db, P, f"{u.id}:{n}"); audio = old.get("audio")
    if b.audio:
        from .town_common import own_file
        if own_file(db, u, b.audio).kind != "audio": raise HTTPException(400, "Only a voice recording can go here")
        audio = b.audio.split("?")[0]
    kv_put(db, P, f"{u.id}:{n}", {"q": old.get("q") or qs[n - 1], "audio": audio, "text": encrypt(b.text.strip()) if b.text.strip() else None, "at": M.now_ms()}); db.commit()
    if not old:
        for i in _friends(db, u, v.get("family") or []): N.tell(i, f"A new page in {u.name}'s story book", qs[n - 1], "StoryBook", {"id": u.id})
    return my_story(u, db)

@router.delete("/me/story/pages/{n}")
def drop_page(n: int, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always works, also with the switch off."""
    if r := db.get(M.KV, (P, f"{u.id}:{n}")): db.delete(r)
    db.commit(); return {"ok": True}

@router.get("/story/{uid}")
def book(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .feature_center import may
    N.need(db, u, STORY); o = db.get(M.User, uid)
    if uid != u.id and (not o or not may(db, o, STORY) or u.id not in (N.get(db, B, uid).get("family") or []) or not _friends(db, u, [uid])): raise HTTPException(404, "Story book not found")
    return {"person": N.person(db, uid), "pages": _pages(db, uid)}

class QIn(BaseModel): items: list[str] = Field(min_length=1, max_length=200); reason: str = Field(min_length=3, max_length=300)

@router.get("/admin/story-questions")
def admin_q(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"items": questions(db), "own": bool(N.get(db, *QCFG))}

@router.put("/admin/story-questions")
def admin_put_q(b: QIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    items = list(dict.fromkeys(" ".join(x.split())[:200] for x in b.items if len(x.strip()) >= 5))
    if not items: raise HTTPException(422, "Write at least one question")
    kv_put(db, *QCFG, {"items": items}); audit(db, a.handle, "story.questions", f"{len(items)}: {b.reason}"[:300]); db.commit(); return admin_q(a, db)


# ---------------------------------------------------------------- the clock and the end
_last = {"at": 0}

def sweep(db: Session, force: bool = False) -> int:
    """Once a minute: a medicine not ticked, told once to whoever the person picked, and the week's question."""
    now = M.now_ms()
    if not force and now - _last["at"] < 60_000: return 0
    _last["at"] = now; n, t, day = 0, _now(), N.today()
    from .feature_center import may
    for r in db.scalars(select(M.KV).where(M.KV.ns == C, M.KV.value["tellLate"].as_boolean() == True).limit(5000)):  # noqa: E712
        o = db.get(M.User, r.key)
        if not o or not r.value.get("watchers") or not may(db, o, CARE) or not may(db, o, "elderMode"): continue
        late = N.count(db, o, "limits.elderLateMinutes", 45, 10, 240)
        for x in _day(db, o.id, r.value, day):
            gone = t.hour * 60 + t.minute - int(x["time"][:2]) * 60 - int(x["time"][3:])
            if x["took"] or not late <= gone < late + 60 or now - r.value.get("since", 0) < gone * 60_000: continue      # an hour added after it had passed today is not late
            k = f"{o.id}:{day}:{x['medId']}:{x['time'].replace(':', '')}"; insert_once(db, M.KV, ns=T, key=k, value={}); m = kv_lock(db, T, k)
            if m.value.get("told") or m.value.get("at"): db.commit(); continue
            m.value = {**m.value, "told": now}; db.commit(); n += 1
            for i in _friends(db, o, r.value["watchers"]): N.tell(i, f"{o.name} has not ticked {x['time']}", "A medicine is not ticked yet. Maybe call them.", "ElderCare", {"family": True})
    qs = questions(db); total = len(qs)
    for r in db.scalars(select(M.KV).where(M.KV.ns == B, M.KV.value["on"].as_boolean() == True).limit(5000).with_for_update(skip_locked=True)):  # noqa: E712
        due = _due(r.value)
        if due <= r.value.get("asked", 0) or due > total or not 9 <= t.hour < 20: continue
        r.value = {**r.value, "asked": due}; o = db.get(M.User, r.key)
        if o and may(db, o, STORY): N.tell(o.id, "This week's question", qs[due - 1], "StoryBook", {"n": due}); n += 1
    old = (t - timedelta(days=60)).date().isoformat()
    for r in db.scalars(select(M.KV).where(M.KV.ns == T, M.KV.key.contains(f":{old}:")).limit(500)): db.delete(r)
    db.commit(); return n

def forget(db: Session, uid: str) -> None:
    """Taken off other people's lists. Their own rows go by the key."""
    from sqlalchemy import String, cast
    for ns, f in ((C, "watchers"), (B, "family")):
        for r in db.scalars(select(M.KV).where(M.KV.ns == ns, cast(M.KV.value, String).contains(uid, autoescape=True)).with_for_update()):
            r.value = {**r.value, f: [i for i in r.value.get(f) or [] if i != uid]}
