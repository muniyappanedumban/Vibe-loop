"""Speak instead of type (EM-09-003, EM-10-003): self-hosted speech-to-text with the same whisper.cpp the captions use.

POST /speech/transcribe {url, lang?}: the caller's own short voice clip (an upload from /uploads, ≤ 60 s) → {text}.
Nothing leaves the server, and the clip is deleted as soon as it is read (file and row), so a spoken question isn't
kept as media. Switch: features.speechInput (off by default). Without whisper/ffmpeg it answers 503 with a plain message
and the app keeps the keyboard.
"""
import json, os, secrets, subprocess
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, captions
from .config_resolver import BASE
from .db import get_db
from .ratelimit import write_limit

BASE["features"]["speechInput"] = False
router = APIRouter(tags=["speech"])
MAX_SEC = 60

class SpeechIn(BaseModel):
    url: str = Field(max_length=300)
    lang: str = Field(default="auto", pattern=r"^(auto|en|hi|ta|te|kn|ml|mr|bn|gu|pa|ur|or)$")

def _drop(db: Session, m: M.MediaFile, path: str | None):
    from .render import release, media_dir
    release(path)
    for f in os.listdir(media_dir()):
        if f.startswith(m.id + "."):
            try: os.remove(os.path.join(media_dir(), f))
            except OSError: pass
    try:
        from . import storage
        if storage.is_s3(): storage.delete(f"{m.id}.{(m.mime or '').split('/')[-1]}")
    except Exception: pass
    db.delete(m); db.commit()

def clip_to_text(db: Session, u: M.User, url: str, lang: str = "auto", max_sec: int = MAX_SEC) -> tuple[str, str | None]:
    """The caller's own short clip → (text, language whisper heard or None). The clip is deleted as soon as it is read. Raises HTTPException with a plain sentence."""
    from .render import FFMPEG, path_of, media_dir
    mid = url.split("/")[-1].split("?")[0].split(".")[0]
    m = db.get(M.MediaFile, mid) if mid.isalnum() else None
    if not m or m.owner_id != u.id or m.kind not in ("audio", "video"): raise HTTPException(404, "Voice clip not found")
    if m.duration_sec and m.duration_sec > max_sec: raise HTTPException(400, f"Keep it under {max_sec} seconds")
    from .ai_stop import spend; spend(db, u, "voice")      # L1560 cost cap
    from .ai_stop import WORDS, stopped
    from . import own_places
    here = own_places.hears(lang, captions.capable())
    if why := WORDS if stopped(db) else None if FFMPEG and (captions.capable() or here) else "Voice typing isn't available on this server yet — please type instead.":
        _drop(db, m, None); raise HTTPException(503, why)      # what somebody said isn't kept because we couldn't read it
    db.commit()      # nothing is held while S3 and whisper work
    src = path_of(url); base = os.path.join(media_dir(), f"stt-{secrets.token_hex(6)}"); wav = base + ".wav"
    try:
        if not src: raise HTTPException(404, "Voice clip not found")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", src, "-t", str(max_sec), "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", wav], check=True, timeout=60, capture_output=True)
        if here: data = own_places.listen(wav, lang)      # a language whisper doesn't know
        else:
            subprocess.run([captions.whisper_bin(), "-m", captions.whisper_model(), "-f", wav, "-oj", "-of", base, "-l", lang, "-t", str(captions.THREADS), "-np"],
                           check=True, timeout=120, capture_output=True)
            with open(base + ".json", encoding="utf-8") as fh: data = json.load(fh)
        segs = captions.parse_whisper_json(data); heard = ((data.get("result") or {}).get("language") or None) if isinstance(data.get("result"), dict) else None
    except subprocess.TimeoutExpired: raise HTTPException(503, "That took too long — please type instead.")
    except (subprocess.CalledProcessError, ValueError, httpx.HTTPError): raise HTTPException(422, "Couldn't hear that clearly — try again or type.")
    finally:
        for f in (wav, base + ".json"):
            try: os.remove(f)
            except FileNotFoundError: pass
        _drop(db, m, src)
    return " ".join(s["text"] for s in segs).strip(), heard

@router.post("/speech/transcribe")
def transcribe(b: SpeechIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "speechInput"): raise HTTPException(404, "Not available")
    text, _ = clip_to_text(db, u, b.url, b.lang)
    return {"text": text[:500]}


# ---------- voice-message transcripts (curated 046/074) ----------
BASE["features"]["voiceTranscripts"] = False

def confidence(data: dict) -> float | None:
    """Mean token probability from whisper.cpp full JSON (-ojf); None when the build doesn't report it."""
    ps = [t.get("p") for seg in data.get("transcription") or [] for t in seg.get("tokens") or [] if isinstance(t.get("p"), (int, float)) and not str(t.get("text", "")).startswith("[_")]
    return round(sum(ps) / len(ps), 2) if ps else None

@router.post("/messages/{mid}/transcript")
def transcript(mid: str, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """Someone in the chat asks for the text of a voice note. Opt-in per tap; the text is kept on the message itself (ChatMsg.meta), so it
    goes when the message does. Never for an encrypted note, or one of somebody under 18 or with AI features off. Confidence is shown so nobody mistakes a guess for a quote."""
    from .realtime import feature
    from .render import FFMPEG, path_of, release, media_dir
    from .ai import agrees
    from .routes_chat import get_msg
    if not feature(db, u, "voiceTranscripts"): raise HTTPException(404, "Not available")
    def ask() -> M.ChatMsg:
        m, _c = get_msg(db, mid, u)      # in this chat, still there for this person, and the chat isn't locked
        if m.deleted or m.kind != "voice" or not m.attachment or m.enc: raise HTTPException(404, "Voice message not found")
        if not agrees(db.get(M.User, m.sender)): raise HTTPException(403, "This voice note can't be turned into text")
        return m
    m = ask()
    if kept := (m.meta or {}).get("said"): return kept
    from .ai_stop import refuse; refuse(db)      # one that is made already can still be read
    if not (FFMPEG and captions.capable()): raise HTTPException(503, "Transcripts aren't available yet.")
    db.commit()      # nothing is held while S3 and whisper work: the database ends a transaction that idles for a minute
    src = path_of(m.attachment.get("url", "")); base = os.path.join(media_dir(), f"vt-{secrets.token_hex(6)}"); wav = base + ".wav"
    try:
        if not src: raise HTTPException(404, "Voice file is missing")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", src, "-t", "300", "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", wav], check=True, timeout=60, capture_output=True)
        subprocess.run([captions.whisper_bin(), "-m", captions.whisper_model(), "-f", wav, "-ojf", "-of", base, "-l", "auto", "-t", str(captions.THREADS), "-np"], check=True, timeout=300, capture_output=True)
        with open(base + ".json", encoding="utf-8") as fh: data = json.load(fh)
    except subprocess.TimeoutExpired: raise HTTPException(503, "That voice note is too long to transcribe right now.")
    except subprocess.CalledProcessError: raise HTTPException(422, "Couldn't make a transcript of this voice note.")
    finally:
        for f in (wav, base + ".json"):
            try: os.remove(f)
            except FileNotFoundError: pass
        release(src)
    text = " ".join(s["text"] for s in captions.parse_whisper_json(data)).strip()
    out = {"text": text or "", "confidence": confidence(data), "lang": (data.get("result") or {}).get("language"), "machine": True}
    db.expire_all(); db.get(M.ChatMsg, mid, with_for_update=True); m = ask()      # all asked again: it may be gone, locked or no longer theirs
    m.meta = {**(m.meta or {}), "said": out}; db.commit(); return out
