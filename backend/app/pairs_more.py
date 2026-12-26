"""Skill swap pairs and the Memory capsule for two (ideas26 #9 skillPairs, #10 capsulePair; both OFF).
  GET /skills/pairs                         my open Skill Swap listings and only the people who teach what I want AND want what I teach (addons b3 keeps the listings and requests)
  GET /me/capsule-pairs · POST {withId, title, text, photo?, openAt, place?} · POST /capsule-pairs/{id}/answer {yes, text?}
  POST /capsule-pairs/{id}/here             both press within ten minutes, on or after the date, and it opens for both · DELETE /capsule-pairs/{id}
The two must be friends. Until it opens nobody reads the other's words, not even that there is a photo. A place is only a name both agreed on: no position is read.
With features.capsuleGather (OFF) up to four friends can be asked (`withIds`), and it opens when `need` of them press within the same ten minutes (way "gather"),
or by itself on its date (way "wait"). Who says no is out; it closes as soon as two have said yes, and the others may still join until it opens.
KV cappair {id} {by, to, more: [ids], said: {id: words}, need, way} for friends; for two {by, to, title, text, reply, photo, openAt, place, state, here, at}; words are kept encrypted."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .crypto_store import decrypt, encrypt
from .db import get_db
from .kvutil import kv_lock, kv_put
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["pairs"]); NS, TOGETHER, ALONE_AFTER = "cappair", 10 * 60_000, 30 * N.DAY


@router.get("/skills/pairs")
def skill_pairs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, "skillSwap"); N.need(db, u, "skillPairs"); N.adult(u, "Skill swap pairs")
    from .addons.routes_addons_b3 import SkillListing, SwapRequest, _like, skill_json
    mine = list(db.scalars(select(SkillListing).where(SkillListing.user_id == u.id, SkillListing.open == True).limit(10)))  # noqa: E712
    out, seen, asked = [], set(), set(db.scalars(select(SwapRequest.listing_id).where(SwapRequest.from_id == u.id, SwapRequest.status == "pending"))) if mine else set()
    if mine:
        first = lambda s: f"%{N.norm(s).split()[0]}%"  # noqa: E731   the database narrows by one word; _like decides
        q = select(SkillListing).where(SkillListing.open == True, SkillListing.user_id != u.id, or_(*[SkillListing.teach.ilike(first(m.learn)) for m in mine])).order_by(SkillListing.at.desc()).limit(500)  # noqa: E712
        for o in db.scalars(q):
            m = next((m for m in mine if _like(o.teach, m.learn) and _like(o.learn, m.teach)), None); p = db.get(M.User, o.user_id)
            if not m or o.user_id in seen or not N.meets(db, u, p): continue
            seen.add(o.user_id); out.append({**skill_json(db, o, u), "sameTown": bool(N.norm(u.city)) and N.same_town(p, N.town(u)), "asked": o.id in asked, "forListing": m.id})
    out.sort(key=lambda x: (not x["sameTown"], -x["at"]))
    return {"mine": [skill_json(db, s, u) for s in mine], "pairs": out[:50], "note": "Meet the first time in a public place, and tell somebody where you go."}


# ---------------------------------------------------------------- two people, one capsule
def _cap(db: Session, u: M.User) -> None: N.need(db, u, "vibeCapsule"); N.need(db, u, "capsulePair")

def _file(db: Session, url: str) -> str | None:
    from .town_common import signed, visible_file
    return (signed(url) or {}).get("url") if visible_file(db, url) else None

def _all(v: dict) -> list[str]: return [v["by"], *([v["to"]] if v.get("to") else []), *v.get("more", [])]

def _friends_json(db: Session, k: str, v: dict, u: M.User) -> dict:
    """A capsule for friends: who is in it, who is there now, and the words once it is open. Somebody the reader may not see is counted, not named."""
    from .leaving import gone_for
    now = M.now_ms(); here, said = v.get("here") or {}, v.get("said") or {}; opened = v["state"] == "open"; ids = _all(v); seen = [i for i in ids if i == u.id or not gone_for(u, db.get(M.User, i))]
    return {"id": k, "title": v["title"], "openAt": v["openAt"], "place": v.get("place"), "state": v["state"] if v["state"] != "closed" or u.id in said else "asked", "at": v["at"], "mine": v["by"] == u.id, "with": N.person(db, v["by"] if v["by"] != u.id else next((i for i in seen if i != u.id), u.id)),
            "way": v["way"], "need": v["need"], "people": [{"user": N.person(db, i), "in": i in said, "here": now - here.get(i, 0) < TOGETHER} for i in seen], "canPress": v["state"] == "closed" and v["way"] == "gather" and u.id in said and now >= v["openAt"],
            "iAmHere": now - here.get(u.id, 0) < TOGETHER, "theyAreHere": False, "aloneFrom": None,
            **({"words": [{"by": N.person(db, i), "text": decrypt(said[i])} for i in seen if said.get(i)], "photo": _file(db, v["photo"]) if v.get("photo") else None, "openedAt": v.get("openedAt")} if opened else {})}

def _json(db: Session, k: str, v: dict, u: M.User) -> dict:
    if v.get("way"): return _friends_json(db, k, v, u)
    a = u.id == v["by"]; other = v["to"] if a else v["by"]; now = M.now_ms(); here = v.get("here") or {}; opened = v["state"] == "open"
    return {"id": k, "title": v["title"], "openAt": v["openAt"], "place": v.get("place"), "state": v["state"], "at": v["at"], "mine": a, "with": N.person(db, other), "canPress": v["state"] == "closed" and now >= v["openAt"],
            "iAmHere": now - here.get(u.id, 0) < TOGETHER, "theyAreHere": now - here.get(other, 0) < TOGETHER, "aloneFrom": v["openAt"] + ALONE_AFTER,
            **({"words": [{"by": N.person(db, i), "text": decrypt(t)} for i, t in ((v["by"], v["text"]), (v["to"], v.get("reply"))) if t], "photo": _file(db, v["photo"]) if v.get("photo") else None, "openedAt": v.get("openedAt")} if opened else {})}

def _one(db: Session, u: M.User, k: str) -> M.KV:
    r = kv_lock(db, NS, k[:80], {})
    if not r.value or u.id not in _all(r.value): db.rollback(); raise HTTPException(404, "Capsule not found")
    return r

def _with(uid: str): return or_(M.KV.value["by"].as_string() == uid, M.KV.value["to"].as_string() == uid, M.KV.value["more"].as_string().contains(f'"{uid}"', autoescape=True))

@router.get("/me/capsule-pairs")
def mine_(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _cap(db, u); rows = list(db.scalars(select(M.KV).where(M.KV.ns == NS, _with(u.id)).limit(200))); now = M.now_ms()
    for r in rows:      # "after a wait": it is open from its date on, without anybody pressing
        if r.value.get("way") == "wait" and r.value["state"] == "closed" and now >= r.value["openAt"]: r.value = {**r.value, "state": "open", "openedAt": r.value["openAt"]}
    db.commit()
    return {"items": sorted((_json(db, r.key, r.value, u) for r in rows), key=lambda x: (x["state"] == "open", x["openAt"]))}

class NewIn(BaseModel):
    withId: str = Field(max_length=40); title: str = Field(min_length=1, max_length=80); text: str = Field(min_length=1, max_length=2000); photo: str | None = Field(None, max_length=200); openAt: int; place: str | None = Field(None, max_length=80)
    withIds: list[str] = Field(default_factory=list, max_length=3); need: int = Field(2, ge=2, le=5); way: Literal["gather", "wait"] | None = None      # features.capsuleGather (OFF)

@router.post("/me/capsule-pairs")
def new(b: NewIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _cap(db, u)
    from .leaving import gone_for
    from .v2common import are_friends
    o = db.get(M.User, b.withId); now = M.now_ms()
    if not o or o.id == u.id or gone_for(u, o) or not are_friends(db, u.id, o.id): raise HTTPException(404, "Choose one of your friends")
    group = b.way is not None and __import__("app.realtime", fromlist=["x"]).feature(db, u, "capsuleGather"); more = [i for i in dict.fromkeys(b.withIds) if i not in (u.id, o.id)] if group else []
    if more:
        from .adult import may_meet
        from .leaving import blocked_between
        us = [o, *(db.get(M.User, i) for i in more)]
        if any(not x or gone_for(u, x) or not are_friends(db, u.id, x.id) for x in us): raise HTTPException(404, "Choose one of your friends")
        if any(blocked_between(db, x.id, y.id) or gone_for(x, y) or gone_for(y, x) or not may_meet(db, x, y) for i, x in enumerate(us) for y in us[:i]): raise HTTPException(409, "These friends can't share one capsule. Choose others")
    if group and b.need > 2 + len(more): raise HTTPException(422, "More friends needed than you asked")
    if not (now - N.HOUR if group and b.way == "gather" else now + N.HOUR) <= b.openAt <= now + 3650 * N.DAY: raise HTTPException(422, "Pick a date from an hour to ten years from now")
    if b.photo:
        from .town_common import own_file
        if own_file(db, u, b.photo).kind != "image": raise HTTPException(400, "Only a photo can go in")
    k = M.nid("cp"); kv_put(db, NS, k, {"by": u.id, "to": o.id, "title": N.words(b.title), "text": encrypt(b.text.strip()), "reply": None, "photo": b.photo.split("?")[0] if b.photo else None, "openAt": b.openAt, "place": N.words(b.place) if b.place and b.place.strip() else None, "state": "asked", "here": {}, "at": now,
        **({"more": more, "said": {u.id: encrypt(b.text.strip())}, "need": b.need, "way": b.way} if group else {})})
    db.commit(); [N.tell(i, f"{u.name} made a memory capsule for you " + ("all" if more else "both"), b.title[:80], "CapsulePair", {"id": k}) for i in (o.id, *more)]; return _json(db, k, N.get(db, NS, k), u)

class AnswerIn(BaseModel): yes: bool; text: str = Field("", max_length=2000)

@router.post("/capsule-pairs/{k}/answer")
def answer(k: str, b: AnswerIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    if b.yes: _cap(db, u)      # a no always works
    r = _one(db, u, k); v = r.value
    if v.get("way"):
        said = v.get("said") or {}
        if u.id in said or v["state"] == "open": db.rollback(); raise HTTPException(409, "There is nothing to answer")
        if not b.yes:
            _out(db, r, u.id); db.commit(); return {"state": None}
        said = {**said, u.id: encrypt(b.text.strip()) if b.text.strip() else None}; r.value = v = {**v, "said": said, "state": "closed"}; db.commit(); N.tell(v["by"], f"{u.name} closed the capsule with you", v["title"], "CapsulePair", {"id": k}); return _json(db, k, v, u)
    if v["to"] != u.id or v["state"] != "asked": db.rollback(); raise HTTPException(409, "There is nothing to answer")
    if not b.yes: db.delete(r); db.commit(); return {"state": None}
    r.value = v = {**v, "state": "closed", "reply": encrypt(b.text.strip()) if b.text.strip() else None}; db.commit(); N.tell(v["by"], f"{u.name} closed the capsule with you", v["title"], "CapsulePair", {"id": k}); return _json(db, k, v, u)

@router.post("/capsule-pairs/{k}/here")
def here(k: str, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _cap(db, u); r = _one(db, u, k); v = r.value; now = M.now_ms()
    if v.get("way"):
        if v["state"] == "open": db.rollback(); return _json(db, k, v, u)
        if v["way"] != "gather" or v["state"] != "closed" or u.id not in (v.get("said") or {}) or now < v["openAt"]: db.rollback(); raise HTTPException(409, "It can't be opened yet")
        h = {**(v.get("here") or {}), u.id: now}; there = [i for i in v["said"] if now - h.get(i, 0) < TOGETHER]; done = len(there) >= min(v["need"], len(_all(v)))
        r.value = v = {**v, "here": h, **({"state": "open", "openedAt": now} if done else {})}; db.commit()
        for i in v["said"]:
            if i != u.id and (done or i not in there): N.tell(i, "Your capsule is open" if done else f"{u.name} is at the capsule: {len(there)} of {v['need']} are there", v["title"], "CapsulePair", {"id": k})
        return _json(db, k, v, u)
    other = v["to"] if v["by"] == u.id else v["by"]
    if v["state"] == "open": db.rollback(); return _json(db, k, v, u)
    if v["state"] != "closed" or now < v["openAt"]: db.rollback(); raise HTTPException(409, "It opens on its date")
    h = {**(v.get("here") or {}), u.id: now}; both = now - h.get(other, 0) < TOGETHER; alone = now >= v["openAt"] + ALONE_AFTER
    r.value = v = {**v, "here": h, **({"state": "open", "openedAt": now} if both or alone else {})}; db.commit()
    N.tell(other, f"{u.name} opened your capsule" if v["state"] == "open" else f"{u.name} is ready to open the capsule", v["title"], "CapsulePair", {"id": k}); return _json(db, k, v, u)

@router.delete("/capsule-pairs/{k}")
def drop(k: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Either of the two, at any time, also with the switch off. Of a capsule for friends: who made it takes it away for all, anybody else only leaves it."""
    r = _one(db, u, k)
    if r.value.get("way") and r.value["by"] != u.id: _out(db, r, u.id); db.commit(); return {"ok": True}
    db.delete(r); db.commit(); return {"ok": True}

def _out(db: Session, r: M.KV, uid: str) -> None:
    """One person leaves a capsule for friends, with their words. The last one asked: it goes."""
    v = r.value; rest = [i for i in _all(v) if i not in (uid, v["by"])]
    if not rest: db.delete(r); return
    r.value = {**v, "to": rest[0], "more": rest[1:], "said": {i: t for i, t in (v.get("said") or {}).items() if i != uid}, "here": {i: t for i, t in (v.get("here") or {}).items() if i != uid}, "need": min(v["need"], len(rest) + 1)}

def forget(db: Session, uid: str) -> None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, _with(uid))):
        if r.value.get("way") and r.value["by"] != uid: _out(db, r, uid)
        else: db.delete(r)
