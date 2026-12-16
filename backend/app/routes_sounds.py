"""Soundboard: sound catalogue, "use this sound", sound pages, sound search, audio posts helper, staff Sound Library.

User API (features.sounds):
  GET  /sounds?q=&genre=&cursor=           trending (most used) or search by title/artist (pg_trgm when available)
  GET  /sounds/{id}                        sound + up to 30 visible posts that use it
  POST /sounds {mediaUrl,title,artist?,genre?}  save my own recording/upload as an "original" sound (audio ≤ limits.soundMaxSec)
Posts: create a post with sound="snd_…" to attach a catalogue sound (link_post_sound, called by create_post).
Audio posts (features.audioPosts): kind "audio" + mediaUrl of an uploaded audio file (validated in create_post).
Staff API (content.read/write): GET/POST /admin/sounds, PATCH /admin/sounds/{id} {title,artist,genre,status,coverUrl}.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, update
from .config_resolver import BASE
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models_sounds import Sound, PostSound
from .security import current_user, audit
from .perms import perm

router = APIRouter()
from . import rights as _RIGHTS  # noqa: E402  media rights registry (admin)
router.include_router(_RIGHTS.router)
PAGE = 30
SOUND_MAX_SEC_DEFAULT = 300


def _on(db: Session, u: M.User, flag: str):
    from .realtime import feature
    if not feature(db, u, flag): raise HTTPException(403, "This feature is switched off")


def _max_sec(db: Session, u: M.User) -> int:
    from .config_resolver import resolve
    return int((resolve(db, u).get("limits") or {}).get("soundMaxSec", SOUND_MAX_SEC_DEFAULT) or SOUND_MAX_SEC_DEFAULT)


def rights_ok(db: Session, u: M.User | None = None):
    """Rights registry: library sounds are listed/usable only with an APPROVED, in-term rights record (when enforced).
    Creators' own recordings (source=original) are covered by the upload declaration flow instead."""
    from . import rights
    from . import film_songs as FS      # film songs: only by their licence batch, whatever else is filed or enforced
    films = FS.film_ids(db); good = FS.allowed(db, u) if films else films
    if not rights.settings(db)["enforce"]: return Sound.id.not_in(films - good) if films - good else Sound.id.is_not(None)
    return or_(Sound.source != "library", Sound.id.in_((rights.usable_ids(db, "sound") - films) | good or {""}))

def sound_json(s: Sound, by: M.User | None = None) -> dict:
    from .leaving import gone_for
    return {"id": s.id, "title": s.title, "artist": s.artist, "url": s.url, "durationSec": s.duration_sec, "coverUrl": s.cover_url,
            "genre": s.genre, "source": s.source, "status": s.status, "uses": s.uses, "at": s.at,
            "by": {"id": by.id, "handle": by.handle, "name": by.name} if not gone_for(None, by) else None}


def _audio_file(db: Session, u: M.User, url: str, max_sec: int) -> M.MediaFile:
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the audio first")
    if mf.kind != "audio": raise HTTPException(400, "That file isn't audio")
    if mf.scan_status == "blocked": raise HTTPException(400, "This file can't be used")
    if mf.duration_sec and mf.duration_sec > max_sec + 0.5: raise HTTPException(400, f"Sounds can be up to {max_sec} seconds")
    return mf


def check_audio_post(db: Session, u: M.User, media_url: str | None):
    """Called by create_post for kind == "audio"."""
    _on(db, u, "audioPosts")
    if not media_url: raise HTTPException(400, "Record or pick audio first")
    _audio_file(db, u, media_url, _max_sec(db, u))


def link_post_sound(db: Session, p: M.Post, u: M.User, sound: str | None):
    """Called by create_post after flush: `sound` may be a catalogue id (snd_…); free text stays as-is (legacy)."""
    if not sound or not sound.startswith("snd_"): return
    from .realtime import feature
    if not feature(db, u, "sounds"): p.sound = None; return
    s = db.get(Sound, sound)
    if not s or s.status != "active": raise HTTPException(400, "That sound isn't available")
    if s.source == "library" and not db.scalar(select(Sound.id).where(Sound.id == s.id, rights_ok(db, u))): raise HTTPException(400, "That sound isn't cleared for use yet")
    db.add(PostSound(post_id=p.id, sound_id=s.id))
    db.execute(update(Sound).where(Sound.id == s.id).values(uses=Sound.uses + 1))
    p.sound = f"{s.title} · {s.artist}"[:80] if s.artist else s.title[:80]


@router.get("/sounds")
def list_sounds(q: str | None = Query(None, max_length=60), genre: str | None = Query(None, max_length=30), cursor: int = Query(0, ge=0),
                u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "sounds")
    qy = select(Sound).where(Sound.status == "active", rights_ok(db, u))
    if genre: qy = qy.where(func.lower(Sound.genre) == genre.lower())
    if q and q.strip():
        t = q.strip()
        like = or_(Sound.title.ilike(f"%{t}%"), Sound.artist.ilike(f"%{t}%"))
        try:
            sim = func.greatest(func.similarity(Sound.title, t), func.similarity(Sound.artist, t))
            db.execute(select(func.similarity("a", "a")))  # pg_trgm present?
            qy = qy.where(or_(like, sim > 0.25)).order_by(sim.desc(), Sound.uses.desc(), Sound.id)
        except Exception:
            db.rollback(); qy = qy.where(like).order_by(Sound.uses.desc(), Sound.id)
    else: qy = qy.order_by(Sound.uses.desc(), Sound.at.desc(), Sound.id)
    rows = db.scalars(qy.offset(cursor).limit(PAGE + 1)).all()
    by = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({s.created_by for s in rows[:PAGE]})))} if rows else {}
    return {"items": [sound_json(s, by.get(s.created_by)) for s in rows[:PAGE]], "nextCursor": cursor + PAGE if len(rows) > PAGE else None}


BASE["features"].setdefault("soundsNearMe", False)
STATE_MIN = 3      # a sound counts for a state only when this many different people there used it: a short list must not give away where one person lives

@router.get("/sounds/trending")
def trending_sounds(days: int = Query(7, ge=1, le=30), limit: int = Query(20, ge=1, le=50), near: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Trending audio (Reels-style): sounds ranked by how many public Drops/Flicks used them in the last `days`, boosted
    by growth vs the window before. Hidden sounds and non-public/hidden posts don't count.
    near=true (features.soundsNearMe, OFF): the same list, only from posts by people whose profile names my state, private accounts left out."""
    _on(db, u, "sounds"); here = []
    if near:
        from .realtime import feature
        if feature(db, u, "soundsNearMe") is not True: raise HTTPException(404, "Not found")
        if not u.state: return {"items": [], "days": days, "state": None}
        from .india_states import codes
        from .private_account import private_rows
        here = [M.Post.author_id.in_(select(M.User.id).where(M.User.state.in_(codes(u.state)), ~func.coalesce(private_rows(), False)))]
    from sqlalchemy import case
    now = M.now_ms(); w = days * 86_400_000
    rows = db.execute(select(PostSound.sound_id,
                             func.sum(case((M.Post.at >= now - w, 1), else_=0)),
                             func.sum(case((M.Post.at < now - w, 1), else_=0)))
                      .join(M.Post, M.Post.id == PostSound.post_id)
                      .where(M.Post.at >= now - 2 * w, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", *here)  # noqa: E712
                      .group_by(PostSound.sound_id).having(func.count(func.distinct(M.Post.author_id)) >= (STATE_MIN if near else 1))).all()
    stats = {sid: (int(cur or 0), int(prev or 0)) for sid, cur, prev in rows if (cur or 0) > 0}
    more = {"state": u.state} if near else {}
    if not stats: return {"items": [], "days": days, **more}
    snds = {x.id: x for x in db.scalars(select(Sound).where(Sound.id.in_(list(stats)), Sound.status == "active", rights_ok(db, u)))}
    def score(sid): cur, prev = stats[sid]; return cur + 0.5 * max(0, cur - prev)
    top = sorted((sid for sid in stats if sid in snds), key=lambda sid: (-score(sid), snds[sid].title))[:limit]
    return {"days": days, **more, "items": [{**sound_json(snds[sid]), "usesInWindow": stats[sid][0], "usesBefore": stats[sid][1],
                                     "trend": "new" if stats[sid][1] == 0 else "up" if stats[sid][0] > stats[sid][1] else "steady" if stats[sid][0] == stats[sid][1] else "down"} for sid in top]}


@router.get("/sounds/{sid}")
def get_sound(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "sounds")
    s = db.get(Sound, sid)
    if not s or (s.status != "active" and s.created_by != u.id): raise HTTPException(404, "Sound not found")
    if __import__("app.film_songs", fromlist=["blocked"]).blocked(db, u) & {s.id}: raise HTTPException(404, "Sound not found")      # its licence ended, or never reached this person
    from .routes_feed import can_see, blocked_ids
    from .serial import posts_json
    blocked = __import__("app.leaving", fromlist=["Away"]).Away(db, u)
    pids = db.scalars(select(PostSound.post_id).where(PostSound.sound_id == s.id).order_by(PostSound.at.desc()).limit(90)).all()
    _rows = __import__("app.leaving", fromlist=["pre"]).pre(blocked, db.scalars(select(M.Post).where(M.Post.id.in_(pids), M.Post.hidden == False, M.Post.publish_at.is_(None))), "author_id")  # noqa: E712
    _hid = __import__("app.routes_v6", fromlist=["hidden_private"]).hidden_private(db, u).load(p.author_id for p in _rows)   # scale: once per page
    posts = [p for p in _rows if p.author_id not in blocked and can_see(db, p, u, None, _hid)][:PAGE]
    posts.sort(key=lambda p: -p.at)
    return {"sound": sound_json(s, db.get(M.User, s.created_by)), "posts": posts_json(db, posts, u)}


@router.get("/posts/{pid}/sound")
def post_sound(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R72 slice 3 (Flicks sound page, features.flicksSoundPage in the app): the catalogue sound a Drop uses, with the other Drops using it."""
    _on(db, u, "sounds")
    from .routes_feed import viewable_post
    viewable_post(db, pid[:40], u)
    sid = db.scalar(select(PostSound.sound_id).where(PostSound.post_id == pid[:40]).limit(1))
    if not sid: raise HTTPException(404, "This Drop has no sound from the library")
    return get_sound(sid, u, db)


class SoundIn(BaseModel):
    mediaUrl: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$")
    title: str = Field(min_length=1, max_length=80)
    artist: str = Field(default="", max_length=80)
    genre: str = Field(default="", max_length=30)
    coverUrl: str | None = Field(default=None, max_length=120, pattern=r"^/media/[\w.-]+$")
    declaration: "RU.DeclIn | None" = None  # RIGHTS-2: where the sound comes from (required while upload review is on)


from . import rights_uploads as RU  # noqa: E402
router.include_router(RU.router)
SoundIn.model_rebuild()


@router.post("/sounds")
def create_sound(b: SoundIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "sounds")
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    RU.check_declaration(db, u, b.declaration)
    mf = _audio_file(db, u, b.mediaUrl, _max_sec(db, u))
    from .routes_media import mark_public
    mark_public(db, b.mediaUrl, u)
    if b.coverUrl: mark_public(db, b.coverUrl, u)      # shown with the sound to everybody
    s = Sound(title=b.title.strip(), artist=(b.artist or u.name).strip(), url=b.mediaUrl, duration_sec=int(round(mf.duration_sec or 0)),
              genre=b.genre.strip(), cover_url=b.coverUrl, source="original", created_by=u.id)
    db.add(s); db.flush(); RU.on_sound_created(db, u, s, b.declaration); audit(db, u.handle, "sound.create", s.id); db.commit()
    return sound_json(s, u)


# ---------- staff: Sound Library ----------
@router.get("/admin/sounds")
def admin_sounds(status: str | None = Query(None, pattern="^(active|hidden)$"), source: str | None = Query(None, pattern="^(library|original)$"),
                 q: str | None = Query(None, max_length=60), cursor: int = Query(0, ge=0),
                 _: M.User = Depends(perm("content.read")), db: Session = Depends(get_db)):
    qy = select(Sound)
    if status: qy = qy.where(Sound.status == status)
    if source: qy = qy.where(Sound.source == source)
    if q: qy = qy.where(or_(Sound.title.ilike(f"%{q}%"), Sound.artist.ilike(f"%{q}%")))
    total = db.scalar(select(func.count()).select_from(qy.subquery()))
    rows = db.scalars(qy.order_by(Sound.at.desc(), Sound.id).offset(cursor).limit(50)).all()
    by = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({s.created_by for s in rows})))} if rows else {}
    return {"total": total, "items": [sound_json(s, by.get(s.created_by)) for s in rows], "nextCursor": cursor + 50 if cursor + 50 < total else None}


@router.post("/admin/sounds")
def admin_add_sound(b: SoundIn, staff: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    mf = _audio_file(db, staff, b.mediaUrl, 600)
    from .routes_media import mark_public
    mark_public(db, b.mediaUrl, staff)
    s = Sound(title=b.title.strip(), artist=b.artist.strip(), url=b.mediaUrl, duration_sec=int(round(mf.duration_sec or 0)), genre=b.genre.strip(),
              cover_url=b.coverUrl, source="library", created_by=staff.id)
    db.add(s); audit(db, staff.handle, "sound.library_add", s.id); db.commit()
    return sound_json(s, staff)


class SoundPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    artist: str | None = Field(default=None, max_length=80)
    genre: str | None = Field(default=None, max_length=30)
    status: str | None = Field(default=None, pattern="^(active|hidden)$")
    coverUrl: str | None = Field(default=None, max_length=120, pattern=r"^/media/[\w.-]+$")


@router.patch("/admin/sounds/{sid}")
def admin_edit_sound(sid: str, b: SoundPatch, staff: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    s = db.get(Sound, sid)
    if not s: raise HTTPException(404, "Sound not found")
    if b.status == "active" and s.status != "active":
        from .rights_uploads import UploadDeclaration as D
        d = db.scalar(select(D.status).where(D.sound_id == s.id).order_by(D.at.desc()).limit(1))
        if d and d != "APPROVED": raise HTTPException(409, "Rights review hasn't approved this sound")
    for k, attr in (("title", "title"), ("artist", "artist"), ("genre", "genre"), ("status", "status"), ("coverUrl", "cover_url")):
        v = getattr(b, k)
        if v is not None: setattr(s, attr, v.strip() if isinstance(v, str) and attr != "status" else v)
    audit(db, staff.handle, f"sound.{'hide' if b.status == 'hidden' else 'edit'}", s.id); db.commit()
    return sound_json(s, db.get(M.User, s.created_by))
