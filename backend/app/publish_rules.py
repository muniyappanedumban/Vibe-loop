"""R187 section 18: per-destination media rules, enforced on the server behind features.publishRules (OFF = no check).
Mirrors mobile/src/lib/publishRules.ts. A Drop takes a photo carousel or one video; a Blink takes one photo or one video;
a thought takes text only. The client check is for the composer; this is the one the server applies."""
from __future__ import annotations
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M


def problem(dest: str, photos: int, videos: int, max_photos: int = 10) -> str | None:
    total = max(0, photos) + max(0, videos)
    if dest == "flick":
        return None if videos == 1 and photos == 0 else "A video post takes one video and no photos."
    if dest == "thought":
        return "A thought is text only. Remove the photo or video, or share it as a post." if total else None
    if dest == "story":
        return "A story takes one photo or one video." if total > 1 else None
    if videos > 1: return "A post takes one video. Remove the extra video."
    if videos == 1 and photos > 0: return "A post is photos or one video, not both."
    if photos > max_photos: return f"A post takes up to {max_photos} photos."
    return None


def _kinds(db: Session, ids: list[str]) -> tuple[int, int]:
    photos = videos = 0
    for mid in ids:
        mf = db.get(M.MediaFile, mid)
        if mf is None: continue
        if mf.kind == "video": videos += 1
        elif mf.kind == "image": photos += 1
    return photos, videos


def _id(url: str | None) -> str | None:
    return url.split("/")[-1].split(".")[0] if url and url.startswith("/media/") else None


def check_drop(db: Session, kind: str, media_url: str | None, media: list | None, max_photos: int = 10) -> None:
    """Raise 422 when a Drop breaks the rules. Only called when the switch is ON."""
    if kind in ("motion", "flick"):   # a Flick: one video, no photos
        ids = [_id(getattr(m, "url", None)) for m in (media or [])]
        if media_url and _id(media_url) not in ids: ids.append(_id(media_url))
        known = [i for i in ids if i and db.get(M.MediaFile, i) is not None]
        # an address with no stored upload row (older or imported media) is not counted against the Flick: it passes, as before the rule
        kp, kv = _kinds(db, known)
        why = None if len(known) < len([i for i in ids if i]) and not kp and kv <= 1 else problem("flick", kp, kv)
    elif kind == "thought":
        ids = [x for x in [_id(media_url)] if x] + [_id(getattr(m, "url", None)) for m in (media or [])]
        why = problem("thought", *_kinds(db, [i for i in ids if i]), max_photos=max_photos)
    else:
        ids = [_id(getattr(m, "url", None)) for m in (media or [])]
        if media_url and _id(media_url) not in ids: ids.append(_id(media_url))
        photos, videos = _kinds(db, [i for i in ids if i])
        why = problem("post", photos, videos, max_photos=max_photos)
    if why: raise HTTPException(422, why)


def check_blink(db: Session, media_url: str | None) -> None:
    """A Blink carries one picture or one video. The Blink endpoint takes one media address, so two photos can't arrive here at all;
    the rule is still applied to what does arrive, and to the pure table (tests)."""
    photos, videos = _kinds(db, [i for i in [_id(media_url)] if i])
    why = problem("story", photos, videos)
    if why: raise HTTPException(422, why)


def on(db: Session) -> bool:
    from .config_resolver import resolve
    return resolve(db, None)["features"].get("publishRules") is True
