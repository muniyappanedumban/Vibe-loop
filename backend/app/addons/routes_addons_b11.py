"""VibeLoop add-ons, batch 11 (Glow) — each one switchable in User App Settings (addons.glow.*).

  Playlist Pins       share a song link with a mood tag; others save it to their own pin list; top pins of the week.
  Two-Truths Game     post three statements (one is a lie); followers guess; reveal after N guesses or by the author.
  Bucket Board        public bucket list; mark an item done with a photo you uploaded; friends tap "me too".
  Throwback Thursday  staff unlock one throwback prompt a week; users repost one of their own old posts with a caption.
  Vibe Swap           opt in for the month; staff run a random pairing; each pair swaps one recommendation.
  Shoutout Swap       ask a creator with a similar follower count for a mutual shoutout; accept / decline; both mark done.
"""
import random
from datetime import datetime, timezone
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, ForeignKey, UniqueConstraint, select, func, or_, and_
from sqlalchemy.orm import Session, Mapped, mapped_column
from ..leaving import gone_for
from ..db import get_db
from ..private_account import is_private
from ..v2common import by_itself
from .. import models as M
from ..adult import is_minor, may_meet
from ..models import Base, nid, now_ms
from ..security import current_user, require, audit
from ..routes_addons import on, need, push, who

router = APIRouter()
from ..perms import perm
STAFF = perm("moderation")
DAY = 86_400_000
WEEK = 7 * DAY
UID = lambda: mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)  # noqa: E731

# ============================== models ==============================
class B11Pin(Base):
    __tablename__ = "b11_pins"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pp"))
    user_id: Mapped[str] = UID(); url: Mapped[str] = mapped_column(String(300)); title: Mapped[str] = mapped_column(String(100))
    artist: Mapped[str] = mapped_column(String(80), default=""); mood: Mapped[str] = mapped_column(String(20), index=True)
    note: Mapped[str] = mapped_column(String(140), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B11PinSave(Base):
    __tablename__ = "b11_pin_saves"
    __table_args__ = (UniqueConstraint("pin_id", "user_id", name="uq_b11_pin_save"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ps"))
    pin_id: Mapped[str] = mapped_column(ForeignKey("b11_pins.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = UID()
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B11TruthGame(Base):
    __tablename__ = "b11_truth_games"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tt"))
    author_id: Mapped[str] = UID(); statements: Mapped[list] = mapped_column(JSON, default=list)
    lie: Mapped[int] = mapped_column(Integer); revealed: Mapped[bool] = mapped_column(Boolean, default=False)
    revealed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B11TruthGuess(Base):
    __tablename__ = "b11_truth_guesses"
    __table_args__ = (UniqueConstraint("game_id", "user_id", name="uq_b11_truth_guess"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tg"))
    game_id: Mapped[str] = mapped_column(ForeignKey("b11_truth_games.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = UID()
    pick: Mapped[int] = mapped_column(Integer); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B11BucketItem(Base):
    __tablename__ = "b11_bucket_items"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("bk"))
    user_id: Mapped[str] = UID(); text: Mapped[str] = mapped_column(String(120))
    done_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); photo_url: Mapped[str | None] = mapped_column(String(200), nullable=True)
    metoo: Mapped[list] = mapped_column(JSON, default=list); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B11ThrowbackPrompt(Base):
    __tablename__ = "b11_throwback_prompts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tb"))
    week: Mapped[str] = mapped_column(String(8), unique=True)  # ISO week, e.g. 2026-W47 — one prompt a week
    text: Mapped[str] = mapped_column(String(140)); opens_at: Mapped[int] = mapped_column(BigInteger, index=True)
    created_by: Mapped[str] = mapped_column(String(60), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B11ThrowbackEntry(Base):
    __tablename__ = "b11_throwback_entries"
    __table_args__ = (UniqueConstraint("prompt_id", "user_id", name="uq_b11_throwback_entry"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tbe"))
    prompt_id: Mapped[str] = mapped_column(ForeignKey("b11_throwback_prompts.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = UID()
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True); caption: Mapped[str] = mapped_column(String(200))
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B11SwapOptIn(Base):
    __tablename__ = "b11_swap_optins"
    __table_args__ = (UniqueConstraint("user_id", "month", name="uq_b11_swap_optin"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("so"))
    user_id: Mapped[str] = UID(); month: Mapped[str] = mapped_column(String(7), index=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B11SwapPair(Base):
    __tablename__ = "b11_swap_pairs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("sp"))
    month: Mapped[str] = mapped_column(String(7), index=True)
    a_id: Mapped[str] = UID(); b_id: Mapped[str] = UID()
    rec_a: Mapped[dict] = mapped_column(JSON, default=dict); rec_b: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B11Shoutout(Base):
    __tablename__ = "b11_shoutouts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("sh"))
    from_id: Mapped[str] = UID(); to_id: Mapped[str] = UID(); note: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)  # pending|accepted|declined|cancelled|done
    done_by: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

# ============================== shared helpers ==============================
def this_month() -> str: return datetime.now(timezone.utc).strftime("%Y-%m")
def next_month(m: str) -> str:
    y, mo = int(m[:4]), int(m[5:]); return f"{y + mo // 12}-{mo % 12 + 1:02d}"
def iso_week(ms: int) -> str:
    y, w, _ = datetime.fromtimestamp(ms / 1000, timezone.utc).isocalendar(); return f"{y}-W{w:02d}"

def blocked_set(db: Session, me: M.User) -> set:
    from ..leaving import Away     # asked about the people in hand, no platform-wide set
    return Away(db, me)

def follows(db: Session, a: str, b: str) -> bool: return db.get(M.Edge, (a, "follow", b)) is not None

def hidden_from(db: Session, me: M.User, uid: str, blocked: set | None = None) -> bool:
    """True when `me` must not see `uid`'s add-on content: block either way, suspended, or a private account I don't follow."""
    if uid == me.id: return False
    if uid in (blocked if blocked is not None else blocked_set(db, me)): return True
    t = db.get(M.User, uid)
    if gone_for(me, t): return True
    return is_private(t) and not follows(db, me.id, uid)

def not_restricted(u: M.User):
    from ..routes_trust import assert_not_restricted
    assert_not_restricted(u)

def count_since(db: Session, model, col, uid: str, since: int) -> int:
    return db.scalar(select(func.count()).select_from(model).where(col == uid, model.at >= since)) or 0

# ============================== Playlist Pins ==============================
MOODS = ["chill", "hype", "happy", "sad", "focus", "romantic", "nostalgic", "party"]
MUSIC_HOSTS = ("open.spotify.com", "spotify.link", "music.apple.com", "youtube.com", "youtu.be", "music.youtube.com", "soundcloud.com",
               "jiosaavn.com", "gaana.com", "wynk.in", "deezer.com", "tidal.com", "bandcamp.com", "music.amazon.in", "music.amazon.com")

def clean_song_url(raw: str) -> str:
    u = urlparse(raw.strip())
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not host or u.username or u.password: raise HTTPException(400, "Use an https:// song link")
    if not any(host == h or host.endswith("." + h) for h in MUSIC_HOSTS): raise HTTPException(400, "Pin a link from a music service")   # R81: no other brands in what people read; the host list stays in code
    return raw.strip()

def pins_json(db: Session, rows: list, me: M.User) -> list[dict]:
    """pin_json for a list: the counts in two queries. The caller holds the people."""
    ids = [p.id for p in rows] or [""]
    n = dict(db.execute(select(B11PinSave.pin_id, func.count()).where(B11PinSave.pin_id.in_(ids)).group_by(B11PinSave.pin_id)).all())
    mine = set(db.scalars(select(B11PinSave.pin_id).where(B11PinSave.pin_id.in_(ids), B11PinSave.user_id == me.id)))
    return [pin_json(db, p, me, n.get(p.id, 0), p.id in mine) for p in rows]

def pin_json(db: Session, p: B11Pin, me: M.User, saves: int | None = None, saved: bool | None = None) -> dict:
    n = saves if saves is not None else (db.scalar(select(func.count()).select_from(B11PinSave).where(B11PinSave.pin_id == p.id)) or 0)
    if saved is None: saved = db.scalar(select(B11PinSave.id).where(B11PinSave.pin_id == p.id, B11PinSave.user_id == me.id)) is not None
    return {"id": p.id, "url": p.url, "title": p.title, "artist": p.artist, "mood": p.mood, "note": p.note, "at": p.at,
            "user": who(db, p.user_id), "mine": p.user_id == me.id, "saves": n, "saved": saved}

def get_pin(db: Session, pid: str, u: M.User) -> B11Pin:
    p = db.get(B11Pin, pid)
    if not p or hidden_from(db, u, p.user_id): raise HTTPException(404, "Pin not found")
    return p

class PinIn(BaseModel):
    url: str = Field(min_length=10, max_length=300); title: str = Field(min_length=1, max_length=100)
    artist: str = Field(default="", max_length=80); mood: str = Field(min_length=3, max_length=20); note: str = Field(default="", max_length=140)

@router.post("/addons/b11/pins")
def pin_create(b: PinIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.playlistPins", "Playlist Pins"); not_restricted(u)
    if b.mood not in MOODS: raise HTTPException(400, f"Pick a mood: {', '.join(MOODS)}")
    url = clean_song_url(b.url)
    if count_since(db, B11Pin, B11Pin.user_id, u.id, now_ms() - DAY) >= (cap := on(db, u, "addons.glow.playlistPinsPerDay")):
        raise HTTPException(429, f"You can pin {cap} songs a day — come back tomorrow")
    p = B11Pin(user_id=u.id, url=url, title=b.title.strip(), artist=b.artist.strip(), mood=b.mood, note=b.note.strip()); db.add(p); db.commit()
    return pin_json(db, p, u, 0)

@router.get("/addons/b11/pins")
def pin_feed(mood: str | None = Query(None, max_length=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.playlistPins", "Playlist Pins")
    if mood and mood not in MOODS: raise HTTPException(400, "Unknown mood")
    q = select(B11Pin).order_by(B11Pin.at.desc()).limit(120)
    if mood: q = q.where(B11Pin.mood == mood)
    bl = blocked_set(db, u)
    from ..v2common import people
    rows = __import__("app.leaving", fromlist=["pre"]).pre(bl, db.scalars(q)); _people = people(db, (p.user_id for p in rows))
    rows = [p for p in rows if not hidden_from(db, u, p.user_id, bl)][:50]
    return {"moods": MOODS, "pins": pins_json(db, rows, u)}

@router.get("/addons/b11/pins/top")
def pin_top(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Most-saved pins over the last 7 days."""
    need(db, u, "addons.glow.playlistPins", "Playlist Pins")
    rows = db.execute(select(B11PinSave.pin_id, func.count()).where(B11PinSave.at >= now_ms() - WEEK).group_by(B11PinSave.pin_id).order_by(func.count().desc()).limit(40)).all()
    bl = blocked_set(db, u); out = []
    _pins = {p.id: p for p in db.scalars(select(B11Pin).where(B11Pin.id.in_([pid for pid, _ in rows] or [""])))}; bl.load(p.user_id for p in _pins.values())
    for pid, n in rows:
        p = _pins.get(pid)
        if p and not hidden_from(db, u, p.user_id, bl): out.append({**pin_json(db, p, u), "weekSaves": n})
    return out[:10]

@router.get("/addons/b11/pins/saved")
def pin_saved(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.playlistPins", "Playlist Pins")
    bl = blocked_set(db, u)
    rows = db.scalars(select(B11Pin).join(B11PinSave, B11PinSave.pin_id == B11Pin.id).where(B11PinSave.user_id == u.id).order_by(B11PinSave.at.desc()).limit(200)).all()
    from ..v2common import people
    rows = __import__("app.leaving", fromlist=["pre"]).pre(bl, rows); _people = people(db, (p.user_id for p in rows))
    return pins_json(db, [p for p in rows if not hidden_from(db, u, p.user_id, bl)], u)

@router.post("/addons/b11/pins/{pid}/save")
def pin_save(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Toggle: save to / remove from your own pin list."""
    need(db, u, "addons.glow.playlistPins", "Playlist Pins")
    p = get_pin(db, pid, u)
    if p.user_id == u.id: raise HTTPException(400, "It's already your pin")
    if s := db.scalar(select(B11PinSave).where(B11PinSave.pin_id == pid, B11PinSave.user_id == u.id)): db.delete(s)
    else:
        db.add(B11PinSave(pin_id=pid, user_id=u.id))
        push(p.user_id, "Someone saved your Playlist Pin", p.title, "PlaylistPins")
    db.commit(); return pin_json(db, p, u)

@router.delete("/addons/b11/pins/{pid}")
def pin_delete(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.playlistPins", "Playlist Pins")
    p = db.get(B11Pin, pid)
    if not p or p.user_id != u.id: raise HTTPException(404, "Pin not found")
    db.delete(p); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b11/pins/{pid}")
def admin_pin_delete(pid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if p := db.get(B11Pin, pid): db.delete(p)
    audit(db, a.handle, "addons.b11_pin_remove", pid); db.commit(); return {"ok": True}

# ============================== Two-Truths Game ==============================
def game_visible(db: Session, g: B11TruthGame, u: M.User) -> bool:
    """Author or a follower of the author (no block either way, author not suspended)."""
    if g.author_id == u.id: return True
    return not hidden_from(db, u, g.author_id) and follows(db, u.id, g.author_id)

def game_json(db: Session, g: B11TruthGame, me: M.User) -> dict:
    guesses = db.scalars(select(B11TruthGuess).where(B11TruthGuess.game_id == g.id)).all()
    mine = next((x for x in guesses if x.user_id == me.id), None); author = g.author_id == me.id
    out = {"id": g.id, "statements": list(g.statements or []), "author": who(db, g.author_id), "mineGame": author, "at": g.at,
           "guesses": len(guesses), "myGuess": mine.pick if mine else None, "revealed": g.revealed, "revealAt": on(db, me, "addons.glow.twoTruthsRevealAt"),
           "lie": g.lie if (g.revealed or author) else None, "counts": None, "fooled": None, "gotIt": None}
    if g.revealed or author:  # the crowd's split stays hidden from guessers until the reveal (no herding)
        out["counts"] = [sum(1 for x in guesses if x.pick == i) for i in range(3)]
    if g.revealed:
        out["fooled"] = sum(1 for x in guesses if x.pick != g.lie)
        out["gotIt"] = (mine.pick == g.lie) if mine else None
    return out

def get_game(db: Session, gid: str, u: M.User) -> B11TruthGame:
    g = db.get(B11TruthGame, gid)
    if not g or not game_visible(db, g, u): raise HTTPException(404, "Game not found")
    return g

@by_itself
def do_reveal(db: Session, g: B11TruthGame):
    g.revealed = True; g.revealed_at = now_ms()
    for uid in db.scalars(select(B11TruthGuess.user_id).where(B11TruthGuess.game_id == g.id)):
        push(uid, "Two-Truths: the lie is out", "See if you spotted it", "TwoTruthsRound", {"id": g.id})

class GameIn(BaseModel):
    statements: list[str] = Field(min_length=3, max_length=3); lie: int = Field(ge=0, le=2)

@router.post("/addons/b11/truths")
def game_create(b: GameIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.twoTruths", "Two-Truths Game"); not_restricted(u)
    st = [s.strip() for s in b.statements]
    if any(not (3 <= len(s) <= 140) for s in st): raise HTTPException(400, "Each statement needs 3–140 characters")
    if len({s.lower() for s in st}) < 3: raise HTTPException(400, "The three statements must be different")
    if count_since(db, B11TruthGame, B11TruthGame.author_id, u.id, now_ms() - DAY) >= 5: raise HTTPException(429, "Five games a day — come back tomorrow")
    g = B11TruthGame(author_id=u.id, statements=st, lie=b.lie, revealed=False); db.add(g); db.commit()
    return game_json(db, g, u)

@router.get("/addons/b11/truths")
def game_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Games from people you follow, plus your own."""
    need(db, u, "addons.glow.twoTruths", "Two-Truths Game")
    from ..v2common import followed_by
    following = set(followed_by(db, u.id))
    bl = blocked_set(db, u)
    rows = db.scalars(select(B11TruthGame).where(B11TruthGame.author_id.in_(following | {u.id})).order_by(B11TruthGame.at.desc()).limit(60)).all()
    rows = __import__("app.leaving", fromlist=["pre"]).pre(bl, rows, "author_id"); return [game_json(db, g, u) for g in rows if not hidden_from(db, u, g.author_id, bl)][:40]

@router.get("/addons/b11/truths/{gid}")
def game_get(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.twoTruths", "Two-Truths Game"); return game_json(db, get_game(db, gid, u), u)

class GuessIn(BaseModel): pick: int = Field(ge=0, le=2)
@router.post("/addons/b11/truths/{gid}/guess")
def game_guess(gid: str, b: GuessIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.twoTruths", "Two-Truths Game")
    g = get_game(db, gid, u)
    if g.author_id == u.id: raise HTTPException(400, "You know the answer already")
    if g.revealed: raise HTTPException(409, "The lie has been revealed — guessing is closed")
    if x := db.scalar(select(B11TruthGuess).where(B11TruthGuess.game_id == gid, B11TruthGuess.user_id == u.id)): x.pick = b.pick; x.at = now_ms()
    else: db.add(B11TruthGuess(game_id=gid, user_id=u.id, pick=b.pick))
    db.flush()
    n = db.scalar(select(func.count()).select_from(B11TruthGuess).where(B11TruthGuess.game_id == gid)) or 0
    if n >= on(db, u, "addons.glow.twoTruthsRevealAt"):
        do_reveal(db, g); push(g.author_id, "Your Two-Truths game was revealed", f"{n} guesses are in", "TwoTruthsRound", {"id": g.id})
    db.commit(); return game_json(db, g, u)

@router.post("/addons/b11/truths/{gid}/reveal")
def game_reveal(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.twoTruths", "Two-Truths Game")
    g = get_game(db, gid, u)
    if g.author_id != u.id: raise HTTPException(403, "Only the author can reveal the lie")
    if g.revealed: raise HTTPException(409, "Already revealed")
    do_reveal(db, g); db.commit(); return game_json(db, g, u)

@router.delete("/addons/b11/truths/{gid}")
def game_delete(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.twoTruths", "Two-Truths Game")
    g = db.get(B11TruthGame, gid)
    if not g or not game_visible(db, g, u): raise HTTPException(404, "Game not found")
    if g.author_id != u.id: raise HTTPException(403, "Only the author can delete this game")
    db.delete(g); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b11/truths/{gid}")
def admin_game_delete(gid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if g := db.get(B11TruthGame, gid): db.delete(g)
    audit(db, a.handle, "addons.b11_truths_remove", gid); db.commit(); return {"ok": True}

# ============================== Bucket Board ==============================
def bucket_json(db: Session, i: B11BucketItem, me: M.User) -> dict:
    mt = list(i.metoo or []); mine = i.user_id == me.id
    return {"id": i.id, "text": i.text, "done": i.done_at is not None, "doneAt": i.done_at, "photoUrl": i.photo_url, "at": i.at,
            "user": who(db, i.user_id), "mine": mine, "meToo": len(mt), "meTooed": me.id in mt,
            "meTooBy": [x for x in (who(db, uid) for uid in mt[:20] if not gone_for(me, db.get(M.User, uid))) if x] if mine else None}

def own_item(db: Session, iid: str, u: M.User) -> B11BucketItem:
    i = db.get(B11BucketItem, iid)
    if not i or i.user_id != u.id: raise HTTPException(404, "Item not found")
    return i

def board(db: Session, uid: str) -> list[B11BucketItem]:
    return list(db.scalars(select(B11BucketItem).where(B11BucketItem.user_id == uid).order_by(B11BucketItem.done_at.is_not(None), B11BucketItem.at.desc())))

@router.get("/addons/b11/bucket")
def bucket_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.bucketBoard", "Bucket Board")
    items = board(db, u.id)
    return {"user": who(db, u.id), "items": [bucket_json(db, i, u) for i in items], "done": sum(1 for i in items if i.done_at), "max": on(db, u, "addons.glow.bucketMaxItems")}

@router.get("/addons/b11/bucket/user/{uid}")
def bucket_of(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.bucketBoard", "Bucket Board")
    if hidden_from(db, u, uid): raise HTTPException(404, "Board not found")
    from ..v2common import are_friends
    items = board(db, uid)
    return {"user": who(db, uid), "items": [bucket_json(db, i, u) for i in items], "done": sum(1 for i in items if i.done_at),
            "friend": uid != u.id and are_friends(db, u.id, uid)}

@router.get("/addons/b11/bucket/friends")
def bucket_friends(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Recent items from your friends — the ones you can say "me too" to."""
    need(db, u, "addons.glow.bucketBoard", "Bucket Board")
    from ..v2common import friends_of
    friends = set(friends_of(db, u.id))
    bl = blocked_set(db, u)
    rows = db.scalars(select(B11BucketItem).where(B11BucketItem.user_id.in_(friends)).order_by(B11BucketItem.at.desc()).limit(80)).all() if friends else []
    rows = __import__("app.leaving", fromlist=["pre"]).pre(bl, rows); return [bucket_json(db, i, u) for i in rows if not hidden_from(db, u, i.user_id, bl)][:50]

class BucketIn(BaseModel): text: str = Field(min_length=3, max_length=120)
@router.post("/addons/b11/bucket")
def bucket_add(b: BucketIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.bucketBoard", "Bucket Board"); not_restricted(u)
    n = db.scalar(select(func.count()).select_from(B11BucketItem).where(B11BucketItem.user_id == u.id)) or 0
    if n >= (cap := on(db, u, "addons.glow.bucketMaxItems")): raise HTTPException(429, f"Your board holds {cap} items — clear a few first")
    if db.scalar(select(B11BucketItem.id).where(B11BucketItem.user_id == u.id, func.lower(B11BucketItem.text) == b.text.strip().lower())):
        raise HTTPException(409, "That's already on your board")
    i = B11BucketItem(user_id=u.id, text=b.text.strip(), metoo=[]); db.add(i); db.commit(); return bucket_json(db, i, u)

class DoneIn(BaseModel): photoUrl: str = Field(pattern=r"^/media/[\w.-]+$", max_length=200)
@router.post("/addons/b11/bucket/{iid}/done")
def bucket_done(iid: str, b: DoneIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Tick an item off — proof is a photo you uploaded yourself."""
    need(db, u, "addons.glow.bucketBoard", "Bucket Board"); not_restricted(u)
    i = own_item(db, iid, u)
    mf = db.get(M.MediaFile, b.photoUrl.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the photo first")
    if mf.view_once or mf.kind != "image": raise HTTPException(400, "Use a photo you uploaded")
    from ..routes_media import mark_public
    mark_public(db, b.photoUrl, u)
    first = i.done_at is None
    i.done_at = now_ms(); i.photo_url = b.photoUrl
    if first:
        for uid in list(i.metoo or [])[:50]: push(uid, f"{u.name} ticked off a bucket item you share", i.text, "BucketBoard")
    db.commit(); return bucket_json(db, i, u)

@router.post("/addons/b11/bucket/{iid}/reopen")
def bucket_reopen(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.bucketBoard", "Bucket Board")
    i = own_item(db, iid, u); i.done_at = None; i.photo_url = None; db.commit(); return bucket_json(db, i, u)

@router.post("/addons/b11/bucket/{iid}/metoo")
def bucket_metoo(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Toggle "me too" — friends only."""
    need(db, u, "addons.glow.bucketBoard", "Bucket Board")
    from ..v2common import are_friends
    i = db.get(B11BucketItem, iid)
    if not i or hidden_from(db, u, i.user_id): raise HTTPException(404, "Item not found")
    if i.user_id == u.id: raise HTTPException(400, "It's your own item")
    if not are_friends(db, u.id, i.user_id): raise HTTPException(403, "Only friends can say me too")
    mt = list(i.metoo or [])
    if u.id in mt: mt.remove(u.id)
    else: mt.append(u.id); push(i.user_id, f"{u.name} wants to do this too", i.text, "BucketBoard")
    i.metoo = mt; db.commit(); return bucket_json(db, i, u)

@router.delete("/addons/b11/bucket/{iid}")
def bucket_delete(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.bucketBoard", "Bucket Board")
    db.delete(own_item(db, iid, u)); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b11/bucket/{iid}")
def admin_bucket_delete(iid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if i := db.get(B11BucketItem, iid): db.delete(i)
    audit(db, a.handle, "addons.b11_bucket_remove", iid); db.commit(); return {"ok": True}

# ============================== Throwback Thursday ==============================
def current_prompt(db: Session) -> B11ThrowbackPrompt | None:
    t = now_ms()
    return db.scalar(select(B11ThrowbackPrompt).where(B11ThrowbackPrompt.opens_at <= t, B11ThrowbackPrompt.opens_at > t - WEEK).order_by(B11ThrowbackPrompt.opens_at.desc(), B11ThrowbackPrompt.id.desc()).limit(1))

def prompt_json(db: Session, p: B11ThrowbackPrompt) -> dict:
    n = db.scalar(select(func.count()).select_from(B11ThrowbackEntry).where(B11ThrowbackEntry.prompt_id == p.id)) or 0
    return {"id": p.id, "week": p.week, "text": p.text, "opensAt": p.opens_at, "closesAt": p.opens_at + WEEK, "open": p.opens_at <= now_ms() < p.opens_at + WEEK, "entries": n}

def post_brief(p: M.Post) -> dict:
    return {"id": p.id, "text": (p.text or "")[:200], "mediaUrl": p.media_url, "mediaKind": p.media_kind, "hue": p.hue, "at": p.at}

def tb_entry_json(db: Session, e: B11ThrowbackEntry, p: M.Post, me: M.User) -> dict:
    return {"id": e.id, "caption": e.caption, "at": e.at, "user": who(db, e.user_id), "mine": e.user_id == me.id, "post": post_brief(p)}

def tb_entries(db: Session, pr: B11ThrowbackPrompt, me: M.User) -> list[dict]:
    from ..routes_feed import viewable_post
    out = []
    for e in db.scalars(select(B11ThrowbackEntry).where(B11ThrowbackEntry.prompt_id == pr.id).order_by(B11ThrowbackEntry.at.desc()).limit(200)):
        try: p = viewable_post(db, e.post_id, me)  # the old post's audience still applies
        except HTTPException: continue
        if gone_for(me, db.get(M.User, e.user_id)): continue
        out.append(tb_entry_json(db, e, p, me))
    return out

@router.get("/addons/b11/throwback")
def throwback_now(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.throwbackThursday", "Throwback Thursday")
    pr = current_prompt(db)
    past = db.scalars(select(B11ThrowbackPrompt).where(B11ThrowbackPrompt.opens_at <= now_ms() - WEEK).order_by(B11ThrowbackPrompt.opens_at.desc()).limit(8)).all()
    if not pr: return {"prompt": None, "entries": [], "mine": None, "minAgeDays": on(db, u, "addons.glow.throwbackMinAgeDays"), "past": [prompt_json(db, p) for p in past]}
    ent = tb_entries(db, pr, u)
    return {"prompt": prompt_json(db, pr), "entries": ent, "mine": next((e for e in ent if e["mine"]), None),
            "minAgeDays": on(db, u, "addons.glow.throwbackMinAgeDays"), "past": [prompt_json(db, p) for p in past]}

@router.get("/addons/b11/throwback/{prid}")
def throwback_get(prid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.throwbackThursday", "Throwback Thursday")
    pr = db.get(B11ThrowbackPrompt, prid)
    if not pr or pr.opens_at > now_ms(): raise HTTPException(404, "Prompt not found")
    return {"prompt": prompt_json(db, pr), "entries": tb_entries(db, pr, u)}

@router.get("/addons/b11/throwback-posts")
def throwback_my_posts(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Your own posts old enough to throw back to."""
    need(db, u, "addons.glow.throwbackThursday", "Throwback Thursday")
    cut = now_ms() - on(db, u, "addons.glow.throwbackMinAgeDays") * DAY
    rows = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.at <= cut).order_by(M.Post.at.desc()).limit(60)).all()  # noqa: E712
    return [post_brief(p) for p in rows]

class TbIn(BaseModel): postId: str = Field(min_length=1, max_length=40); caption: str = Field(min_length=2, max_length=200)
@router.post("/addons/b11/throwback/{prid}/entry")
def throwback_enter(prid: str, b: TbIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.throwbackThursday", "Throwback Thursday"); not_restricted(u)
    pr = db.get(B11ThrowbackPrompt, prid)
    if not pr or pr.opens_at > now_ms(): raise HTTPException(404, "Prompt not found")
    if now_ms() >= pr.opens_at + WEEK: raise HTTPException(409, "This throwback has closed")
    p = db.get(M.Post, b.postId)
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Pick one of your own posts")
    days = on(db, u, "addons.glow.throwbackMinAgeDays")
    if p.at > now_ms() - days * DAY: raise HTTPException(400, f"Throwbacks need a post at least {days} days old")
    e = db.scalar(select(B11ThrowbackEntry).where(B11ThrowbackEntry.prompt_id == prid, B11ThrowbackEntry.user_id == u.id))
    if e: e.post_id = p.id; e.caption = b.caption.strip(); e.at = now_ms()  # one entry each — re-posting replaces it
    else: e = B11ThrowbackEntry(prompt_id=prid, user_id=u.id, post_id=p.id, caption=b.caption.strip()); db.add(e)
    db.commit(); return tb_entry_json(db, e, p, u)

@router.delete("/addons/b11/throwback/entries/{eid}")
def throwback_entry_delete(eid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.throwbackThursday", "Throwback Thursday")
    e = db.get(B11ThrowbackEntry, eid)
    if not e or e.user_id != u.id: raise HTTPException(404, "Entry not found")
    db.delete(e); db.commit(); return {"ok": True}

class PromptIn(BaseModel): text: str = Field(min_length=5, max_length=140)
@router.post("/admin/addons/b11/throwback")
def admin_throwback_unlock(b: PromptIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Unlock this week's throwback prompt (one per ISO week; open for 7 days)."""
    t = now_ms(); wk = iso_week(t)
    if db.scalar(select(B11ThrowbackPrompt.id).where(B11ThrowbackPrompt.week == wk)): raise HTTPException(409, "This week's throwback is already unlocked")
    p = B11ThrowbackPrompt(week=wk, text=b.text.strip(), opens_at=t, created_by=a.handle); db.add(p)
    audit(db, a.handle, "addons.b11_throwback_unlock", f"{wk} {b.text[:80]}"); db.commit(); return prompt_json(db, p)

@router.get("/admin/addons/b11/throwback")
def admin_throwback_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [prompt_json(db, p) for p in db.scalars(select(B11ThrowbackPrompt).order_by(B11ThrowbackPrompt.opens_at.desc()).limit(30))]

@router.delete("/admin/addons/b11/throwback/{prid}")
def admin_throwback_delete(prid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if p := db.get(B11ThrowbackPrompt, prid): db.delete(p)
    audit(db, a.handle, "addons.b11_throwback_remove", prid); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b11/throwback/entries/{eid}")
def admin_throwback_entry_delete(eid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if e := db.get(B11ThrowbackEntry, eid): db.delete(e)
    audit(db, a.handle, "addons.b11_throwback_entry_remove", eid); db.commit(); return {"ok": True}

# ============================== Vibe Swap ==============================
REC_KINDS = ["song", "film", "show", "book", "podcast", "place", "food", "other"]

def paired(db: Session, month: str) -> bool:
    return db.scalar(select(B11SwapPair.id).where(B11SwapPair.month == month).limit(1)) is not None

def my_pair(db: Session, uid: str, month: str) -> B11SwapPair | None:
    return db.scalar(select(B11SwapPair).where(B11SwapPair.month == month, or_(B11SwapPair.a_id == uid, B11SwapPair.b_id == uid)))

def pair_json(db: Session, p: B11SwapPair, me: M.User) -> dict:
    a_side = p.a_id == me.id
    mine, theirs = (p.rec_a, p.rec_b) if a_side else (p.rec_b, p.rec_a)
    both = bool(p.rec_a) and bool(p.rec_b)
    partner = p.b_id if a_side else p.a_id
    return {"id": p.id, "month": p.month, "partner": None if hidden_from(db, me, partner) else who(db, partner),
            "mine": mine or None, "theirs": (theirs or None) if both else None, "theySent": bool(theirs), "complete": both}

@router.get("/addons/b11/swap")
def swap_get(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.vibeSwap", "Vibe Swap")
    m = this_month(); nm = next_month(m)
    joined = set(db.scalars(select(B11SwapOptIn.month).where(B11SwapOptIn.user_id == u.id, B11SwapOptIn.month.in_([m, nm]))))
    p = my_pair(db, u.id, m)
    history = db.scalars(select(B11SwapPair).where(B11SwapPair.month < m, or_(B11SwapPair.a_id == u.id, B11SwapPair.b_id == u.id)).order_by(B11SwapPair.month.desc()).limit(12)).all()
    return {"month": m, "nextMonth": nm, "pairedThisMonth": paired(db, m), "joinedThisMonth": m in joined, "joinedNextMonth": nm in joined,
            "optedIn": db.scalar(select(func.count()).select_from(B11SwapOptIn).where(B11SwapOptIn.month == (nm if paired(db, m) else m))) or 0,
            "pair": pair_json(db, p, u) if p else None, "history": [pair_json(db, h, u) for h in history], "kinds": REC_KINDS}

@router.post("/addons/b11/swap/join")
def swap_join(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Opt in for the next pairing: this month if it hasn't been paired yet, else next month."""
    need(db, u, "addons.glow.vibeSwap", "Vibe Swap"); not_restricted(u)
    m = this_month(); target = next_month(m) if paired(db, m) else m
    if not db.scalar(select(B11SwapOptIn.id).where(B11SwapOptIn.user_id == u.id, B11SwapOptIn.month == target)):
        db.add(B11SwapOptIn(user_id=u.id, month=target)); db.commit()
    return {"ok": True, "month": target}

@router.post("/addons/b11/swap/leave")
def swap_leave(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.vibeSwap", "Vibe Swap")
    m = this_month(); months = [next_month(m)] + ([] if paired(db, m) else [m])  # can't leave a month already paired
    rows = db.scalars(select(B11SwapOptIn).where(B11SwapOptIn.user_id == u.id, B11SwapOptIn.month.in_(months))).all()
    if not rows: raise HTTPException(409, "You're not waiting for a pairing")
    for r in rows: db.delete(r)
    db.commit(); return {"ok": True}

class RecIn(BaseModel):
    kind: str = Field(min_length=3, max_length=10); title: str = Field(min_length=1, max_length=100)
    note: str = Field(default="", max_length=280); url: str | None = Field(default=None, max_length=300)
@router.post("/addons/b11/swap/rec")
def swap_rec(b: RecIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Send (or edit) your one recommendation to this month's partner."""
    need(db, u, "addons.glow.vibeSwap", "Vibe Swap"); not_restricted(u)
    if b.kind not in REC_KINDS: raise HTTPException(400, f"Pick a kind: {', '.join(REC_KINDS)}")
    url = None
    if b.url and b.url.strip():
        pu = urlparse(b.url.strip())
        if pu.scheme != "https" or not pu.hostname or pu.username or pu.password: raise HTTPException(400, "Links must start with https://")
        url = b.url.strip()
    p = my_pair(db, u.id, this_month())
    if not p: raise HTTPException(404, "You don't have a swap partner this month")
    partner = p.b_id if p.a_id == u.id else p.a_id
    if hidden_from(db, u, partner) or not may_meet(db, u, db.get(M.User, partner)): raise HTTPException(403, "This swap is no longer available")
    rec = {"kind": b.kind, "title": b.title.strip(), "note": b.note.strip(), "url": url, "at": now_ms()}
    first = not (p.rec_a if p.a_id == u.id else p.rec_b)
    if p.a_id == u.id: p.rec_a = rec
    else: p.rec_b = rec
    if first: push(partner, "Your Vibe Swap partner sent a recommendation", "Send yours to unlock it", "VibeSwap")
    db.commit(); return pair_json(db, p, u)

@by_itself
def run_pairing(db: Session, month: str) -> dict:
    uids = [uid for uid in db.scalars(select(B11SwapOptIn.user_id).where(B11SwapOptIn.month == month))
            if not gone_for(None, db.get(M.User, uid))]
    from ..v2common import pending_deletion_ids
    gone = __import__("app.v2common", fromlist=["pending"]).pending(db)
    for i in range(0, len(uids), 5000): gone.load(uids[i:i + 5000])      # Postgres takes at most 65,535 ids in a list
    uids = [x for x in uids if x not in gone]   # a pending deletion or deactivation is not paired (one query)
    random.SystemRandom().shuffle(uids)
    blocks = {(e.user_id, e.target) for e in db.scalars(select(M.Edge).where(M.Edge.kind == "block", M.Edge.user_id.in_(select(B11SwapOptIn.user_id).where(B11SwapOptIn.month == month)), M.Edge.target.in_(select(B11SwapOptIn.user_id).where(B11SwapOptIn.month == month))))}
    young = {x for x in uids if is_minor(db.get(M.User, x))}; pool, pairs = list(uids), []      # under-18s only with each other
    while len(pool) >= 2:
        a = pool.pop(0)
        j = next((k for k, b in enumerate(pool) if (a, b) not in blocks and (b, a) not in blocks and (a in young) == (b in young)), None)
        if j is None: continue  # nobody left a can be paired with
        b = pool.pop(j); pairs.append((a, b))
    for a, b in pairs:
        db.add(B11SwapPair(month=month, a_id=a, b_id=b, rec_a={}, rec_b={}))
        for x in (a, b): push(x, "Your Vibe Swap partner is here", "Send them one recommendation", "VibeSwap")
    db.flush()      # the session has autoflush off: whoever asks next in it (the admin count, a test) sees the pairs
    unpaired = [x for x in uids if not any(x in p for p in pairs)]
    return {"month": month, "optedIn": len(uids), "pairs": len(pairs), "unpaired": len(unpaired)}

class PairIn(BaseModel): month: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}$")
@router.post("/admin/addons/b11/swap/pair")
def admin_swap_pair(b: PairIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Run this month's random pairing (once per month)."""
    m = b.month or this_month()
    if m != this_month(): raise HTTPException(400, "Only the current month can be paired")
    if paired(db, m): raise HTTPException(409, "This month is already paired")
    r = run_pairing(db, m)
    if not r["pairs"]: raise HTTPException(409, "Not enough people have opted in to pair")
    audit(db, a.handle, "addons.b11_swap_pair", f"{m} {r['pairs']} pairs"); db.commit(); return r

@router.get("/admin/addons/b11/swap")
def admin_swap_status(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    m = this_month()
    pairs = db.scalars(select(B11SwapPair).where(B11SwapPair.month == m)).all()
    return {"month": m, "paired": bool(pairs), "optedIn": db.scalar(select(func.count()).select_from(B11SwapOptIn).where(B11SwapOptIn.month == m)) or 0,
            "pairs": len(pairs), "complete": sum(1 for p in pairs if p.rec_a and p.rec_b)}

# ============================== Shoutout Swap ==============================
def followers(db: Session, uid: str) -> int:
    return db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == uid)) or 0

def band(db: Session, u: M.User, n: int) -> tuple[int, int]:
    w = max(10, n * on(db, u, "addons.glow.shoutoutRangePct") // 100)
    return max(0, n - w), n + w

def so_json(db: Session, s: B11Shoutout, me: M.User) -> dict:
    other = s.to_id if s.from_id == me.id else s.from_id
    return {"id": s.id, "status": s.status, "note": s.note, "at": s.at, "updatedAt": s.updated_at, "outgoing": s.from_id == me.id,
            "other": who(db, other), "otherFollowers": followers(db, other), "iMarkedDone": me.id in (s.done_by or []),
            "theyMarkedDone": other in (s.done_by or [])}

def get_so(db: Session, sid: str, u: M.User) -> B11Shoutout:
    s = db.get(B11Shoutout, sid)
    if not s or u.id not in (s.from_id, s.to_id): raise HTTPException(404, "Request not found")
    return s

@router.get("/addons/b11/shoutouts")
def so_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.shoutoutSwap", "Shoutout Swap")
    mine = followers(db, u.id); lo, hi = band(db, u, mine)
    rows = db.scalars(select(B11Shoutout).where(or_(B11Shoutout.from_id == u.id, B11Shoutout.to_id == u.id)).order_by(B11Shoutout.updated_at.desc()).limit(100)).all()
    bl = blocked_set(db, u)
    rows = [s for s in rows if (s.to_id if s.from_id == u.id else s.from_id) not in bl]
    return {"followers": mine, "range": [lo, hi],
            "incoming": [so_json(db, s, u) for s in rows if s.to_id == u.id and s.status == "pending"],
            "outgoing": [so_json(db, s, u) for s in rows if s.from_id == u.id and s.status == "pending"],
            "active": [so_json(db, s, u) for s in rows if s.status == "accepted"],
            "history": [so_json(db, s, u) for s in rows if s.status in ("done", "declined", "cancelled")][:30]}

@router.get("/addons/b11/shoutouts/matches")
def so_matches(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Creators whose follower count sits in your range."""
    need(db, u, "addons.glow.shoutoutSwap", "Shoutout Swap")
    lo, hi = band(db, u, followers(db, u.id))
    # Never a count of every follow on the platform: creators in order of id, from mine on and round again, 500 at a time and at most 2000,
    # and nobody's followers are counted further than one past the range (ix_edges_kind_target)
    some = select(M.Edge.user_id).where(M.Edge.kind == "follow", M.Edge.target == M.User.id).correlate(M.User).limit(hi + 1).subquery()
    n_ = select(func.count()).select_from(some).scalar_subquery()
    bl = blocked_set(db, u); out = []; after, wrapped = u.id, False
    for _ in range(4):
        q = select(M.User, n_).where(M.User.id > after, M.User.suspended == False, M.User.role == "creator")  # noqa: E712
        if wrapped: q = q.where(M.User.id < u.id)
        rows = db.execute(q.order_by(M.User.id).limit(500)).all()
        near = [(t, n) for t, n in rows if lo <= n <= hi]; bl.load(t.id for t, _ in near)
        out += [{"user": who(db, t.id), "followers": n} for t, n in near if not hidden_from(db, u, t.id, bl) and may_meet(db, u, t)]
        if len(out) >= 25 or (wrapped and len(rows) < 500): break
        after, wrapped = (rows[-1][0].id, wrapped) if len(rows) == 500 else ("", True)
    out.sort(key=lambda x: -x["followers"]); return out[:25]

class SoIn(BaseModel): to: str = Field(min_length=1, max_length=60); note: str = Field(default="", max_length=200)
@router.post("/addons/b11/shoutouts")
def so_request(b: SoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.shoutoutSwap", "Shoutout Swap"); not_restricted(u)
    from ..v2common import find_by_handle
    t = db.get(M.User, b.to) or find_by_handle(db, b.to)
    if gone_for(u, t) or hidden_from(db, u, t.id) or not may_meet(db, u, t): raise HTTPException(404, "No one with that @ID")
    if t.id == u.id: raise HTTPException(400, "You can't shout yourself out")
    lo, hi = band(db, u, followers(db, u.id)); tn = followers(db, t.id)
    if not lo <= tn <= hi: raise HTTPException(400, f"Shoutout Swap pairs similar-size creators — pick someone with {lo}–{hi} followers")
    if db.scalar(select(B11Shoutout.id).where(B11Shoutout.status.in_(["pending", "accepted"]), or_(
            and_(B11Shoutout.from_id == u.id, B11Shoutout.to_id == t.id), and_(B11Shoutout.from_id == t.id, B11Shoutout.to_id == u.id)))):
        raise HTTPException(409, "You already have an open shoutout swap with them")
    if count_since(db, B11Shoutout, B11Shoutout.from_id, u.id, now_ms() - DAY) >= (cap := on(db, u, "addons.glow.shoutoutRequestsPerDay")):
        raise HTTPException(429, f"You can send {cap} requests a day")
    s = B11Shoutout(from_id=u.id, to_id=t.id, note=b.note.strip(), status="pending", done_by=[]); db.add(s)
    push(t.id, f"{u.name} wants to swap shoutouts", b.note.strip() or "Accept or decline in Shoutout Swap", "ShoutoutSwap")
    db.commit(); return so_json(db, s, u)

class SoAct(BaseModel): action: str = Field(pattern=r"^(accept|decline|cancel|done)$")
@router.post("/addons/b11/shoutouts/{sid}")
def so_act(sid: str, b: SoAct, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "addons.glow.shoutoutSwap", "Shoutout Swap")
    s = get_so(db, sid, u); other = s.to_id if s.from_id == u.id else s.from_id
    if hidden_from(db, u, other): raise HTTPException(404, "Request not found")
    if b.action in ("accept", "decline"):
        if s.to_id != u.id: raise HTTPException(403, "Only the person asked can answer")
        if s.status != "pending": raise HTTPException(409, "This request was already answered")
        if b.action == "accept" and not may_meet(db, u, db.get(M.User, other)): raise HTTPException(404, "Request not found")
        s.status = "accepted" if b.action == "accept" else "declined"
        push(s.from_id, f"{u.name} {'accepted' if b.action == 'accept' else 'declined'} your shoutout swap", "", "ShoutoutSwap")
    elif b.action == "cancel":
        if s.from_id != u.id: raise HTTPException(403, "Only the sender can cancel")
        if s.status != "pending": raise HTTPException(409, "Only a pending request can be cancelled")
        s.status = "cancelled"
    else:
        if s.status != "accepted": raise HTTPException(409, "Mark done once the swap is accepted")
        d = list(s.done_by or [])
        if u.id not in d: d.append(u.id); push(other, f"{u.name} posted your shoutout", "Mark yours done when you've posted", "ShoutoutSwap")
        s.done_by = d
        if {s.from_id, s.to_id} <= set(d): s.status = "done"
    s.updated_at = now_ms(); db.commit(); return so_json(db, s, u)

# ============================== admin overview ==============================
@router.get("/admin/addons/b11")
def admin_b11(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    wk = now_ms() - WEEK
    c = lambda model: db.scalar(select(func.count()).select_from(model).where(model.at > wk)) or 0  # noqa: E731
    items = [("Playlist Pins", "playlistPins", c(B11Pin) + c(B11PinSave)), ("Two-Truths Game", "twoTruths", c(B11TruthGame) + c(B11TruthGuess)),
             ("Bucket Board", "bucketBoard", c(B11BucketItem)), ("Throwback Thursday", "throwbackThursday", c(B11ThrowbackPrompt) + c(B11ThrowbackEntry)),
             ("Vibe Swap", "vibeSwap", c(B11SwapOptIn) + c(B11SwapPair)), ("Shoutout Swap", "shoutoutSwap", c(B11Shoutout))]
    return {"title": "Glow Extras · Batch 11", "module": "glow",
            "items": [{"name": n, "flag": f"addons.glow.{k}", "on": bool(on(db, None, f"addons.glow.{k}")), "week": w} for n, k, w in items]}
