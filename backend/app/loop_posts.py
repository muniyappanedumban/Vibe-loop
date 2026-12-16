"""R155 shared posts: publish or share → replies → choose one → chat → both confirm. One flow for the modules in POST_MODULES (HelpLoop, LoopMarket, FindBack,
ReuseLoop, Loop Services, LocalLoop, DecisionHub; the public side of SplitNow and ApproveFlow); switches, people, places, plans and functions come from feature_center, like the shared sessions (loop_sessions.py).

  Hush: only who it is shared with. Glow: everybody who may use the module; staff approve first unless the admin lifts that.
  Adults only. An area, never an address; no phone numbers, links or serial numbers in public words. LoopVib takes no payment: a price is what the owner asks for.
  What is available is what its owner says: nothing is counted or held by the server.

  POST /loop-posts · GET /loop-posts?module=&side=&view=open|mine&type=&kind=&q= · GET /loop-posts/{id} · POST /loop-posts/{id}/reply {text, amount?} · DELETE /loop-posts/{id}/reply
  POST /loop-posts/{id}/choose {userId} · /reopen · /complete · /close (owner) · /confirm (the chosen person)
  A poll's discussion (function "discussion"): GET · POST /loop-posts/{id}/comments {text} · DELETE /loop-posts/comments/{id} (who wrote it, or who asked)
  Staff: GET /admin/loop-posts?status= · POST /admin/loop-posts/{id} {action: approve|refuse|stop, reason}"""
import re
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import JSON, BigInteger, Boolean, ForeignKey, Index, Integer, String, func, or_, select, text
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .feature_center import PLATFORM_OK, limit, may
from .loop_modules import GLOW_ONLY, KINDS, MODULES, POST_MODULES, POST_TYPES, QUOTES, TALKS, VOTES
from .loop_sessions import StaffIn, adult, commit_then_tell, hidden_from
from .ratelimit import write_limit
from .perms import perm
from .security import audit, current_user
from .teacher_check import mark

router = APIRouter(tags=["loop-posts"])
STAFF = perm("moderation")
PLATFORM_OK.update(POST_MODULES)
DAY, OPEN_MAX, REPLIES_MAX = 86_400_000, 10, 200
VOTES_SHOWN = 3      # fewer votes would say whose they are
ACTIVE = ("review", "open", "agreed")
SERIAL = re.compile(r"(?<![A-Za-z0-9-])(?!\d{1,4}-\d{1,2}-\d{1,4}\b)(?=[A-Za-z0-9-]*\d)(?=(?:[A-Za-z-]*\d){5})[A-Za-z0-9][A-Za-z0-9-]{7,}\b")      # a whole token only: "-12-2026" inside a date is not a number of its own      # IMEI, serial, document and account numbers; a date isn't one


class LoopPost(Base):
    __tablename__ = "loop_posts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("lp"))
    module: Mapped[str] = mapped_column(String(20)); side: Mapped[str] = mapped_column(String(5)); type: Mapped[str] = mapped_column(String(8)); kind: Mapped[str] = mapped_column(String(20))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(80)); about: Mapped[str] = mapped_column(String(600), default=""); area: Mapped[str] = mapped_column(String(60), default="")
    price: Mapped[int | None] = mapped_column(Integer, nullable=True); photo: Mapped[str | None] = mapped_column(String(200), nullable=True)
    options: Mapped[list] = mapped_column(JSON, default=list)      # what a poll asks; a vote is a reply with the words of one of them
    status: Mapped[str] = mapped_column(String(8))      # review | open | agreed | done | closed
    chosen_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    expires_at: Mapped[int] = mapped_column(BigInteger); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    alerted: Mapped[bool] = mapped_column(Boolean, default=False)      # whether people who asked (loop_alerts.py) have heard of it
    __table_args__ = (Index("ix_loop_posts_new", "at", postgresql_where=text("alerted = false")), Index("ix_loop_posts_list", "module", "side", "status", "at"), Index("ix_loop_posts_due", "status", "expires_at"))


class LoopReply(Base):
    __tablename__ = "loop_post_replies"
    post_id: Mapped[str] = mapped_column(ForeignKey("loop_posts.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    status: Mapped[str] = mapped_column(String(8))      # shared | sent | chosen | passed
    text: Mapped[str] = mapped_column(String(300), default=""); amount: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class LoopComment(Base):
    """What people say about a poll. Not their vote: that stays secret."""
    __tablename__ = "loop_post_comments"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("lc"))
    post_id: Mapped[str] = mapped_column(ForeignKey("loop_posts.id", ondelete="CASCADE")); user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(String(300)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_loop_post_comments_list", "post_id", "at"),)


# ---------------------------------------------------------------- rules
def allowed(db: Session, u: M.User, module: str, side: str, fn: str | None = None) -> bool: return module in POST_MODULES and not (side == "hush" and module in GLOW_ONLY) and may(db, u, module, side, fn)

def need(db: Session, u: M.User, module: str, side: str):
    if not allowed(db, u, module, side): raise HTTPException(404, "Not available")

def words(p_module: str, *texts: str):
    from .routes_meetings import check_words
    check_words(*texts)
    if p_module in ("findBack", "loopMarket") and any(SERIAL.search(t or "") for t in texts): raise HTTPException(422, "Leave out serial, document and account numbers. Ask about them in the chat.")

def get(db: Session, u: M.User, pid: str, lock: bool = False, gate: bool = True) -> tuple[LoopPost, LoopReply | None]:
    p = db.get(LoopPost, pid, with_for_update=lock or None, populate_existing=lock); r = db.get(LoopReply, (pid, u.id), populate_existing=lock) if p else None
    if not p or not (p.owner_id == u.id or (r and p.status != "review") or (p.side == "glow" and p.status == "open")): raise HTTPException(404, "Not found")
    if gate:
        need(db, u, p.module, p.side)
        if hidden_from(db, u, [p.owner_id]): raise HTTPException(404, "Not found")
    return p, r

def own(db: Session, u: M.User, pid: str, gate: bool = True) -> LoopPost:
    p, _ = get(db, u, pid, lock=True, gate=gate)
    if p.owner_id != u.id: raise HTTPException(403, "Only the owner can do this")
    return p

def replies(db: Session, pid: str, *status: str) -> list[LoopReply]:
    return list(db.scalars(select(LoopReply).where(LoopReply.post_id == pid, LoopReply.status.in_(status)).order_by(LoopReply.at)))

def line(p: LoopPost) -> dict:
    return {"id": p.id, "module": p.module, "side": p.side, "type": p.type, "typeName": POST_TYPES[p.module][p.type], "kind": KINDS[p.module].get(p.kind), "title": p.title, "area": p.area,
            "price": p.price, "photo": p.photo, "status": p.status, "expiresAt": p.expires_at, "at": p.at}

def show(db: Session, p: LoopPost, me: M.User) -> dict:
    from .adult import is_known_adult
    from .v2common import user_json
    mine = p.owner_id == me.id; r = db.get(LoopReply, (p.id, me.id))
    out = line(p) | {"about": p.about, "isOwner": mine, "quotes": p.module in QUOTES, "talks": p.module in TALKS, "owner": user_json(db.get(M.User, p.owner_id)),
                     "my": {"status": r.status, "text": r.text, "amount": r.amount, "confirmed": r.confirmed} if r else None}
    if p.module in VOTES:      # only counts, for who asked, who voted, and everybody once it is over
        out["options"] = p.options; out["discussion"] = is_known_adult(me) and allowed(db, me, p.module, p.side, "discussion")
        if mine or (r and r.status == "sent") or p.status == "closed":
            n = dict(db.execute(select(LoopReply.text, func.count()).where(LoopReply.post_id == p.id, LoopReply.status == "sent").group_by(LoopReply.text)).all()); out["votes"] = [n.get(x, 0) for x in p.options] if sum(n.values()) >= VOTES_SHOWN else None
    elif mine:
        rs = replies(db, p.id, "sent", "chosen"); gone = hidden_from(db, me, [x.user_id for x in rs])
        out["replies"] = [{"user": user_json(db.get(M.User, x.user_id)), "text": x.text, "amount": x.amount, "status": x.status, "confirmed": x.confirmed} for x in rs if x.user_id not in gone]
        if p.module == "loopServices" and p.kind == "tutor": mark(db, me, [x["user"] for x in out["replies"]], p.side)
        if p.status == "open" and p.side == "glow" and len(POST_TYPES[p.module]) == 2 and p.module not in TALKS:      # lost ↔ found, need ↔ offer
            from .leaving import away_sql
            other = next(t for t in POST_TYPES[p.module] if t != p.type)
            out["matches"] = [line(x) for x in db.scalars(select(LoopPost).where(LoopPost.module == p.module, LoopPost.side == "glow", LoopPost.status == "open", LoopPost.type == other, LoopPost.kind == p.kind,
                              func.lower(LoopPost.area) == p.area.lower(), LoopPost.owner_id != me.id, LoopPost.expires_at > M.now_ms(), away_sql(LoopPost.owner_id, me.id)).order_by(LoopPost.at.desc()).limit(10))]
    return out

def tell(db: Session, p: LoopPost, uid: str, title: str, body: str = "", by: str | None = None):
    """by: who this is about. Nothing goes between two people who no longer see each other."""
    u = db.get(M.User, uid)
    if not u or (by and hidden_from(db, u, [by])): return
    d = {"id": p.id}; db.add(M.Notice(user_id=uid, kind="addon", title=title[:200], body=(body or p.title)[:500], route="LoopPost", params=d))
    db.info.setdefault("ls_out", []).append((uid, title, "", d, p.status, "LoopPost", p.module))

def end(db: Session, p: LoopPost, status: str, title: str):
    for r in replies(db, p.id, "sent", "chosen"): tell(db, p, r.user_id, title, by=p.owner_id)
    p.status = status


# ---------------------------------------------------------------- people
class PostIn(BaseModel):
    module: str = Field(max_length=20); side: str = Field(pattern="^(hush|glow)$"); type: str = Field(max_length=8); kind: str = Field(max_length=20)
    title: str = Field(min_length=3, max_length=80); about: str = Field(default="", max_length=600); area: str = Field(default="", max_length=60); options: list[str] = Field(default_factory=list, max_length=10)
    price: int | None = Field(default=None, ge=0, le=10_000_000); photo: str | None = Field(default=None, max_length=200); share: list[str] = Field(default_factory=list, max_length=50)

def _check_choice(b: "PostIn", u: M.User, on) -> None:
    if b.type not in POST_TYPES[b.module]: raise HTTPException(400, "Choose what this is")
    if b.kind not in KINDS[b.module] or not on(f"kind_{b.kind}"): raise HTTPException(400, "Choose one of the kinds that are open")
    if b.side == "glow" and not u.verified and not on("anyHost"): raise HTTPException(403, "Only verified people can publish here")
    if b.price is not None and (b.module != "loopMarket" or b.type != "sell"): raise HTTPException(400, "Only something for sale has a price")
    if b.module == "loopMarket" and b.type == "sell" and not b.price: raise HTTPException(400, "Add a price")


def _clean_texts(b: "PostIn") -> tuple:
    title, area = " ".join(b.title.split()), " ".join(b.area.split())
    vote = b.module in VOTES; picks = list(dict.fromkeys(" ".join(x.split())[:80] for x in b.options if x.strip())) if vote else []
    if len(title) < 3 or (len(area) < 2 and not vote): raise HTTPException(400, "Add a title and an area")
    if vote and len(picks) < 2: raise HTTPException(400, "Give at least two different answers")
    return title, area, vote, picks


def _hush_guests(db: Session, u: M.User, b: "PostIn") -> list:
    from .v2common import can_message, find_by_handle
    guests = []
    if b.side == "hush":
        for h in dict.fromkeys(x.strip() for x in b.share if x.strip()):
            t = find_by_handle(db, h); ok = bool(t) and t.id != u.id and allowed(db, t, b.module, "hush")
            if ok:
                try: can_message(db, u, t); adult(t)
                except HTTPException: ok = False
            if not ok: raise HTTPException(400, f"Can't share with {h}")
            guests.append(t.id)
        if not guests: raise HTTPException(400, "Share it with at least one person")
    return guests


def _check_photo(b: "PostIn", on) -> None:
    if b.photo:
        if b.side == "hush": raise HTTPException(400, "Send photos of a private post in the chat")
        if b.kind == "papers": raise HTTPException(400, "Documents can't have a photo: it would show somebody's details")
        if not on("photos"): raise HTTPException(403, "Photos are turned off")


def _check_open_limit(db: Session, u: M.User, b: "PostIn") -> None:
    most = OPEN_MAX if (n := limit(db, u, b.module)) is None else n
    db.get(M.User, u.id, with_for_update=True)      # two at once: the second one counts the first
    if (db.scalar(select(func.count()).select_from(LoopPost).where(LoopPost.owner_id == u.id, LoopPost.module == b.module, LoopPost.status.in_(ACTIVE))) or 0) >= most: raise HTTPException(429, f"Your plan allows {most} open posts here")


@router.post("/loop-posts")
def create(b: PostIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """The checks run in the same order as before (complexity backlog split, no change in behaviour), so the first refusal is unchanged."""
    from .user_app import setting
    need(db, u, b.module, b.side); adult(u); on = lambda f: allowed(db, u, b.module, b.side, f)      # noqa: E731
    _check_choice(b, u, on)
    title, area, _vote, picks = _clean_texts(b)
    words(b.module, title, b.about, area, *picks)
    guests = _hush_guests(db, u, b)
    _check_photo(b, on)
    _check_open_limit(db, u, b)
    if b.photo:
        from .addons.routes_addons_b12 import own_image
        own_image(db, b.photo, u)
    p = LoopPost(module=b.module, side=b.side, alerted=b.side != "glow", type=b.type, kind=b.kind, owner_id=u.id, title=title, about=b.about.strip(), area=area, price=b.price, photo=b.photo, options=picks,
                 status="review" if b.side == "glow" and not on("noReview") else "open", expires_at=M.now_ms() + setting(db, f"addons.glow.{b.module}PostDays", u) * DAY)
    db.add(p); db.flush()
    for i in guests: db.add(LoopReply(post_id=p.id, user_id=i, status="shared")); tell(db, p, i, f"{u.name} shared something with you", by=u.id)
    audit(db, u.handle, "loop_post.create", f"{p.id} {p.module}.{p.side}"); commit_then_tell(db); return show(db, p, u)

@router.get("/loop-posts")
def listing(module: str = Query(max_length=20), side: str = Query(pattern="^(hush|glow)$"), view: str = Query("open", pattern="^(open|mine)$"), type: str | None = Query(None, max_length=8),
            kind: str | None = Query(None, max_length=20), q: str | None = Query(None, max_length=60), before: str | None = Query(None, max_length=80), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import away_sql
    from .paging import page
    need(db, u, module, side); s = select(LoopPost).where(LoopPost.module == module, LoopPost.side == side)
    if view == "mine" or side == "hush":
        got = select(LoopReply.post_id).where(LoopReply.user_id == u.id); s = s.where(or_(LoopPost.owner_id == u.id, LoopPost.id.in_(got) & (LoopPost.status != "review") & away_sql(LoopPost.owner_id, u.id)))
    else: s = s.where(LoopPost.status == "open", LoopPost.expires_at > M.now_ms(), away_sql(LoopPost.owner_id, u.id))
    if type: s = s.where(LoopPost.type == type)
    if kind: s = s.where(LoopPost.kind == kind)
    if q and q.strip(): s = s.where(or_(LoopPost.title.icontains(q.strip(), autoescape=True), LoopPost.area.icontains(q.strip(), autoescape=True)))
    r = Response(); rows = page(db, s, LoopPost.at, LoopPost.id, 30, before, r)
    return {"items": [line(p) | {"isOwner": p.owner_id == u.id} for p in rows], "next": r.headers.get("X-Next-Cursor")}

@router.get("/loop-posts/options")
def options(module: str = Query(max_length=20), side: str | None = Query(None, pattern="^(hush|glow)$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    sides = [x for x in ("hush", "glow") if allowed(db, u, module, x)]
    if not sides: raise HTTPException(404, "Not available")
    at = side if side in sides else sides[-1]; on = lambda f, s=at: allowed(db, u, module, s, f)      # noqa: E731
    return {"name": MODULES[module][0], "sides": sides, "types": POST_TYPES[module], "kinds": {k: n for k, n in KINDS[module].items() if on(f"kind_{k}")}, "adult": is_known_adult(u),
            "photos": on("photos", "glow"), "reviewed": not on("noReview", "glow"), "mayPublish": bool(u.verified or on("anyHost", "glow")), **__import__("app.loop_alerts", fromlist=["mine"]).mine(db, u, module)}

@router.get("/loop-posts/{pid}")
def one(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): p, _ = get(db, u, pid); return show(db, p, u)

class ReplyIn(BaseModel): text: str = Field(min_length=1, max_length=300); amount: int | None = Field(default=None, ge=1, le=10_000_000)

@router.post("/loop-posts/{pid}/reply")
def reply(pid: str, b: ReplyIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    p, r = get(db, u, pid, lock=True); adult(u); vote = p.module in VOTES
    if not vote: words(p.module, b.text)
    if p.owner_id == u.id: raise HTTPException(400, "This is your own post")
    if p.status != "open" or p.expires_at <= M.now_ms(): raise HTTPException(409, "This isn't taking replies")
    if r and r.status != "shared": raise HTTPException(409, "You already replied")
    if p.module in QUOTES:
        from .routes_services import _verified_provider
        if not _verified_provider(db, u): raise HTTPException(403, "Only verified professionals and organisations can answer this")
        if b.amount is None: raise HTTPException(400, "Add your price")
    elif b.amount is not None and p.price is None: raise HTTPException(400, "This has no price to make an offer on")
    if vote and b.text not in p.options: raise HTTPException(400, "Choose one of the answers")
    if not vote and len(b.text.strip()) < 2: raise HTTPException(400, "Write a reply")
    if not vote and len(replies(db, pid, "sent")) >= REPLIES_MAX: raise HTTPException(409, "This has enough replies")
    if r: r.status, r.text, r.amount, r.at = "sent", b.text if vote else b.text.strip(), b.amount, M.now_ms()
    else: db.add(LoopReply(post_id=pid, user_id=u.id, status="sent", text=b.text if vote else b.text.strip(), amount=b.amount))
    db.flush()
    if not vote: tell(db, p, p.owner_id, f"{u.name} replied to your post", by=u.id)
    commit_then_tell(db); return show(db, p, u)

@router.delete("/loop-posts/{pid}/reply")
def take_back(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always possible: across a block, after being chosen, and with the module switched off."""
    p = db.get(LoopPost, pid, with_for_update=True); r = db.get(LoopReply, (pid, u.id), populate_existing=True) if p else None
    if not r or p.status in ("done", "closed"): raise HTTPException(404, "Not found")
    if r.status == "chosen": p.status, p.chosen_id = "open", None; tell(db, p, p.owner_id, "The person you chose can't do it", by=u.id)
    db.delete(r); commit_then_tell(db); return {"ok": True}

class CommentIn(BaseModel): text: str = Field(min_length=1, max_length=300)

def talk(db: Session, u: M.User, pid: str) -> LoopPost:
    p, _ = get(db, u, pid)
    if p.module not in VOTES or not allowed(db, u, p.module, p.side, "discussion"): raise HTTPException(404, "Not available")
    return p

@router.get("/loop-posts/{pid}/comments")
def comments(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .v2common import user_json
    p = talk(db, u, pid)
    if not is_known_adult(u): raise HTTPException(403, "The discussion is for people aged 18 and over")
    rows = list(db.scalars(select(LoopComment).where(LoopComment.post_id == pid).order_by(LoopComment.at.desc()).limit(100))); gone = hidden_from(db, u, list({x.user_id for x in rows}))
    return {"items": [{"id": x.id, "user": user_json(db.get(M.User, x.user_id)), "text": x.text, "at": x.at, "mine": x.user_id == u.id, "canDelete": u.id in (x.user_id, p.owner_id)} for x in reversed(rows) if x.user_id not in gone]}

@router.post("/loop-posts/{pid}/comments")
def comment(pid: str, b: CommentIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    from .routes_trust import assert_not_restricted
    p = talk(db, u, pid); adult(u); assert_not_restricted(u); words(p.module, b.text)
    if not b.text.strip(): raise HTTPException(400, "Write something")
    if p.status != "open" or p.expires_at <= M.now_ms(): raise HTTPException(409, "This poll has ended")
    db.add(LoopComment(post_id=pid, user_id=u.id, text=b.text.strip()))
    if p.owner_id != u.id: tell(db, p, p.owner_id, f"{u.name} commented on your poll", by=u.id)
    commit_then_tell(db); return comments(pid, u, db)

@router.delete("/loop-posts/comments/{cid}")
def comment_delete(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Also with the module off."""
    x = db.get(LoopComment, cid); p = db.get(LoopPost, x.post_id) if x else None
    if not p or u.id not in (x.user_id, p.owner_id): raise HTTPException(404, "Not found")
    db.delete(x); db.commit(); return {"ok": True}

class ChooseIn(BaseModel): userId: str = Field(max_length=40)

@router.post("/loop-posts/{pid}/choose")
def choose(pid: str, b: ChooseIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import open_dm
    p = own(db, u, pid); adult(u); r = db.get(LoopReply, (pid, b.userId), populate_existing=True); t = db.get(M.User, b.userId)
    if p.module in VOTES + TALKS: raise HTTPException(400, "Nobody is chosen here")
    if p.status != "open": raise HTTPException(409, "You already chose somebody")
    if not r or r.status != "sent" or not t or hidden_from(db, u, [b.userId]): raise HTTPException(404, "This reply is gone")
    if not allowed(db, t, p.module, p.side): raise HTTPException(409, "This person can't take part any more")
    c = open_dm(db, u, t, p.side)      # they talk where everybody talks; if they can't, nobody is chosen
    r.status, p.status, p.chosen_id = "chosen", "agreed", t.id
    tell(db, p, t.id, f"{u.name} chose you", by=u.id); audit(db, u.handle, "loop_post.choose", p.id); commit_then_tell(db); return show(db, p, u) | {"convId": c.id}

@router.post("/loop-posts/{pid}/reopen")
def reopen(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = own(db, u, pid)
    if p.status != "agreed": raise HTTPException(409, "Nobody is chosen")
    if (r := db.get(LoopReply, (pid, p.chosen_id or ""))): r.status = "passed"; r.confirmed = False; tell(db, p, r.user_id, "The owner is looking for somebody else", by=u.id)
    p.status, p.chosen_id = "open", None; commit_then_tell(db); return show(db, p, u)

@router.post("/loop-posts/{pid}/confirm")
def confirm(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p, r = get(db, u, pid, lock=True)
    if not r or r.status != "chosen" or p.status != "agreed": raise HTTPException(409, "There is nothing to confirm")
    r.confirmed = True; tell(db, p, p.owner_id, f"{u.name} says it's done", by=u.id); commit_then_tell(db); return show(db, p, u)

@router.post("/loop-posts/{pid}/complete")
def complete(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = own(db, u, pid, gate=False)
    if p.status != "agreed": raise HTTPException(409, "Choose somebody first")
    p.status = "done"
    if p.chosen_id: tell(db, p, p.chosen_id, "Marked as done", by=u.id)
    audit(db, u.handle, "loop_post.complete", p.id); commit_then_tell(db); return show(db, p, u)

@router.post("/loop-posts/{pid}/close")
def close(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = own(db, u, pid, gate=False)
    if p.status not in ACTIVE: raise HTTPException(409, "Already closed")
    end(db, p, "closed", "A post you replied to was closed"); commit_then_tell(db); return show(db, p, u)


# ---------------------------------------------------------------- staff, the clock, reports
@router.get("/admin/loop-posts")
def staff_list(status: str = Query("review", pattern="^(review|open|agreed)$"), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Public posts only."""
    rows = list(db.scalars(select(LoopPost).where(LoopPost.status == status, LoopPost.side == "glow").order_by(LoopPost.at).limit(100)))
    hs = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_({p.owner_id for p in rows})))} if rows else {}
    return {"items": [line(p) | {"name": MODULES[p.module][0], "about": p.about, "host": hs.get(p.owner_id)} for p in rows]}

@router.post("/admin/loop-posts/{pid}")
def staff_act(pid: str, b: StaffIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    p = db.get(LoopPost, pid, with_for_update=True)
    if not p or p.side != "glow": raise HTTPException(404, "Not found")
    if p.owner_id == a.id: raise HTTPException(403, "Somebody else has to decide about your own post")
    if p.status not in (ACTIVE if b.action == "stop" else ("review",)): raise HTTPException(409, "Already decided")
    before = p.status
    if b.action == "approve": p.status = "open"; tell(db, p, p.owner_id, "Your post is published")
    elif b.action == "refuse": p.status = "closed"; tell(db, p, p.owner_id, "Your post wasn't approved", b.reason)
    else: stop(db, p)
    audit(db, a.handle, f"loop_post.{b.action}", f"{pid} {before} → {p.status} ({b.reason})"[:300]); commit_then_tell(db); return {"id": pid, "status": p.status}

def stop(db: Session, p: LoopPost):
    end(db, p, "closed", "A post was removed by LoopVib staff"); tell(db, p, p.owner_id, "Your post was removed by LoopVib staff")

def tidy(db: Session) -> int:
    rows = list(db.scalars(select(LoopPost).where(LoopPost.status.in_(("review", "open")), LoopPost.expires_at < M.now_ms()).limit(500).with_for_update(skip_locked=True)))
    for p in rows: p.status = "closed"; tell(db, p, p.owner_id, "Your post has ended")
    commit_then_tell(db); return len(rows)

def _report_target():
    from .routes_speakup import register_target
    def info(db, i): p = db.get(LoopPost, i); return p and {"label": p.title, "userId": p.owner_id, "status": p.status}
    def visible(db, u, i): p = db.get(LoopPost, i); return bool(p and (p.owner_id == u.id or db.get(LoopReply, (i, u.id)) or (p.side == "glow" and p.status != "review")))
    def remove(db, i):
        p = db.get(LoopPost, i, with_for_update=True)
        if p and p.status in ACTIVE: stop(db, p); commit_then_tell(db)
        return f"removed post:{i}" if p else None
    register_target("loop_post", others_only=True, info=info, visible=visible, remove=remove)
    def reply(db, i): pid, _, uid = i.partition(":"); return db.get(LoopReply, (pid, uid))
    def r_info(db, i): r = reply(db, i); return r and {"label": r.text[:80], "userId": r.user_id, "status": r.status}
    def r_visible(db, u, i):      # only who owns the post reads what was answered
        r = reply(db, i); p = r and db.get(LoopPost, r.post_id); return bool(p and p.owner_id == u.id and p.module not in VOTES and r.status in ("sent", "chosen"))
    def r_remove(db, i):
        if not (r := reply(db, i)): return None
        r.text = ""; db.commit(); return f"removed reply:{i}"
    register_target("loop_reply", others_only=True, info=r_info, visible=r_visible, remove=r_remove)
    def c_info(db, i): x = db.get(LoopComment, i); return x and {"label": x.text[:80], "userId": x.user_id}
    def c_visible(db, u, i):
        x = db.get(LoopComment, i)
        return bool(x and x.user_id != u.id and visible(db, u, x.post_id))
    def c_remove(db, i):
        if not (x := db.get(LoopComment, i)): return None
        db.delete(x); db.commit(); return f"removed comment:{i}"
    register_target("loop_talk", others_only=True, info=c_info, visible=c_visible, remove=c_remove)

_report_target()
