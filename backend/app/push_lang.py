"""L305 push notifications in the person's own language (features.pushInLanguage, OFF).
A push says what LoopVib wrote in English. While this switch AND languagePacks are on, and the person's app language has a pack a native
speaker REVIEWED (meta.reviewed true; machine drafts never), a title or body that matches an English line in that pack's "push" section is sent
in that language. Anything without an entry (names, message text, a line not yet translated) stays as it was: nothing is machine-translated here
and no outside service is called."""
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

# Kinds whose body can be words a person wrote (a message, comment, reply, status): only the title is ever swapped, never the body.
PERSON_TEXT = {"message", "mention", "ping", "town", "status", "comment", "reaction", "blink", "post", "addon"}

BASE["features"].setdefault("pushInLanguage", False); META["pushInLanguage"] = ("core", "vibeloop2", "normal", ["languagePacks"])


def localise(db: Session, u: M.User, title: str, body: str, kind: str = "") -> tuple[str, str]:
    try: return _localise(db, u, title, body, kind)
    except Exception: return title, body      # a push is never lost to this: English goes out


def _localise(db: Session, u: M.User, title: str, body: str, kind: str) -> tuple[str, str]:
    from .realtime import feature
    lang = ((u.settings or {}).get("lang") or "en").lower()
    if lang == "en" or not feature(db, u, "pushInLanguage") or not feature(db, u, "languagePacks"): return title, body
    from .config_resolver import languages
    if lang not in languages(db)["available"]: return title, body
    from . import i18n_packs
    try: p = i18n_packs.pack(lang)
    except Exception: return title, body
    if (p.get("meta") or {}).get("reviewed") is not True: return title, body
    words = p.get("push") or {}
    return words.get(title, title), (body if kind in PERSON_TEXT else words.get(body, body))
