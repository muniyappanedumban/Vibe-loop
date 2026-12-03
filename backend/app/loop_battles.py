"""Loop Battles (owner doc A/L3): two creators put one released Loop each side by side and people vote. Switch: features.loopBattles (OFF).
No money, bets, prizes or paid votes. Totals only: nobody is ever told who voted for what.

  POST   /loop-battles            {postId, theirPostId}   ask: each Drop is the public side of a released Loop
  POST   /loop-battles/{id}/answer {accept}               the other creator; only a yes starts it, for 24 hours
  POST   /loop-battles/{id}/vote  {choice: a|b}           once per person (the database refuses a second), never in your own battle
  DELETE /loop-battles/{id}                               either creator, at any time
  GET    /loop-battles                                    live ones I may see, my own, and the Drops I could put up

Who sees and votes: only who may open BOTH Drops now (viewable_post: blocks, private accounts, audience, hidden, leaving). Both Loops must still be released.
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, String, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from .db import Base, get_db
from . import models as M
from .security import audit, current_user, require

router = APIRouter(tags=["loops"])
HOURS = 24; MAX_OPEN = 5


class LoopBattle(Base):
    __tablename__ = "loop_battles"
    __table_args__ = (CheckConstraint("a_user <> b_user", name="ck_loop_battle_two_people"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("lb"))
    a_user: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True); b_user: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    a_post: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True); b_post: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True)
    a_loop: Mapped[str] = mapped_column(ForeignKey("loops.id", ondelete="CASCADE"), index=True); b_loop: Mapped[str] = mapped_column(ForeignKey("loops.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(10), default="asked")     # asked | live
    ends_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class LoopBattleVote(Base):
    __tablename__ = "loop_battle_votes"
    battle_id: Mapped[str] = mapped_column(ForeignKey("loop_battles.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    choice: Mapped[str] = mapped_column(String(1)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def on(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    from .realtime import feature
    if not feature(db, u, "loopBattles"): raise HTTPException(403, "Loop Battles are turned off")
    return u


def _loop(db: Session, p: M.Post) -> M.Loop:
    """The released Loop this Drop is the public side of. Both must belong to the same person."""
    kv = db.get(M.KV, ("loopPost", p.id)); lp = db.get(M.Loop, kv.value) if kv and isinstance(kv.value, str) else None
    if not lp or lp.status != "released" or lp.owner_id != p.author_id: raise HTTPException(409, "Both Drops must come from a released Loop")
    if p.audience != "public": raise HTTPException(409, "Both Drops must be public")
    return lp


def _open(db: Session, b: LoopBattle, u: M.User) -> bool:
    """May this person see the battle now? Asked again each time, so a block, a hidden Drop or a withdrawn Loop ends it for them at once."""
    from .routes_feed import viewable_post
    try:
        for pid in (b.a_post, b.b_post): _loop(db, viewable_post(db, pid, u))
    except HTTPException: return False
    return True


def _json(db: Session, b: LoopBattle, u: M.User) -> dict:
    n = dict(db.execute(select(LoopBattleVote.choice, func.count()).where(LoopBattleVote.battle_id == b.id).group_by(LoopBattleVote.choice)).all())
    mine = db.get(LoopBattleVote, (b.id, u.id)); now = M.now_ms()
    side = lambda pid, uid, k: {"postId": pid, "userId": uid, "handle": db.get(M.User, uid).handle, "title": db.get(M.Post, pid).text[:120], "votes": n.get(k, 0)}  # noqa: E731
    return {"id": b.id, "status": "ended" if b.ends_at and b.ends_at <= now else b.status, "endsAt": b.ends_at, "a": side(b.a_post, b.a_user, "a"), "b": side(b.b_post, b.b_user, "b"),
            "myVote": mine.choice if mine else None, "canVote": b.status == "live" and (b.ends_at or 0) > now and u.id not in (b.a_user, b.b_user) and not mine}


def _drops(db: Session, u: M.User) -> list[dict]:
    """My public Drops that are the public side of a released Loop."""
    out = []
    for p in db.scalars(select(M.Post).join(M.KV, (M.KV.ns == "loopPost") & (M.KV.key == M.Post.id)).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at == None)  # noqa: E711,E712
                        .order_by(M.Post.at.desc()).limit(30)):
        try: _loop(db, p); out.append({"postId": p.id, "title": p.text[:120]})
        except HTTPException: pass
    return out


def forget_post(db: Session, pid: str) -> None:
    """A deleted Drop takes its battles and their votes along (the votes go with the battle)."""
    db.execute(delete(LoopBattle).where(or_(LoopBattle.a_post == pid, LoopBattle.b_post == pid)))


class AskIn(BaseModel): postId: str = Field(max_length=40); theirPostId: str = Field(max_length=40)
class AnswerIn(BaseModel): accept: bool
class VoteIn(BaseModel): choice: Literal["a", "b"]


@router.post("/loop-battles")
def ask(b: AskIn, req: Request, u: M.User = Depends(on), _: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    from .ratelimit import client_ip, enforce_write; enforce_write("post", u.id, client_ip(req), db, u)
    from .routes_feed import viewable_post
    mine, theirs = viewable_post(db, b.postId, u), viewable_post(db, b.theirPostId, u)
    if mine.author_id != u.id or theirs.author_id == u.id: raise HTTPException(400, "Choose one of your Drops and one of somebody else's")
    la, lb = _loop(db, mine), _loop(db, theirs); them = db.get(M.User, theirs.author_id)
    try: viewable_post(db, mine.id, them)
    except HTTPException: raise HTTPException(404, "Post not found")
    db.get(M.User, u.id, with_for_update=True)      # two taps at once: the second sees the first
    waiting = [x for x in db.scalars(select(LoopBattle).where(LoopBattle.a_user == u.id)) if x.status == "asked" or (x.ends_at or 0) > M.now_ms()]
    if len(waiting) >= MAX_OPEN: raise HTTPException(409, f"You can have {MAX_OPEN} battles open at once")
    if any(x.b_user == them.id for x in waiting): raise HTTPException(409, "You already have a battle open with this creator")
    r = LoopBattle(a_user=u.id, b_user=them.id, a_post=mine.id, b_post=theirs.id, a_loop=la.id, b_loop=lb.id); db.add(r); db.flush()
    db.add(M.Notice(user_id=them.id, kind="loop", title=f"{u.name} asks for a Loop Battle", body="It starts only if you say yes.", route="LoopBattles", params={"id": r.id}))
    audit(db, u.handle, "loop_battle.ask", r.id); db.commit(); return _json(db, r, u)


def _mine(db: Session, bid: str, u: M.User) -> LoopBattle:
    r = db.get(LoopBattle, bid, with_for_update=True)
    if not r or u.id not in (r.a_user, r.b_user): raise HTTPException(404, "Battle not found")
    return r


@router.post("/loop-battles/{bid}/answer")
def answer(bid: str, b: AnswerIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    r = _mine(db, bid, u)
    if u.id != r.b_user: raise HTTPException(403, "Only the creator who was asked can answer")
    if r.status != "asked": raise HTTPException(409, "Already answered")
    if not b.accept: db.delete(r); db.commit(); return {"ok": True}
    if not _open(db, r, u) or not _open(db, r, db.get(M.User, r.a_user)): raise HTTPException(409, "One of the Drops isn't available any more")
    r.status, r.ends_at = "live", M.now_ms() + HOURS * 3_600_000
    audit(db, u.handle, "loop_battle.start", r.id); db.commit(); return _json(db, r, u)


@router.post("/loop-battles/{bid}/vote")
def vote(bid: str, b: VoteIn, req: Request, u: M.User = Depends(on), db: Session = Depends(get_db)):
    from .ratelimit import client_ip, enforce_write; enforce_write("react", u.id, client_ip(req), db, u)
    r = db.get(LoopBattle, bid)
    if not r or r.status != "live" or not _open(db, r, u): raise HTTPException(404, "Battle not found")
    if u.id in (r.a_user, r.b_user): raise HTTPException(403, "You can't vote in your own battle")
    if (r.ends_at or 0) <= M.now_ms(): raise HTTPException(409, "This battle has ended")
    db.add(LoopBattleVote(battle_id=r.id, user_id=u.id, choice=b.choice))
    try: db.commit()
    except IntegrityError: db.rollback(); raise HTTPException(409, "You already voted")
    return _json(db, r, u)


@router.delete("/loop-battles/{bid}")
def stop(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):   # also while the feature is off: leaving is always possible
    r = _mine(db, bid, u); db.delete(r); audit(db, u.handle, "loop_battle.stop", bid); db.commit(); return {"ok": True}


@router.get("/loop-battles")
def battles(u: M.User = Depends(on), db: Session = Depends(get_db)):
    mine = list(db.scalars(select(LoopBattle).where(or_(LoopBattle.a_user == u.id, LoopBattle.b_user == u.id)).order_by(LoopBattle.at.desc()).limit(50)))
    live = list(db.scalars(select(LoopBattle).where(LoopBattle.status == "live", LoopBattle.ends_at > M.now_ms(), LoopBattle.a_user != u.id, LoopBattle.b_user != u.id)
                           .order_by(LoopBattle.ends_at).limit(50)))
    return {"mine": [{**_json(db, r, u), "asked": r.b_user == u.id and r.status == "asked"} for r in mine if _open(db, r, u)], "live": [_json(db, r, u) for r in live if _open(db, r, u)], "myDrops": _drops(db, u)}
