"""EM-09-048 · Voice consent for Saathi (voice help). Voice processing itself is NOT built: speech-to-text and text-to-speech
need a provider the owner has not chosen (EM-09-003/004). This module only makes consent ready and provable, so the
voice feature can never start without it.

Consent reuses ENT-11 consent records (consents.py, document "voice"): append-only, versioned, withdrawable at any time,
separate from chat and marketing consent. Teens can't give it. The document is only listed while the switch is on.
  GET /assistant/voice   {switch, provider: false, consent: {accepted, version, at}, allowed}
allowed() is what a future voice endpoint must call: switch on AND a provider connected AND current consent given."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import current_user

BASE["features"].setdefault("saathiVoice", False)
router = APIRouter()


def switch_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return bool(feature(db, u, "saathiVoice")) and not _teen(u)


def _teen(u: M.User) -> bool:
    try:
        from .routes_trust import is_teen
        return bool(is_teen(u))
    except Exception:
        return False


def provider_connected(db: Session) -> bool:
    return False  # no speech provider is wired; change only when the owner connects one through Vibe Connect


def consent(db: Session, u: M.User) -> dict:
    from .consents import state
    v = state(db, u.id)["voice"]; return {"accepted": v["accepted"], "version": v["current"], "at": v["at"]}


def allowed(db: Session, u: M.User) -> bool:
    return switch_on(db, u) and provider_connected(db) and consent(db, u)["accepted"]


@router.get("/assistant/voice")
def status(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    on = switch_on(db, u)
    return {"switch": on, "provider": provider_connected(db), "consent": consent(db, u) if on else None, "allowed": allowed(db, u)}
