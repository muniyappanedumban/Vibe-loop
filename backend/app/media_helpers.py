"""R71 area 12 (#19 best thumbnail, #21 noise clean-up + loudness): plain FFmpeg, no model, behind features.mediaHelpers (OFF).
  POST /media/{id}/thumbnails      the owner's own video: up to 6 cover candidates {at, url, score}; 404 while OFF
Picking one goes through the EXISTING Post.edit.coverAt (seconds); an A/B test through the existing POST /loops/{id}/thumbnails.
Post.edit.denoise (afftdn) and Post.edit.loudness="auto" (cutroom.LOUDNORM) are applied by render.build_cmd only while the switch is ON
for the author. A repeat request returns the stored candidates (no second FFmpeg run)."""
import os, re, secrets, subprocess
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .ratelimit import write_limit
from .security import audit

router = APIRouter()
NS, BUSY, N, TIMEOUT, BUDGET = "thumbs", "thumbs_busy", 6, 8, 30   # one frame ≤ 8 s, the whole request ≤ 30 s, one at a time per person
YAVG = re.compile(r"lavfi\.signalstats\.YAVG=([\d.]+)"); BLUR = re.compile(r"lavfi\.blur=([\d.]+)")


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and feature(db, u, "mediaHelpers")


def times(dur: float, n: int = N) -> list[float]:
    """Evenly from 10 % to 90 % of the clip (never the black first frame or the end card)."""
    if dur <= 0: return [0.3]
    return [round(dur * (0.1 + 0.8 * i / max(1, n - 1)), 2) for i in range(n)]


def frame_cmd(ff: str, src: str, at: float, out: str) -> list[str]:
    return [ff, "-hide_banner", "-v", "info", "-ss", f"{at:.2f}", "-i", src, "-frames:v", "1",
            "-vf", "scale=720:-2,signalstats,blurdetect,metadata=print:file=-", "-q:v", "4", "-y", out]


def score(text: str) -> float:
    """0–1: brightness near the middle (not dark, not blown out) and sharpness (low blur). Plain numbers, no model."""
    y = YAVG.search(text); b = BLUR.search(text)
    bright = 1 - abs((float(y.group(1)) if y else 128) - 128) / 128
    sharp = 1 / (1 + (float(b.group(1)) if b else 5) / 5)
    return round(max(0.0, min(1.0, 0.5 * bright + 0.5 * sharp)), 3)


@router.post("/media/{mid}/thumbnails")
def thumbnails(mid: str, u: M.User = Depends(write_limit("insights")), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not found")
    from .ai_stop import refuse; refuse(db)   # R114 ai_stop port: the emergency stop refuses a new video/AI job before anything is written
    mf = db.get(M.MediaFile, mid.split(".")[0][:40])
    if not mf or mf.owner_id != u.id or mf.kind != "video": raise HTTPException(404, "Video not found")
    key = f"{u.id}:{mf.id}"
    if (r := db.get(M.KV, (NS, key))) and r.value: return _shown(db, r.value, u)
    from . import render as R
    import time
    from sqlalchemy.exc import IntegrityError
    now = M.now_ms()
    b = db.get(M.KV, (BUSY, u.id), with_for_update=True)             # one running request per person: the row is the lock
    if b and now - int((b.value or {}).get("at", 0)) < (BUDGET + 10) * 1000: raise HTTPException(429, "Still working on your last request")
    try:
        if b: b.value = {"at": now}
        else: db.add(M.KV(ns=BUSY, key=u.id, value={"at": now}))
        db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(429, "Still working on your last request")
    try: return _run(db, u, mf, key, R, time.monotonic() + BUDGET)
    finally:
        db.query(M.KV).filter(M.KV.ns == BUSY, M.KV.key == u.id).delete(synchronize_session=False); db.commit()


def _shown(db: Session, res: dict, u: M.User) -> dict:
    """With the author's links: one that was the cover of a video for some people, or was the cover before, no longer opens by its plain address."""
    from .media_scope import views
    return {**res, "view": views(db, [c.get("url") for c in res.get("candidates", [])], u.id)}


def _run(db: Session, u: M.User, mf: M.MediaFile, key: str, R, deadline: float) -> dict:
    import time
    if not R.FFMPEG: raise HTTPException(503, "Thumbnails aren't available right now")
    src = R.path_of(f"/media/{mf.id}.{(mf.mime or 'video/mp4').split('/')[-1]}") or next(
        (R.path_of(f"/media/{mf.id}.{x}") for x in ("mp4", "mov", "webm") if R.path_of(f"/media/{mf.id}.{x}")), None)
    if not src: raise HTTPException(404, "Video not found")
    out = []
    try:
        for at in times(float(mf.duration_sec or 0)):
            left = deadline - time.monotonic()
            if left < 1: break                                       # the whole request stays inside BUDGET
            tmp = os.path.join(R.media_dir(), f"thumb-{secrets.token_hex(6)}.jpg")
            try:
                p = subprocess.run(frame_cmd(R.FFMPEG, src, at, tmp), capture_output=True, text=True, timeout=min(TIMEOUT, left))
                if p.returncode != 0 or not os.path.exists(tmp): continue
                _, url = R._new_media(db, u.id, tmp, "image", "image/jpeg", "jpg", mf)
                out.append({"at": at, "url": url, "score": score(p.stdout + p.stderr)})
            except subprocess.TimeoutExpired: pass
            finally:
                if os.path.exists(tmp): os.remove(tmp)
    finally: R.release(src)
    now = db.get(M.MediaFile, mf.id, populate_existing=True)
    if now is None or now.scan_status == "blocked" or not now.size:      # blocked or erased while FFmpeg worked: no public picture of it stays
        db.expunge_all()
        for c in out:
            try: os.remove(os.path.join(R.media_dir(), c["url"].split("/")[-1]))
            except FileNotFoundError: pass
        raise HTTPException(404, "Video not found")
    res = {"candidates": sorted(out, key=lambda c: -c["score"])}
    db.merge(M.KV(ns=NS, key=key, value=res)); audit(db, u.handle, "media.thumbnails", f"{mf.id} {len(out)}"); db.commit()
    return _shown(db, res, u)


def audio_filters(edit: dict) -> list[str]:
    """For render.build_cmd: only what the worker already let through (it drops both keys while the switch is OFF)."""
    from .cutroom import LOUDNORM
    f = []
    if edit.get("denoise") is True: f.append("afftdn=nf=-25")
    from .voice_effects import filters
    from .clear_sound import audio_filters as clear; f += clear(edit)      # noise clean-up and equaliser (clear_sound.py)
    f += filters(edit)      # after the clean-up, before the loudness is measured
    if edit.get("loudness") == "auto": f.append(LOUDNORM)
    return f


def set_cover(db: Session, u: M.User, p: M.Post, url: str):
    """PATCH /posts/{pid} {coverUrl}: after publish, the cover becomes one of the candidates made for THIS post's video by its author.
    No re-render: the poster is swapped. 404 while OFF, 400 for any other picture."""
    if not on(db, u): raise HTTPException(404, "Not found")
    if p.media_kind != "video" or not p.media_url: raise HTTPException(400, "Only a video Drop has a cover")
    mid = p.media_url.split("/")[-1].split(".")[0]
    r = db.get(M.KV, (NS, f"{u.id}:{mid}"))
    if not r or url not in {c.get("url") for c in (r.value or {}).get("candidates", [])}: raise HTTPException(400, "Pick one of the suggested covers")
    media = list(p.media or [{"url": p.media_url, "kind": "video"}])
    media[0] = {**media[0], "poster": url}; p.media = media
    p.edit = {**(p.edit or {}), "poster": url}
    audit(db, u.handle, "post.cover", f"{p.id} {url}")
