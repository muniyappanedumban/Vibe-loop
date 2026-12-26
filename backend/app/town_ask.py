"""Ask my town (ideas26 #1, features.askTown, OFF; owner yes 26 Dec). A question goes to adults of the same town who joined; they answer in words.
  GET /town/ask · PUT /town/ask/me {on}                       my town's open questions, my choice to be asked
  POST /town/ask {text, photo?} · GET|DELETE /town/ask/{qid}
  POST /town/ask/{qid}/answers {text} · DELETE /town/ask/{qid}/answers/{aid}
  PUT  /town/ask/{qid}/answers/{aid}/helpful {on} · PUT /town/ask/{qid}/best {answerId}
The town is the name in the profile; no position is read or stored. Reading needs a join too, so nobody looks from outside. A question closes after limits.askTownHours.
Everybody told gets at most limits.askTownTellDay of these a day. Reports go to the staff's queue (targets "townask", "townaskr").
KV: townask {qid} {by, town, text, photo, at, until, best}; townaskr {qid}:{aid} {by, text, at}; townaskh {qid}:{aid}:{uid} {of, at}; townaskme {uid} {on, town, day, n}; townaskday {uid}."""
import random
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import insert_once, kv_lock, kv_put
from .ratelimit import write_limit
from .routes_speakup import register_target
from .security import current_user

KEY, Q, A, H, ME = "askTown", "townask", "townaskr", "townaskh", "townaskme"
router = APIRouter(tags=["town-ask"])


def _in(db: Session, u: M.User, joined: bool = True) -> str:
    N.need(db, u, KEY); N.adult(u, "Ask my town"); t = N.town(u)
    if joined and not N.get(db, ME, u.id).get("on"): raise HTTPException(409, "Join first: then you can ask and answer")
    return t

def _q(db: Session, u: M.User, qid: str) -> dict:
    t = _in(db, u); v = N.get(db, Q, qid)
    if not v or v["town"] != t or (v["by"] != u.id and not N.meets(db, u, db.get(M.User, v["by"]))): raise HTTPException(404, "Question not found")
    return v

def _photo(db: Session, v: dict) -> str | None:
    from .town_common import signed, visible_file
    return (signed(v["photo"]) or {}).get("url") if v.get("photo") and visible_file(db, v["photo"]) else None

def helped(db: Session, uid: str) -> int:
    """How many times this person's answers were marked helpful: a count, no score is made up."""
    return db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == H, M.KV.value["of"].as_string() == uid)) or 0

def _json(db: Session, u: M.User, qid: str, v: dict, full: bool = False) -> dict:
    ans = [r for r in N.many(db, A, f"{qid}:") if r.value["by"] == u.id or N.meets(db, u, db.get(M.User, r.value["by"]))]
    out = {"id": qid, "text": v["text"], "photo": _photo(db, v), "at": v["at"], "until": v["until"], "open": v["until"] > M.now_ms(), "mine": v["by"] == u.id,
           "by": N.person(db, v["by"]), "answers": len(ans), "best": v.get("best")}
    if full:
        items = [{"id": (aid := r.key.split(":")[1]), "text": r.value["text"], "at": r.value["at"], "mine": r.value["by"] == u.id, "by": N.person(db, r.value["by"]), "helpedBefore": helped(db, r.value["by"]),
                  "helpful": N.how_many(db, H, f"{qid}:{aid}:"), "iSaidHelpful": bool(N.get(db, H, f"{qid}:{aid}:{u.id}"))} for r in ans]
        out["items"] = sorted(items, key=lambda x: (x["id"] != v.get("best"), -x["helpful"], x["at"]))
    return out


class OnIn(BaseModel): on: bool

@router.put("/town/ask/me")
def join(b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.on: _in(db, u, False)      # leaving works with the switch off too
    r = kv_lock(db, ME, u.id, {}); r.value = {**(r.value or {}), "on": b.on, "town": N.town(u) if b.on else None}; db.commit(); return {"on": b.on}

@router.get("/town/ask")
def board(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _in(db, u, False); me = N.get(db, ME, u.id)
    if me.get("on") and me.get("town") != t: r = kv_lock(db, ME, u.id, {}); r.value = {**r.value, "town": t}; db.commit()      # they moved: asked in the new town from now on
    now = M.now_ms(); items = []
    if me.get("on"):
        from .kvutil import kv_ms
        for r in db.scalars(select(M.KV).where(M.KV.ns == Q, M.KV.value["town"].as_string() == t, kv_ms("until") > now - N.DAY).order_by(kv_ms("at").desc()).limit(60)):
            if r.value["by"] == u.id or N.meets(db, u, db.get(M.User, r.value["by"])): items.append(_json(db, u, r.key, r.value))
    return {"on": bool(me.get("on")), "town": u.city, "helped": helped(db, u.id), "items": items}


class AskIn(BaseModel): text: str = Field(min_length=5, max_length=300); photo: str | None = Field(None, max_length=200)

@router.post("/town/ask")
def ask(b: AskIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    t = _in(db, u); text = N.words(b.text, 5); photo = None
    if b.photo:
        from .town_common import own_file
        if own_file(db, u, b.photo).kind != "image": raise HTTPException(400, "Only a photo can go with a question")
        photo = b.photo.split("?")[0]
    N.once_more(db, "townaskday", u.id, N.count(db, u, "limits.askTownDay", 3, 1, 50), "You asked your questions for today. Ask again tomorrow")
    qid, now = M.nid("tq"), M.now_ms(); v = {"by": u.id, "town": t, "text": text, "photo": photo, "at": now, "until": now + N.count(db, u, "limits.askTownHours", 24, 1, 168) * N.HOUR}
    kv_put(db, Q, qid, v)
    from . import safety_words; safety_words.look(db, u, "hush", text, f"townask:{qid}")
    most, told = N.count(db, u, "limits.askTownTell", 20, 1, 200), []
    ids = [r.key for r in N.rows(db, ME, "town", t, 2000) if r.value.get("on") and r.key != u.id]; random.shuffle(ids)
    for i in ids:
        if len(told) >= most: break
        o = db.get(M.User, i)
        if N.same_town(o, t) and N.meets(db, u, o) and N.one_more(db, ME, i, N.count(db, o, "limits.askTownTellDay", 3, 1, 50)): told.append(i)
    db.commit()
    for i in told: N.tell(i, f"Somebody in {u.city} asks", text[:120], "TownAsk", {"id": qid})
    return {**_json(db, u, qid, v), "asked": len(told)}

@router.get("/town/ask/{qid}")
def one(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _json(db, u, qid, _q(db, u, qid), True)

def _drop(db: Session, qid: str) -> None:
    for ns in (A, H):
        for r in N.many(db, ns, f"{qid}:"): db.delete(r)
    if r := db.get(M.KV, (Q, qid)): db.delete(r)

@router.delete("/town/ask/{qid}")
def remove(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if N.get(db, Q, qid).get("by") != u.id: raise HTTPException(404, "Question not found")
    _drop(db, qid); db.commit(); return {"ok": True}


class AnswerIn(BaseModel): text: str = Field(min_length=1, max_length=500)

@router.post("/town/ask/{qid}/answers")
def answer(qid: str, b: AnswerIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    v = _q(db, u, qid)
    if v["by"] == u.id: raise HTTPException(400, "This is your own question")
    if v["until"] <= M.now_ms(): raise HTTPException(409, "This question is closed")
    kv_lock(db, Q, qid)
    if sum(1 for r in N.many(db, A, f"{qid}:") if r.value["by"] == u.id) >= 3: raise HTTPException(409, "You answered this three times already")
    aid, text = M.nid("ta"), N.words(b.text); kv_put(db, A, f"{qid}:{aid}", {"by": u.id, "text": text, "at": M.now_ms()})
    from . import safety_words; safety_words.look(db, u, "hush", text, f"townaskr:{aid}")
    db.commit(); N.tell(v["by"], f"{u.name} answered your question", text[:120], "TownAsk", {"id": qid}); return _json(db, u, qid, v, True)

def _a(db: Session, qid: str, aid: str) -> M.KV:
    r = db.get(M.KV, (A, f"{qid}:{aid}"[:80]))
    if not r: raise HTTPException(404, "Answer not found")
    return r

@router.delete("/town/ask/{qid}/answers/{aid}")
def unanswer(qid: str, aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _a(db, qid, aid)
    if r.value["by"] != u.id: raise HTTPException(404, "Answer not found")
    for h in N.many(db, H, f"{qid}:{aid}:"): db.delete(h)
    db.delete(r); db.commit(); return {"ok": True}

@router.put("/town/ask/{qid}/answers/{aid}/helpful")
def helpful(qid: str, aid: str, b: OnIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    v = _q(db, u, qid); r = _a(db, qid, aid); k = f"{qid}:{aid}:{u.id}"
    if r.value["by"] == u.id: raise HTTPException(400, "This is your own answer")
    if b.on: insert_once(db, M.KV, ns=H, key=k, value={"of": r.value["by"], "at": M.now_ms()})
    elif h := db.get(M.KV, (H, k)): db.delete(h)
    db.commit(); return _json(db, u, qid, v, True)

class BestIn(BaseModel): answerId: str | None = Field(None, max_length=40)

@router.put("/town/ask/{qid}/best")
def best(qid: str, b: BestIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _q(db, u, qid)
    if v["by"] != u.id: raise HTTPException(403, "Only the person who asked picks the best answer")
    a = _a(db, qid, b.answerId) if b.answerId else None
    r = kv_lock(db, Q, qid); r.value = v = {**r.value, "best": b.answerId}; db.commit()
    if a: N.tell(a.value["by"], "Your answer was picked as the best", v["text"][:120], "TownAsk", {"id": qid})
    return _json(db, u, qid, v, True)


# ---- reports: the staff's queue that exists ----
def _find(db: Session, i: str) -> M.KV | None:
    return db.scalar(select(M.KV).where(M.KV.ns == A, M.KV.key.endswith(f":{i}", autoescape=True)))
def _seen(db: Session, u: M.User, by: str) -> bool: return by != u.id and N.get(db, ME, u.id).get("on") is True and N.same_town(db.get(M.User, by), N.town(u))
def _gone(db: Session, i: str) -> str | None:
    if not N.get(db, Q, i): return None
    _drop(db, i); return f"removed townask:{i}"
def _gone_a(db: Session, i: str) -> str | None:
    if not (r := _find(db, i)): return None
    db.delete(r); return f"removed townaskr:{i}"
register_target("townask", info=lambda db, i: {"label": f"Town question: {v['text']}", "userId": v["by"]} if (v := N.get(db, Q, i)) else None,
                visible=lambda db, u, i: bool(v := N.get(db, Q, i)) and _seen(db, u, v["by"]), remove=_gone, others_only=True, keep=True)
register_target("townaskr", info=lambda db, i: {"label": f"Town answer: {r.value['text']}", "userId": r.value["by"]} if (r := _find(db, i)) else None,
                visible=lambda db, u, i: bool(r := _find(db, i)) and _seen(db, u, r.value["by"]), remove=_gone_a, others_only=True, keep=True)


def sweep(db: Session) -> int:
    """Questions closed for a month go, with their answers."""
    from .kvutil import kv_ms
    ids = list(db.scalars(select(M.KV.key).where(M.KV.ns == Q, kv_ms("until") < M.now_ms() - 30 * N.DAY).limit(100)))
    for i in ids: _drop(db, i)
    db.commit(); return len(ids)
