"""L1151 Language Pulse (features.languagePulse, OFF): browse public posts by the language they are written in.

posts.lang is set once at create time from the text's writing system (text_script.script_lang; rule-based, no AI).
Scripts, not exact languages: Devanagari counts as hi, Arabic script as ur, Latin letters as en. Older posts have no lang.
GET /discover/by-language?lang=<code>&before=<cursor>&limit=<1..50> pages newest first on ix_posts_lang_at with the
Glow feed's own filters (routes_ranking._base + keyset_page: blocks, hidden/removed, scheduled, private accounts,
leaving accounts, Not interested, content preferences)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .text_script import SCRIPTS, script_lang

router = APIRouter()
LANGS = ("en",) + tuple(k for k, _, _ in SCRIPTS)   # every code here has an app language pack (i18n_packs) or is English
LIMIT_MAX = 50


def detect(text: str | None) -> str | None:
    k = script_lang(text or "")
    k = "en" if k == "latin" else k
    return k if k in LANGS else None


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "languagePulse"): raise HTTPException(403, "Language Pulse is turned off")


@router.get("/discover/by-language")
def by_language(lang: str = Query(..., max_length=8), before: str | None = Query(None, max_length=400), limit: int = Query(20, ge=1, le=LIMIT_MAX),
                u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if lang not in LANGS: raise HTTPException(400, "Pick a language from the list")
    from . import ranking as RK
    from .routes_ranking import _base, keyset_page, dec
    from .serial import posts_json
    q = _base(db, u).where(M.Post.lang == lang, M.Post.audience == "public")
    ctx = RK.user_context(db, u, RK.get_config(db))
    page, nxt = keyset_page(db, u, q, dec(before) if before else {}, limit, ctx)
    return {"lang": lang, "items": posts_json(db, page, u), "next": nxt, "langs": list(LANGS)}
