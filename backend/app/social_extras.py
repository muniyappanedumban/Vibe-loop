"""Nine small additions to what Glow and Hush already do (owner 15 Dec, "OK all" on the missing-features page). Each has its own switch,
all OFF: while one is off its routes answer 404 and nothing else changes. The person's own choices are in /me/extras.

  profileOrder        put your own posts in the order you like          GET/PUT /me/profile-order
  commentGifs         a GIF from the shared pack as a comment           (main.comment)
  commentVideoAnswer  answer a comment with a new video                 POST /posts/{pid}/answering; the video shows the comment
  videosFriends       a Friends list in Videos                          GET /feed/friends-videos
  avatarStickers      stickers made from your own avatar                POST /me/avatar-stickers[/preview]
  groupEveryone       @everyone in a group                              GET/PUT /conv/{cid}/everyone; announce() calls everyone()
  chatGoToDate        open a chat at a date                             GET /conv/{cid}/day
  chatKeepMsg         keep a disappearing message                       POST /messages/{mid}/keep · /messages/{mid}/unkeep
  chatMovePhone       move chat history to a new phone                  POST/GET/DELETE /me/chat-move

Moving: the old phone locks the history with a code it shows on its screen; only the locked text passes through here, in pieces, and is
deleted when the new phone has it or after 15 minutes. The code is never sent to us."""
import datetime as dt, re, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import case, delete, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .avatar_maker import Spec
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .realtime import feature
from .security import current_user

for _n, _side in (("profileOrder", "glow"), ("commentGifs", "glow"), ("commentVideoAnswer", "glow"), ("videosFriends", "glow"), ("avatarStickers", "hush"),
                  ("groupEveryone", "hush"), ("chatGoToDate", "hush"), ("chatKeepMsg", "hush"), ("chatMovePhone", "hush")):
    BASE["features"].setdefault(_n, False); META[_n] = (_side, "vibeloop4", "normal", [])
router = APIRouter(tags=["extras"])
PREFS, ORDER, ANSWER, MOVE = "extras_prefs", "profile_order", "answer_post", "chatmove"
ORDER_MAX, EVERYONE_PER_HOUR, MOVE_PARTS, MOVE_TTL = 60, 5, 60, 900


def _v(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}


# ---------- the person's own choices ----------
class PrefsIn(BaseModel):
    keepMine: bool | None = None          # others may keep my disappearing messages
    everyone: bool | None = None          # @everyone may reach me
    storyComments: Literal["all", "friends", "off"] | None = None      # who may comment on my stories (chat_story_extras)
    showLikes: bool | None = None         # friends may see videos I liked in their Friends list

def prefs(u: M.User, v: dict) -> dict:
    from .adult import is_minor
    return {"keepMine": v.get("keepMine", True), "everyone": v.get("everyone", True), "showLikes": v.get("showLikes", not is_minor(u)), "storyComments": v.get("storyComments", "friends")}

@router.get("/me/extras")
def get_prefs(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return prefs(u, _v(db, PREFS, u.id))

@router.put("/me/extras")
def put_prefs(b: PrefsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = {**_v(db, PREFS, u.id), **b.model_dump(exclude_none=True)}
    db.merge(M.KV(ns=PREFS, key=u.id, value=v)); db.commit(); return prefs(u, v)


# ---------- arrange your profile ----------
class OrderIn(BaseModel): ids: list[str] = Field(max_length=ORDER_MAX)

def order_by(db: Session, t: M.User) -> list:
    """Sort terms that put the chosen posts first, in their order; nothing while the switch is off or nothing is chosen."""
    if not feature(db, t, "profileOrder") or not (ids := _v(db, ORDER, t.id).get("ids")): return []
    return [case({i: n for n, i in enumerate(ids)}, value=M.Post.id, else_=len(ids))]

@router.get("/me/profile-order")
def get_order(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not feature(db, u, "profileOrder"): raise HTTPException(404, "Not available")
    return {"ids": _v(db, ORDER, u.id).get("ids") or [], "max": ORDER_MAX}

@router.put("/me/profile-order")
def put_order(b: OrderIn, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    if not feature(db, u, "profileOrder"): raise HTTPException(404, "Not available")
    ids = list(dict.fromkeys(b.ids)); mine = set(db.scalars(select(M.Post.id).where(M.Post.id.in_(ids), M.Post.author_id == u.id))) if ids else set()
    if any(i not in mine for i in ids): raise HTTPException(400, "You can only arrange your own posts")
    db.merge(M.KV(ns=ORDER, key=u.id, value={"ids": ids})); db.commit(); return {"ids": ids, "max": ORDER_MAX}


# ---------- answer a comment with a video ----------
class AnswerIn(BaseModel): commentId: str = Field(max_length=40)

@router.post("/posts/{pid}/answering")
def answering(pid: str, b: AnswerIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    """Marks one of my videos as the answer to a comment on one of my posts."""
    if not feature(db, u, "commentVideoAnswer"): raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid)
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if p.media_kind != "video": raise HTTPException(400, "Choose a video")
    c = db.get(M.Comment, b.commentId); src = db.get(M.Post, c.post_id) if c else None
    if not c or c.held or not src or src.hidden or src.author_id != u.id: raise HTTPException(404, "Comment not found")
    if src.audience != "public" and p.audience == "public": raise HTTPException(400, "That comment is on a post not everyone can see")
    if _v(db, ANSWER, pid): raise HTTPException(409, "This video already answers a comment")
    db.add(M.KV(ns=ANSWER, key=pid, value={"comment": c.id, "by": c.by}))
    if c.by != u.id:
        from .social_notify import activity; activity(db, c.by, u, "comment", "answered your comment with a video", "Comments", {"id": pid}, c.text)
    db.commit(); return {"ok": True}

def answers(db: Session, ids: list[str], away) -> dict[str, dict]:
    """{post id: the comment it answers}, read live: a removed, held or blocked comment is not shown."""
    if not ids or not feature(db, None, "commentVideoAnswer"): return {}
    rows = {k.key: k.value.get("comment") for k in db.scalars(select(M.KV).where(M.KV.ns == ANSWER, M.KV.key.in_(ids)))}
    if not rows: return {}
    cs = {c.id: (c, h) for c, h in db.execute(select(M.Comment, M.User.handle).join(M.User, M.User.id == M.Comment.by).where(
        M.Comment.id.in_(rows.values()), M.Comment.held == False, M.User.suspended == False))}  # noqa: E712
    return {p: {"commentId": c, "postId": cs[c][0].post_id, "handle": cs[c][1], "text": cs[c][0].text[:200]} for p, c in rows.items() if c in cs and cs[c][0].by not in away}


# ---------- Friends in Videos ----------
@router.get("/feed/friends-videos")
def friends_videos(cursor: str | None = Query(None, max_length=400), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Videos my friends posted, and videos they liked when they let friends see that. Newest first. Same privacy rules as every feed."""
    if not feature(db, u, "videosFriends"): raise HTTPException(404, "Not available")
    from . import routes_ranking as R
    from .leaving import gone_for
    from .serial import posts_json
    from .v2common import friends_of
    cfg = R.RK.get_config(db); ctx = R.RK.user_context(db, u, cfg); fr = friends_of(db, u.id)
    if not fr: return {"mode": "friends", "items": [], "next": None}
    own = {k.key: k.value or {} for k in db.scalars(select(M.KV).where(M.KV.ns == PREFS, M.KV.key.in_(fr)))}
    likers = {x.id: x.name for x in db.scalars(select(M.User).where(M.User.id.in_(fr), M.User.suspended == False)) if not gone_for(u, x) and prefs(x, own.get(x.id, {}))["showLikes"]}  # noqa: E712
    liked = select(M.PostReaction.post_id).where(M.PostReaction.user_id.in_(list(likers) or [""]))
    q = R._base(db, u).where(or_(M.Post.kind == "motion", M.Post.media_kind == "video"), M.Post.author_id != u.id, or_(M.Post.author_id.in_(fr), M.Post.id.in_(liked)))
    page, nxt = R.keyset_page(db, u, q, R.dec(cursor) if cursor else {}, int(cfg["pageSize"]), ctx)
    items = posts_json(db, page, u)
    from .adult_posts import hidden_for; hide = hidden_for(db, u, [i["id"] for i in items])
    who: dict[str, list[str]] = {}
    for pid, uid in db.execute(select(M.PostReaction.post_id, M.PostReaction.user_id).where(M.PostReaction.post_id.in_([p.id for p in page]), M.PostReaction.user_id.in_(list(likers) or [""])).order_by(M.PostReaction.at.desc())):
        who.setdefault(pid, []).append(likers[uid])
    return {"mode": "friends", "items": [{**i, "friendsLiked": who.get(i["id"], [])[:3]} for i in items if i["id"] not in hide], "next": nxt}


# ---------- stickers from your avatar ----------
Mood = Literal["happy", "laugh", "love", "sad", "wow", "cool", "sleepy", "party"]
class StickerIn(BaseModel):
    """Drawn from parts (spec), or with a person: `mine`, one's own avatar, or one of our people (features.avatarUse, avatar_use.py)."""
    mood: Mood; spec: Spec | None = None; who: str | None = Field(default=None, pattern=r"^(mine|[A-Za-z0-9_]{1,24})$"); wear: str = Field(default="", pattern=r"^[A-Za-z]{0,24}$"); words: str = Field(default="", max_length=24)
    @model_validator(mode="after")
    def _one(self):
        if (self.spec is None) == (self.who is None): raise ValueError("a drawn face or a person")
        if self.who and self.mood == "sad": raise ValueError("this face is not there for a person")
        self.words = " ".join(self.words.split()); return self

def draw_sticker(s: Spec, mood: str) -> bytes:
    """The avatar with a feeling, cut to a circle. Pictures only, no words."""
    import io
    from PIL import Image, ImageDraw
    from .avatar_maker import SIZE, draw
    face = {"happy": ("smile", "smile"), "laugh": ("smile", "grin"), "love": ("smile", "smile"), "sad": ("dots", "flat"), "wow": ("wide", "grin"), "cool": ("dots", "smile"), "sleepy": ("smile", "flat"), "party": ("wide", "grin")}[mood]
    im = Image.open(io.BytesIO(draw(s.model_copy(update={"eyes": face[0], "mouth": face[1], **({"extra": "glasses"} if mood == "cool" else {})})))).convert("RGBA")
    mask = Image.new("L", im.size, 0); ImageDraw.Draw(mask).ellipse((14, 14, SIZE - 14, SIZE - 14), fill=255); im.putalpha(mask); adorn(im, mood)
    out = io.BytesIO(); im.save(out, "PNG", optimize=True); return out.getvalue()

FACE = {"happy": "plain", "cool": "plain", "laugh": "laugh", "love": "laugh", "party": "laugh", "wow": "talk", "sleepy": "blink"}
def draw_person_sticker(pics: dict, mood: str, words: str, own: bool) -> bytes:
    """A person with a feeling, cut out, with a few words below in their own script. One's own avatar carries the small word."""
    import io
    from PIL import Image, ImageDraw
    from .studio_person import faces
    from .studio_render import _font_of
    im = faces(pics)[FACE[mood]]; b = im.getchannel("A").getbbox() or (0, 0, *im.size); side = min(im.width, im.height - b[1]); left = max(0, min(im.width - side, round((b[0] + b[2] - side) / 2)))
    out = Image.new("RGBA", (512, 512), (0, 0, 0, 0)); who = im.crop((left, b[1], left + side, b[1] + side)).resize((472, 472), Image.Resampling.LANCZOS); out.alpha_composite(who, (20, 40)); adorn(out, mood); d = ImageDraw.Draw(out)
    if words:
        px = 60
        while (f := _font_of(words, px)) and px > 18 and f.getlength(words) > 440: px -= 3
        if f is None: raise HTTPException(400, "These letters can't be written here yet")
        w = f.getlength(words); d.rounded_rectangle((256 - w / 2 - 18, 452 - px * 1.45, 256 + w / 2 + 18, 452), px * .4, fill=(255, 255, 255, 240)); d.text((256, 452 - px * .42), words, font=f, anchor="ms", fill=(16, 24, 48, 255))
    if own: f = _font_of("Avatar", 20); w = f.getlength("Avatar"); d.rounded_rectangle((256 - w / 2 - 12, 474, 256 + w / 2 + 12, 504), 15, fill=(10, 14, 26, 190)); d.text((256, 489), "Avatar", font=f, anchor="mm", fill=(255, 255, 255, 255))
    b_ = io.BytesIO(); out.save(b_, "PNG", optimize=True); return b_.getvalue()

def adorn(im, mood: str) -> None:
    """The small drawings of a feeling, laid on a picture of 512 by 512."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    def heart(x, y, r): d.ellipse((x - r, y - r, x, y), fill="#E5484D"); d.ellipse((x, y - r, x + r, y), fill="#E5484D"); d.polygon([(x - r + 2, y - r // 3), (x + r - 2, y - r // 3), (x, y + r)], fill="#E5484D")
    if mood == "love":
        for x, y, r in ((90, 120, 44), (420, 90, 54), (430, 400, 38)): heart(x, y, r)
    if mood in ("sad", "laugh"):
        for x in ((176,) if mood == "sad" else (150, 362)): d.ellipse((x - 15, 270, x + 15, 312), fill="#5BB8FF"); d.polygon([(x - 13, 284), (x + 13, 284), (x, 248)], fill="#5BB8FF")
    if mood == "wow":
        for x in (415, 455): d.rounded_rectangle((x - 9, 60, x + 9, 130), 9, fill="#FFD54A"); d.ellipse((x - 10, 142, x + 10, 162), fill="#FFD54A")
    if mood == "sleepy":
        for x, y, k in ((360, 130, 26), (410, 80, 36)): d.line([(x, y), (x + k, y), (x, y + k), (x + k, y + k)], fill="#FFFFFF", width=9, joint="curve")
    if mood == "party":
        d.polygon([(256, 20), (196, 130), (316, 130)], fill="#FFB020"); d.ellipse((240, 8, 272, 40), fill="#E5484D")
        for x, y, f in ((90, 110, "#5BB8FF"), (420, 130, "#2FB67C"), (70, 330, "#FFD54A"), (440, 340, "#E5484D")): d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=f)

def _sticker(db: Session, u: M.User, b: StickerIn) -> tuple:
    """(what makes it the same file, how it is drawn)."""
    if not b.who: return b.spec.model_dump_json(), lambda: draw_sticker(b.spec, b.mood)
    from . import avatar_use as U
    from .studio_jobs import CantMake
    U.need(db, u, "stickers", b.who); at = ((U.kept(db, u.id).get("sets") or {}).get(b.wear) or {}).get("at") if b.who == "mine" else U._served()[0]
    try: pics = U.pictures(db, u.id, b.who, b.wear)
    except CantMake as e: raise HTTPException(409, str(e).rstrip("."))
    if b.who == "mine": U.in_use(db, u.id)
    return f"{b.who}:{b.wear}:{at}:{b.words}", lambda: draw_person_sticker(pics, b.mood, b.words, b.who == "mine")

@router.post("/me/avatar-stickers/preview")
def sticker_preview(b: StickerIn, u: M.User = Depends(write_limit("search")), db: Session = Depends(get_db)):
    if not feature(db, u, "avatarStickers"): raise HTTPException(404, "Not available")
    import base64; return {"image": "data:image/png;base64," + base64.b64encode(_sticker(db, u, b)[1]()).decode()}

@router.post("/me/avatar-stickers")
def sticker(b: StickerIn, u: M.User = Depends(write_limit("search")), db: Session = Depends(get_db)):
    """The sticker as a file of mine, ready to send. The same face and feeling is one file however often it is sent."""
    if not feature(db, u, "avatarStickers"): raise HTTPException(404, "Not available")
    import hashlib, os
    from . import storage
    from .render import media_dir
    same, draw = _sticker(db, u, b); mid = hashlib.sha256(f"avs:{u.id}:{b.mood}:{same}".encode()).hexdigest()[:24]
    if not db.get(M.MediaFile, mid):
        png = draw(); path = os.path.join(media_dir(), f"{mid}.png")
        with open(path, "wb") as f: f.write(png)
        db.add(M.MediaFile(id=mid, owner_id=u.id, mime="image/png", size=len(png), kind="image", scan_status="clean", name="avatar-sticker.png"))
        if b.who == "mine": from .avatar_use import AVATAR, mark; mark(db, u.id, mid, AVATAR)
        db.commit()
        storage.commit(path, f"{mid}.png", "image/png")
    else: db.commit()      # it was used again: the days it is kept start again
    return {"url": f"/media/{mid}.png"}


# ---------- @everyone ----------
EVERYONE = re.compile(r"(?<![\w@.])@everyone(?![\w.]*\w)", re.I)
class EveryoneIn(BaseModel): who: Literal["admins", "all", "off"]

def _who(c: M.Conv) -> str: return ((c.state or {}).get("_g") or {}).get("everyone") or "admins"
def _may(c: M.Conv, uid: str) -> bool:
    from .routes_groups import role
    w = _who(c); return w == "all" or (w == "admins" and role(c, uid) in ("owner", "admin"))

@router.get("/conv/{cid}/everyone")
def get_everyone(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group
    c = group(db, cid, u)
    if not feature(db, u, "groupEveryone"): raise HTTPException(404, "Not available")
    return {"who": _who(c), "may": _may(c, u.id), "perHour": EVERYONE_PER_HOUR}

@router.put("/conv/{cid}/everyone")
def put_everyone(cid: str, b: EveryoneIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group, need_admin
    c = group(db, cid, u)
    if not feature(db, u, "groupEveryone"): raise HTTPException(404, "Not available")
    need_admin(c, u); db.refresh(c, with_for_update=True)
    st = dict(c.state or {}); st["_g"] = {**(st.get("_g") or {}), "everyone": b.who}; c.state = st; db.commit()
    return {"who": b.who, "may": _may(c, u.id), "perHour": EVERYONE_PER_HOUR}

def everyone(db: Session, c: M.Conv, u: M.User, m: M.ChatMsg, told: set[str]) -> None:
    """@everyone in a group message: a mention notice for each member who hasn't muted the group, blocked the writer or said no to it."""
    if not EVERYONE.search(m.text or "") or not feature(db, u, "groupEveryone") or not _may(c, u.id): return
    from .ratelimit import limiter
    if limiter.hit(f"everyone:{c.id}:{u.id}", EVERYONE_PER_HOUR, 3600): return      # the message goes; the loud notice doesn't
    from .leaving import Away
    from .routes_chat import is_muted, my_state, notice_words
    from .v2common import chat_notice
    ids = [i for i in c.members if i != u.id and i not in told and not is_muted(my_state(c, i))]
    if not ids: return
    away = Away(db, u).among(set(ids))
    no = {k.key for k in db.scalars(select(M.KV).where(M.KV.ns == PREFS, M.KV.key.in_(ids))) if (k.value or {}).get("everyone") is False}
    for t in db.scalars(select(M.User.id).where(M.User.id.in_(ids), M.User.suspended == False)):  # noqa: E712
        if t not in away and t not in no: chat_notice(db, t, "mention", f"{u.name} mentioned everyone in {c.title}", notice_words(m.text), "ChatRoom", {"id": c.id})


# ---------- open a chat at a date ----------
@router.get("/conv/{cid}/day")
def day(cid: str, date: dt.date, tz: int = Query(330, ge=-720, le=840), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The first message I can see on that day or after it (tz: minutes ahead of UTC). Nothing is marked read."""
    if not feature(db, u, "chatGoToDate"): raise HTTPException(404, "Not available")
    from . import private_chats as PCx
    from .routes_chat import get_conv
    c = get_conv(db, cid, u); PCx.reading(db, u, c); now = M.now_ms()
    start = int((dt.datetime(date.year, date.month, date.day, tzinfo=dt.timezone.utc) - dt.timedelta(minutes=tz)).timestamp() * 1000)
    hidden = list(((c.state or {}).get(u.id) or {}).get("hidden") or [])
    from .chat_story_extras import since
    q = select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.at >= max(start, since(db, c, u.id)), M.ChatMsg.at <= now, or_(M.ChatMsg.expires_at.is_(None), M.ChatMsg.expires_at > now),
                                or_(M.ChatMsg.send_at.is_(None), M.ChatMsg.send_at <= now), M.ChatMsg.id.notin_(hidden))
    m = db.scalars(q.order_by(M.ChatMsg.at, M.ChatMsg.id).limit(1)).first()
    return {"id": m.id if m else None, "at": m.at if m else None, "sameDay": bool(m and m.at < start + 86_400_000)}


# ---------- keep a disappearing message ----------
@router.post("/messages/{mid}/keep")
def keep(mid: str, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    """Stops one message from disappearing, for everyone in the chat. The writer is told and can take it back for good."""
    if not feature(db, u, "chatKeepMsg"): raise HTTPException(404, "Not available")
    from .routes_chat import get_msg, msg_json, publish_msg
    from .v2common import chat_notice
    m, c = get_msg(db, mid, u); db.refresh(m, with_for_update=True); x = dict(m.meta or {})
    if x.get("keep"): return msg_json(db, m, u)
    if m.deleted or not m.expires_at or m.expires_at <= M.now_ms() or m.kind in ("viewonce", "snap"): raise HTTPException(409, "This message can't be kept")
    if x.get("noKeep") or (m.sender != u.id and (w := db.get(M.User, m.sender)) and not prefs(w, _v(db, PREFS, w.id))["keepMine"]): raise HTTPException(403, "Its writer chose not to let it be kept")
    m.meta = {**x, "keep": {"by": u.id, "was": m.expires_at}}; m.expires_at = None
    if m.sender != u.id: chat_notice(db, m.sender, "message", f"{u.name} kept your message", "It won't disappear. You can undo this in the chat.", "ChatRoom", {"id": c.id})
    db.commit(); publish_msg(db, c, m, "message.updated"); return msg_json(db, m, u)

@router.post("/messages/{mid}/unkeep")
def unkeep(mid: str, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    """Whoever kept it, or its writer, lets it disappear again at its old time. After the writer does, nobody can keep it. Works with the switch off too."""
    from .routes_chat import get_msg, publish_msg
    m, c = get_msg(db, mid, u); db.refresh(m, with_for_update=True); x = dict(m.meta or {}); k = x.pop("keep", None)
    if not k: raise HTTPException(409, "This message isn't kept")
    if u.id not in (m.sender, k.get("by")): raise HTTPException(403, "Only the writer or whoever kept it can do that")
    if u.id == m.sender: x["noKeep"] = True
    m.expires_at = k["was"]; m.meta = x or None; db.commit(); publish_msg(db, c, m, "message.updated")
    return {"ok": True, "gone": k["was"] <= M.now_ms()}

def kept_json(m: M.ChatMsg, me: str) -> dict:
    k = (m.meta or {}).get("keep") if not m.deleted else None
    return {"kept": True, "canUnkeep": me in (m.sender, k.get("by"))} if k else {}


# ---------- move to a new phone ----------
class PartIn(BaseModel):
    part: int = Field(ge=0, lt=MOVE_PARTS); total: int = Field(ge=1, le=MOVE_PARTS)
    data: str = Field(min_length=1, max_length=400_000)

def _parts(db: Session, uid: str) -> dict[int, dict]:
    """My waiting pieces that have not run out (values only as needed: the caller asks for one piece at a time)."""
    rows = db.execute(select(M.KV.key, M.KV.value["total"].as_integer(), M.KV.value["exp"].as_float()).where(M.KV.ns == MOVE, M.KV.key.in_([f"{uid}:{i}" for i in range(MOVE_PARTS)]))).all()
    return {int(k.rsplit(":", 1)[1]): {"total": t, "exp": e} for k, t, e in rows if e and e > time.time()}

def _mine(uid: str): return delete(M.KV).where(M.KV.ns == MOVE, M.KV.key.in_([f"{uid}:{i}" for i in range(MOVE_PARTS)]))

@router.post("/me/chat-move")
def move_put(b: PartIn, u: M.User = Depends(write_limit("chatmove")), db: Session = Depends(get_db)):
    if not feature(db, u, "chatMovePhone"): raise HTTPException(404, "Not available")
    if b.part >= b.total: raise HTTPException(400, "Unknown part")
    if b.part == 0: db.execute(_mine(u.id)); purge(db)      # a new move replaces the old one
    db.merge(M.KV(ns=MOVE, key=f"{u.id}:{b.part}", value={"total": b.total, "exp": time.time() + MOVE_TTL, "data": b.data})); db.commit()
    return {"ok": True, "minutes": MOVE_TTL // 60}

@router.get("/me/chat-move")
def move_state(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not feature(db, u, "chatMovePhone"): raise HTTPException(404, "Not available")
    p = _parts(db, u.id); total = p[0]["total"] if 0 in p else 0
    return {"total": total, "have": len(p), "ready": bool(total) and all(i in p for i in range(total))}

@router.get("/me/chat-move/{part}")
def move_get(part: int, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not feature(db, u, "chatMovePhone"): raise HTTPException(404, "Not available")
    v = _v(db, MOVE, f"{u.id}:{part}")
    if not v or v["exp"] <= time.time(): raise HTTPException(404, "Nothing is waiting. Start again on your old phone.")
    return {"data": v["data"]}

@router.delete("/me/chat-move")
def move_done(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(_mine(u.id)); db.commit(); return {"ok": True}

def purge(db: Session) -> int:
    """Pieces nobody fetched in time."""
    n = db.execute(delete(M.KV).where(M.KV.ns == MOVE, M.KV.value["exp"].as_float() < time.time())).rowcount; db.commit(); return n
