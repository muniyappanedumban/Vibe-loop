"""What three of the live engines of the home part (live27/home.py) keep on the server, each behind its own switch, all OFF:
  lanternSky    GET /keepsakes/lanterns            how many lights were let go today, some of their wishes without a name, and my own
                POST /keepsakes/lanterns {w}       let my one light of today go, only on a confirmed festival of lamps
                DELETE /keepsakes/lanterns         take it back, always
  colourStorm   GET /keepsakes/storm               whether friends may throw colour at my profile picture, and the friends who said yes for theirs
                PUT /keepsakes/storm {on}          say yes, or take it back (always)
  familyFrame   GET|PUT|DELETE /keepsakes/frame    the one photo I hang for my family. Only family_people shows it, and only while I share "photo" there
KV "lantern" {day}:{uid} = {w, at, i, down?} (i = a random name of the wish for Speak Up, target "lantern" = "{day}:{i}"; down = staff took the words away) · "stormok" {uid} = {at} · "famphoto" {uid} = {url, at}. Each goes with its person (erase_extra.BY_PERSON); lights go after a day (sweep)."""
import random, re, secrets, time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import family_people as FP, models as M
from .db import get_db
from .engine_friends import _drop, _erase, _photo, day_of, need, people
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(prefix="/keepsakes", tags=["engines"]); SKY, STORM, FRAME = "lantern", "stormok", "famphoto"


def festival(db: Session, u: M.User, which: str) -> dict | None:
    """The festival of today that is on this list ("lampDays", "colourDays", "kiteDays": App settings) and whose own day is confirmed where this person is. The look the app wears is never asked:
    a theme made by hand, a planned look, a campaign named like a festival and the days around one open nothing. A quiet day wins, and so does what the person chose (no festivals, hidden, communities)."""
    from . import festival_looks as F
    from .realtime import feature
    from .user_app import setting
    if not feature(db, u, "festivalLooks"): return None
    v, p, d, st = F.pack(db), F.mine(db, u.id), F.today(), (u.state or "").upper(); own, mode = [st, *([p["home"]] if p.get("home") else [])], p.get("mode", "region")
    if v.get("stop") or p.get("noFestivals") or mode == "original" or F.quiet(v, own, d) == "quiet": return None
    for i in setting(db, "defaults.social." + which, u) or ():
        if i not in F.book()["by"] or i in (v.get("off") or ()): continue
        x = F.row(v, i); s0 = x.get("states")
        if x.get("calm") or not F.wants(p, x): continue
        for s in [""] if mode == "india" else list(F.book()["langs"]) if mode == "one" and s0 and not any(F.hit(o, s0) for o in own if o) else own:
            if (not s0 or F.hit(s, s0)) and any(on == d for on, _r in F.days(v, x, s, d.year)): return {"id": i, "name": x["name"]}
    return None


KITE_MOST, _FLOWN = 8, {}      # frames of a kite a person may send in one second (the app sends five at most)
def kite_room(uid: str) -> bool:
    """Is there room for one more frame now? Asked before anything is read. What is too much is dropped: the next one says the same and more."""
    now = time.monotonic(); had = [t for t in _FLOWN.get(uid, ()) if now - t < 1]
    if len(_FLOWN) > 5000: [_FLOWN.pop(k) for k in [k for k, q in _FLOWN.items() if not q or now - q[-1] >= 1]]
    if len(had) >= KITE_MOST: _FLOWN[uid] = had; return False
    _FLOWN[uid] = [*had, now]; return True


def kite_day(db: Session, u: M.User) -> bool:
    """Asked for every move of a kite, so the answer is kept for half a minute."""
    from .cache import cache
    return bool(cache.get_or_set(f"kiteday:{u.id}", 30, lambda: bool(festival(db, u, "kiteDays"))))


# ---------- the sky ----------
def _today(db: Session, day: str) -> dict:
    """The number of lights of today and the newest wishes. The same for everybody, so it is worked out once in a quarter of a minute, however many people look."""
    here = (M.KV.ns == SKY, M.KV.key.startswith(f"{day}:", autoescape=True)); by = func.split_part(M.KV.key, ":", 2); lit = M.KV.value["w"].as_string() != ""
    rows = db.execute(select(by, M.KV.value).join(M.User, M.User.id == by).where(*here, M.User.suspended.is_not(True), lit).order_by(M.KV.value["at"].as_float().desc()).limit(200)).all()
    return {"n": db.scalar(select(func.count()).select_from(M.KV).where(*here, lit)) or 0, "new": [[i, str(v["w"]), f"{day}:{v.get('i')}"] for i, v in rows if v.get("i")]}


def _sky(db: Session, u: M.User) -> dict:
    """No name and no ID of a person leaves this function. Wishes of people who are blocked either way are not shown, nor the ones I reported."""
    from .cache import cache
    from .v2common import blocked_ids
    day = day_of(M.now_ms()); own = db.get(M.KV, (SKY, f"{day}:{u.id}")); gone = {u.id, *blocked_ids(db, u.id)}; f = festival(db, u, "lampDays")
    all_ = cache.get_or_set(f"lanterns:{day}", 15, lambda: _today(db, day)); told = set(db.scalars(select(M.Ticket.target_id).where(M.Ticket.reporter_id == u.id, M.Ticket.target_type == SKY, M.Ticket.target_id.startswith(f"{day}:", autoescape=True))))
    wishes = [{"i": t, "w": w} for i, w, t in all_["new"] if i not in gone and t not in told]; random.shuffle(wishes)
    return {"open": bool(f), "festival": f["name"] if f else None, "n": all_["n"], "wishes": wishes[:24], "mine": {"w": own.value.get("w") or "", "at": own.value.get("at"), "down": own.value.get("down") is True} if own else None}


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
    if not festival(db, u, "lampDays"): raise HTTPException(409, "The sky opens on a festival of lamps")
    w = " ".join(b.w.split())
    if not w: raise HTTPException(422, "Write a short wish first")
    if any(c.isdigit() or c in "@/#" for c in w): raise HTTPException(422, "Only words, please: no numbers, names of accounts or links")
    _clean(w); day = day_of(M.now_ms())
    if not insert_once(db, M.KV, ns=SKY, key=f"{day}:{u.id}", value={"w": w, "at": M.now_ms(), "i": secrets.token_hex(6)}): raise HTTPException(409, "Your light of today is in the sky already")
    safety_words.look(db, u, "glow", w, f"lantern:{day}"); db.commit(); _new(day); return _sky(db, u)


@router.delete("/lanterns")
def take_down(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always. Only a wish staff took down stays as an empty row until the night: nothing of it is seen, and no second one goes up today."""
    day = day_of(M.now_ms())
    if (r := db.get(M.KV, (SKY, f"{day}:{u.id}"), with_for_update=True)) and not r.value.get("down"): db.delete(r)
    db.commit(); _new(day); return {"ok": True}


def sweep(db: Session) -> int:
    """Hourly: the lights of the days before yesterday go."""
    n = db.execute(delete(M.KV).where(M.KV.ns == SKY, func.left(M.KV.key, 10) < day_of(M.now_ms(), -1))).rowcount; db.commit(); return n


def _wish(db: Session, t: str | None, lock: bool = False) -> M.KV | None:
    """The light behind the random name of a wish. A wish that is taken back or taken down has none."""
    if not re.fullmatch(r"\d{4}-\d\d-\d\d:[0-9a-f]{12}", t or ""): return None
    day, i = t.split(":"); q = select(M.KV).where(M.KV.ns == SKY, M.KV.key.startswith(f"{day}:", autoescape=True), M.KV.value["i"].as_string() == i, M.KV.value["w"].as_string() != "")
    return db.scalar(q.with_for_update() if lock else q)


def _wish_target():
    """Report this wish: Speak Up's own path and queue. Who wrote it stands in the ticket for staff only, and not for staff who reported it themselves."""
    from .routes_speakup import register_target
    writer = lambda r: r.key.partition(":")[2]      # noqa: E731
    def info(db, t): r = _wish(db, t); return {"label": f"Wish on a light (Lantern sky): {r.value['w']}", "userId": writer(r)} if r else None
    def visible(db, u, t):
        from .realtime import feature
        from .v2common import blocked_ids
        if not feature(db, u, "lanternSky") or (r := _wish(db, t)) is None: return False
        p = db.get(M.User, writer(r)); again = db.scalar(select(M.Ticket.id).where(M.Ticket.reporter_id == u.id, M.Ticket.target_type == SKY, M.Ticket.target_id == t).limit(1))
        return p is not None and p.id != u.id and not p.suspended and p.id not in blocked_ids(db, u.id) and not again      # reported once: it is hidden for me, so there is nothing to report again
    def remove(db, t):
        if (r := _wish(db, t, lock=True)) is None: return None
        r.value = {"w": "", "at": r.value.get("at"), "down": True}; db.commit(); _new(t[:10]); return f"removed lantern:{t}"
    register_target(SKY, others_only=True, keep=True, insiders=lambda db, t: set(), info=info, visible=visible, remove=remove)


_wish_target()


# ---------- colour on a friend's picture ----------
@router.get("/storm")
def storm(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only friends of mine who said yes, both of us known to be 18 or over, and only the picture I may see anyway."""
    from .adult import is_known_adult
    from .realtime import feature
    from .v2common import blocked_ids, friends_of
    need(db, u, "colourStorm"); grown = is_known_adult(u); out = []; open_ = festival(db, u, "colourDays") is not None
    if grown and open_:
        fr = [i for i in friends_of(db, u.id) if i not in blocked_ids(db, u.id)]; yes = list(db.scalars(select(M.KV.key).where(M.KV.ns == STORM, M.KV.key.in_(fr or [""])).limit(200)))
        ok = {p.id for p in db.scalars(select(M.User).where(M.User.id.in_(yes or [""]))) if not p.suspended and is_known_adult(p) and feature(db, p, "colourStorm")}
        out = sorted((p for i, p in people(db, u, ok).items() if p.get("avatar")), key=lambda p: (p["name"] or "", p["id"]))[:40]
    return {"open": open_, "may": grown, "mine": db.get(M.KV, (STORM, u.id)) is not None, "friends": out}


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
