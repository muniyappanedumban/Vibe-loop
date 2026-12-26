"""L1330 Tribe Polls (features.townPolls, OFF): polls inside a Hood. The chat poll model and vote rule are reused (routes_chat PollIn: a question
and 2-6 options; stored {q, options: [{text, votes}], voters: {uid: index}}; one vote per member, taken under a row lock so parallel taps never
count twice) with a close time on top.
  GET    /towns/{tid}/polls?before=&limit=        members: newest first, results and my vote; polls by people in a block with me are left out
  POST   /towns/{tid}/polls {q, options, closesAt?}   members or only owner and admins, as the Hood chose (default: only owner and admins)
  POST   /towns/{tid}/polls/{pid}/vote {option}    members, once, until it closes
  POST   /towns/{tid}/polls/{pid}/close            its maker, the owner or an admin
  DELETE /towns/{tid}/polls/{pid}                  its maker, the owner, an admin or a moderator
  PUT    /towns/{tid}/polls/settings {who: members|admins}   owner and admins
Storage is KV (no migration): townpoll "<tid>:<pid>" (value.by is the maker), townpollcfg "<tid>". Erasure (erase_extra): the person's polls go,
and their votes leave others' polls (counts go down). Their own polls are in their download (export_kv)."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit
from .routes_chat import PollIn
from . import town_common as C

router = APIRouter(tags=["towns"])
NS, CFG = "townpoll", "townpollcfg"
DEF = {"who": "admins"}
MAX_OPEN_MS = 30 * 86_400_000


def _on(db: Session, u: M.User) -> None: C.on(db, u, "townPolls", "Tribe Polls")

def _closed(v: dict) -> bool: return bool(v.get("closed")) or (bool(v.get("closesAt")) and v["closesAt"] <= M.now_ms())

def _json(v: dict, pid: str, u: M.User, people: dict) -> dict:
    p = people.get(v.get("by"))
    return {"id": pid, "q": v["q"], "options": [{"text": o["text"], "votes": o["votes"]} for o in v["options"]], "myVote": (v.get("voters") or {}).get(u.id),
            "total": sum(o["votes"] for o in v["options"]), "at": v.get("at"), "closesAt": v.get("closesAt"), "closed": _closed(v), "mine": v.get("by") == u.id,
            "by": {"id": p.id, "name": p.name, "hue": p.hue} if p else None}

def _get(db: Session, t: M.Town, pid: str, lock: bool = False) -> M.KV:
    r = db.get(M.KV, (NS, f"{t.id}:{pid[:20]}"), with_for_update=lock)
    if not r or not isinstance(r.value, dict): raise HTTPException(404, "Poll not found")
    return r


@router.get("/towns/{tid}/polls")
def list_polls(tid: str, before: int | None = None, limit: int = Query(20, ge=1, le=50), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u)
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{t.id}:", autoescape=True))) if isinstance(r.value, dict)]
    away = C.hidden_from(db, u, mem, {r.value.get("by") for r in rows})
    rows = sorted([r for r in rows if r.value.get("by") not in away and (before is None or (r.value.get("at") or 0) < before)], key=lambda r: -(r.value.get("at") or 0))
    more = len(rows) > limit; rows = rows[:limit]
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_({r.value.get("by") for r in rows})))} if rows else {}
    cfg = C.cfg(db, CFG, t.id, DEF)
    return {"items": [_json(r.value, r.key.split(":", 1)[1], u, people) for r in rows], "who": cfg["who"], "next": rows[-1].value.get("at") if more else None,
            "canCreate": cfg["who"] == "members" or mem.role in C.STAFF, "canManage": mem.role in C.STAFF}


class TownPollIn(PollIn): closesAt: int | None = None

@router.post("/towns/{tid}/polls")
def create(tid: str, b: TownPollIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u)
    if C.cfg(db, CFG, t.id, DEF)["who"] != "members" and mem.role not in C.STAFF: raise HTTPException(403, "In this Hood only the owner and admins start polls")
    from .group_perms import need_post; need_post(db, t, mem, u)
    if not b.q.strip() or any(not o.strip() or len(o) > 80 for o in b.options): raise HTTPException(400, "A poll needs a question and 2–6 options")      # as a chat poll
    now = M.now_ms()
    if b.closesAt is not None and not (now < b.closesAt <= now + MAX_OPEN_MS): raise HTTPException(400, "A poll closes within 30 days")
    pid = "pl" + secrets.token_hex(6)
    v = {"town": t.id, "by": u.id, "q": b.q.strip(), "options": [{"text": o.strip(), "votes": 0} for o in b.options], "voters": {}, "at": now, "closesAt": b.closesAt}
    db.add(M.KV(ns=NS, key=f"{t.id}:{pid}", value=v))
    if t.open and not t.approval:      # a public Hood: its text is looked at as a channel message is (routes_chat.channel_send)
        from . import safety_words; safety_words.look(db, u, "hush", " ".join([v["q"], *(o["text"] for o in v["options"])]), f"hood:{t.id}:{pid}")
    audit(db, u.handle, "town.poll", f"{t.id} {pid}"); db.commit()
    return _json(v, pid, u, {u.id: u})


class VoteIn(BaseModel): option: int = Field(ge=0, le=5)

@router.post("/towns/{tid}/polls/{pid}/vote")
def vote(tid: str, pid: str, b: VoteIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u)
    r = _get(db, t, pid, lock=True); v = r.value          # one vote at a time per poll (as routes_chat.vote)
    if v.get("by") in C.hidden_from(db, u, mem, {v.get("by")}): raise HTTPException(404, "Poll not found")
    if _closed(v): raise HTTPException(409, "This poll has closed")
    if b.option >= len(v["options"]): raise HTTPException(400, "Unknown option")
    if u.id in (v.get("voters") or {}): raise HTTPException(409, "You already voted")
    p = {**v, "options": [dict(o) for o in v["options"]], "voters": {**(v.get("voters") or {}), u.id: b.option}}
    p["options"][b.option]["votes"] += 1; r.value = p; db.commit()
    return _json(p, pid, u, {})


def _maker_or(mem: M.TownMember, v: dict, u: M.User, roles: tuple) -> None:
    if v.get("by") != u.id and mem.role not in roles: raise HTTPException(403, "Only who started the poll, or the Hood's owner and admins, can do this")

@router.post("/towns/{tid}/polls/{pid}/close")
def close(tid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u); r = _get(db, t, pid, lock=True); _maker_or(mem, r.value, u, C.STAFF)
    r.value = {**r.value, "closed": True, "closedAt": M.now_ms()}; db.commit(); return _json(r.value, pid, u, {})

@router.delete("/towns/{tid}/polls/{pid}")
def remove(tid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u); r = _get(db, t, pid); _maker_or(mem, r.value, u, C.MODS)
    db.delete(r); audit(db, u.handle, "town.poll_delete", f"{t.id} {pid}"); db.commit(); return {"ok": True}


class CfgIn(BaseModel): who: Literal["members", "admins"]

@router.put("/towns/{tid}/polls/settings")
def settings(tid: str, b: CfgIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, _ = C.staff(db, tid, u)
    db.merge(M.KV(ns=CFG, key=t.id, value={"who": b.who})); audit(db, u.handle, "town.poll_settings", f"{t.id} who={b.who}"); db.commit(); return {"who": b.who}


def erase(db: Session, uid: str) -> None:
    """Account erasure (erase_extra.run): the person's polls go; their votes leave everyone else's polls."""
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS).with_for_update()).all():
        v = r.value if isinstance(r.value, dict) else {}
        if v.get("by") == uid: db.delete(r); continue
        if uid in (v.get("voters") or {}):
            i = v["voters"][uid]; opts = [dict(o) for o in v["options"]]
            if 0 <= i < len(opts): opts[i]["votes"] = max(0, opts[i]["votes"] - 1)
            r.value = {**v, "options": opts, "voters": {k: x for k, x in v["voters"].items() if k != uid}}

def forget_town(db: Session, tid: str) -> None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{tid}:", autoescape=True))): db.delete(r)
    if (r := db.get(M.KV, (CFG, tid))): db.delete(r)
