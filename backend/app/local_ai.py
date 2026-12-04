"""Self-hosted speech output and translation (EM-09-004, EM-10-004, EM-10-005). Owner decision 28 Nov 2026: free and
self-hosted, nothing sent to an outside company.

  POST /speech/say {text, lang}          → {url} a WAV made by Piper on this server       (features.speechOutput)
  POST /translate {text, target, source?} → {text, source, target} via our own LibreTranslate (features.translation)

Piper: PIPER_BIN (default `piper` on PATH) + PIPER_VOICES, a folder of `<lang>.onnx` voices (e.g. en.onnx, hi.onnx).
LibreTranslate: LIBRETRANSLATE_URL, an internal URL of the self-hosted container (default unset = off). Speech is
a private file for the person who asked, opened by a link that ends and deleted by the first hourly clean-up after an hour; translations are never kept. Either text can be private. Without the engine the
endpoint answers 503 with a plain message and the app hides the button. Text is never logged.
"""
import os, secrets, shutil, subprocess
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .ratelimit import write_limit

BASE["features"]["speechOutput"] = False
BASE["features"]["translation"] = False
__import__("app.feature_registry", fromlist=["META"]).META.setdefault("translation", ("core", "vibeloop4", "normal", []))   # R72: exploreTranslate depends on it
router = APIRouter(tags=["speech"])
LANGS = r"^(en|hi|ta|te|kn|ml|mr|bn|gu|pa|ur|or)$"

def piper_bin() -> str | None: return os.environ.get("PIPER_BIN") or shutil.which("piper")
def voice(lang: str) -> str | None:
    d = os.environ.get("PIPER_VOICES"); p = os.path.join(d, f"{lang}.onnx") if d else None
    return p if p and os.path.isfile(p) else None
def lt_url() -> str | None: return (os.environ.get("LIBRETRANSLATE_URL") or "").rstrip("/") or None

SAY_NS, SAY_KEEP_MS = "readAloud", 3_600_000   # one row per audio file, its time first in the key

def sweep(db: Session, batch: int = 500) -> int:
    """Hourly: the audio of what people had read out goes, with its file. One its owner used somewhere since is theirs to keep."""
    from . import storage
    from .media_publish import private_use
    cut, n = f"{M.now_ms() - SAY_KEEP_MS:015d}", 0
    while rows := list(db.scalars(select(M.KV).where(M.KV.ns == SAY_NS, M.KV.key < cut).order_by(M.KV.key).limit(batch))):
        files = db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_([r.key.split("-", 1)[1] for r in rows]))).all()
        gone = [m for m in files if not m.public and not private_use(db, m)]
        storage.erase([f"{m.id}.wav" for m in gone], db)
        for x in (*gone, *rows): db.delete(x)
        db.commit(); n += len(gone)
    return n

def _on(db: Session, u: M.User, flag: str):
    from .ai_stop import refuse
    from .realtime import feature
    if not feature(db, u, flag): raise HTTPException(404, "Not available")
    refuse(db)      # the emergency stop

class SayIn(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    lang: str = Field(default="en", pattern=LANGS)

@router.get("/speech/capabilities")
def capabilities():
    """What this server can do, so the app shows only working buttons."""
    d = os.environ.get("PIPER_VOICES") or ""
    voices = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".onnx")) if d and os.path.isdir(d) else []
    return {"speak": bool(piper_bin() and voices), "voices": voices, "translate": bool(lt_url())}

@router.post("/speech/say")
def say(b: SayIn, u: M.User = Depends(write_limit("search")), db: Session = Depends(get_db)):
    _on(db, u, "speechOutput")
    v, exe = voice(b.lang), piper_bin()
    if not (v and exe): raise HTTPException(503, "Read aloud isn't available in this language yet.")
    from .render import media_dir
    from .routes_media import signed_attachment
    mid = secrets.token_hex(12); out = os.path.join(media_dir(), f"{mid}.wav")
    db.commit()      # nothing is held while Piper speaks
    try: subprocess.run([exe, "--model", v, "--output_file", out], input=b.text, text=True, check=True, timeout=60, capture_output=True)
    except subprocess.TimeoutExpired: raise HTTPException(503, "That took too long — try a shorter piece.")
    except (subprocess.CalledProcessError, OSError): raise HTTPException(503, "Read aloud didn't work. Please try again.")
    mf = M.MediaFile(id=mid, owner_id=u.id, mime="audio/wav", size=os.path.getsize(out), kind="audio", scan_status="clean", name="read-aloud.wav"); db.add(mf)
    db.add(M.KV(ns=SAY_NS, key=f"{M.now_ms():015d}-{mid}", value={})); db.commit()
    # never public and never shared with someone else: the text can be a followers-only Drop or a private answer
    return {"url": signed_attachment({"url": f"/media/{mid}.wav"})["url"]}

class TrIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    target: str = Field(pattern=LANGS)
    source: str = Field(default="auto", pattern=r"^(auto|en|hi|ta|te|kn|ml|mr|bn|gu|pa|ur|or)$")

@router.post("/translate")
def translate(b: TrIn, u: M.User = Depends(write_limit("search")), db: Session = Depends(get_db)):
    _on(db, u, "translation")
    base = lt_url()
    if not base: raise HTTPException(503, "Translation isn't available yet.")
    try:
        r = httpx.post(f"{base}/translate", json={"q": b.text, "source": b.source, "target": b.target, "format": "text"}, timeout=30)
        r.raise_for_status(); j = r.json()
    except Exception: raise HTTPException(503, "Translation is busy — try again in a moment.")
    src = (j.get("detectedLanguage") or {}).get("language") or b.source
    return {"text": str(j.get("translatedText") or "")[:6000], "source": src, "target": b.target, "machine": True}
