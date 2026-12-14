"""L992 Namma Voice (features.nammaVoice, OFF; limits.nammaVoiceMaxSec 60, 5-300): "your language, your voice". Built ON audio posts (features.audioPosts):
a public audio Drop (POST /posts kind "audio", routes_sounds.check_audio_post) is tagged with one Indian language, and a shelf lists them by language.
  POST /namma-voice/tag {postId, lang}        my own public audio Drop, its audio my own upload (audio, not blocked), at most limits.nammaVoiceMaxSec long
  DELETE /namma-voice/tag/{pid}               my own: the tag goes, the Drop stays
  GET  /namma-voice?lang=&before=&limit=      public tagged audio Drops in that language, newest first, with the Glow feed's own filters
                                              (routes_ranking._base + keyset_page, as language_pulse: blocks, hidden/removed, private and leaving accounts)
Languages are language_pulse.LANGS. Both switches must be on (audioPosts is the post type). OFF: 403, posts unchanged.
Storage is KV (no migration): ns "nammaVoice", key <post id>, {lang, durationSec}: erased with the post (erase_extra BY_POST), given in the author's download (export_kv BY_THEIR_POST)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .ratelimit import write_limit
from .language_pulse import LANGS

router = APIRouter(tags=["glow"])
NS, LIMIT_MAX = "nammaVoice", 50


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "nammaVoice") or not feature(db, u, "audioPosts"): raise HTTPException(403, "Namma Voice is turned off")


def max_sec(db: Session, u: M.User) -> int:
    from .user_app import setting
    return max(5, min(300, int(setting(db, "limits.nammaVoiceMaxSec", u) or 60)))


def _lang(lang: str) -> str:
    if lang not in LANGS: raise HTTPException(400, "Pick a language from the list")
    return lang


class TagIn(BaseModel): postId: str = Field(min_length=3, max_length=40); lang: str = Field(max_length=8)

@router.post("/namma-voice/tag")
def tag(b: TagIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); lang = _lang(b.lang)
    p = db.get(M.Post, b.postId)
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if p.kind != "audio" or not p.media_url: raise HTTPException(400, "Namma Voice is for audio Drops")
    if (p.audience or "public") != "public": raise HTTPException(400, "Only a public Drop goes on the Namma Voice shelf")
    from .routes_sounds import _audio_file
    mx = max_sec(db, u); mf = _audio_file(db, u, p.media_url, mx)       # own upload, audio, not blocked, not longer than the limit (when known)
    if not (mf.mime or "").startswith("audio/"): raise HTTPException(400, "That file isn't audio")
    sec = mf.duration_sec or 0
    from .kvutil import kv_put
    kv_put(db, NS, p.id, {"lang": lang, **({"durationSec": round(sec, 1)} if sec else {})}); db.commit()
    return {"postId": p.id, "lang": lang, "maxSec": mx}


@router.delete("/namma-voice/tag/{pid}")
def untag(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if (r := db.get(M.KV, (NS, p.id))): db.delete(r); db.commit()
    return {"ok": True}


@router.get("/namma-voice")
def shelf(lang: str = Query(..., max_length=8), before: str | None = Query(None, max_length=400), limit: int = Query(20, ge=1, le=LIMIT_MAX),
          u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _lang(lang)
    from . import ranking as RK
    from .routes_ranking import _base, keyset_page, dec
    from .serial import posts_json
    q = _base(db, u).join(M.KV, and_(M.KV.ns == NS, M.KV.key == M.Post.id)).where(M.KV.value["lang"].as_string() == lang, M.Post.kind == "audio", M.Post.audience == "public")
    page, nxt = keyset_page(db, u, q, dec(before) if before else {}, limit, RK.user_context(db, u, RK.get_config(db)))
    return {"lang": lang, "items": posts_json(db, page, u), "next": nxt, "langs": list(LANGS), "maxSec": max_sec(db, u)}
