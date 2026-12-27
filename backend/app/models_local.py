"""The model files in the models folder (owner 27 Dec: every model in the folder is used, nothing missing, admin control, nothing paid).

One list, read fresh each time, for the admin page: for each model its job, licence, the switch that opens it, whether its file is on this server
and what still waits. Nothing here downloads, starts or pays for anything; the list only looks. Paths come from MODELS_DIR (default /srv/loopvib/models)
and the same settings the parts already use (WHISPER_MODEL, WHISPER_BIN, OLLAMA_URL, the RAJI models page, the voice page).

  GET /admin/models/local            staff with config.read
  features.selfieCutout (OFF)        the cut-out of a person from a photo with selfie_segmenter.tflite: the switch and the file are here, the reader of
                                     .tflite files is not on this server (tflite-runtime) nor in the app (a native package): both need the owner's yes."""
import glob, os, shutil

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm

router = APIRouter(tags=["admin"])
BASE["features"].setdefault("selfieCutout", False); META["selfieCutout"] = ("glow", "vibeloop10", "normal", [])
DIR = os.environ.get("MODELS_DIR", "/srv/loopvib/models")


def _file(*parts: str) -> str | None:
    hits = sorted(glob.glob(os.path.join(DIR, *parts))); return hits[0] if hits else None


def _mb(path: str | None) -> int | None:
    try: return round(os.path.getsize(path) / 1_000_000) if path else None
    except OSError: return None


def local(db: Session) -> list[dict]:
    """Every model folder the owner keeps, with what is true on this server right now."""
    from .captions import whisper_bin
    from .media_ready import tools
    from .rji_models import config as rji_cfg
    from .rji_voice import config as voice_cfg
    f = BASE["features"]; r = rji_cfg(db); v = voice_cfg(db)
    gguf = _file("qwen2.5-1.5b-instruct-q4_k_m", "*.gguf")
    whisper_file = os.environ.get("WHISPER_MODEL") or _file("whisper-small", "ggml-*.bin"); wb = whisper_bin()
    tflite = _file("selfie_segmenter", "*.tflite")
    ff = tools(); ffl = _file("ffmpeg-lgpl", "bin", "ffmpeg")
    wake = _file("raji-wake-words", "files.json"); wake_files = (v.get("wakeModel") or {}).get("files") or []
    ollama = os.environ.get("OLLAMA_URL", "")
    def row(id: str, name: str, program: str, job: str, licence: str, folder: str, switches: list[str], present: bool, path: str | None, waits: list[str]) -> dict:
        return {"id": id, "name": name, "program": program, "job": job, "licence": licence, "folder": folder, "switches": switches, "on": all(f.get(k) is True for k in switches),
                "present": present, "path": path, "mb": _mb(path), "waits": waits, "ready": present and not waits}
    return [
        row("qwen-phone", "RAJI phone model", "Qwen 2.5 1.5B instruct, q4_k_m", "RAJI's answers on the phone itself, without the server", "Apache-2.0", "qwen2.5-1.5b-instruct-q4_k_m", ["rji"],
            bool(gguf), gguf, [*([] if gguf else ["the .gguf file in the folder"]), *([] if r.get("phoneOn") else ["phoneOn in Admin > RAJI > models, with the file's address and SHA-256"])]),
        row("qwen-server", "RAJI server model", "Qwen 2.5 through Ollama", "RAJI's answers from the server", "Apache-2.0", "ollama", ["rji"],
            bool(ollama), ollama or None, [] if ollama else ["OLLAMA_URL on the server; the models page shows which model answers"]),
        row("whisper-small", "Caption listener", "Whisper small, whisper.cpp", "Words of a film from its sound: auto captions", "MIT", "whisper-small", ["autoCaptions"],
            bool(whisper_file and os.path.isfile(whisper_file)), whisper_file, [*([] if whisper_file and os.path.isfile(whisper_file) else ["ggml-small.bin in the folder, or WHISPER_MODEL"]), *([] if wb else ["the whisper-cli program (WHISPER_BIN)"])]),
        row("selfie-segmenter", "Person cut-out", "MediaPipe selfie segmenter (.tflite)", "Cuts a person out of a photo for stickers and backgrounds", "Apache-2.0", "selfie_segmenter", ["selfieCutout"],
            bool(tflite), tflite, ["a reader of .tflite files: tflite-runtime on the server or a native package in the app; both need the owner's yes"]),
        row("ffmpeg-lgpl", "Video and sound tool", "FFmpeg 7.1, LGPL build", "Measures, cuts and converts video and sound", "LGPL-2.1", "ffmpeg-lgpl", ["uploadHealthGate"],
            ff["ffmpeg"] and ff["ffprobe"], shutil.which("ffmpeg") or ffl, [] if ff["ffmpeg"] and ff["ffprobe"] else ["ffmpeg and ffprobe on the PATH (the folder's bin can be linked there)"]),
        row("raji-wake-words", "Wake-word listener", "Vosk small en-IN", "Hears “Hello RAJI” on the phone, all day", "Apache-2.0", "raji-wake-words", ["rji", "rjiVoice", "rjiWakeWord"],
            bool(wake), wake, [*([] if wake else ["files.json and the model files in the folder"]), *([] if wake_files else ["the file list entered in Admin > RAJI > voice (wakeModel), with real addresses"])]),
    ]


@router.get("/admin/models/local")
def get_local(db: Session = Depends(get_db), _: M.User = Depends(perm("config.read"))):
    items = local(db)
    return {"dir": DIR, "items": items, "ready": sum(1 for x in items if x["ready"]), "note": "Looks only: nothing is downloaded, started or paid for here. A model answers only while its switch is on and its file is present."}
