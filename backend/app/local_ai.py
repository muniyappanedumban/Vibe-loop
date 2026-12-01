"""Self-hosted speech output and translation (EM-09-004, EM-10-004, EM-10-005). Owner decision 28 Nov 2026: free and
self-hosted, nothing sent to an outside company.

  POST /speech/say {text, lang}          → {url} a WAV made by Piper on this server       (features.speechOutput)
  POST /translate {text, target, source?} → {text, source, target} via our own LibreTranslate (features.translation)

Piper: PIPER_BIN (default `piper` on PATH) + PIPER_VOICES, a folder of `<lang>.onnx` voices (e.g. en.onnx, hi.onnx).
LibreTranslate: LIBRETRANSLATE_URL, an internal URL of the self-hosted container (default unset = off). Results are
cached in KV by a hash of the input, so the same help answer or post isn't processed twice. Without the engine the
endpoint answers 503 with a plain message and the app hides the button. Text is never logged.
"""
import hashlib, os, secrets, shutil, subprocess
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .ratelimit import write_limit

BASE["features"]["speechOutput"] = False
BASE["features"]["translation"] = False
router = APIRouter(tags=["speech"])
LANGS = r"^(en|hi|ta|te|kn|ml|mr|bn|gu|pa|ur|or)$"

def piper_bin() -> str | None: return os.environ.get("PIPER_BIN") or shutil.which("piper")
def voice(lang: str) -> str | None:
    d = os.environ.get("PIPER_VOICES"); p = os.path.join(d, f"{lang}.onnx") if d else None
    return p if p and os.path.isfile(p) else None
def lt_url() -> str | None: return (os.environ.get("LIBRETRANSLATE_URL") or "").rstrip("/") or None

def _key(*parts: str) -> str: return hashlib.sha256("\x00".join(parts).encode()).hexdigest()[:40]
def _cached(db: Session, ns: str, k: str):
    r = db.get(M.KV, (ns, k)); return r.value if r else None
def _store(db: Session, ns: str, k: str, v: dict):
    db.merge(M.KV(ns=ns, key=k, value=v)); db.commit()

def _on(db: Session, u: M.User, flag: str):
    from .realtime import feature
    if not feature(db, u, flag): raise HTTPException(404, "Not available")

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
    if not (v and exe): raise HTTPException(503, "Read aloud isn't available in this language on this server yet.")
    k = _key(b.lang, b.text); hit = _cached(db, "tts", k)
    from .render import media_dir
    if hit and os.path.isfile(os.path.join(media_dir(), hit["url"].split("/")[-1])): return hit
    mid = secrets.token_hex(12); out = os.path.join(media_dir(), f"{mid}.wav")
    try: subprocess.run([exe, "--model", v, "--output_file", out], input=b.text, text=True, check=True, timeout=60, capture_output=True)
    except subprocess.TimeoutExpired: raise HTTPException(503, "That took too long — try a shorter piece.")
    except (subprocess.CalledProcessError, OSError): raise HTTPException(503, "Read aloud failed on this server.")
    mf = M.MediaFile(id=mid, owner_id=u.id, mime="audio/wav", size=os.path.getsize(out), kind="audio", scan_status="clean", name="read-aloud.wav"); db.add(mf)
    from .media_publish import publish
    publish(db, mf, u.id)   # the cache hands this link to anyone reading the same text: made public the one way files are
    res = {"url": f"/media/{mid}.wav"}; _store(db, "tts", k, res); return res

class TrIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    target: str = Field(pattern=LANGS)
    source: str = Field(default="auto", pattern=r"^(auto|en|hi|ta|te|kn|ml|mr|bn|gu|pa|ur|or)$")

@router.post("/translate")
def translate(b: TrIn, u: M.User = Depends(write_limit("search")), db: Session = Depends(get_db)):
    _on(db, u, "translation")
    base = lt_url()
    if not base: raise HTTPException(503, "Translation isn't available on this server yet.")
    k = _key(b.source, b.target, b.text); hit = _cached(db, "translate", k)
    if hit: return hit
    try:
        r = httpx.post(f"{base}/translate", json={"q": b.text, "source": b.source, "target": b.target, "format": "text"}, timeout=30)
        r.raise_for_status(); j = r.json()
    except Exception: raise HTTPException(503, "Translation is busy — try again in a moment.")
    src = (j.get("detectedLanguage") or {}).get("language") or b.source
    res = {"text": str(j.get("translatedText") or "")[:6000], "source": src, "target": b.target, "machine": True}
    _store(db, "translate", k, res); return res
