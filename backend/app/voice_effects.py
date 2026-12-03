"""Voice changer for a video's own sound (A/M26; plain FFmpeg, no model; features.voiceEffects, OFF: the choice is kept but nothing is changed). Post.edit.voice = deep | high | robot | echo.
Made once, when the video is rendered; the length stays the same. It is fun, not a disguise: a changed pitch can be turned back, and the app must say so. Never a copy of somebody's voice."""
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("voiceEffects", False); META["voiceEffects"] = ("glow", "vibeloop2", "normal", ["videoRender"])

def _pitch(f: float) -> str: return f"aresample=48000,asetrate={round(48000 * f)},aresample=48000,atempo={1 / f:.6f}"
EFFECTS = {"deep": _pitch(0.8), "high": _pitch(1.35), "echo": "aecho=0.8:0.88:60:0.4", "robot": "afftfilt=real='hypot(re,im)*sin(0)':imag='hypot(re,im)*cos(0)':win_size=512:overlap=0.75"}

def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and feature(db, u, "voiceEffects") is True

def filters(edit: dict) -> list[str]: return [EFFECTS[v]] if isinstance(v := edit.get("voice"), str) and v in EFFECTS else []
