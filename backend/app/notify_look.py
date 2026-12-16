"""Owner GO 15 Dec: every notification looks like LoopVib (original logo), says where it is from, and works like WhatsApp/Instagram.
features.notifyLook (OFF) + admin settings notify.* + the person's own settings.notifyLook. Nothing here runs while the feature is off:
push._deliver then sends exactly what it sent before. Forced pushes (security, safety alarms) are never shaped or dropped here.
The logo itself is the app icon (app.json notification icon, next native build); the in-app banner draws the same logo from data.tile."""
from __future__ import annotations

import re

from sqlalchemy import func, select

from . import models as M

PARTS = ["source", "actions", "group", "badge", "privacy"]      # admin notify.parts: which parts may be used at all
KINDS = ["messages", "calls", "social", "money", "location", "account", "default"]      # push.CATEGORY channels (safety_alarms is never switched off)
PRIVACY = ["full", "name", "hidden"]
REPLY_KINDS = {"message", "ping", "town", "status", "mention"}      # a chat push: Reply + Mark read buttons


def source(kind: str, module: str | None) -> str:
    """The label a person sees: Hush, Hush call, Glow, RAJI, Ads Manager, website (else LoopVib)."""
    from .push import CATEGORY, HUSH_NAMED
    m = (module or "").lower()
    if CATEGORY.get(kind) == "calls": return "Hush call"
    if m.startswith(("rji", "raji")): return "RAJI"
    if m.startswith(("ads", "adworks")): return "Ads Manager"
    if m in ("web", "website"): return "website"
    if m == "chat" or kind in HUSH_NAMED - {"orbit"}: return "Hush"
    if m in ("", "social"): return "Glow"
    return "LoopVib"


def why_on(db, u) -> bool:
    """May the notification list show "Why?"? Read from the switches alone: opening the list is not a use of RAJI."""
    from .config_resolver import resolve
    f = resolve(db, u)["features"]
    return all(f.get(k) is True for k in ("notifyLook", "raji01", "rji"))


def why_of(n) -> str:
    """The tag "why did I get this?" explains, for a row of the notification list."""
    from .push import CATEGORY
    return f"{source(n.kind, n.module)}:{'security' if n.kind == 'security' else CATEGORY.get(n.kind, 'account')}:{n.kind}"[:60]


def mine(u) -> dict:
    """The person's own choices; every part OFF until they turn it on (privacy: as the admin set it)."""
    v = ((u.settings or {}).get("notifyLook") or {}) if u is not None else {}
    return v if isinstance(v, dict) else {}


def _admin(db) -> tuple[list, list, str, str]:
    from .user_app import setting
    parts = [p for p in (setting(db, "notify.parts") or []) if p in PARTS]
    kinds = [k for k in (setting(db, "notify.kindsOn") or KINDS) if k in KINDS]
    priv = setting(db, "notify.lockPrivacy") or "full"
    tile = str(setting(db, "notify.logoTile") or "")
    tile = tile if re.fullmatch(r"#[0-9A-Fa-f]{6}", tile) else "#2541B2"      # a wrong colour falls back to LoopVib blue
    return parts, kinds, priv if priv in PRIVACY else "full", tile


def badge(db, uid: str) -> int:
    """Icon badge: unread notices, at most 99 (one indexed count)."""
    n = db.scalar(select(func.count()).select_from(select(M.Notice.id).where(M.Notice.user_id == uid, M.Notice.read == False).limit(100).subquery())) or 0  # noqa: E712
    return min(int(n), 99)


def shape(db, u, kind: str, module: str | None, title: str, body: str, data: dict, force: bool = False):
    """None = send as before. ("drop", why) = the admin or the person switched this kind off. Else (title, body, data, extra Expo fields)."""
    from .push import CATEGORY
    from .realtime import feature
    if force or u is None or not feature(db, u, "notifyLook"): return None
    cat = CATEGORY.get(kind, "account")
    if cat == "account" and kind == "security": return None
    parts, kinds, priv, tile = _admin(db)
    me = mine(u)
    if cat in KINDS and cat not in kinds: return ("drop", "admin_kind_off")
    on = lambda p: p in parts and me.get(p) is True
    src = source(kind, module)
    d = {**(data or {}), "src": src, "tile": tile, "why": f"{src}:{cat}:{kind}"[:60]}      # why: what "why did I get this?" (RAJI / Help) explains
    extra: dict = {}
    if on("source"): extra["subtitle"] = src
    cid = ((data or {}).get("params") or {}).get("id")
    if on("actions") and kind in REPLY_KINDS and isinstance(cid, str): extra["categoryId"] = "vl_chat"
    if on("group") and isinstance(cid, str): extra["threadId"] = cid[:64]
    if on("badge"): extra["badge"] = badge(db, u.id)
    p = me.get("privacy") if "privacy" in parts and me.get("privacy") in PRIVACY else priv      # stricter of the two wins
    p = max(p, priv, key=PRIVACY.index)
    if p == "hidden": title, body = "LoopVib", "New notification"
    elif p == "name": body = {"Hush call": "Incoming call"}.get(src, "New notification")
    return title, body, d, extra


# ── the person's own switches: GET/PATCH /me/notify-look (404 while features.notifyLook is off) ──
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .db import get_db
from .security import current_user

router = APIRouter(tags=["notify-look"])


class LookIn(BaseModel):
    source: bool | None = None; actions: bool | None = None; group: bool | None = None; badge: bool | None = None
    privacy: str | None = None      # each kind ON/OFF for a person is the existing /me/push-prefs


def view(db, u) -> dict:
    parts, kinds, priv, tile = _admin(db); me = mine(u)
    return {"allowed": parts, "kinds": kinds, "adminPrivacy": priv, "tile": tile, **{p: me.get(p) is True for p in PARTS if p != "privacy"},
            "privacy": me.get("privacy") if me.get("privacy") in PRIVACY else priv}


def _on(db, u):
    from .realtime import feature
    if not feature(db, u, "notifyLook"): raise HTTPException(404, "Not available")


@router.get("/me/notify-look")
def get_look(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return view(db, u)


@router.patch("/me/notify-look")
def patch_look(b: LookIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); parts, _k, priv, _t = _admin(db); d = b.model_dump(exclude_unset=True)
    for p in ("source", "actions", "group", "badge"):
        if d.get(p) and p not in parts: raise HTTPException(403, "Switched off by LoopVib")
    if "privacy" in d:
        if d["privacy"] not in PRIVACY: raise HTTPException(400, "privacy must be full, name or hidden")
        if "privacy" not in parts: raise HTTPException(403, "Switched off by LoopVib")
        if PRIVACY.index(d["privacy"]) < PRIVACY.index(priv): raise HTTPException(400, "Can't show more than LoopVib allows")
    from .private_account import fresh_settings; fresh_settings(db, u)      # settings are one JSON, written whole
    s = dict(u.settings or {}); s["notifyLook"] = {**mine(u), **{k: v for k, v in d.items() if v is not None}}; u.settings = s
    db.commit(); return view(db, u)
