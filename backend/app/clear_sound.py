"""Clear sound and picture (owner approved the preview on 13 Dec): noise clean-up, sound modes, equaliser, volume above normal and a clearer picture.

Thirteen switches, all OFF. `clearSound` is the main one: while it is off for a person, every other one is off for them too.
  GET /admin/sound/range → {range, limits}
  PUT /admin/sound/range {range, was, reason}     `was` = what the page showed: 409 when somebody changed it since
The app reads GET /app-config → sound: {calls, modes, boost, edit, picture, rji, compare, notes, watch, headset, strong, place, range} or null. Volume is a percentage of the normal signal
(200 = twice, about 6 dB); headphones have their own, never higher, limit.
Editing: Post.edit.noise (off|less|least), eq (five bands, dB) and picture (0-200 %) are used when the video is rendered, plain FFmpeg on our own
server, and only while `clearEdit` / `clearPicture` are on for the author."""
import base64, logging, os, re, subprocess, tempfile, threading, time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .ratelimit import write_limit
from .security import audit

router = APIRouter(tags=["sound"])
NS, KEY, CACHE_KEY = "clearsound", "range", "clearsound:range"
MAIN = "clearSound"
# the app's word: the switch
PARTS = {"calls": "clearCalls", "modes": "soundModes", "boost": "soundBoost", "edit": "clearEdit", "picture": "clearPicture", "rji": "rjiSound",
         "compare": "soundCompare", "notes": "clearNotes", "watch": "soundWatch", "headset": "headsetDetect", "strong": "strongClean", "place": "noiseControl"}
for _k in (MAIN, *PARTS.values()):
    BASE["features"].setdefault(_k, False); META[_k] = ("both", "vibeloop7", "normal", [] if _k == MAIN else [MAIN])

# page 99, M15: a stronger clean-up of voice notes with the pack "quiet" (engine_packs.py). Without the file, when it takes too long or goes wrong in any way: the usual one
BASE["features"].setdefault("noteFiner", False); META["noteFiner"] = ("both", "LoopVib15", "normal", ["clearNotes"])
FINER_SEC, FINER_WAIT = 20, 12      # a longer note goes the usual way; all steps of the finer way together, so that the usual one still fits into the 30 s of a request

BANDS = (60, 170, 1000, 3000, 9000)   # deep bass, bass, middle, voice, treble (Hz)
EQ_MAX = 8


class Range(BaseModel):
    """What a person can choose from. Percentages of the normal signal."""
    volumeMax: int = Field(default=200, ge=100, le=200); headphonesMax: int = Field(default=150, ge=100, le=200)
    volumeStep: int = Field(default=10, ge=5, le=25); volumeStart: int = Field(default=100, ge=50, le=100)
    pictureMax: int = Field(default=200, ge=50, le=200); pictureStep: int = Field(default=25, ge=10, le=50)

    @model_validator(mode="after")
    def _order(self):
        if self.headphonesMax > self.volumeMax: raise ValueError("The headphones limit can't be above the highest volume")
        return self


class RangeIn(BaseModel):
    range: Range; was: Range; reason: str = Field(min_length=5, max_length=300)


def _read(v) -> dict:
    """A saved value that no longer fits the rules falls back to the standard range, never to no limit."""
    try: return Range(**(v or {})).model_dump()
    except ValueError: return Range().model_dump()

def saved(db: Session) -> dict:
    r = db.query(M.KV).filter(M.KV.ns == NS, M.KV.key == KEY).first()
    return _read(r.value if r else None)

def public(db: Session, features: dict) -> dict | None:
    """For one person, from their resolved switches. None = today's app."""
    if features.get(MAIN) is not True: return None
    return {**{p: features.get(k) is True for p, k in PARTS.items()}, "range": cache.get_or_set(CACHE_KEY, 30, lambda: saved(db))}

def on(db: Session, u: M.User | None, part: str) -> bool:
    from .realtime import feature
    return bool(u) and feature(db, u, MAIN) is True and feature(db, u, PARTS[part]) is True


# ---- RAJI: it offers, the person taps (RjiAi.tsx); the phone then checks the person's own "RAJI may change my sound" ----
_ASK = [("modes", re.compile(r"\b(?:travel|train|bus|metro) (?:mode|sound)\b", re.I), {"mode": "travel"}, "Turn on Travel mode", "Turn on Travel mode: strongest noise clean-up and louder speech?"),
        ("modes", re.compile(r"\b(?:headphones?|headset) mode\b", re.I), {"mode": "headphones"}, "Turn on Headset mode", "Turn on Headset mode?"),
        ("modes", re.compile(r"\bnormal (?:mode|sound)\b", re.I), {"mode": "normal"}, "Back to Normal", "Put the sound back to Normal?"),
        ("calls", re.compile(r"\b(?:background noise|noise cancel\w{0,8}|clean my voice|clear my voice|shor kam)\b", re.I), {"clean": "strong"}, "Clean my voice", "Clean your voice more strongly in calls?"),
        ("boost", re.compile(r"\b(?:volume up|louder|awaaz badhao)\b", re.I), {"louder": True}, "Make calls louder", "Make the other person's voice one step louder in calls?"),
        ("boost", re.compile(r"\b(?:volume down|softer|quieter|awaaz kam)\b", re.I), {"louder": False}, "Make calls softer", "Make the other person's voice one step softer in calls?")]

def rji_ask(db: Session, u: M.User, text: str) -> dict | None:
    hit = next((x for x in _ASK if x[1].search(text)), None)
    return {"sound": hit[2], "label": hit[3], "say": hit[4]} if hit and len(text) <= 80 and on(db, u, "rji") and on(db, u, hit[0]) else None


# ---- editing: what the render worker lets through, and the filters made from it ----
def allowed(db: Session, u: M.User | None, edit: dict) -> dict:
    out = {k: edit[k] for k in ("noise", "eq") if k in edit} if on(db, u, "edit") else {}
    if edit.get("picture") and on(db, u, "picture"): out["picture"] = min(_pct(edit["picture"]), saved(db)["pictureMax"])
    return out

def _pct(v) -> int: return max(0, min(200, v)) if isinstance(v, int) and not isinstance(v, bool) else 0

# The order matters: rumble out, steady noise out, then quiet what is left between words. No loudness here: that would lift the noise again.
_RUMBLE = "highpass=f=130,highpass=f=130"
NOISE = {"less": f"{_RUMBLE},afftdn=nr=20:nf=-25",
         "least": f"{_RUMBLE},afftdn=nr=24:nf=-20,afftdn=nr=12:nf=-38:tn=1,agate=threshold=0.03:ratio=2:range=0.12:attack=5:release=220"}

def audio_filters(edit: dict) -> list[str]:
    f = [NOISE[n]] if isinstance(n := edit.get("noise"), str) and n in NOISE else []
    eq = edit.get("eq")
    if isinstance(eq, list) and len(eq) == len(BANDS) and all(isinstance(g, int) and not isinstance(g, bool) for g in eq) and any(eq):
        f += [f"equalizer=f={hz}:t=q:w=0.9:g={max(-EQ_MAX, min(EQ_MAX, g))}" for hz, g in zip(BANDS, eq) if g] + ["alimiter=limit=0.95:level=false"]
    return f

def picture_filter(edit: dict) -> str:
    """Grain out, a little light and contrast, then sharper; '' = as filmed. Goes after the size cap."""
    k = _pct(edit.get("picture")) / 100
    if not k: return ""
    return (f",hqdn3d={4 * k:.2f}:{3 * k:.2f}:{6 * k:.2f}:{4.5 * k:.2f},eq=brightness={0.03 * k:.3f}:contrast={1 + 0.08 * k:.3f}:saturation={1 + 0.05 * k:.3f}"
            f",unsharp=5:5:{0.5 * k:.2f}:5:5:0")


# ---- hearing it first, and voice notes: worked on in a private folder and answered in the same request, nothing is kept ----
SECS, TRY_SEC, NOTE_SEC = 8, 12, 25      # together under the 30 s a request may take
_SLOTS = threading.BoundedSemaphore(2)      # per server process: the render worker keeps the rest of the CPU
Band = Annotated[int, Field(ge=-EQ_MAX, le=EQ_MAX)]

class TryIn(BaseModel):
    url: str = Field(max_length=300); at: float = Field(default=0, ge=0, le=14_400)
    noise: Literal["off", "less", "least"] = "off"; eq: list[Band] | None = Field(default=None, min_length=5, max_length=5); picture: int = Field(default=0, ge=0, le=200)
    denoise: bool = False; loudness: Literal["off", "auto"] = "off"

def _ffmpeg(*args: str, secs: int):
    from . import render as R
    if not R.FFMPEG: raise HTTPException(503, "This isn't available right now")
    try: p = subprocess.run(R.safe_cmd([R.FFMPEG, "-nostdin", "-y", "-v", "error", "-threads", "2", *args]), capture_output=True, timeout=secs)
    except subprocess.TimeoutExpired: raise HTTPException(503, "This took too long. Please try again")
    if p.returncode != 0: raise HTTPException(422, "This file can't be played")

class _Slot:
    def __enter__(self):
        if not _SLOTS.acquire(blocking=False): raise HTTPException(429, "Many people are doing this now. Please try again in a moment")
    def __exit__(self, *a): _SLOTS.release()

def _finer(src: str, d: str, file: str, out: str) -> bool:
    """Writes the note with less noise to `out`. False, whatever went wrong: not done, go the usual way."""
    end = time.monotonic() + FINER_WAIT
    try: return _finer_steps(src, d, file, out, end)
    except Exception as e: logging.getLogger("vibeloop.sound").warning("finer note not made: %s", type(e).__name__); return False

def _finer_steps(src: str, d: str, file: str, out: str, end: float) -> bool:
    import numpy as np
    from . import see_files
    raw = os.path.join(d, "note.raw"); _ffmpeg("-t", str(FINER_SEC + 1), "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", raw, secs=3); x = np.fromfile(raw, np.float32)
    if not 1600 < len(x) <= FINER_SEC * 16000 or (left := end - time.monotonic() - 2) < 1 or (y := see_files.ask("quiet", file, x, left)) is None: return False
    y.tofile(raw); _ffmpeg("-f", "f32le", "-ar", "16000", "-ac", "1", "-i", raw, "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", out, secs=max(1, end - time.monotonic())); return os.path.getsize(out) > 0

def _b64(path: str) -> str:
    with open(path, "rb") as f: return base64.b64encode(f.read()).decode()

@router.post("/sound/try")
def try_edit(b: TryIn, u: M.User = Depends(write_limit("sound_try")), db: Session = Depends(get_db)):
    """Eight seconds of the person's own uploaded video, as filmed and with the choices: {before, after} as base64 MP4."""
    if not on(db, u, "compare"): raise HTTPException(404, "Not found")
    from . import render as R
    from .media_helpers import audio_filters as all_audio, on as helpers_on
    mf = db.get(M.MediaFile, b.url.split("/")[-1].split(".")[0][:40])
    if not mf or mf.owner_id != u.id or mf.kind != "video" or mf.scan_status == "blocked": raise HTTPException(404, "Video not found")
    edit = allowed(db, u, b.model_dump(exclude={"url", "at"}, exclude_none=True))
    if helpers_on(db, u): edit |= {"denoise": b.denoise, "loudness": b.loudness}
    at = min(b.at, max(0.0, float(mf.duration_sec or b.at + 1) - 1))      # a start past the end would give an empty piece
    db.commit(); db.close()      # no database connection is held while FFmpeg works
    src = R.path_of(b.url)
    if not src: raise HTTPException(404, "Video not found")
    try:
        with _Slot(), tempfile.TemporaryDirectory() as d:
            size = "scale=-2:'min(480,ih)'"; before, after = os.path.join(d, "a.mp4"), os.path.join(d, "b.mp4"); af = all_audio(edit)
            out = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-fpsmax", "30", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart"]
            cut = ("-ss", f"{at:.3f}", "-t", str(SECS), "-i", src)
            _ffmpeg(*cut, "-vf", size, *out, before, secs=TRY_SEC)      # two runs: one FFmpeg with both outputs can wait for itself for ever
            _ffmpeg(*cut, "-vf", size + picture_filter(edit), *(["-af", ",".join(af)] if af else []), *out, after, secs=TRY_SEC)
            return {"before": _b64(before), "after": _b64(after), "seconds": SECS}
    finally: R.release(src)

@router.post("/sound/note")
def clean_note(file: UploadFile, u: M.User = Depends(write_limit("sound_try")), db: Session = Depends(get_db)):
    """A voice note with less background noise, before it is sent. The app never asks this for an encrypted chat (lib/soundNative.ts)."""
    if not on(db, u, "notes"): raise HTTPException(404, "Not found")
    from . import engine_packs
    from .realtime import feature
    from .routes_uploads import family
    pack = engine_packs.file_of(db, "quiet") if feature(db, u, "noteFiner") is True else None
    db.commit(); db.close()
    if family(file.file.read(4096)) not in ("ftyp", "ebml", "ogg", "wav", "mp3"): raise HTTPException(415, "Send a sound recording")
    file.file.seek(0)
    with _Slot(), tempfile.TemporaryDirectory() as d:
        src, out = os.path.join(d, "in"), os.path.join(d, "out.m4a")
        with open(src, "wb") as f:
            while part := file.file.read(1 << 20): f.write(part)
        start = time.monotonic()
        if not (pack and _finer(src, d, pack, out)): _ffmpeg("-t", "1800", "-i", src, "-vn", "-af", NOISE["less"], "-ac", "1", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", out, secs=min(NOTE_SEC, 28 - (time.monotonic() - start)))
        return {"audio": _b64(out), "mime": "audio/mp4"}


@router.post("/sound/check")
def check_sound(file: UploadFile, u: M.User = Depends(write_limit("sound_try")), db: Session = Depends(get_db)):
    """A recording before it is sent: too loud, too quiet, noisy (media_checks.sound_rows). Looked at once and not kept; never asked for an encrypted chat."""
    from . import media_checks as MC
    from .realtime import feature
    from .routes_uploads import family
    if feature(db, u, "soundCheck") is not True: raise HTTPException(404, "Not found")
    db.commit(); db.close()
    if family(file.file.read(4096)) not in ("ftyp", "ebml", "ogg", "wav", "mp3"): raise HTTPException(415, "Send a sound recording")
    file.file.seek(0)
    with _Slot(), tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "in")
        with open(src, "wb") as f:
            while part := file.file.read(1 << 20): f.write(part)
        return {"groups": [{"key": "sound", "checks": MC.sound_of(src)}], "note": MC.NOTE}


@router.get("/admin/sound/range")
def get_range(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return {"range": saved(db), "limits": {k: [f.metadata[0].ge, f.metadata[1].le] for k, f in Range.model_fields.items()}}

@router.put("/admin/sound/range")
def put_range(b: RangeIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    r = kv_lock(db, NS, KEY, {}); now, new = _read(r.value), b.range.model_dump()
    if now != b.was.model_dump(): db.rollback(); raise HTTPException(409, "Somebody changed this range since. Load the page again")
    diff = [k for k in new if new[k] != now[k]]
    if not diff: db.rollback(); return {"range": now}
    r.value = new
    audit(db, a.handle, "sound.range", f"({b.reason}): " + "; ".join(f"{k}: {now[k]} → {new[k]}" for k in diff)); db.commit(); cache.delete(CACHE_KEY)
    return {"range": new}
