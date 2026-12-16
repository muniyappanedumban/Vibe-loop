"""One board that the people of a chat draw on together: a Hush chat or group, a call there, a Loop Live class (owner 16 Dec 2026). features.sharedBoard, OFF, and each person's own off switch.
The server never sees the drawing. The phone that opens a board makes its key and seals it to each person's own device keys (e2ee.ts); every line, word and colour arrives here already sealed.
Kept beside them: who, when, and which chat. All of it goes when the board is closed, or after some hours without a new line (limits.sharedBoardHours).

  GET    /conv/{cid}/board                  the open board, my sealed key, who waits for one, and the sealed marks in order
  POST   /conv/{cid}/board                  {id, enc}: open one; enc is its key, sealed to myself. One board in a chat: a second one answers with the first
  POST   /conv/{cid}/board/want             {id}: I have no key (or it doesn't open): a phone that has it seals one for me
  POST   /conv/{cid}/board/keys             {id, to, enc}
  POST   /conv/{cid}/board/marks            {id, ref, box}: one line or text; the same ref again is the same mark
  DELETE /conv/{cid}/board/marks/{ref}?id=  undo: my own marks only
  POST   /conv/{cid}/board/clean            {id}: whoever opened it
  DELETE /conv/{cid}/board?id=              close: whoever opened it, or the group's admins; also with the switch OFF
KV ns "board", key conv id {id, by, at, last, n, keys: {person: {by, enc}}, want: [person]}; ns "boardmark", key "{board}:{ref}" {by, at, n, box}. Events board.* (realtime.py), never kept for a replay."""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_center import USER_OFF
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

NAME, NS, MARK, HOUR = "sharedBoard", "board", "boardmark", 3_600_000
BASE["features"].setdefault(NAME, False); META[NAME] = ("hush", "vibeloop7", "normal", ["e2ee"]); USER_OFF |= {NAME}
router = APIRouter(tags=["shared-board"]); WRITE = write_limit("shared_board")
ID, REF, B64 = r"^[a-f0-9]{16}$", r"^[a-z0-9]{8,24}$", re.compile(r"^[A-Za-z0-9+/]+={0,2}$")


def hours(db: Session) -> int:
    from .user_app import limit
    return limit(db, "limits.sharedBoardHours", 24, 1, 168)
def most(db: Session) -> int:
    from .user_app import limit
    return limit(db, "limits.sharedBoardMarks", 600, 50, 2000)

def _on(db: Session, u: M.User) -> bool:
    from .feature_center import may
    from .realtime import feature
    return feature(db, u, "sharedBoard") is True and may(db, u, NAME)

def _chat(db: Session, cid: str, u: M.User, gate: bool = True) -> M.Conv:
    from .private_chats import reading
    from .routes_chat import get_conv
    if gate and not _on(db, u): raise HTTPException(404, "Not available")
    c = get_conv(db, cid[:40], u); reading(db, u, c)
    if u.id not in c.members: raise HTTPException(404, "Conversation not found")
    return c

def _draws(db: Session, c: M.Conv, u: M.User) -> bool:
    """Whoever may write in this chat may draw in it."""
    from .routes_groups import can_post
    from .v2common import blocked_between
    if not can_post(c, u.id, db): return False
    return bool(c.group) or not any(blocked_between(db, u.id, i) for i in c.members if i != u.id)

def _need_draw(db: Session, c: M.Conv, u: M.User):
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    if not _draws(db, c, u): raise HTTPException(403, "You can't write in this chat")

def _row(db: Session, cid: str, bid: str) -> M.KV:
    r = kv_lock(db, NS, cid) if db.get(M.KV, (NS, cid)) else None
    if not r or (r.value or {}).get("id") != bid: raise HTTPException(410, "This board is closed")
    return r

def _marks(bid: str): return (M.KV.ns == MARK, M.KV.key.startswith(f"{bid}:", autoescape=True))

def _tell(db: Session, c: M.Conv, u: M.User, what: str, **more):
    from .realtime import hub
    from .v2common import blocked_ids
    no = blocked_ids(db, u.id); hub.publish([i for i in c.members if i not in no], {"type": f"board.{what}", "convId": c.id, "userId": u.id, **more})


class Enc(BaseModel):
    """The sealed key as the phone makes it (e2ee.ts, v2): one small box for each device."""
    v: int = Field(ge=2, le=2); nonce: str = Field(min_length=32, max_length=32); senderKey: str = Field(min_length=44, max_length=44); boxes: dict[str, str] = Field(min_length=1, max_length=12)
    @field_validator("boxes")
    @classmethod
    def _small(cls, v):
        if any(len(k) != 44 or len(x) > 400 or not B64.match(k) or not B64.match(x) for k, x in v.items()): raise ValueError("Not a sealed key")
        return v

class Which(BaseModel): id: str = Field(pattern=ID)
class Open(Which): enc: Enc
class Give(Open): to: str = Field(min_length=1, max_length=40)
class Mark(Which):
    ref: str = Field(pattern=REF); box: str = Field(min_length=40, max_length=24_000)
    @field_validator("box")
    @classmethod
    def _sealed(cls, v):
        if not B64.match(v): raise ValueError("Not sealed")
        return v


def view(db: Session, c: M.Conv, u: M.User, peek: bool = False) -> dict:
    from .leaving import gone_for
    from .routes_groups import role
    from .v2common import blocked_ids
    r = db.get(M.KV, (NS, c.id), populate_existing=True); draws = _draws(db, c, u); out = {"open": False, "canDraw": draws, "most": most(db), "hours": hours(db)}
    if not r or not r.value: return out
    v = r.value; no = blocked_ids(db, u.id); by = db.get(M.User, v["by"]); rows = [] if peek else sorted(db.scalars(select(M.KV).where(*_marks(v["id"]))), key=lambda x: x.value["n"])
    return {**out, "open": True, "id": v["id"], "by": {"id": v["by"], "name": by.name if by and not gone_for(u, by) else ""}, "mine": v["by"] == u.id, "canClose": v["by"] == u.id or bool(c.group and role(c, u.id) in ("owner", "admin")),
            "key": (v.get("keys") or {}).get(u.id), "want": [i for i in v.get("want") or [] if i in c.members and i != u.id and i not in no],
            "marks": [{"ref": x.key.split(":", 1)[1], "by": x.value["by"], "box": x.value["box"]} for x in rows if x.value["by"] not in no]}


@router.get("/conv/{cid}/board")
def look(cid: str, peek: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return view(db, _chat(db, cid, u), u, peek)      # peek: is one open, without its marks

@router.post("/conv/{cid}/board")
def open_board(cid: str, b: Open, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    c = _chat(db, cid, u); _need_draw(db, c, u); r = kv_lock(db, NS, c.id, {})
    if not (r.value or {}).get("id"):
        if db.scalar(select(M.KV.key).where(*_marks(b.id)).limit(1)): raise HTTPException(409, "Open it again")
        now = M.now_ms(); r.value = {"id": b.id, "by": u.id, "at": now, "last": now, "n": 0, "keys": {u.id: {"by": u.id, "enc": b.enc.model_dump()}}, "want": []}; db.commit(); _tell(db, c, u, "open", id=b.id, name=u.name)
    else: db.commit()
    return view(db, c, u)

@router.post("/conv/{cid}/board/want")
def want(cid: str, b: Which, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    c = _chat(db, cid, u); r = _row(db, c.id, b.id); v = r.value
    r.value = {**v, "keys": {k: x for k, x in (v.get("keys") or {}).items() if k != u.id}, "want": [*(i for i in v.get("want") or [] if i != u.id), u.id][-500:]}; db.commit()
    _tell(db, c, u, "want", id=b.id); return {"ok": True}

@router.post("/conv/{cid}/board/keys")
def give(cid: str, b: Give, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Only for somebody of this chat who asked, and only from somebody who holds the key."""
    from .realtime import hub
    from .v2common import blocked_between
    c = _chat(db, cid, u); r = _row(db, c.id, b.id); v = r.value; keys = v.get("keys") or {}
    if u.id not in keys or b.to not in c.members or blocked_between(db, u.id, b.to): raise HTTPException(404, "Not found")
    if b.to in (v.get("want") or []):      # two phones answer at once: the first key stays
        k = {"by": u.id, "enc": b.enc.model_dump()}; r.value = {**v, "keys": {**keys, b.to: k}, "want": [i for i in v["want"] if i != b.to]}; db.commit()
        hub.publish([b.to], {"type": "board.key", "convId": c.id, "userId": u.id, "id": b.id, "key": k})
    return {"ok": True}

@router.post("/conv/{cid}/board/marks")
def mark(cid: str, b: Mark, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    c = _chat(db, cid, u); _need_draw(db, c, u); r = _row(db, c.id, b.id); key = f"{b.id}:{b.ref}"
    if old := db.get(M.KV, (MARK, key)):
        if old.value["by"] != u.id: raise HTTPException(409, "Try again")
        return {"ok": True}      # sent twice
    if len(db.scalars(select(M.KV.key).where(*_marks(b.id)).limit(m := most(db))).all()) >= m: raise HTTPException(409, "The board is full. Clean it, or open a new one")
    now = M.now_ms(); n = int(r.value.get("n") or 0) + 1; r.value = {**r.value, "n": n, "last": now}
    db.add(M.KV(ns=MARK, key=key, value={"by": u.id, "at": now, "n": n, "box": b.box})); db.commit()
    _tell(db, c, u, "mark", id=b.id, ref=b.ref, box=b.box); return {"ok": True}

@router.delete("/conv/{cid}/board/marks/{ref}")
def undo(cid: str, ref: str, id: str = Query(pattern=ID), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _chat(db, cid, u); _row(db, c.id, id); x = db.get(M.KV, (MARK, f"{id}:{ref[:24]}"))
    if x and x.value["by"] == u.id: db.delete(x); db.commit(); _tell(db, c, u, "undo", id=id, ref=ref[:24])
    return {"ok": True}

@router.post("/conv/{cid}/board/clean")
def clean(cid: str, b: Which, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    c = _chat(db, cid, u); r = _row(db, c.id, b.id)
    if r.value["by"] != u.id: raise HTTPException(403, "Only the person who opened the board can clean it")
    db.execute(delete(M.KV).where(*_marks(b.id))); r.value = {**r.value, "last": M.now_ms()}; db.commit(); _tell(db, c, u, "clean", id=b.id); return {"ok": True}

@router.delete("/conv/{cid}/board")
def close(cid: str, id: str = Query(pattern=ID), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import role
    c = _chat(db, cid, u, gate=False); r = _row(db, c.id, id)
    if r.value["by"] != u.id and not (c.group and role(c, u.id) in ("owner", "admin")): raise HTTPException(403, "Only the person who opened the board can close it")
    _drop(db, r); db.commit(); _tell(db, c, u, "close", id=id); return {"open": False}


def _drop(db: Session, r: M.KV):
    if (r.value or {}).get("id"): db.execute(delete(M.KV).where(*_marks(r.value["id"])))
    db.delete(r)

def forget_person(db: Session, uid: str) -> int:
    """An account is deleted: the boards this person opened go whole; on others, their marks and their key."""
    n = 0
    for k in db.scalars(select(M.KV.key).where(M.KV.ns == NS)).all():
        r = kv_lock(db, NS, k); v = r.value or {}
        if v.get("by") == uid: _drop(db, r); n += 1
        elif uid in (v.get("keys") or {}) or uid in (v.get("want") or []): r.value = {**v, "keys": {i: x for i, x in v["keys"].items() if i != uid}, "want": [i for i in v.get("want") or [] if i != uid]}
    n += db.execute(delete(M.KV).where(M.KV.ns == MARK, M.KV.value["by"].as_string() == uid)).rowcount; return n

def sweep(db: Session) -> int:
    """Nobody drew for some hours, or the chat is gone: the board goes."""
    edge = M.now_ms() - hours(db) * HOUR; n = 0
    for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS)).all():
        if (v or {}).get("last", 0) >= edge and db.get(M.Conv, k): continue
        r = kv_lock(db, NS, k)
        if (r.value or {}).get("last", 0) < edge or not db.get(M.Conv, k): _drop(db, r); n += 1
    db.commit(); return n
