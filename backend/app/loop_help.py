"""R155 SafeCircle: ask your own helpers for help, see who answered, and say when you're fine. Nothing public, and nothing new under it:
the helpers are Silent Check's (friends the person picked), the call goes out by its call_for_help, with its retries. A location is only ever shared by the person, in Orbit.
LoopVib is not an emergency service: every answer carries that line and 112.
  GET /safe-circle · POST /safe-circle {note} · POST /safe-circle/{id}/answer {status: coming|here} (a helper) · POST /safe-circle/{id}/end"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .addons.routes_addons_b17 import B17SilentCheck as Check, call_for_help, helpers_of
from .db import Base, get_db
from .feature_center import may
from .security import current_user

router = APIRouter(tags=["safe-circle"])
AGAIN, DAY = 600_000, 86_400_000      # after 10 minutes a second call goes out again: retries of the first one end after an hour
NOTE = "LoopVib is not an emergency service and can't promise that help comes. If you're in danger, call 112."


class HelpAnswer(Base):
    __tablename__ = "loop_help_answers"
    check_id: Mapped[str] = mapped_column(ForeignKey("b17_silent_checks.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    status: Mapped[str] = mapped_column(String(8)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)      # asked | coming | here


def need(db: Session, u: M.User):
    if not may(db, u, "safeCircle", "hush") or not may(db, u, "addons.hush.silentCheck"): raise HTTPException(404, "Not available")

def running(db: Session, uid: str) -> Check | None:
    """The person's own call from here: asked by nobody else."""
    return db.scalar(select(Check).where(Check.asker_id == uid, Check.target_id == uid, Check.answer == "need_help", Check.answered_at >= M.now_ms() - DAY).order_by(Check.at.desc()).limit(1))

def show(db: Session, u: M.User) -> dict:
    from .addons.routes_addons_b17 import nobody_told, told
    from .safe_arrival import with_phone
    from .loop_sessions import hidden_from
    from .v2common import user_json
    names = lambda ids: (lambda g: [user_json(x) for i in ids if i not in g and (x := db.get(M.User, i))])(hide(ids))      # noqa: E731
    hide = lambda ids: hidden_from(db, u, list(ids))      # noqa: E731  blocked either way, suspended, leaving or gone
    c = running(db, u.id); mine = None
    if c:
        gone = hide(c.alerted or []); a = {x.user_id: x.status for x in db.scalars(select(HelpAnswer).where(HelpAnswer.check_id == c.id))}
        t = told(db, c) or set(); shown = [i for i in c.alerted or [] if i not in gone]
        mine = {"id": c.id, "note": c.note, "at": c.answered_at, "sent": len(t & set(shown)), "nobodyTold": nobody_told(db, c),      # sent: only among the people shown here
                "people": [{"user": user_json(x), "status": a.get(i), "told": i in t} for i in shown if (x := db.get(M.User, i))]}
    rows = db.execute(select(Check, HelpAnswer.status).join(HelpAnswer, HelpAnswer.check_id == Check.id).where(HelpAnswer.user_id == u.id, Check.answer == "need_help", Check.answered_at >= M.now_ms() - DAY).order_by(Check.answered_at.desc())).all()
    gone = hide({x.target_id for x, _ in rows}); calls = [x for x, _ in rows if x.target_id not in gone]; ans = {x.id: st for x, st in rows}
    hs = helpers_of(db, u.id); ok = with_phone(db, hs)      # canReach: yes/no only, for the person's own chosen helpers (vibeloop2)
    return {"note": NOTE, "helpers": [{**x, "canReach": x["id"] in ok} for x in names(hs)], "mine": mine, "calls": [{"id": x.id, "user": user_json(db.get(M.User, x.target_id)), "note": x.note, "at": x.answered_at, "my": ans.get(x.id)} for x in calls]}

@router.get("/safe-circle")
def home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Also when it was closed in the middle of a call: whoever asked, or was asked, still finds it."""
    out = show(db, u)
    if not out["mine"] and not out["calls"]: need(db, u)
    return out

class HelpIn(BaseModel): note: str = Field(default="", max_length=140)

@router.post("/safe-circle")
def ask(b: HelpIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u)
    db.get(M.User, u.id, with_for_update=True, populate_existing=True)      # two taps ask once
    old = running(db, u.id)
    if old and old.answered_at > M.now_ms() - AGAIN: return show(db, u)
    hs = helpers_of(db, u.id)
    if old:      # whom the safe word told stays told (safety_more.sos)
        from .trusted_contacts import trusted_of
        keep = trusted_of(db, u); hs = list(dict.fromkeys([*hs, *(i for i in old.alerted or [] if i in keep)]))
    if not hs: raise HTTPException(409, "You haven't chosen anybody to ask yet. If you're in danger, call 112.")
    call_out(db, u, hs, b.note.strip()); return show(db, u)

def call_out(db: Session, u: M.User, hs: list[str], note: str = "", words: tuple[str, str] | None = None) -> Check:
    """One call to these people: past quiet hours, tried again for an hour. The caller holds the person's row. An older call ends in this one, and who is on the way already stays so."""
    old = running(db, u.id)
    c = Check(asker_id=u.id, target_id=u.id, answer="need_help", note=note or (old.note if old else ""), answered_at=M.now_ms(), alerted=hs); db.add(c); db.flush()
    said = {x.user_id: x.status for x in db.scalars(select(HelpAnswer).where(HelpAnswer.check_id == old.id))} if old else {}      # who is on the way already stays so
    for h in hs: db.add(HelpAnswer(check_id=c.id, user_id=h, status=said.get(h, "asked")))
    if old: old.answer = "ok"
    letters, held = call_for_help(db, u, c, words); db.commit()
    from . import deadletter, push as P
    from .safe_arrival import later_aside
    P._submit(deadletter.now, letters); later_aside(db, held); return c

class AnswerIn(BaseModel): status: str = Field(pattern="^(coming|here)$")

@router.post("/safe-circle/{cid}/answer")
def answer(cid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Also with the module off since: somebody is waiting for it."""
    from .push import queue
    from .v2common import blocked_between
    c = db.get(Check, cid, with_for_update=True, populate_existing=True)
    if c and c.asker_id == c.target_id and c.answer != "need_help" and u.id in (c.alerted or []) and (r := running(db, c.target_id)):      # they asked again since: this answers the newer call
        c, cid = db.get(Check, r.id, with_for_update=True, populate_existing=True), r.id
    if not c or c.asker_id != c.target_id or c.answer != "need_help" or u.id not in (c.alerted or []) or blocked_between(db, u.id, c.target_id): raise HTTPException(404, "This call has ended")
    a = db.get(HelpAnswer, (cid, u.id)); new = not a or a.status != b.status
    if a: a.status, a.at = b.status, M.now_ms()
    else: db.add(HelpAnswer(check_id=cid, user_id=u.id, status=b.status))
    db.commit()
    # whoever stands next to them may read their locked screen: no name, nothing about help
    if new: queue(c.target_id, "addon", "New message", "Open LoopVib to see it", {"route": "SafeCircle", "params": {}, "must": True})
    return {"ok": True}

@router.post("/safe-circle/{cid}/end")
def end(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always possible. What is still on its way to a helper isn't sent any more (safe_arrival.still_true)."""
    from .push import queue
    from .loop_sessions import hidden_from
    db.get(M.User, u.id, with_for_update=True, populate_existing=True)      # as ask(): one after the other
    c = db.get(Check, cid, with_for_update=True, populate_existing=True)
    if not c or c.asker_id != u.id or c.target_id != u.id: raise HTTPException(404, "Not found")
    if c.answer != "need_help" and (r := running(db, u.id)): c = r      # from an older screen: the newer call ends
    first = c.answer == "need_help"; c.answer = "ok"; gone = hidden_from(db, u, c.alerted or []); who = [i for i in c.alerted or [] if i not in gone]; db.commit()
    if first:
        for i in who: queue(i, "addon", f"{u.name[:60]} ended their call for help", "Call them if you're unsure", {"route": "SafeCircle", "params": {}, "must": True})
    return {"ok": True}
