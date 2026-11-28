"""Public website admin control (owner 28 Nov: "entire website admin OFF completely, don't show others").

  GET  /admin/site/settings    config.read  — current settings + the last 10 versions
  PUT  /admin/site/settings    config.write — partial update, validated, audited, previous version kept
  POST /admin/site/rollback    config.write — restore the previous version, audited

Settings (KV site/settings):
  enabled     master switch for the whole public website (/_site). OFF = every page answers 503 with only a
              maintenance notice: no nav, no search, no member content, no sitemap. App-link files
              (/.well-known/assetlinks.json), the manifest and the logo stay so installed apps keep working.
  keepLegal   while the site is OFF, still serve Privacy / Terms / Delete-account (Google Play requires a reachable
              deletion page). Default on; the owner can switch it off too.
  message     maintenance text shown while OFF (plain text, ≤ 300 chars, escaped on output).
  sections    per-section switches. OFF = the route answers 404 "not available" and every link to it (nav, footer,
              sitemap, search box, tags) disappears.
  show        what a post / profile page shows: counts, video, related Drops, share links, report link, app prompt.

Enforced by the server (public_site.GateRoute), never only by hiding links."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
CFG = perm("config")
SECTIONS = ("glow", "hush", "features", "safety", "about", "help", "blog", "legal", "search", "profiles", "posts",
            "explore", "local", "creators", "mood")
# V2 spec 0.3: new optional features start OFF until the owner switches them on (glow.discovery, glow.local, creators, glow.discovery.mood)
NEW_OFF = ("explore", "local", "creators", "mood")
SHOW = ("counts", "video", "related", "share", "report", "appPrompt")
DEFAULT_MESSAGE = "The VibeLoop website is switched off for maintenance. Please check back soon."
DEFAULTS = {"enabled": True, "keepLegal": True, "message": DEFAULT_MESSAGE,
            "sections": {k: k not in NEW_OFF for k in SECTIONS}, "show": {k: True for k in SHOW}}
HISTORY = 10


def _merge(v: dict | None) -> dict:
    v = v or {}
    return {"enabled": bool(v.get("enabled", True)), "keepLegal": bool(v.get("keepLegal", True)),
            "message": str(v.get("message") or DEFAULT_MESSAGE)[:300],
            "sections": {k: bool((v.get("sections") or {}).get(k, k not in NEW_OFF)) for k in SECTIONS},
            "show": {k: bool((v.get("show") or {}).get(k, True)) for k in SHOW}}


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("site", "settings")); return _merge(r.value if r else None)


def _history(db: Session) -> list:
    r = db.get(M.KV, ("site", "history")); return list((r.value or {}).get("items", [])) if r else []


def _save(db: Session, new: dict, who: str, action: str, detail: str):
    import time
    old = settings(db)
    db.merge(M.KV(ns="site", key="history", value={"items": ([{"at": int(time.time() * 1000), "by": who, "value": old}] + _history(db))[:HISTORY]}))
    db.merge(M.KV(ns="site", key="settings", value=new))
    audit(db, who, action, detail[:300]); db.commit()


def _view(db: Session) -> dict:
    return {**settings(db), "sectionKeys": list(SECTIONS), "showKeys": list(SHOW),
            "history": [{"at": h["at"], "by": h["by"], "enabled": h["value"].get("enabled", True)} for h in _history(db)]}


@router.get("/admin/site/settings")
def get_settings(a: M.User = Depends(CFG), db: Session = Depends(get_db)): return _view(db)


@router.put("/admin/site/settings")
def put_settings(b: dict, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    s = settings(db)
    for k, v in b.items():
        if k in ("enabled", "keepLegal"):
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
            s[k] = v
        elif k == "message":
            if not isinstance(v, str) or not 1 <= len(v.strip()) <= 300: raise HTTPException(400, "message is 1–300 characters")
            s[k] = v.strip()
        elif k in ("sections", "show"):
            keys = SECTIONS if k == "sections" else SHOW
            if not isinstance(v, dict) or any(x not in keys or not isinstance(y, bool) for x, y in v.items()):
                raise HTTPException(400, f"{k}: {{key: true/false}} for {', '.join(keys)}")
            s[k] = {**s[k], **v}
        else: raise HTTPException(400, f"Unknown setting: {k}")
    _save(db, s, a.handle, "site.settings", str(b)); return _view(db)


@router.post("/admin/site/rollback")
def rollback(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    h = _history(db)
    if not h: raise HTTPException(409, "Nothing to roll back to")
    prev = _merge(h[0]["value"])
    _save(db, prev, a.handle, "site.rollback", f"restored version from {h[0]['by']}")
    db.merge(M.KV(ns="site", key="history", value={"items": h[1:]})); db.commit()  # the restored version leaves the list
    return _view(db)
