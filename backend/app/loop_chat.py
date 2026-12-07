"""R155: what three modules add inside an ordinary Hush chat. Members, blocks and leaving are the chat's own (conv_for).
  LifeSync     tasks: somebody does it, by a date, with a reminder. (Rotating chores: Chore Rotation. Lists: Pacts.)
  ApproveFlow  requests: up to 5 reviewers, one after the other; the first no ends it. Only the sender and the reviewers see it; every decision stays with its time.
               A file is one that is in the chat already (fileId = its message): whoever can't open it there can't open it here.
  SplitNow     a reminder to whoever still owes on a Hush Tab; the expenses, shares and balances are the Tab's. No money moves here.

  GET · POST /loop-chat/{conv}/tasks {title, about, who, dueAt?} · POST /loop-chat/tasks/{id} {status: open|doing|done} · DELETE /loop-chat/tasks/{id}
  GET · POST /loop-chat/{conv}/requests {title, about, reviewers, fileId?} · POST /loop-chat/requests/{id} {approve, text} · DELETE /loop-chat/requests/{id} (take back, while it waits)
  POST /loop-chat/tabs/{id}/remind (who paid, once a day)"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .feature_center import PLATFORM_OK, limit, may
from .ratelimit import write_limit
from .routes_addons import conv_for
from .security import current_user

router = APIRouter(tags=["loop-chat"])
PLATFORM_OK.update(("lifeSync", "approveFlow", "splitNow"))
DAY, OPEN_MAX, STEPS = 86_400_000, 50, 5
ROUTE = {"lifeSync": "ChatTasks", "approveFlow": "ChatApprovals"}


class LoopRecord(Base):
    __tablename__ = "loop_records"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("lr"))
    module: Mapped[str] = mapped_column(String(20)); conv_id: Mapped[str] = mapped_column(String(40))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120)); about: Mapped[str] = mapped_column(String(600), default="")
    status: Mapped[str] = mapped_column(String(8))      # task: open | doing | done; request: waiting | approved | rejected
    due_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); reminded: Mapped[bool] = mapped_column(Boolean, default=False); file_id: Mapped[str | None] = mapped_column(String(40), nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_loop_records_chat", "conv_id", "module", "at"), Index("ix_loop_records_due", "status", "due_at"))


class LoopRecordPerson(Base):
    """Who does the task, or a reviewer: step 0 comes first."""
    __tablename__ = "loop_record_people"
    record_id: Mapped[str] = mapped_column(ForeignKey("loop_records.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    step: Mapped[int] = mapped_column(Integer, default=0); status: Mapped[str] = mapped_column(String(8), default="waiting")      # waiting | yes | no
    text: Mapped[str] = mapped_column(String(300), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def need(db: Session, u: M.User, module: str):
    if not may(db, u, module, "hush"): raise HTTPException(404, "Not available")

def people(db: Session, rid: str) -> list[LoopRecordPerson]:
    return list(db.scalars(select(LoopRecordPerson).where(LoopRecordPerson.record_id == rid).order_by(LoopRecordPerson.step)))

def file_of(db: Session, u: M.User, c: M.Conv, mid: str | None) -> dict | None:
    """The file of a message, with the rules of the chat's own files page (routes_chat2.conv_media)."""
    from .routes_chat import my_state, visible
    from .routes_media import signed_attachment
    m = db.get(M.ChatMsg, mid) if mid else None; a = (m.attachment or {}) if m else {}
    if not m or m.conv_id != c.id or m.deleted or m.enc is not None or m.at > M.now_ms() or (m.send_at or 0) > M.now_ms() or not visible(m, u, M.now_ms()) or m.kind in ("snap", "viewonce") or a.get("viewOnce") or not a.get("url") or m.id in (my_state(c, u.id).get("hidden") or []): return None
    from .routes_groups import settings
    if not settings(c)["allowDownload"]: return {"name": a.get("name"), "url": None}      # this group doesn't let files be saved: they open in the chat's own page
    return signed_attachment({k: a.get(k) for k in ("url", "name", "size", "mime", "kind")}, db=db, viewer=u.id, conv=c)

def show(db: Session, r: LoopRecord, me: M.User, c: M.Conv) -> dict:
    """Names only of people who are still in the chat and whom this person may see."""
    from .loop_sessions import hidden_from
    from .v2common import user_json
    ps = people(db, r.id); gone = hidden_from(db, me, [r.user_id, *(p.user_id for p in ps)])
    name = lambda i: user_json(db.get(M.User, i)) if i in c.members and i not in gone else None      # noqa: E731
    now = next((p for p in ps if p.status == "waiting"), None)
    return {"id": r.id, "title": r.title, "about": r.about, "status": r.status, "dueAt": r.due_at, "at": r.at, "mine": r.user_id == me.id, "by": name(r.user_id), "hasFile": r.file_id is not None, "file": file_of(db, me, c, r.file_id),
            "myTurn": bool(now and now.user_id == me.id and r.status != "rejected"),
            "people": [{"user": name(p.user_id), "status": p.status, "text": p.text if p.user_id not in gone else "", "at": p.at} for p in ps]}

def tell(db: Session, r: LoopRecord, uid: str, title: str, by: str | None = None):
    """After the commit. Never to somebody who left the chat, across a block, or with the module off for them. The chat may be locked: no title in the push."""
    from .loop_sessions import hidden_from
    from .push import queue
    u, c = db.get(M.User, uid), db.get(M.Conv, r.conv_id)
    if not u or not c or uid not in c.members or (by and (uid == by or hidden_from(db, u, [by]))) or not may(db, u, r.module, "hush"): return
    queue(uid, "addon", title, "Open the chat to see it", {"route": ROUTE[r.module], "params": {"convId": r.conv_id}, "feature": r.module})

def load(db: Session, u: M.User, rid: str, module: str, gate: bool = True) -> tuple[LoopRecord, M.Conv]:
    if gate: need(db, u, module)
    r = db.get(LoopRecord, rid, with_for_update=True, populate_existing=True)
    if not r or r.module != module: raise HTTPException(404, "Not found")
    c = conv_for(db, r.conv_id, u)
    if module == "approveFlow" and u.id != r.user_id and not db.get(LoopRecordPerson, (rid, u.id)): raise HTTPException(404, "Not found")
    return r, c

def listed(db: Session, u: M.User, cid: str, module: str) -> dict:
    need(db, u, module); c = conv_for(db, cid, u); q = select(LoopRecord).where(LoopRecord.conv_id == c.id, LoopRecord.module == module)
    if module == "approveFlow": q = q.where((LoopRecord.user_id == u.id) | LoopRecord.id.in_(select(LoopRecordPerson.record_id).where(LoopRecordPerson.user_id == u.id)))
    from .v2common import user_json
    from .loop_sessions import hidden_from
    gone = hidden_from(db, u, list(c.members))
    return {"items": [show(db, r, u, c) for r in db.scalars(q.order_by(LoopRecord.at.desc()).limit(100))],
            "members": [user_json(x) for i in c.members if i not in gone and (x := db.get(M.User, i)) and (i != u.id or module == "lifeSync")]}

def create(db: Session, u: M.User, cid: str, module: str, b, who: list[str], status: str, due: int | None = None, file: str | None = None) -> tuple[LoopRecord, M.Conv]:
    from .loop_sessions import hidden_from
    from .routes_trust import assert_not_restricted
    need(db, u, module); assert_not_restricted(u); c = conv_for(db, cid, u); who = list(dict.fromkeys(who)); title = " ".join(b.title.split())
    if not title: raise HTTPException(400, "Add a title")
    gone = hidden_from(db, u, [i for i in who if i != u.id])
    if any(i not in c.members or i in gone or not (t := db.get(M.User, i)) or not may(db, t, module, "hush") for i in who): raise HTTPException(400, "Choose people who are in this chat and can use this")
    if file and not file_of(db, u, c, file): raise HTTPException(400, "This file isn't in the chat any more")
    most = OPEN_MAX if (n := limit(db, u, module)) is None else n
    db.get(M.User, u.id, with_for_update=True)      # two at once: the second one counts the first
    if (db.scalar(select(func.count()).select_from(LoopRecord).where(LoopRecord.user_id == u.id, LoopRecord.module == module, LoopRecord.status.in_(("open", "doing", "waiting")))) or 0) >= most:
        raise HTTPException(429, f"Your plan allows {most} open at a time")
    r = LoopRecord(module=module, conv_id=c.id, user_id=u.id, title=title, about=b.about.strip(), status=status, due_at=due, file_id=file); db.add(r); db.flush()
    for i, x in enumerate(who): db.add(LoopRecordPerson(record_id=r.id, user_id=x, step=i))
    db.commit(); return r, c


# ---------------------------------------------------------------- LifeSync
class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=120); about: str = Field(default="", max_length=600); who: str = Field(max_length=40); dueAt: int | None = None
class TaskStatus(BaseModel): status: str = Field(pattern="^(open|doing|done)$")

@router.get("/loop-chat/{cid}/tasks")
def tasks(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return listed(db, u, cid, "lifeSync")

@router.post("/loop-chat/{cid}/tasks")
def task_add(cid: str, b: TaskIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if b.dueAt is not None and not M.now_ms() < b.dueAt < M.now_ms() + 366 * DAY: raise HTTPException(400, "Choose a time in the coming year")
    from .loop_sessions import hidden_from
    if b.who and hidden_from(db, u, [b.who]): raise HTTPException(404, "This person isn't here")
    r, c = create(db, u, cid, "lifeSync", b, [b.who], "open", b.dueAt); tell(db, r, b.who, f"{u.name} gave you a task", u.id); return show(db, r, u, c)

@router.post("/loop-chat/tasks/{rid}")
def task_status(rid: str, b: TaskStatus, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, c = load(db, u, rid, "lifeSync"); ps = people(db, rid)
    if u.id != r.user_id and all(p.user_id != u.id for p in ps): raise HTTPException(403, "This task is somebody else's")
    new = r.status != b.status; r.status = b.status; db.commit()
    if new and b.status == "done":
        for i in {r.user_id, *(p.user_id for p in ps)}: tell(db, r, i, f"{u.name} finished a task", u.id)
    return show(db, r, u, c)

@router.delete("/loop-chat/tasks/{rid}")
def task_delete(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _delete(db, u, rid, "lifeSync")

def _delete(db: Session, u: M.User, rid: str, module: str) -> dict:
    """Also with the module off."""
    r, _ = load(db, u, rid, module, gate=False)
    if r.user_id != u.id: raise HTTPException(403, "Only who made it can delete it")
    if r.status in ("approved", "rejected"): raise HTTPException(409, "It has been decided and stays in the history")
    db.delete(r); db.commit(); return {"ok": True}


# ---------------------------------------------------------------- ApproveFlow
class RequestIn(BaseModel):
    title: str = Field(min_length=1, max_length=120); about: str = Field(default="", max_length=600); reviewers: list[str] = Field(min_length=1, max_length=STEPS); fileId: str | None = Field(default=None, max_length=40)
class DecideIn(BaseModel): approve: bool; text: str = Field(default="", max_length=300)

@router.get("/loop-chat/{cid}/requests")
def requests(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return listed(db, u, cid, "approveFlow")

@router.post("/loop-chat/{cid}/requests")
def request_add(cid: str, b: RequestIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if u.id in b.reviewers: raise HTTPException(400, "Somebody else has to review it")
    r, c = create(db, u, cid, "approveFlow", b, b.reviewers, "waiting", file=b.fileId); tell(db, r, b.reviewers[0], f"{u.name} asks for your approval", u.id); return show(db, r, u, c)

@router.post("/loop-chat/requests/{rid}")
def request_decide(rid: str, b: DecideIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, c = load(db, u, rid, "approveFlow"); ps = people(db, rid); now = next((p for p in ps if p.status == "waiting"), None)
    if r.status != "waiting" or not now: raise HTTPException(409, "This has been decided")
    if now.user_id != u.id: raise HTTPException(403, "It's not your turn")
    if not b.approve and not b.text.strip(): raise HTTPException(400, "Say why")
    now.status, now.text, now.at = ("yes" if b.approve else "no"), b.text.strip(), M.now_ms()
    nxt = next((p for p in ps if p.status == "waiting"), None) if b.approve else None
    if not nxt: r.status = "approved" if b.approve else "rejected"
    db.commit()
    if nxt: tell(db, r, nxt.user_id, "A request needs your approval", r.user_id)
    else: tell(db, r, r.user_id, f"Your request was {r.status}", u.id)
    return show(db, r, u, c)

@router.delete("/loop-chat/requests/{rid}")
def request_delete(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _delete(db, u, rid, "approveFlow")


# ---------------------------------------------------------------- SplitNow
@router.post("/loop-chat/tabs/{tid}/remind")
def remind(tid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .loop_sessions import hidden_from
    from .push import queue
    from .routes_trust import assert_not_restricted
    need(db, u, "splitNow"); assert_not_restricted(u)
    if not may(db, u, "addons.hush.tab"): raise HTTPException(404, "Not available")
    t = db.get(M.Tab, tid, with_for_update=True)
    if not t: raise HTTPException(404, "Tab not found")
    c = conv_for(db, t.conv_id, u)
    if t.paid_by != u.id: raise HTTPException(403, "Only who paid can remind the others")
    k = db.get(M.KV, ("tab_remind", tid))
    if k and (k.value or {}).get("at", 0) > M.now_ms() - DAY: raise HTTPException(429, "You can send one reminder a day")
    owing = [i for i in t.split or {} if i != u.id and i not in (t.settled or []) and i in c.members]; gone = hidden_from(db, u, owing); owing = [i for i in owing if i not in gone]
    if not owing: raise HTTPException(409, "Nobody owes anything on this")
    if k: k.value = {"at": M.now_ms()}
    else: db.add(M.KV(ns="tab_remind", key=tid, value={"at": M.now_ms()}))
    db.commit()
    for i in owing: queue(i, "addon", f"{u.name} sent a reminder about a shared expense", "Open the chat to see it", {"route": "HushTab", "params": {"convId": c.id}, "feature": "splitNow"})
    return {"reminded": len(owing)}


def tidy(db: Session) -> int:
    """One reminder in the day before a task is due."""
    now = M.now_ms(); rows = list(db.scalars(select(LoopRecord).where(LoopRecord.status.in_(("open", "doing")), LoopRecord.reminded == False, LoopRecord.due_at.between(now, now + DAY)).limit(500).with_for_update(skip_locked=True)))  # noqa: E712
    for r in rows: r.reminded = True
    db.commit()
    for r in rows:
        for p in people(db, r.id): tell(db, r, p.user_id, "A task is due within a day", None if p.user_id == r.user_id else r.user_id)
    return len(rows)
