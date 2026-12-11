"""L305 push notifications in the person's own language (features.pushInLanguage, OFF).
A push says what VibeLoop wrote in English. While this switch AND languagePacks are on, and the person's app language has a pack a native
speaker REVIEWED (meta.reviewed true; machine drafts never), a title or body that matches an English line in that pack's "push" section is sent
in that language. Anything without an entry (names, message text, a line not yet translated) stays as it was: nothing is machine-translated here
and no outside service is called."""
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("pushInLanguage", False); META["pushInLanguage"] = ("core", "vibeloop2", "normal", ["languagePacks"])


def localise(db: Session, u: M.User, title: str, body: str) -> tuple[str, str]:
    from .realtime import feature
    lang = ((u.settings or {}).get("lang") or "en").lower()
    if lang == "en" or not feature(db, u, "pushInLanguage") or not feature(db, u, "languagePacks"): return title, body
    from . import i18n_packs
    try: p = i18n_packs.pack(lang)
    except Exception: return title, body
    if (p.get("meta") or {}).get("reviewed") is not True: return title, body
    words = p.get("push") or {}
    return words.get(title, title), words.get(body, body)
