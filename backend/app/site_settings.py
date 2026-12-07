"""Public website admin control (owner 28 Nov: "entire website admin OFF completely"; R114 port of bde099f61, made for today's public_site).

  GET  /admin/site/settings    config.read   current settings + who changed them last (10 versions)
  PUT  /admin/site/settings    config.write  partial update, validated, audited, the previous version kept
  POST /admin/site/rollback    config.write  restore the previous version, audited

enabled   the whole public website (/_site). OFF = every page answers 503 with only a maintenance notice: no menu, search or member content.
sections  one switch each. OFF = 404, and every link to it (menu, footer, cards, sitemap, search box) disappears.
message   the notice shown while OFF (plain text, escaped).
Always up, whatever is switched off: privacy, terms and account deletion (the law and Google Play need them), and the app-link files.
Default = everything on, as today. Enforced by the server (public_site.GateRoute), never only by hiding links. Not ported: the old branch's
designs, display switches and discovery pages (they belong to a redesign of the pages themselves)."""
import time
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["site"])
SECTIONS = ("glow", "hush", "features", "safety", "about", "help", "blog", "search", "profiles", "posts")
MESSAGE = "The VibeLoop website is switched off for maintenance. Please check back soon."
HISTORY, CACHE_KEY, CACHE_SEC = 10, "site:settings", 30


def _merge(v: dict | None) -> dict:
    v = v or {}; s = v.get("sections") or {}
    return {"enabled": v.get("enabled", True) is not False, "message": str(v.get("message") or MESSAGE)[:300], "sections": {k: s.get(k, True) is not False for k in SECTIONS}}


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("site", "settings")); return _merge(r.value if r else None)


def current(db: Session) -> dict:
    """For the public pages: one read per 30 s, not one per visitor. A save drops it at once."""
    return cache.get_or_set(CACHE_KEY, CACHE_SEC, lambda: settings(db))


def _history(db: Session) -> list:
    r = db.get(M.KV, ("site", "history")); return list((r.value or {}).get("items", [])) if r else []


def _save(db: Session, new: dict, history: list, who: str, action: str, detail: str) -> dict:
    db.merge(M.KV(ns="site", key="history", value={"items": history[:HISTORY]})); db.merge(M.KV(ns="site", key="settings", value=new))
    audit(db, who, action, detail[:300]); db.commit(); cache.delete(CACHE_KEY); return _view(db)


def _view(db: Session) -> dict:
    return {**settings(db), "sectionKeys": list(SECTIONS), "history": [{"at": h["at"], "by": h["by"], "enabled": h["value"].get("enabled", True)} for h in _history(db)]}


@router.get("/admin/site/settings")
def get_settings(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return _view(db)


@router.put("/admin/site/settings")
def put_settings(b: dict, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    kv_lock(db, "site_lock", "site")      # two admins at once: the second builds on what the first saved
    old = settings(db); s = {**old, "sections": dict(old["sections"])}
    for k, v in b.items():
        if k == "enabled":
            if not isinstance(v, bool): raise HTTPException(400, "enabled must be true or false")
            s[k] = v
        elif k == "message":
            if not isinstance(v, str) or not 1 <= len(v.strip()) <= 300: raise HTTPException(400, "message is 1–300 characters")
            s[k] = v.strip()
        elif k == "sections":
            if not isinstance(v, dict) or any(x not in SECTIONS or not isinstance(y, bool) for x, y in v.items()): raise HTTPException(400, f"sections: {{key: true/false}} for {', '.join(SECTIONS)}")
            s[k].update(v)
        else: raise HTTPException(400, f"Unknown setting: {k}")
    return _save(db, s, [{"at": int(time.time() * 1000), "by": a.handle, "value": old}] + _history(db), a.handle, "site.settings", str(b))


@router.post("/admin/site/rollback")
def rollback(a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    kv_lock(db, "site_lock", "site"); h = _history(db)
    if not h: raise HTTPException(409, "Nothing to roll back to")
    return _save(db, _merge(h[0]["value"]), h[1:], a.handle, "site.rollback", f"restored the version {h[0]['by']} replaced")
