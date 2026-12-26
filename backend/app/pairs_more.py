"""Skill swap pairs and the Memory capsule for two (ideas26 #9 skillPairs, #10 capsulePair; both OFF).
  GET /skills/pairs                         my open Skill Swap listings and only the people who teach what I want AND want what I teach (addons b3 keeps the listings and requests)
  GET /me/capsule-pairs · POST {withId, title, text, photo?, openAt, place?} · POST /capsule-pairs/{id}/answer {yes, text?}
  POST /capsule-pairs/{id}/here             both press within ten minutes, on or after the date, and it opens for both · DELETE /capsule-pairs/{id}
The two must be friends. Until it opens nobody reads the other's words, not even that there is a photo. A place is only a name both agreed on: no position is read.
KV cappair {id} {by, to, title, text, reply, photo, openAt, place, state, here, at}; words are kept encrypted."""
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

def _json(db: Session, k: str, v: dict, u: M.User) -> dict:
    a = u.id == v["by"]; other = v["to"] if a else v["by"]; now = M.now_ms(); here = v.get("here") or {}; opened = v["state"] == "open"
    return {"id": k, "title": v["title"], "openAt": v["openAt"], "place": v.get("place"), "state": v["state"], "at": v["at"], "mine": a, "with": N.person(db, other), "canPress": v["state"] == "closed" and now >= v["openAt"],
            "iAmHere": now - here.get(u.id, 0) < TOGETHER, "theyAreHere": now - here.get(other, 0) < TOGETHER, "aloneFrom": v["openAt"] + ALONE_AFTER,
            **({"words": [{"by": N.person(db, i), "text": decrypt(t)} for i, t in ((v["by"], v["text"]), (v["to"], v.get("reply"))) if t], "photo": _file(db, v["photo"]) if v.get("photo") else None, "openedAt": v.get("openedAt")} if opened else {})}

def _one(db: Session, u: M.User, k: str) -> M.KV:
    r = kv_lock(db, NS, k[:80], {})
    if not r.value or u.id not in (r.value["by"], r.value["to"]): db.rollback(); raise HTTPException(404, "Capsule not found")
    return r

@router.get("/me/capsule-pairs")
def mine_(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _cap(db, u); rows = db.scalars(select(M.KV).where(M.KV.ns == NS, or_(M.KV.value["by"].as_string() == u.id, M.KV.value["to"].as_string() == u.id)).limit(200))
    return {"items": sorted((_json(db, r.key, r.value, u) for r in rows), key=lambda x: (x["state"] == "open", x["openAt"]))}

class NewIn(BaseModel):
    withId: str = Field(max_length=40); title: str = Field(min_length=1, max_length=80); text: str = Field(min_length=1, max_length=2000); photo: str | None = Field(None, max_length=200); openAt: int; place: str | None = Field(None, max_length=80)

@router.post("/me/capsule-pairs")
def new(b: NewIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _cap(db, u)
    from .leaving import gone_for
    from .v2common import are_friends
    o = db.get(M.User, b.withId); now = M.now_ms()
    if not o or o.id == u.id or gone_for(u, o) or not are_friends(db, u.id, o.id): raise HTTPException(404, "Choose one of your friends")
    if not now + N.HOUR <= b.openAt <= now + 3650 * N.DAY: raise HTTPException(422, "Pick a date from an hour to ten years from now")
    if b.photo:
        from .town_common import own_file
        if own_file(db, u, b.photo).kind != "image": raise HTTPException(400, "Only a photo can go in")
    k = M.nid("cp"); kv_put(db, NS, k, {"by": u.id, "to": o.id, "title": N.words(b.title), "text": encrypt(b.text.strip()), "reply": None, "photo": b.photo.split("?")[0] if b.photo else None, "openAt": b.openAt, "place": N.words(b.place) if b.place and b.place.strip() else None, "state": "asked", "here": {}, "at": now})
    db.commit(); N.tell(o.id, f"{u.name} made a memory capsule for you both", b.title[:80], "CapsulePair", {"id": k}); return _json(db, k, N.get(db, NS, k), u)

class AnswerIn(BaseModel): yes: bool; text: str = Field("", max_length=2000)

@router.post("/capsule-pairs/{k}/answer")
def answer(k: str, b: AnswerIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    if b.yes: _cap(db, u)      # a no always works
    r = _one(db, u, k); v = r.value
    if v["to"] != u.id or v["state"] != "asked": db.rollback(); raise HTTPException(409, "There is nothing to answer")
    if not b.yes: db.delete(r); db.commit(); return {"state": None}
    r.value = v = {**v, "state": "closed", "reply": encrypt(b.text.strip()) if b.text.strip() else None}; db.commit(); N.tell(v["by"], f"{u.name} closed the capsule with you", v["title"], "CapsulePair", {"id": k}); return _json(db, k, v, u)

@router.post("/capsule-pairs/{k}/here")
def here(k: str, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _cap(db, u); r = _one(db, u, k); v = r.value; now = M.now_ms(); other = v["to"] if v["by"] == u.id else v["by"]
    if v["state"] == "open": db.rollback(); return _json(db, k, v, u)
    if v["state"] != "closed" or now < v["openAt"]: db.rollback(); raise HTTPException(409, "It opens on its date")
    h = {**(v.get("here") or {}), u.id: now}; both = now - h.get(other, 0) < TOGETHER; alone = now >= v["openAt"] + ALONE_AFTER
    r.value = v = {**v, "here": h, **({"state": "open", "openedAt": now} if both or alone else {})}; db.commit()
    N.tell(other, f"{u.name} opened your capsule" if v["state"] == "open" else f"{u.name} is ready to open the capsule", v["title"], "CapsulePair", {"id": k}); return _json(db, k, v, u)

@router.delete("/capsule-pairs/{k}")
def drop(k: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Either of the two, at any time, also with the switch off."""
    r = _one(db, u, k); db.delete(r); db.commit(); return {"ok": True}

def forget(db: Session, uid: str) -> None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, or_(M.KV.value["by"].as_string() == uid, M.KV.value["to"].as_string() == uid))): db.delete(r)
