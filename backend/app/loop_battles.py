"""Loop Battles (owner doc A/L3): two creators put one released Loop each side by side and people vote. Switch: features.loopBattles (OFF).
No money, bets, prizes or paid votes. Totals only: nobody is ever told who voted for what.

  POST   /loop-battles            {postId, theirPostId}   ask: each Drop is the public side of a released Loop
  POST   /loop-battles/{id}/answer {accept}               the other creator; only a yes starts it, for 24 hours
  POST   /loop-battles/{id}/vote  {choice: a|b}           once per person (the database refuses a second), never in your own battle
  DELETE /loop-battles/{id}                               either creator, at any time; its votes go
  GET    /loop-battles                                    live ones I may see, my own, and the Drops I could put up

Who sees and votes: only adults who may open BOTH Drops now (viewable_posts: blocks, private accounts, audience, hidden, leaving). Both Loops must still be released and both creators adults.
One ask per creator in 30 days, whatever the answer was; an ask without an answer ends after 7 days.
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, String, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from .db import Base, get_db
from . import models as M
from .adult import is_known_adult, is_minor, need_adult
from .security import audit, current_user, require

router = APIRouter(tags=["loops"])
HOURS = 24; MAX_OPEN = 5; DAY = 86_400_000; ASK_ENDS = 7 * DAY; ASK_AGAIN = 30 * DAY


class LoopBattle(Base):
    __tablename__ = "loop_battles"
    __table_args__ = (CheckConstraint("a_user <> b_user", name="ck_loop_battle_two_people"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("lb"))
    a_user: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True); b_user: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    a_post: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True); b_post: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True)
    a_loop: Mapped[str] = mapped_column(ForeignKey("loops.id", ondelete="CASCADE"), index=True); b_loop: Mapped[str] = mapped_column(ForeignKey("loops.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(10), default="asked")     # asked | live | no (refused, withdrawn or stopped: kept so the same person can't ask again at once)
    ends_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class LoopBattleVote(Base):
    __tablename__ = "loop_battle_votes"
    battle_id: Mapped[str] = mapped_column(ForeignKey("loop_battles.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    choice: Mapped[str] = mapped_column(String(1)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def on(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    from .realtime import feature
    if not feature(db, u, "loopBattles"): raise HTTPException(403, "Loop Battles are turned off")
    need_adult(u, "Loop Battles are for people aged 18 and over")
    return u


def _loops(db: Session, posts: list[M.Post]) -> dict[str, M.Loop]:
    """Drop id → the released Loop it is the public side of. Both must belong to the same person."""
    ids = [p.id for p in posts]; kv = {k.key: k.value for k in db.scalars(select(M.KV).where(M.KV.ns == "loopPost", M.KV.key.in_(ids))) if isinstance(k.value, str)} if ids else {}
    loops = {x.id: x for x in db.scalars(select(M.Loop).where(M.Loop.id.in_(set(kv.values())), M.Loop.status == "released"))} if kv else {}
    return {p.id: lp for p in posts if p.audience == "public" and (lp := loops.get(kv.get(p.id))) and lp.owner_id == p.author_id}


def _page(db: Session, rows: list[LoopBattle], u: M.User) -> list[dict]:
    """The battles this person may see now, with as many questions for fifty as for one. Asked again each time, so a block, a hidden Drop or a withdrawn Loop ends it for them at once."""
    from .routes_feed import viewable_posts
    if not rows: return []
    seen = viewable_posts(db, {p for r in rows for p in (r.a_post, r.b_post)}, u); posts = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(seen)))} if seen else {}
    loops = _loops(db, list(posts.values())); people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({i for r in rows for i in (r.a_user, r.b_user)})))}
    rows = [r for r in rows if r.a_post in loops and r.b_post in loops and not is_minor(people[r.a_user]) and not is_minor(people[r.b_user])]; ids = [r.id for r in rows]
    if not ids: return []
    n = {(b, c): k for b, c, k in db.execute(select(LoopBattleVote.battle_id, LoopBattleVote.choice, func.count()).where(LoopBattleVote.battle_id.in_(ids)).group_by(LoopBattleVote.battle_id, LoopBattleVote.choice))}
    mine = dict(db.execute(select(LoopBattleVote.battle_id, LoopBattleVote.choice).where(LoopBattleVote.battle_id.in_(ids), LoopBattleVote.user_id == u.id)).all()); now = M.now_ms()
    side = lambda r, k: {"postId": (p := getattr(r, k + "_post")), "userId": (i := getattr(r, k + "_user")), "handle": people[i].handle, "title": posts[p].text[:120], "votes": n.get((r.id, k), 0)}  # noqa: E731
    return [{"id": r.id, "status": "ended" if r.ends_at and r.ends_at <= now else r.status, "endsAt": r.ends_at, "a": side(r, "a"), "b": side(r, "b"), "myVote": mine.get(r.id), "asked": r.b_user == u.id and r.status == "asked",
             "canVote": r.status == "live" and (r.ends_at or 0) > now and u.id not in (r.a_user, r.b_user) and r.id not in mine} for r in rows]


def _one(db: Session, r: LoopBattle, u: M.User) -> dict: return next(iter(_page(db, [r], u)), {"ok": True})      # saved already: a Drop hidden at this very moment is no error
def _waiting(r: LoopBattle) -> bool: return r.status == "asked" and r.at > M.now_ms() - ASK_ENDS


def _drops(db: Session, u: M.User) -> list[dict]:
    """My public Drops that are the public side of a released Loop."""
    ps = list(db.scalars(select(M.Post).join(M.KV, (M.KV.ns == "loopPost") & (M.KV.key == M.Post.id)).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at == None)  # noqa: E711,E712
                         .order_by(M.Post.at.desc()).limit(30))); ok = _loops(db, ps)
    return [{"postId": p.id, "title": p.text[:120]} for p in ps if p.id in ok]


def forget_post(db: Session, pid: str) -> None:
    """A deleted Drop takes its battles and their votes along (the votes go with the battle)."""
    db.execute(delete(LoopBattle).where(or_(LoopBattle.a_post == pid, LoopBattle.b_post == pid)))
    from .report_desk import stay_down; stay_down(db, pid)


class AskIn(BaseModel): postId: str = Field(max_length=40); theirPostId: str = Field(max_length=40)
class AnswerIn(BaseModel): accept: bool
class VoteIn(BaseModel): choice: Literal["a", "b"]


@router.post("/loop-battles")
def ask(b: AskIn, req: Request, u: M.User = Depends(on), _: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    from .ratelimit import client_ip, enforce_write; enforce_write("post", u.id, client_ip(req), db, u)
    from .routes_feed import viewable_post
    mine, theirs = viewable_post(db, b.postId, u), viewable_post(db, b.theirPostId, u)
    if mine.author_id != u.id or theirs.author_id == u.id: raise HTTPException(400, "Choose one of your Drops and one of somebody else's")
    them = db.get(M.User, theirs.author_id)
    if not is_known_adult(them): raise HTTPException(404, "Post not found")      # the same answer as a Drop that isn't there: their age isn't given away
    viewable_post(db, mine.id, them); loops = _loops(db, [mine, theirs])
    if len(loops) < 2: raise HTTPException(409, "Both Drops must be public and come from a released Loop")
    db.get(M.User, u.id, with_for_update=True)      # two taps at once: the second sees the first
    asked = list(db.scalars(select(LoopBattle).where(LoopBattle.a_user == u.id, LoopBattle.at > M.now_ms() - ASK_AGAIN)))
    if any(x.b_user == them.id for x in asked): raise HTTPException(409, "You can ask the same creator once in 30 days")
    if len(_page(db, [x for x in asked if _waiting(x) or (x.status == "live" and (x.ends_at or 0) > M.now_ms())], u)) >= MAX_OPEN: raise HTTPException(409, f"You can have {MAX_OPEN} battles open at once")
    r = LoopBattle(a_user=u.id, b_user=them.id, a_post=mine.id, b_post=theirs.id, a_loop=loops[mine.id].id, b_loop=loops[theirs.id].id); db.add(r); db.flush()
    from .social_notify import activity      # follows Restrict and their own notification choices
    activity(db, them.id, u, "loop", "asks for a Loop Battle", route="LoopBattles", params={"id": r.id}, body="It starts only if you say yes.")
    audit(db, u.handle, "loop_battle.ask", r.id); db.commit(); return _one(db, r, u)


def _mine(db: Session, bid: str, u: M.User) -> LoopBattle:
    r = db.get(LoopBattle, bid, with_for_update=True)
    if not r or r.status == "no" or u.id not in (r.a_user, r.b_user): raise HTTPException(404, "Battle not found")
    return r


def _end(db: Session, r: LoopBattle) -> None: r.status = "no"; db.execute(delete(LoopBattleVote).where(LoopBattleVote.battle_id == r.id))


@router.post("/loop-battles/{bid}/answer")
def answer(bid: str, b: AnswerIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    r = _mine(db, bid, u)
    if u.id != r.b_user: raise HTTPException(403, "Only the creator who was asked can answer")
    if r.status != "asked": raise HTTPException(409, "Already answered")
    if not b.accept: _end(db, r); db.commit(); return {"ok": True}
    if not _waiting(r) or not _page(db, [r], u) or not _page(db, [r], db.get(M.User, r.a_user)): raise HTTPException(409, "This battle isn't available any more")
    r.status, r.ends_at = "live", M.now_ms() + HOURS * 3_600_000
    audit(db, u.handle, "loop_battle.start", r.id); db.commit(); return _one(db, r, u)


@router.post("/loop-battles/{bid}/vote")
def vote(bid: str, b: VoteIn, req: Request, u: M.User = Depends(on), db: Session = Depends(get_db)):
    from .ratelimit import client_ip, enforce_write; enforce_write("react", u.id, client_ip(req), db, u)
    r = db.get(LoopBattle, bid, with_for_update={"read": True})      # shared: votes don't wait for each other, only for a creator stopping it
    if not r or r.status != "live" or not _page(db, [r], u): raise HTTPException(404, "Battle not found")
    if u.id in (r.a_user, r.b_user): raise HTTPException(403, "You can't vote in your own battle")
    if (r.ends_at or 0) <= M.now_ms(): raise HTTPException(409, "This battle has ended")
    db.add(LoopBattleVote(battle_id=r.id, user_id=u.id, choice=b.choice))
    try: db.commit()
    except IntegrityError: db.rollback(); raise HTTPException(409, "You already voted")
    return _one(db, r, u)


@router.delete("/loop-battles/{bid}")
def stop(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):   # also while the feature is off: leaving is always possible
    r = _mine(db, bid, u); _end(db, r); audit(db, u.handle, "loop_battle.stop", bid); db.commit(); return {"ok": True}


@router.get("/loop-battles")
def battles(u: M.User = Depends(on), db: Session = Depends(get_db)):
    mine = list(db.scalars(select(LoopBattle).where(or_(LoopBattle.a_user == u.id, LoopBattle.b_user == u.id), or_(LoopBattle.status == "live", (LoopBattle.status == "asked") & (LoopBattle.at > M.now_ms() - ASK_ENDS)))
                           .order_by(LoopBattle.at.desc()).limit(50)))
    live = list(db.scalars(select(LoopBattle).where(LoopBattle.status == "live", LoopBattle.ends_at > M.now_ms(), LoopBattle.a_user != u.id, LoopBattle.b_user != u.id)
                           .order_by(LoopBattle.ends_at).limit(50)))
    return {"mine": _page(db, mine, u), "live": _page(db, live, u), "myDrops": _drops(db, u)}
