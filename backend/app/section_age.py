"""R193 (owner, 12 Dec): an age for each section, set by the admin. Switch features.sectionAge, OFF by default.
safety.minAgeGlow / minAgeHush / minAgeBlink / minAgeDrift (16–21); never below the app's own minimum (check_age at sign-up).
A signed-in person younger than a section's age, or without a known age, gets 403 code section_age on that section's routes.
Turning a whole section on or off stays with the existing switches (feature_registry); this only adds the age."""
import time
from .route_path import route_path
from sqlalchemy.orm import Session
from . import models as M

SECTIONS = (("hush", ("/conv", "/messages", "/hush")), ("blink", ("/blinks", "/sparks")), ("drift", ("/discovery", "/discover", "/search")),
            ("glow", ("/posts", "/feed")))


def section_of(path: str) -> str | None:
    for name, prefixes in SECTIONS:
        if any(path == p or path.startswith(p + "/") for p in prefixes): return name
    return None


def too_young(db: Session, u: M.User | None, section: str) -> int | None:
    """The section's age when this person may not use it, else None."""
    from .realtime import feature
    if not u or not feature(db, u, "sectionAge"): return None
    from .user_app import setting
    from .adult import birth_of
    from .routes_trust import age_of
    least = int(setting(db, f"safety.minAge{section.capitalize()}", u) or 0)
    b = birth_of(u); age = age_of(b) if b else None
    return least if age is None or age < least else None


def closed(db: Session, u: M.User | None, feats: dict) -> dict[str, int]:
    """For /app-config: {section: its age} this person can't use, so that the app says it before a post is made and not after. Nothing while the switch is off."""
    if not u or feats.get("sectionAge") is not True: return {}
    return {name: least for name, _ in SECTIONS if (least := too_young(db, u, name))}


_cache: dict = {"at": 0.0, "on": False}

def _on_anywhere() -> bool:
    if time.monotonic() - _cache["at"] < 30: return _cache["on"]
    from .db import SessionLocal
    from .feature_registry import asked
    from . import config_resolver as R
    db = SessionLocal()
    try: _cache["on"] = bool(asked(R.resolve(db, None)["features"], "sectionAge"))
    except Exception: _cache["on"] = False
    finally: db.close()
    _cache["at"] = time.monotonic(); return _cache["on"]


def _blocked(authorization: str, section: str) -> int | None:
    from .db import SessionLocal
    from .security import decode_access
    db = SessionLocal()
    try:
        try: u = db.get(M.User, decode_access(authorization[7:].strip()).get("sub"))
        except Exception: return None
        return too_young(db, u, section)
    finally: db.close()


class SectionAgeMiddleware:
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and (sec := section_of(route_path(scope))):
            auth = dict(scope.get("headers") or []).get(b"authorization", b"").decode("latin-1")
            if auth.lower().startswith("bearer "):
                from starlette.concurrency import run_in_threadpool
                if await run_in_threadpool(_on_anywhere) and (least := await run_in_threadpool(_blocked, auth, sec)):
                    from fastapi.responses import JSONResponse
                    await JSONResponse({"detail": f"This part of LoopVib is for people {least} and older", "code": "section_age", "section": sec},
                                       status_code=403, headers={"X-Error-Code": "section_age"})(scope, receive, send)
                    return
        await self.app(scope, receive, send)
