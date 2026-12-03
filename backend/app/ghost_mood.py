"""Audit A/MO7 Ghost Mood: a Mood (audience "ghost") that friends see only while its author is online too.   features.ghostMood is OFF.
It says nothing new about anybody: who may see it is realtime.presence_shown, the friends who are being shown "online" at this moment anyway (so never
a blocked person, never in ghost hours or with online hidden). No location is used."""
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE

BASE["features"].setdefault("ghostMood", False)
KIND = "ghost"


def check(db: Session, u: M.User, audience: str):
    from .realtime import feature
    if audience == KIND and feature(db, u, "ghostMood") is not True: raise HTTPException(403, "Ghost Moods are switched off")


def seen_now(db: Session, s: M.Status, me: M.User) -> bool:
    from .realtime import presence_shown
    return s.audience == KIND and presence_shown(db, s.user_id, me.id)
