"""Auto captions (#98) — self-hosted speech-to-text with whisper.cpp, no third-party service, nothing leaves the server.

  POST /posts/{pid}/captions/auto   queue a captions job for your own video Drop      (features.autoCaptions)
  GET  /posts/{pid}/captions        job status + the current captions
  PUT  /posts/{pid}/captions        save edited captions [{text, at, align, style}]  (always allowed on your own video)

The job runs in the existing render worker thread: ffmpeg extracts 16 kHz mono audio, whisper.cpp ("base" model, CPU,
WHISPER_THREADS threads) writes JSON segments, and they're stored as editable overlay captions in Post.edit.captions —
the same field the in-app caption editor and the video player already use. Jobs live in kv ns="captions" (no table).

If this server can't do it (no ffmpeg, no whisper binary, no model file, or it runs past CAPTION_TIMEOUT_SEC) the job ends
"unavailable" with a plain message instead of hanging. Configure with WHISPER_BIN and WHISPER_MODEL (path to
ggml-base.bin); WHISPER_BIN defaults to whisper-cli / whisper-cpp / main on PATH.
"""
import json, logging, os, secrets, shutil, subprocess
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user, audit

log = logging.getLogger("vibeloop.captions")
router = APIRouter()
NS = "captions"
TIMEOUT_SEC = int(os.environ.get("CAPTION_TIMEOUT_SEC", "600"))
THREADS = os.environ.get("WHISPER_THREADS", "2")
MAX_SEGMENTS, MAX_TEXT = 60, 80
UNAVAILABLE = "Auto captions aren't available on this server yet — you can still type captions yourself."


def whisper_bin() -> str | None:
    b = os.environ.get("WHISPER_BIN")
    if b: return b if os.path.isfile(b) and os.access(b, os.X_OK) else None
    for name in ("whisper-cli", "whisper-cpp", "whisper.cpp"):
        if (p := shutil.which(name)): return p
    return None

def whisper_model() -> str | None:
    m = os.environ.get("WHISPER_MODEL", "")
    return m if m and os.path.isfile(m) else None

def capable() -> bool:
    from .render import FFMPEG
    return bool(FFMPEG and whisper_bin() and whisper_model())

def parse_whisper_json(data: dict) -> list[dict]:
    """whisper.cpp -oj output → overlay captions [{text, at (s), until (s), align, style, auto}]."""
    out = []
    for seg in data.get("transcription") or []:
        text = " ".join((seg.get("text") or "").split()).strip()
        if not text or text.startswith("[") and text.endswith("]"): continue  # [Music], [BLANK_AUDIO] …
        off = seg.get("offsets") or {}
        at, until = round((off.get("from") or 0) / 1000, 2), round((off.get("to") or 0) / 1000, 2)
        out.append({"text": text[:MAX_TEXT], "at": at, "until": until, "align": "center", "style": "clean", "auto": True})
        if len(out) >= MAX_SEGMENTS: break
    return out

# ---- whose turn it is (features.voiceTurns, OFF; asked with GET /studio/turns, studio_smart.py) ----
LEAST_APART = 8.0      # steps of the wave, about 5 dB: closer than that and two voices can't be told apart

def turns_of(v: dict) -> dict:
    """The parts of a talk, from what studio_smart.look_at found: a pause ends a part, and parts that are clearly louder or softer than the others are called
    "Voice 1" and "Voice 2". Only loudness and pauses are used: nothing about a voice itself is measured, kept or compared with anybody. An estimate."""
    import statistics
    from .studio_smart import STEP, quiet_parts
    wave, sec = [float(x) for x in v.get("wave") or []], float(v.get("sec") or 0)
    if not wave or sec <= 0 or v.get("silent"): return {"voices": 0, "turns": [], "says": "Nobody can be heard here."}
    step = sec / len(wave)
    if step > 0.7: return {"voices": 0, "turns": [], "says": "This is too long for it. Choose a part of up to twenty minutes."}
    gaps, _ = quiet_parts([x * 0.6 - 60 for x in wave], least=max(0.3, step) * STEP / step, floor=0.02); k = step / STEP; at, talk = 0.0, []
    for a, b in [*([g[0] * k, g[1] * k] for g in gaps), [sec, sec]]:
        if a - at >= 0.4: talk.append([at, a])
        at = b
    level = [statistics.median(wave[int(a / step):max(int(a / step) + 1, int(b / step))]) for a, b in talk]; side = [0] * len(talk); long = [b - a for a, b in talk]
    if len(talk) >= 2:      # the two groups that lie furthest from each other inside themselves the closest
        order = sorted(range(len(talk)), key=lambda i: level[i]); mean = lambda xs: sum(level[i] * long[i] for i in xs) / sum(long[i] for i in xs); cost = lambda xs: sum(long[i] * (level[i] - mean(xs)) ** 2 for i in xs)      # noqa: E731
        n = min(range(1, len(order)), key=lambda n: cost(order[:n]) + cost(order[n:])); soft = set(order[:n])
        if mean(order[n:]) - mean(order[:n]) >= LEAST_APART and level[order[n]] - level[order[n - 1]] >= LEAST_APART / 2: side = [int((i in soft) != (0 in soft)) for i in range(len(talk))]
    turns: list[dict] = []
    for (a, b), w in zip(talk, side):
        if turns and turns[-1]["voice"] == w + 1: turns[-1]["until"] = round(b, 2)
        else: turns.append({"voice": w + 1, "at": round(a, 2), "until": round(b, 2)})
    for t in turns: t["text"] = " ".join(x["w"] for x in v.get("words") or [] if t["at"] - 0.2 <= x["at"] < t["until"])[:400]
    voices = max(side, default=-1) + 1
    return {"voices": voices, "turns": turns[:400], "says": "An estimate from pauses and loudness. It doesn't know who anybody is." if voices > 1 else "Only one voice can be told apart here. Two people who are equally loud sound like one."}


def _video_post(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    if p.media_kind != "video": raise HTTPException(400, "Captions are for video Drops")
    return p

def _place(p: M.Post) -> bool:
    """Are this video's words for the place on our own machine (own_places.speechIndian)? The language is that of its text."""
    from . import own_places
    from .render import FFMPEG
    return bool(FFMPEG and own_places.hears(p.lang, capable()))

def _job(db: Session, pid: str) -> M.KV | None: return db.get(M.KV, (NS, pid))


@router.post("/posts/{pid}/captions/auto")
def request_auto(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "autoCaptions"): raise HTTPException(403, "Auto captions are switched off")
    from .ai_stop import refuse, refuse_own
    refuse_own(u); refuse(db); from .ai_stop import spend; spend(db, u, "captions")
    p = _video_post(db, pid, u)
    j = _job(db, p.id)
    if j and (j.value or {}).get("status") in ("queued", "running"): return {"status": j.value["status"], "captions": (p.edit or {}).get("captions") or []}
    val = {"postId": p.id, "src": p.media_url, "status": "queued", "at": M.now_ms(), "by": u.id}
    if not capable() and not _place(p): val.update(status="unavailable", error=UNAVAILABLE)
    db.merge(M.KV(ns=NS, key=p.id, value=val)); audit(db, u.handle, "captions.request", p.id); db.commit()
    return {"status": val["status"], "error": val.get("error"), "captions": (p.edit or {}).get("captions") or []}

@router.get("/posts/{pid}/captions")
def get_captions(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _video_post(db, pid, u); j = _job(db, p.id); v = (j.value if j else None) or {}
    return {"status": v.get("status", "none"), "error": v.get("error"), "captions": (p.edit or {}).get("captions") or [], "available": capable() or _place(p)}

class Cap(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT); at: float = Field(ge=0, le=3600); until: float | None = Field(default=None, ge=0, le=3600)
    align: Literal["left", "center", "right"] = "center"; style: Literal["pop", "clean", "neon", "word", "karaoke", "type", "bounce"] = "clean"
    alt: str | None = Field(default=None, max_length=MAX_TEXT)   # R49: a second line (e.g. Tanglish under Tamil) for bilingual captions
class CapsIn(BaseModel): captions: list[Cap] = Field(max_length=MAX_SEGMENTS)

@router.put("/posts/{pid}/captions")
def put_captions(pid: str, b: CapsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _video_post(db, pid, u)
    caps = sorted(({**c.model_dump(exclude_none=True), "text": c.text.strip(), **({"alt": c.alt.strip()} if c.alt and c.alt.strip() else {})} for c in b.captions), key=lambda c: c["at"])
    p.edit = {**(p.edit or {}), "captions": caps}; audit(db, u.handle, "captions.edit", f"{p.id} {len(caps)}"); db.commit()
    return {"captions": caps}


# ---------------- worker (called from render.render_loop) ----------------
def process(db: Session, row: M.KV) -> str:
    from .render import FFMPEG, path_of, media_dir
    job = dict(row.value); p = db.get(M.Post, job["postId"])
    def finish(status: str, error: str | None = None):
        job.update(status=status, error=error, at=M.now_ms()); row.value = job; db.commit(); return status
    if not p or p.hidden: return finish("dropped", "Post removed")
    from . import own_places
    here = _place(p); lang = p.lang      # a language whisper doesn't know, and staff filled a place for it
    if not capable() and not here: return finish("unavailable", UNAVAILABLE)
    job["src"] = used = p.media_url or ""   # what people see now: after a render that is the rendered clip
    db.commit()      # nothing is held while S3 and whisper work
    src = path_of(used)
    if not src: return finish("failed", "Video file is missing")
    base = os.path.join(media_dir(), f"cap-{secrets.token_hex(6)}"); wav = base + ".wav"
    try:
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", wav], check=True, timeout=120, capture_output=True)
        if here: caps = parse_whisper_json(own_places.listen(wav, lang))
        else:
            subprocess.run([whisper_bin(), "-m", whisper_model(), "-f", wav, "-oj", "-of", base, "-l", "auto", "-t", str(THREADS), "-np"], check=True, timeout=TIMEOUT_SEC, capture_output=True)
            with open(base + ".json", encoding="utf-8") as fh: caps = parse_whisper_json(json.load(fh))
    except subprocess.TimeoutExpired:
        return finish("unavailable", "This server is too slow for auto captions right now — type them instead.")
    except Exception as e:
        log.warning("captions failed for %s: %s", p.id, e); return finish("failed", "Couldn't make captions for this video")
    finally:
        for f in (wav, base + ".json"):
            try: os.remove(f)
            except FileNotFoundError: pass
        from .render import release
        release(src)   # s3 mode: drop the temp copy of the source
    db.refresh(p)
    if (p.media_url or "") != used:   # the render finished while this ran: these times and words are the other file's
        job["again"] = int(job.get("again", 0)) + 1
        return finish("queued" if job["again"] <= 3 else "failed", "The video changed while captions were made")
    job["kept"] = True
    if not (p.edit or {}).get("rendered"):
        from .caption_range import keep
        caps = keep(caps, (p.edit or {}).get("trimStart"), (p.edit or {}).get("trimEnd"))
    if not caps: return finish("done", "No speech found")
    manual = [c for c in ((p.edit or {}).get("captions") or []) if not c.get("auto")]  # keep anything the creator typed
    from . import ad_seen; approved = ad_seen.of_post(db, p.id)      # an approved ad with this post: our own captions aren't a change by its author
    p.edit = {**(p.edit or {}), "captions": sorted(manual + caps, key=lambda c: c.get("at", 0))[:MAX_SEGMENTS]}
    for c in approved: ad_seen.keep(db, c)
    return finish("done")

def run_pending(limit: int = 2) -> int:
    n = 0
    for _ in range(limit):
        db = SessionLocal()
        try:
            from .ai_stop import stopped
            if stopped(db): db.rollback(); break     # waiting jobs keep their place
            q = select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "queued").order_by(M.KV.key).limit(1).with_for_update(skip_locked=True)
            row = db.scalars(q).first()
            if not row: db.rollback(); break
            row.value = {**row.value, "status": "running", "at": M.now_ms()}; db.commit()
            process(db, row); n += 1
        except Exception:
            log.exception("captions worker error"); db.rollback()
        finally: db.close()
    return n


# ---------------- L1636 translated caption tracks (features.captionTracks, OFF) ----------------
# The original captions stay as they are (Post.edit.captions). A translated track keeps the same times, one line per original line,
# in Post.edit.captionTracks {lang: {"captions": [...], "machine": bool}}. Viewers whose app language has a track see it, with the
# original line under it. A machine track is the author's to check and edit before it is shown as theirs; it is marked machine until saved.
def _tracks_on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "captionTracks"): raise HTTPException(403, "Translated captions are switched off")

def _lang(lang: str) -> str:
    from .local_ai import CODES
    if lang not in CODES: raise HTTPException(422, "This language can't have a caption track here yet.")
    return lang

def _set_track(db: Session, p: M.Post, lang: str, caps: list, machine: bool, by: str):
    tracks = {**((p.edit or {}).get("captionTracks") or {})}
    if caps: tracks[lang] = {"captions": caps, "machine": machine}
    else: tracks.pop(lang, None)
    p.edit = {**(p.edit or {}), "captionTracks": tracks}; audit(db, by, "captions.track", f"{p.id} {lang} {len(caps)}{' machine' if machine else ''}"); db.commit()
    return {"lang": lang, "captions": caps, "machine": machine, "langs": sorted(tracks)}

@router.get("/posts/{pid}/captions/tracks")
def list_tracks(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _tracks_on(db, u); p = _video_post(db, pid, u)
    return {"tracks": (p.edit or {}).get("captionTracks") or {}}

@router.put("/posts/{pid}/captions/tracks/{lang}")
def put_track(pid: str, lang: str, b: CapsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _tracks_on(db, u); p = _video_post(db, pid, u)
    caps = sorted(({**c.model_dump(exclude_none=True), "text": c.text.strip()} for c in b.captions), key=lambda c: c["at"])
    return _set_track(db, p, _lang(lang), caps, False, u.handle)     # saved by the author: theirs now, not marked machine

@router.post("/posts/{pid}/captions/tracks/{lang}/translate")
def translate_track(pid: str, lang: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Our own translation model, line by line, same times. Nothing leaves the server. Counted like other AI jobs."""
    _tracks_on(db, u); p = _video_post(db, pid, u); lang = _lang(lang)
    src = [c for c in ((p.edit or {}).get("captions") or []) if (c.get("text") or "").strip()]
    if not src: raise HTTPException(409, "Add captions first, then translate them")
    from .ai_stop import refuse, refuse_own, spend
    refuse_own(u); refuse(db); spend(db, u, "captions")
    from .local_ai import translate_text
    db.commit()                      # nothing held while the model works
    out = [{**{k: v for k, v in c.items() if k in ("at", "until", "align", "style")}, "text": (translate_text(c["text"], lang)["text"].strip() or c["text"])[:MAX_TEXT]} for c in src[:MAX_SEGMENTS]]
    p = _video_post(db, pid, u)
    return _set_track(db, p, lang, out, True, u.handle)

@router.delete("/posts/{pid}/captions/tracks/{lang}")
def delete_track(pid: str, lang: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _tracks_on(db, u); p = _video_post(db, pid, u)
    return _set_track(db, p, _lang(lang), [], False, u.handle)
