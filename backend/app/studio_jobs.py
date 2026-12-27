"""R132 Studio job queue (prototype screens 66-70, 72-74): exports in a chosen format and quality (up to 4K, rendered on the server when the
phone can't), converters (video → audio, text → audio), video and audio cutters for media up to 2 hours, and imports. features.studioJobs is OFF.

One queue, KV ns "studiojob" (key = job id): {id, owner, type, src, params, status, at, startedAt, doneAt, out, error, tries, forAds, ai}.
Status: queued → running → done | failed (a failed job is retried up to MAX_TRIES, and the person is told when it finally fails).
The work is done by an ENGINE. FFmpeg, Whisper and TTS binaries are downloads that need the owner's yes, so the only engine shipped is
"stub": it accepts nothing and leaves jobs queued with reason "engine_waiting". Tests install a fake engine. An engine is
`fn(job: dict) -> {"out": "/media/..", "size": n}` or raises.
Only the owner's own media can be a source (MediaFile.owner_id); an import is a new upload that the person says they own or have rights to.
Admin (screen 72): BASE["studioTools"][tool] = {"on", "glow", "hush", "maxQuality", "perDay"}. Screen 73: GET /admin/studio/health.
Ads (screen 74): a finished export marked forAds shows in the advertiser's creative library (GET /business/studio-creatives, adworks.studioCreatives OFF)."""
import re, secrets, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, literal_column, select
from sqlalchemy.orm import Session
from . import models as M
from .kvutil import kv_ms
from .db import get_db
from .perms import perm
from .media_links import link
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["studio"])
NS = "studiojob"
MAX_SEC, MAX_TRIES = 2 * 3600, 3
QUALITIES = ("480p", "720p", "1080p", "2k", "4k")
VIDEO_FORMATS, AUDIO_FORMATS, PHOTO_FORMATS, BITRATES = ("mp4", "webm", "mov"), ("mp3", "aac", "wav", "ogg"), ("jpg", "png"), (128, 192, 320)   # what a job may ask; studio_ffmpeg.can_make narrows it to what the engine makes
TOOLS = ("export", "convert_audio", "tts", "cut_video", "cut_audio", "import", "photos", "colour", "shrink", "gif", "photo_change", "photos_pdf", "project")      # the five before the last have their own switches (studio_more.SWITCH)
FROM_VIDEO = ("export", "cut_video", "import", "photos", "colour", "shrink", "gif"); FROM_PHOTO = ("photo_change", "photos_pdf"); MARKED = ("export", "cut_video", "colour", "shrink", "gif")
EVERY, SPLIT_MOST, GIF_MOST, PHOTOS_MOST = (15, 30, 60, 90), 20, 15, 20
WORKSHOP = "people3d"      # staff's 3D work lies in the same queue; people3d.py does it, and nobody's own list shows it
DEFAULT = {t: {"on": True, "glow": True, "hush": False, "maxQuality": "4k", "perDay": 20} for t in TOOLS}
DEFAULT["project"] |= {"hush": True, "maxQuality": "1080p", "maxMin": 10, "atOnce": 1}      # studio_project.py: how long a video may be, and how many one person has in the making
MORE = {"maxMin": (1, 60), "atOnce": (1, 5)}


def _where(field: Literal["owner", "status"], is_: str) -> tuple:
    """Written as constants, not bound parameters: only then does Postgres always use the partial indexes ix_kv_studiojob_* (d6f8b0c2e4a5)."""
    return M.KV.ns == literal_column(f"'{NS}'"), literal_column(f"(kv.value ->> '{field}')", String) == is_


def _stub(job: dict) -> dict:
    raise EngineWaiting()


class EngineWaiting(Exception): pass


class Cancelled(Exception): pass


class CantMake(Exception):
    """Trying again can't help (nothing silent to cut): the person is told why at once."""


ENGINE = {"fn": _stub, "name": "stub"}


def _work(job: dict) -> dict:
    """Magic Edit's video jobs (magic_*) wait in the same queue but have their own worker; everything else goes to the engine."""
    if str(job.get("type")).startswith("magic_"):
        from .magic_video import run
        return run(job)
    if job.get("type") == "project":
        if ENGINE["name"] == "stub": raise EngineWaiting()
        from .studio_render import run
        return run(job)
    if job.get("type") == "project_look":
        if ENGINE["name"] == "stub": raise EngineWaiting()
        from .studio_smart import look_at
        return look_at(job)
    if job.get("type") == "tts":      # our own free voices (studio_voice.py); it needs no video engine
        from .studio_voice import speak
        return speak(job)
    return ENGINE["fn"](job)


def validate(override: dict) -> str | None:
    s = override.get("studioTools")
    if s is None: return None
    if not isinstance(s, dict) or set(s) - set(TOOLS): return f"studioTools has {', '.join(TOOLS)}"
    for t, v in s.items():
        if not isinstance(v, dict) or set(v) - {"on", "glow", "hush", "maxQuality", "perDay", *((*MORE, "parts") if t == "project" else ())}: return f"studioTools.{t}: on, glow, hush, maxQuality, perDay"
        for k in ("on", "glow", "hush"):
            if k in v and not isinstance(v[k], bool): return f"studioTools.{t}.{k} must be true/false"
        if "maxQuality" in v and v["maxQuality"] not in QUALITIES: return f"studioTools.{t}.maxQuality: one of {', '.join(QUALITIES)}"
        if "perDay" in v and (not isinstance(v["perDay"], int) or isinstance(v["perDay"], bool) or not 0 <= v["perDay"] <= 1000): return f"studioTools.{t}.perDay: 0-1000"
        if "parts" in v:
            from .studio_project import PARTS
            if not isinstance(v["parts"], dict) or any(k not in PARTS or not isinstance(x, bool) for k, x in v["parts"].items()): return "studioTools.project.parts: on or off for " + ", ".join(PARTS)
        for k, (lo, hi) in MORE.items():
            if k in v and (not isinstance(v[k], int) or isinstance(v[k], bool) or not lo <= v[k] <= hi): return f"studioTools.{t}.{k}: {lo}-{hi}"
    return None


def _tool(db: Session, u: M.User, tool: str, side: str) -> dict:
    from .config_resolver import resolve
    from .realtime import feature
    if not feature(db, u, "studioJobs"): raise HTTPException(404, "Not available")
    from .studio_more import SWITCH
    if (sw := SWITCH.get(tool)) and feature(db, u, sw) is not True: raise HTTPException(404, "Not available")
    c = {**DEFAULT[tool], **(((resolve(db, u, client={"mode": side}).get("studioTools") or {}).get(tool)) or {})}
    if not c["on"] or not c.get(side): raise HTTPException(403, "This tool is switched off")
    return c


class Turn(BaseModel): voice: str = Field(max_length=24); text: str = Field(min_length=1, max_length=600)


class JobIn(BaseModel):
    type: Literal["export", "convert_audio", "tts", "cut_video", "cut_audio", "import", "photos", "colour", "shrink", "gif", "photo_change", "photos_pdf"]
    src: str | None = Field(default=None, pattern=r"^/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}$")
    side: Literal["glow", "hush"] = "glow"
    quality: str | None = None; format: str | None = None; bitrate: int | None = None; fps: int | None = Field(default=None, ge=12, le=60)
    start: float | None = Field(default=None, ge=0, le=MAX_SEC); end: float | None = Field(default=None, ge=0, le=MAX_SEC)
    cut: Literal["keep", "remove", "silence", "split"] = "keep"      # keep or remove start to end; cut out the silent parts; or split all of it into `parts`
    parts: int | None = Field(default=None, ge=1, le=10)            # split: how many files; photos: how many pictures from start to end
    every: Literal[15, 30, 60, 90] | None = None      # split: parts of so many seconds, for Moods (moodSplit)
    temp: int = Field(default=0, ge=-100, le=100); tint: int = Field(default=0, ge=-100, le=100); strength: int = Field(default=100, ge=0, le=100); look: str | None = Field(default=None, max_length=60)      # colour
    size: Literal["big", "medium", "small"] | None = None      # photo_change
    srcs: list[str] | None = Field(default=None, max_length=20)      # photos_pdf: the photos, in order
    text: str | None = Field(default=None, max_length=5000); lang: str | None = Field(default=None, max_length=24)      # tts: the id of a voice (studio_voice.voices)
    turns: list[Turn] | None = Field(default=None, min_length=1, max_length=16)      # tts: several people one after the other, each with a voice
    ownsRights: bool = False; forAds: bool = False; aiMade: bool = False
    watermark: Literal["brand", "custom", "none"] | None = None; title: str | None = Field(default=None, max_length=120)


def _photos(db: Session, u: M.User, b: JobIn) -> None:
    """Photo jobs: every photo is the person's own, clean and no view-once."""
    urls = (b.srcs or []) if b.type == "photos_pdf" else [b.src or ""]
    if not urls or not all(re.fullmatch(r"/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}", x) for x in urls): raise HTTPException(400, "Choose a photo of yours")
    for x in urls:
        mf = db.get(M.MediaFile, x[7:].split(".")[0])
        if not mf or mf.owner_id != u.id or mf.kind != "image" or mf.view_once: raise HTTPException(404, "Only your own photos can be used")
        if mf.scan_status != "clean": raise HTTPException(409, "This file is still being checked")
    if b.type == "photo_change" and (b.format not in ("jpg", "png", "webp") or not b.size): raise HTTPException(400, "Choose a type and a size")


def _check(db: Session, u: M.User, b: JobIn, c: dict) -> M.MediaFile | None:
    mf = None
    if b.type in FROM_PHOTO: return _photos(db, u, b)
    if b.type != "tts":
        if not b.src: raise HTTPException(400, "Choose a video or audio of yours")
        mf = db.get(M.MediaFile, b.src[7:].split(".")[0])
        if not mf or mf.owner_id != u.id: raise HTTPException(404, "Only your own videos and audio can be used")      # never somebody else's
        if mf.scan_status != "clean": raise HTTPException(409, "This file is still being checked")
        if mf.kind not in (("video",) if b.type in FROM_VIDEO else ("video", "audio")): raise HTTPException(400, "Choose a video" if b.type in FROM_VIDEO else "Choose a video or a sound")
        if (mf.duration_sec or 0) > MAX_SEC: raise HTTPException(400, "Videos and audio up to 2 hours")
    if b.type == "import" and not b.ownsRights: raise HTTPException(400, "You must own the video or have the right to use it")
    if b.type in ("export", "colour", "shrink") or (b.type in ("cut_video", "import") and b.quality):      # a cut is a new video too: its quality follows the same rules
        if b.quality not in QUALITIES or QUALITIES.index(b.quality) > QUALITIES.index(c["maxQuality"]): raise HTTPException(400, f"Quality up to {c['maxQuality']}")
        if b.format not in VIDEO_FORMATS and (b.format or b.type in ("export", "colour", "shrink")): raise HTTPException(400, f"Format: {', '.join(VIDEO_FORMATS)}")
        from .entitlements import export_allowed
        if (why := export_allowed(db, u, b.quality)): raise HTTPException(402, why)      # R135 §5: paid HD, told before anything is made
    from .studio_ffmpeg import can_make      # R142: a format the installed FFmpeg can't make is refused now, never failed later
    if b.type in ("export", "cut_video", "colour", "shrink") and not can_make(b.format or "mp4", "video"): raise HTTPException(400, "This format can't be made yet")
    if b.type in ("convert_audio", "cut_audio") and b.format and not can_make(b.format, "audio"): raise HTTPException(400, "This audio format can't be made yet")
    if b.type == "gif" and (b.start is None or b.end is None or not 0.5 <= b.end - b.start <= GIF_MOST or (mf.duration_sec and b.end > mf.duration_sec + 0.5)): raise HTTPException(400, f"Choose up to {GIF_MOST} seconds")
    if b.type == "colour":
        from .studio_more import NS as LOOKS
        if b.look and not db.get(M.KV, (LOOKS, f"{u.id}:{b.look}")): raise HTTPException(404, "That look is gone")
        if not (b.temp or b.tint or (b.look and b.strength)): raise HTTPException(400, "Change the colour first")
    if b.every:
        from .realtime import feature
        if feature(db, u, "moodSplit") is not True: raise HTTPException(404, "Not available")
        if b.type != "cut_video" or b.cut != "split": raise HTTPException(400, "Only a video can be split like this")
        if not mf.duration_sec: raise HTTPException(400, "The length of this file isn't known, so it can't be split")
        if not b.every + 1 <= mf.duration_sec <= b.every * SPLIT_MOST: raise HTTPException(400, f"Choose a video longer than {b.every} seconds and at most {b.every * SPLIT_MOST // 60} minutes")
    if b.type == "photos":
        if b.format not in PHOTO_FORMATS or not can_make(b.format, "photo"): raise HTTPException(400, "Picture format: " + ", ".join(PHOTO_FORMATS))
        if b.start is None or (mf.duration_sec and b.start >= mf.duration_sec): raise HTTPException(400, "Choose a moment inside the video")
        if (b.parts or 1) > 1 and (b.end is None or b.end <= b.start or (mf.duration_sec and b.end > mf.duration_sec + 0.5)): raise HTTPException(400, "Choose a start before the end")
    if b.type in ("convert_audio", "cut_audio", "tts"):
        if b.format and b.format not in AUDIO_FORMATS: raise HTTPException(400, f"Audio format: {', '.join(AUDIO_FORMATS)}")
        if b.bitrate and b.bitrate not in BITRATES: raise HTTPException(400, "Audio quality: 128, 192 or 320 kbps")
    if b.type in ("cut_video", "cut_audio") and b.cut == "split" and not b.every:
        if not mf.duration_sec: raise HTTPException(400, "The length of this file isn't known, so it can't be split")
        if (b.parts or 0) < 2 or (mf.duration_sec or 0) < b.parts: raise HTTPException(400, "Choose 2 to 10 parts of at least a second each")
    elif b.type in ("cut_video", "cut_audio") and b.cut not in ("silence", "split"):
        if b.start is None or b.end is None or b.end <= b.start: raise HTTPException(400, "Choose a start before the end")
        if mf and mf.duration_sec and b.end > mf.duration_sec + 0.5: raise HTTPException(400, "The end is after the video ends")
        if b.cut == "remove" and mf and mf.duration_sec and mf.duration_sec - (min(b.end, mf.duration_sec) - b.start) < 1: raise HTTPException(400, "Leave at least a second")
    if b.type == "tts":
        from .ai_stop import refuse, refuse_own, spend
        from .avatar_use import value
        from .studio_voice import LONG, NO_VOICE, path_of, too_long, voices
        refuse_own(u); refuse(db)
        said = [t.text for t in b.turns] if b.turns else [b.text or ""]; most = int(value(db, u, "voiceLetters") or 1500)
        if not all(x.strip() for x in said): raise HTTPException(400, "Write the text to read out")
        if not voices() or not all(path_of(x or "") for x in ([t.voice for t in b.turns] if b.turns else [b.lang])): raise HTTPException(400, NO_VOICE)
        if sum(map(len, said)) > most: raise HTTPException(400, f"Up to {most} letters in one go")
        if too_long(said): raise HTTPException(400, LONG)
        if (b.format or "wav") != "wav" and not can_make(b.format, "audio"): raise HTTPException(400, "This audio format can't be made yet")
        spend(db, u, "studio_voice")
    return mf


def _runs(b: JobIn, mf: M.MediaFile | None) -> list[dict]:
    """One request, one new file for each: the parts of a split, or the moments that become pictures (the middle of each stretch, never the very end)."""
    n = b.parts or 1
    if b.every:      # full parts in order; a last bit shorter than a second goes with the part before it
        end = mf.duration_sec; at = [x for x in range(0, int(end) + 1, b.every) if end - x >= 1]
        return [{"cut": "keep", "start": x, "end": round(min(x + b.every, end) if i + 1 < len(at) else end, 3), "part": i + 1, "parts": len(at)} for i, x in enumerate(at)]
    if b.type in ("cut_video", "cut_audio") and b.cut == "split":
        step = mf.duration_sec / n
        return [{"cut": "keep", "start": round(i * step, 3), "end": round((i + 1) * step, 3), "part": i + 1, "parts": n} for i in range(n)]
    if b.type == "photos" and n > 1: return [{"start": round(b.start + (b.end - b.start) * (i + 0.5) / n, 3), "part": i + 1, "parts": n} for i in range(n)]
    return [{}]


@router.post("/studio/jobs")
def create(b: JobIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    c = _tool(db, u, b.type, b.side); runs = _runs(b, _check(db, u, b, c))
    mark = None
    if b.type in MARKED:
        from .entitlements import watermark_for
        try: mark = watermark_for(db, u, b.watermark)                       # R135 §4: what the file will carry, decided and shown now
        except PermissionError as e: raise HTTPException(402, str(e))
        if mark["mark"] == "custom": raise HTTPException(400, "Your own watermark can't be made yet")      # nobody can save one: never promise it and draw ours
    day = M.now_ms() - 86_400_000
    mine = [r.value for r in db.scalars(select(M.KV).where(*_where("owner", u.id), kv_ms("at") > day).limit(1001))]
    if sum(1 for j in mine if j.get("type") == b.type) + len(runs) > c["perDay"]: raise HTTPException(429, f"Up to {c['perDay']} a day for this tool")
    sid = "ss_" + secrets.token_hex(6) if len(runs) > 1 else None; jobs = [_add(db, u, b, {**r, **({"set": sid} if sid else {})}, mark) for r in runs]
    from .access_uses import for_film
    if b.type in MARKED and (g := for_film(db, u, b.quality, mark.get("why") == "your plan includes no watermark")): db.flush(); r = db.get(M.KV, (NS, jobs[0]["id"])); r.value = {**r.value, "uses": g}
    db.commit()
    return _out(jobs[0])


def _add(db: Session, u: M.User, b: JobIn, run: dict, mark: dict | None) -> dict:
    from .avatar_use import marks, mid_of
    jid = "sj_" + secrets.token_hex(8)
    job = {"id": jid, "owner": u.id, "type": b.type, "src": b.src, "side": b.side, "status": "queued", "at": M.now_ms(), "tries": 0,
           "params": {**b.model_dump(exclude={"type", "src", "side", "ownsRights", "forAds", "aiMade", "parts", "every"}, exclude_none=True), **run},
           "forAds": b.forAds, "ai": b.aiMade or b.type == "tts" or bool(marks(db, [mid_of(x) for x in (b.src, *(b.srcs or [])) if x])), "watermark": mark}      # text → audio is AI-made: its label is locked on
    db.add(M.KV(ns=NS, key=jid, value=job)); audit(db, u.handle, "studio.job", f"{jid} {b.type}")
    return job


@router.get("/studio/tools")
def tools(side: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What this person can make now, for the app's Studio tools: only tools that are on, and only formats the engine really makes. No engine yet: ready is false."""
    from .entitlements import export_allowed, watermark_for
    from .realtime import feature
    from .studio_ffmpeg import can_make
    if not feature(db, u, "studioJobs"): raise HTTPException(404, "Not available")
    out = {}
    for t in ("export", "convert_audio", "cut_video", "cut_audio", "photos", "colour", "shrink", "gif", *FROM_PHOTO, "tts"):
        try: c = _tool(db, u, t, side)
        except HTTPException: continue
        if t == "tts":      # only where one of our voices is installed
            from .avatar_use import value
            from .studio_voice import voices
            if v := voices(): out[t] = {"formats": ["wav", *(x for x in ("mp3", "aac") if can_make(x, "audio"))], "voices": v, "maxLetters": int(value(db, u, "voiceLetters") or 1500)}
            continue
        if t in FROM_PHOTO: out[t] = {"formats": ["jpg", "png", "webp"] if t == "photo_change" else ["pdf"]}; continue
        if t == "gif": out[t] = {"formats": ["gif"], "maxSec": GIF_MOST}; continue
        kind = "photo" if t == "photos" else "video" if t in ("export", "cut_video", "colour", "shrink") else "audio"
        f = [x for x in {"photo": PHOTO_FORMATS, "video": VIDEO_FORMATS, "audio": AUDIO_FORMATS}[kind] if can_make(x, kind)]
        if f: out[t] = {"formats": f, **({"qualities": [{"id": q, "why": export_allowed(db, u, q)} for q in QUALITIES[:QUALITIES.index(c["maxQuality"]) + 1]]} if t in ("export", "colour", "shrink") else {}), **({"every": EVERY} if t == "cut_video" and feature(db, u, "moodSplit") is True else {})}
    try: watermark_for(db, u, "none"); free = True
    except PermissionError: free = False
    return {"ready": ENGINE["name"] != "stub", "tools": out, "bitrates": BITRATES, "maxSec": MAX_SEC, "watermark": watermark_for(db, u, None)["mark"], "withoutWatermark": free}


def _out(j: dict) -> dict:
    p = j.get("params") or {}
    return {**{k: j.get(k) for k in ("id", "type", "status", "at", "doneAt", "out", "size", "error", "reason", "watermark")}, **{k: j[k] for k in ("progress", "checks", "madeAt", "note", "cover") if j.get(k) is not None}, **({"project": p.get("project"), "version": p.get("version"), "test": bool(p.get("test"))} if j.get("type") == "project" else {}), "part": p.get("part"), "parts": p.get("parts"), "set": p.get("set"), **({"more": j["more"]} if j.get("more") else {})}


@router.get("/studio/jobs")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = [r.value for r in db.scalars(select(M.KV).where(*_where("owner", u.id), literal_column("(kv.value ->> 'type')", String).not_in(("project_look", WORKSHOP))).order_by(kv_ms("at").desc()).limit(100))]      # looking through a file makes nothing to show
    return {"items": [_out(j) for j in sorted(rows, key=lambda j: -int(j.get("at") or 0))]}


@router.get("/studio/jobs/{jid}")
def one(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, jid[:40]))
    if not r or r.value.get("owner") != u.id: raise HTTPException(404, "Not found")
    v = r.value
    view = link(db, v["out"], u.id) if v.get("out") else None
    from .look_checks import file, film
    return {**_out(v), **{k: v[k] for k in ("sec", "lines") if v.get(k) is not None}, **({"checks": film(v["checks"]) + file(db, v)} if v.get("checks") and v.get("status") == "done" else {}), "view": view if view != v.get("out") else None}      # opens the private file for a few minutes, never stored; None while the file is still being checked


def _lane(lane: str | None) -> tuple:
    t = literal_column("(kv.value ->> 'type')", String); return (t == "tts",) if lane == "voice" else (t != "tts",) if lane else ()


def _nobodys(db: Session, j: dict, res: dict) -> None:
    """Stopped or taken up again just as it was ready: nobody will see these files, so they go."""
    from . import storage
    from .avatar_keys import NS_PICTURE
    names = []
    for url in (res.get("out"), res.get("cover")):
        if not url or url == j.get("src"): continue
        name = url.split("/")[-1]; mf = db.get(M.MediaFile, name.split(".")[0])
        if mf is None or mf.owner_id != j["owner"]: continue
        if (k := db.get(M.KV, (NS_PICTURE, mf.id))): db.delete(k)
        db.delete(mf); names.append(name)
    if names: db.commit(); storage.erase(names, db); db.commit()



def _others(): return literal_column("(kv.value ->> 'type')", String).is_distinct_from(WORKSHOP)


def _requeue_lost(db: Session):
    """A server that stopped mid-way leaves its jobs "running": past the longest a batch may take, each counts as one failed try."""
    from .studio_ffmpeg import TIMEOUT
    # a batch is 4 jobs, and cutting silence runs the engine twice
    old = M.now_ms() - (8 * TIMEOUT + 600) * 1000; lost = []
    for r in db.scalars(select(M.KV).where(*_where("status", "running"), _others()).limit(200).with_for_update(skip_locked=True)):
        if int(r.value.get("startedAt") or 0) > old: continue
        t = int(r.value.get("tries") or 0) + 1; fail = t >= MAX_TRIES
        r.value = {**r.value, "tries": t, "status": "failed" if fail else "queued", "error": "It couldn't be made. Please try again." if fail else None}
        if fail:
            from .access_uses import settle; settle(db, r)
        if fail and str(r.value.get("type")).startswith("magic_"): lost.append(dict(r.value))
        if fail: db.add(M.Notice(user_id=r.value["owner"], kind="system", title="Your Studio job didn't finish", body="Please try again."))
    db.commit()
    for j in lost:
        from .magic_edit import settle_job
        settle_job(db, j)


def run_once(db: Session, limit: int = 4, lane: Literal["films", "voice"] | None = None) -> int:
    """lane: words read aloud have their own worker, so no film ever waits for somebody's text; None takes both. Take up to `limit` queued jobs (one server each: SKIP LOCKED) and hand them to the engine. Never holds a lock while the engine works."""
    from .ai_stop import stopped
    if stopped(db): return 0
    from .studio_desk import waits
    from . import studio_ffmpeg as SF; SF.sync(db)      # the engine path staff set, the same on every server
    _requeue_lost(db)
    if waits(db, lane): return 0      # staff stopped it, or the server is busy or nearly full: what waits stays in its place
    rows = db.scalars(select(M.KV).where(*_where("status", "queued"), *_lane(lane), _others()).order_by(kv_ms("at"), M.KV.key).limit(limit).with_for_update(skip_locked=True)).all()
    todo = []
    for r in rows: r.value = {**r.value, "status": "running", "startedAt": M.now_ms()}; todo.append(dict(r.value))
    db.commit(); n = 0
    for j in todo:
        res: dict = {}; began = time.monotonic()      # the jobs of a batch are made one after the other: startedAt is the same for all
        try: res = _work(j); upd = {"status": "done", "doneAt": M.now_ms(), "out": res.get("out"), "size": res.get("size"), **{k: res[k] for k in ("checks", "madeAt", "note", "cover", "sec", "lines") if k in res}, "progress": None}
        except EngineWaiting: upd = {"status": "queued", "reason": "engine_waiting"}      # nothing to run it with yet: it waits, never fails
        except Cancelled: upd = {"status": "cancelled", "doneAt": M.now_ms()}
        except CantMake as e:
            upd = {"status": "failed", "error": str(e)}
            if j["type"] != "project_look": db.add(M.Notice(user_id=j["owner"], kind="system", title="Your Studio job didn't finish", body=str(e)))
        except Exception as e:
            t = int(j.get("tries") or 0) + 1
            upd = {"status": "queued" if t < MAX_TRIES else "failed", "tries": t, "error": None if t < MAX_TRIES else "It couldn't be made. Please try again."}
            if t >= MAX_TRIES and j["type"] != "project_look": db.add(M.Notice(user_id=j["owner"], kind="system", title="Your Studio job didn't finish", body="Please try again."))
            import logging; logging.getLogger("vibeloop.studio").warning("studio job %s failed (%s)", j["id"], type(e).__name__)
        r = db.get(M.KV, (NS, j["id"]), with_for_update=True, populate_existing=True)
        if r and r.value.get("status") == "running" and r.value.get("startedAt") == j["startedAt"]: r.value = {**r.value, **upd}; n += upd["status"] == "done"      # taken up again meanwhile: the newer run counts
        else: res = {**res, "lost": True}
        if r and upd.get("reason") != "engine_waiting": r.value = {**r.value, "workSec": round(float(r.value.get("workSec") or 0) + time.monotonic() - began, 1)}      # what it really took, however it ended (studio_desk.took)
        if r:
            from .access_uses import settle; settle(db, r)
        if r and j.get("type") == "project" and r.value.get("status") in ("done", "failed", "cancelled"):
            from .studio_project import DOC
            if x := db.get(M.KV, (DOC, j["id"])): db.delete(x)
            if upd["status"] == "done" and r.value["status"] == "done" and not (j.get("params") or {}).get("test"):
                from .look_checks import count
                count(db, "film", r.value.get("checks") or [])
        if r and str(j.get("type")).startswith("magic_") and r.value.get("status") in ("done", "failed"):
            from .magic_edit import settle_job
            settle_job(db, r.value)      # a failed edit is not counted and not charged
        db.commit()
        if res.pop("lost", None): _nobodys(db, j, res)
    return n


@router.get("/admin/studio/health")
def health(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Screen 73: rendering health over the last 24 h, and which engine runs (stub = none installed: downloads wait for the owner)."""
    since = M.now_ms() - 86_400_000; by: dict = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, kv_ms("at") > since).limit(20000)):
        by[r.value.get("status")] = by.get(r.value.get("status"), 0) + 1
    from . import studio_ffmpeg as SF
    ok, why = SF.answers(b := SF.binary())
    return {"engine": ENGINE["name"], "last24h": by, "maxSec": MAX_SEC, "qualities": QUALITIES, "path": b, "answers": ok, "why": None if ok else why}


@router.get("/business/studio-creatives")
def creatives(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Screen 74 / vibeloop3's Creative library: the advertiser's own finished Studio exports marked for ads. ai=true: the label is locked on."""
    from .realtime import feature
    if not feature(db, u, "adworks.studioCreatives"): raise HTTPException(404, "Not found")
    rows = [r.value for r in db.scalars(select(M.KV).where(*_where("owner", u.id)).order_by(kv_ms("at").desc()).limit(500))]
    return {"items": [{"id": j["id"], "title": (j.get("params") or {}).get("title") or "Studio file", "madeWith": "Studio", "mediaId": j["out"][7:].split(".")[0], "kind": "video" if j["type"] in ("export", "cut_video", "import", "project") else "image" if j["type"] == "photos" else "audio", "size": j.get("size"), "status": j["status"], "ai": bool(j.get("ai"))}
                      for j in rows if j.get("forAds") and j.get("status") == "done" and j.get("out")]}


def erase(db: Session, uid: str):
    for r in db.scalars(select(M.KV).where(*_where("owner", uid))): db.delete(r)
    from . import studio_project, studio_smart
    studio_project.erase(db, uid); studio_smart.erase(db, uid)
