"""R171 Status with a song (vibeloop2): a Mood can carry one song from the Sounds library, which plays for whoever may see that Mood.
Not a second music catalogue: the song is a Sound (routes_sounds), listed and usable only while active and, for library sounds, in-term
(rights_ok); a song taken down later simply stops showing. The Mood's own audience decides who sees it (status_json is only built for
viewers the Mood allows). features.moodSong, OFF.
  PUT /status/{sid}/song {soundId | null}   the Mood's author only
KV moodsong/<status id> = {owner, sound, at}: erased with the person (erase_extra BY_OWNER) and given in their download."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("moodSong", False); META["moodSong"] = ("hush", "vibeloop2", "normal", ["sounds"])
router = APIRouter(tags=["mood-song"])
NS = "moodsong"


class SongIn(BaseModel): soundId: str | None = Field(default=None, max_length=40)


def _sound(db: Session, sid: str):
    from .models_sounds import Sound
    from .routes_sounds import rights_ok
    return db.scalar(select(Sound).where(Sound.id == sid, Sound.status == "active", rights_ok(db)))


def song_of(db: Session, s: M.Status) -> dict | None:
    """For status_json: the Mood's song, if one is set and still usable; None otherwise (also while the switch is off)."""
    c = db.info.setdefault("moodsong", {})      # per session: lists build many Moods; each thing is asked once
    if "any" not in c: c["any"] = db.scalar(select(M.KV.key).where(M.KV.ns == NS).limit(1)) is not None
    if not c["any"]: return None      # nobody set a song: no query per Mood
    r = db.get(M.KV, (NS, s.id))
    if not r or not (r.value or {}).get("sound"): return None
    from .realtime import feature
    fk = ("on", s.user_id)
    if fk not in c: c[fk] = feature(db, db.get(M.User, s.user_id), "moodSong") is True
    if not c[fk]: return None
    sk = ("snd", r.value["sound"])
    if sk not in c: c[sk] = _sound(db, r.value["sound"])
    x = c[sk]
    return {"id": x.id, "title": x.title, "artist": x.artist, "url": x.url, "durationSec": x.duration_sec, "coverUrl": x.cover_url} if x else None


@router.put("/status/{sid}/song")
def set_song(sid: str, b: SongIn, u: M.User = Depends(__import__("app.ratelimit", fromlist=["write_limit"]).write_limit("status")), db: Session = Depends(get_db)):
    s = db.get(M.Status, sid[:40])
    if not s or s.user_id != u.id: raise HTTPException(404, "Mood not found")
    if b.soundId is None:      # taking the song off always works
        if (r := db.get(M.KV, (NS, s.id))): db.delete(r)
        db.commit(); db.info.pop("moodsong", None); return {"song": None}
    from .feature_center import may
    if not may(db, u, "moodSong", "hush"): raise HTTPException(404, "Not available")
    if not _sound(db, b.soundId): raise HTTPException(404, "That song isn't available")
    db.merge(M.KV(ns=NS, key=s.id, value={"owner": u.id, "sound": b.soundId, "at": M.now_ms()})); db.commit(); db.info.pop("moodsong", None)
    return {"song": song_of(db, s)}
