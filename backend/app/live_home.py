"""What three of the live engines of the home part (live27/home.py) keep on the server, each behind its own switch, all OFF:
  lanternSky    GET /keepsakes/lanterns            how many lights were let go today, some of their wishes without a name, and my own
                POST /keepsakes/lanterns {w}       let my one light of today go, only on a confirmed festival of lamps
                DELETE /keepsakes/lanterns         take it back, always
  colourStorm   GET /keepsakes/storm               whether friends may throw colour at my profile picture, and the friends who said yes for theirs
                PUT /keepsakes/storm {on}          say yes, or take it back (always)
  familyFrame   GET|PUT|DELETE /keepsakes/frame    the one photo I hang for my family. Only family_people shows it, and only while I share "photo" there
KV "lantern" {day}:{uid} = {w, at} · "stormok" {uid} = {at} · "famphoto" {uid} = {url, at}. Each goes with its person (erase_extra.BY_PERSON); lights go after a day (sweep)."""
import random
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import family_people as FP, models as M
from .db import get_db
from .engine_friends import _drop, _erase, _photo, day_of, need, people
from .live27.home import COLOURS, KITES, LAMPS
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(prefix="/keepsakes", tags=["engines"]); SKY, STORM, FRAME = "lantern", "stormok", "famphoto"


def festival(db: Session, u: M.User, scenes: tuple) -> dict | None:
    """Today's festival of this person when it is one of these: confirmed by staff and no quiet day (festival_looks decides both). A look made by hand counts only when it is a festival we know."""
    from . import festival_looks as F
    f = F.current(db, u); return f if f and f["scene"] in scenes and f["id"] in F.book()["by"] else None


def kite_day(db: Session, u: M.User) -> bool:
    """Asked for every move of a kite, so the answer is kept for half a minute."""
    from .cache import cache
    return bool(cache.get_or_set(f"kiteday:{u.id}", 30, lambda: bool(festival(db, u, KITES))))


# ---------- the sky ----------
def _today(db: Session, day: str) -> dict:
    """The number of lights of today and the newest wishes. The same for everybody, so it is worked out once in a quarter of a minute, however many people look."""
    here = (M.KV.ns == SKY, M.KV.key.startswith(f"{day}:", autoescape=True)); by = func.split_part(M.KV.key, ":", 2)
    rows = db.execute(select(by, M.KV.value).join(M.User, M.User.id == by).where(*here, M.User.suspended.is_not(True)).order_by(M.KV.value["at"].as_float().desc()).limit(200)).all()
    return {"n": db.scalar(select(func.count()).select_from(M.KV).where(*here)) or 0, "new": [[i, str((v or {}).get("w") or "")] for i, v in rows]}


def _sky(db: Session, u: M.User) -> dict:
    """No name and no ID leaves this function. Wishes of people who are blocked either way are not shown."""
    from .cache import cache
    from .v2common import blocked_ids
    day = day_of(M.now_ms()); own = db.get(M.KV, (SKY, f"{day}:{u.id}")); gone = {u.id, *blocked_ids(db, u.id)}; f = festival(db, u, LAMPS)
    all_ = cache.get_or_set(f"lanterns:{day}", 15, lambda: _today(db, day)); wishes = [w for i, w in all_["new"] if i not in gone and w]; random.shuffle(wishes)
    return {"open": bool(f), "festival": f["name"] if f else None, "n": all_["n"], "wishes": wishes[:24], "mine": {"w": own.value.get("w") or "", "at": own.value.get("at")} if own else None}


@router.get("/lanterns")
def lanterns(u: M.User = Depends(current_user), db: Session = Depends(get_db)): need(db, u, "lanternSky"); return _sky(db, u)


def _new(day: str):
    from .cache import cache
    cache.delete(f"lanterns:{day}")


class WishIn(BaseModel): w: str = Field(max_length=16)
@router.post("/lanterns")
def let_go(b: WishIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    from . import safety_words
    from .job_board import _clean
    from .kvutil import insert_once
    from .v2common import publishing_open
    need(db, u, "lanternSky"); publishing_open(db)
    if not festival(db, u, LAMPS): raise HTTPException(409, "The sky opens on a festival of lamps")
    w = " ".join(b.w.split())
    if not w: raise HTTPException(422, "Write a short wish first")
    if any(c.isdigit() or c in "@/#" for c in w): raise HTTPException(422, "Only words, please: no numbers, names of accounts or links")
    _clean(w); day = day_of(M.now_ms())
    if not insert_once(db, M.KV, ns=SKY, key=f"{day}:{u.id}", value={"w": w, "at": M.now_ms()}): raise HTTPException(409, "Your light of today is in the sky already")
    safety_words.look(db, u, "glow", w, f"lantern:{day}"); db.commit(); _new(day); return _sky(db, u)


@router.delete("/lanterns")
def take_down(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    day = day_of(M.now_ms())
    if r := db.get(M.KV, (SKY, f"{day}:{u.id}"), with_for_update=True): db.delete(r)
    db.commit(); _new(day); return {"ok": True}


def sweep(db: Session) -> int:
    """Hourly: the lights of the days before yesterday go."""
    n = db.execute(delete(M.KV).where(M.KV.ns == SKY, func.left(M.KV.key, 10) < day_of(M.now_ms(), -1))).rowcount; db.commit(); return n


# ---------- colour on a friend's picture ----------
@router.get("/storm")
def storm(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only friends of mine who said yes, both of us known to be 18 or over, and only the picture I may see anyway."""
    from .adult import is_known_adult
    from .realtime import feature
    from .v2common import blocked_ids, friends_of
    need(db, u, "colourStorm"); grown = is_known_adult(u); out = []
    if grown and festival(db, u, COLOURS):
        fr = [i for i in friends_of(db, u.id) if i not in blocked_ids(db, u.id)]; yes = list(db.scalars(select(M.KV.key).where(M.KV.ns == STORM, M.KV.key.in_(fr or [""])).limit(200)))
        ok = {p.id for p in db.scalars(select(M.User).where(M.User.id.in_(yes or [""]))) if not p.suspended and is_known_adult(p) and feature(db, p, "colourStorm")}
        out = sorted((p for i, p in people(db, u, ok).items() if p.get("avatar")), key=lambda p: (p["name"] or "", p["id"]))[:40]
    return {"may": grown, "mine": db.get(M.KV, (STORM, u.id)) is not None, "friends": out}


class OnIn(BaseModel): on: StrictBool
@router.put("/storm")
def storm_mine(b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .kvutil import kv_put
    if not b.on:
        if r := db.get(M.KV, (STORM, u.id), with_for_update=True): db.delete(r)
        db.commit(); return {"mine": False}
    need(db, u, "colourStorm")
    if not is_known_adult(u): raise HTTPException(403, "This is for people aged 18 or over")
    kv_put(db, STORM, u.id, {"at": M.now_ms()}); db.commit(); return {"mine": True}


# ---------- a photo for the family ----------
def _link(db: Session, r: M.KV | None) -> str | None:
    from .routes_media import signed_attachment
    f = _photo(db, r.value.get("url")) if r else None
    return (signed_attachment({"url": r.value["url"]}) or {}).get("url") if f is not None and f.scan_status == "clean" else None


def _shown(db: Session, p: M.User) -> dict | None:
    """family_people.SHOWS: called only for a member who shares it and whom the asker may see."""
    from .realtime import feature
    if not feature(db, p, "familyFrame"): return None
    r = db.get(M.KV, (FRAME, p.id)); url = _link(db, r); return {"url": url, "words": r.value.get("words") or "", "at": r.value.get("at")} if url else None
FP.SHOWS["photo"] = _shown


def _frame(db: Session, u: M.User) -> dict:
    r = db.get(M.KV, (FRAME, u.id)); return {"mine": {"url": _link(db, r), "words": r.value.get("words") or "", "at": r.value.get("at")} if r else None}


@router.get("/frame")
def frame(u: M.User = Depends(current_user), db: Session = Depends(get_db)): need(db, u, "familyFrame"); return _frame(db, u)


class FrameIn(BaseModel): mediaUrl: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$"); words: str = Field("", max_length=18)
@router.put("/frame")
def hang(b: FrameIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from . import safety_words
    from .kvutil import kv_lock
    from .v2common import publishing_open
    need(db, u, "familyFrame"); publishing_open(db); f = _photo(db, b.mediaUrl)
    if f is None or f.owner_id != u.id or f.kind != "image" or f.public or f.scan_status == "blocked": raise HTTPException(400, "Choose a photo first")
    r = kv_lock(db, FRAME, u.id); old = dict(r.value or {}); words = " ".join(b.words.split()); names = []
    if old.get("url") and old["url"] != b.mediaUrl: names = _drop(db, r); db.flush(); r = kv_lock(db, FRAME, u.id)
    r.value = {"url": b.mediaUrl, "words": words, "at": M.now_ms()}
    if words: safety_words.look(db, u, "hush", words, f"famphoto:{u.id}")
    db.commit(); _erase(db, names); return _frame(db, u)


@router.delete("/frame")
def take_off(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always, also when it is switched off. The photo goes with it."""
    r = db.get(M.KV, (FRAME, u.id), with_for_update=True); names = _drop(db, r) if r else []; db.commit(); _erase(db, names); return {"mine": None}


def _report_target():
    from .routes_speakup import register_target
    row = lambda db, i: db.get(M.KV, (FRAME, i))
    def info(db, i): r = row(db, i); return r and {"label": "Photo hung for a family", "userId": i, "mediaUrl": (r.value or {}).get("url")}
    def visible(db, u, i):
        f = FP.shown(db, u)["family"]; return any(m["id"] == i and "photo" in m["shows"] for m in (f or {}).get("members", []))
    def remove(db, i):
        if (r := row(db, i)) is None: return None
        names = _drop(db, r); db.commit(); _erase(db, names); return f"removed famphoto:{i}"
    register_target("famphoto", others_only=True, info=info, visible=visible, remove=remove, keep=True)


_report_target()
