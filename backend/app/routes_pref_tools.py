"""CAT10K preference tools (vibeloop4):
  M098.A06 Autoplay · A07 Feed density          GET/PUT /me/media-prefs {autoplay, density: comfortable|compact} (VideoClip, PostCard)
  M098.A10 Preference export (also M095.A03, M091.A06)  GET /me/preferences/export — one JSON of every preference we keep
  M097.A05 Time format · M097.A09 Clipboard timeout   GET/PUT /me/format-prefs {timeFormat: auto|12h|24h, clipboardClearSec: 0|30|60|120}
  M100.A09 Reset notifications                  POST /me/notifications/reset — push categories, quiet hours and per-activity
                                                switches back to defaults (other people's features keep their own keys)
Stored in User.settings (media), existing stores are read, never copied. Each behind its catalogue switch.
"""
from typing import Literal
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from . import catalog10k as K

router = APIRouter()
ITEM = {"confetti": K.item_id(87, 3, 1), "density": K.item_id(98, 7, 2), "mediaExport": K.item_id(95, 4, 1), "voice": K.item_id(93, 7, 2), "caption": K.item_id(93, 6, 2), "time": K.item_id(97, 5, 2), "clipboard": K.item_id(97, 9, 2), "autoplay": K.item_id(98, 6, 2), "export": K.item_id(98, 10, 1), "reset": K.item_id(100, 9, 1)}
MEDIA_DEFAULT = {"autoplay": "wifi", "density": "comfortable"}


def media(u: M.User) -> dict: return {**MEDIA_DEFAULT, **((u.settings or {}).get("media") or {})}

class MediaIn(BaseModel):
    autoplay: Literal["always", "wifi", "never"] | None = None; density: Literal["comfortable", "compact"] | None = None

@router.get("/me/media-prefs")
def get_media(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = K.state(db)
    return {**media(u), "available": {"autoplay": K.enabled(st, ITEM["autoplay"], "glow"), "density": K.enabled(st, ITEM["density"], "glow")}}

@router.put("/me/media-prefs")
def put_media(b: MediaIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.autoplay is not None: K.require_on(db, ITEM["autoplay"], "glow")
    if b.density is not None: K.require_on(db, ITEM["density"], "glow")
    u.settings = {**(u.settings or {}), "media": {**media(u), **b.model_dump(exclude_none=True)}}
    db.commit(); return get_media(u, db)

@router.get("/me/preferences/export")
def export(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["export"], "glow")
    s = u.settings or {}
    out = {"exportedAt": M.now_ms(), "account": {"handle": u.handle},
           "notifications": {"push": s.get("push") or {}, "quietHours": s.get("quietHours") or {"on": False}, "activity": s.get("activity") or {}},
           "media": media(u), "format": fmt(u), "accessibility": a11y(u), "privacy": {k: v for k, v in ((u.social or {}).get("privacy") or {}).items()},
           "appearance": {k: s[k] for k in ("theme", "language", "lang") if k in s}}
    try:
        from .routes_wellbeing import prefs_of; out["wellbeing"] = prefs_of(db, u.id)
    except Exception: pass
    try:
        from .content_prefs import ContentPref
        out["contentPreferences"] = [{"module": r.module, "kind": r.kind, "targetType": r.target_type, "target": r.target, "scope": r.scope}
                                     for r in db.scalars(select(ContentPref).where(ContentPref.user_id == u.id))]
    except Exception: out["contentPreferences"] = []
    try:
        from .consents import history; out["consentHistory"] = history(db, u.id)
    except Exception: pass
    audit(db, u.handle, "preferences.export", ""); db.commit()
    return out

@router.post("/me/notifications/reset")
def reset_notifications(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["reset"], "glow")
    s = {k: v for k, v in (u.settings or {}).items() if k not in ("push", "quietHours", "activity")}
    u.settings = s; audit(db, u.handle, "notifications.reset", ""); db.commit()
    from .push import get_push_prefs
    return get_push_prefs(u, db)


FORMAT_DEFAULT = {"timeFormat": "auto", "clipboardClearSec": 60}
def fmt(u: M.User) -> dict: return {**FORMAT_DEFAULT, **((u.settings or {}).get("format") or {})}

class FormatIn(BaseModel):
    timeFormat: Literal["auto", "12h", "24h"] | None = None; clipboardClearSec: Literal[0, 30, 60, 120] | None = None

@router.get("/me/format-prefs")
def get_format(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = K.state(db)
    return {**fmt(u), "available": {"timeFormat": K.enabled(st, ITEM["time"], "glow"), "clipboard": K.enabled(st, ITEM["clipboard"], "glow")}}

@router.put("/me/format-prefs")
def put_format(b: FormatIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.timeFormat is not None: K.require_on(db, ITEM["time"], "glow")
    if b.clipboardClearSec is not None: K.require_on(db, ITEM["clipboard"], "glow")
    u.settings = {**(u.settings or {}), "format": {**fmt(u), **b.model_dump(exclude_none=True)}}
    db.commit(); return get_format(u, db)


# ---------- M093.A07 voice speed · M093.A06 caption background ----------
A11Y_DEFAULT = {"voiceRate": 1.0, "captionBg": "style", "confetti": True}
def a11y(u: M.User) -> dict: return {**A11Y_DEFAULT, **((u.settings or {}).get("a11y") or {})}

class A11yIn(BaseModel):
    voiceRate: Literal[0.75, 1.0, 1.25, 1.5] | None = None; captionBg: Literal["style", "solid", "translucent", "none"] | None = None
    confetti: bool | None = None   # M087.A03 celebration confetti on/off

@router.get("/me/a11y-prefs")
def get_a11y(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = K.state(db)
    return {**a11y(u), "available": {"voiceRate": K.enabled(st, ITEM["voice"], "hush"), "captionBg": K.enabled(st, ITEM["caption"], "glow"), "confetti": K.enabled(st, ITEM["confetti"], "glow")}}

@router.put("/me/a11y-prefs")
def put_a11y(b: A11yIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.voiceRate is not None: K.require_on(db, ITEM["voice"], "hush")
    if b.captionBg is not None: K.require_on(db, ITEM["caption"], "glow")
    if b.confetti is not None: K.require_on(db, ITEM["confetti"], "glow")
    u.settings = {**(u.settings or {}), "a11y": {**a11y(u), **b.model_dump(exclude_none=True)}}
    db.commit(); return get_a11y(u, db)


# ---------- M095.A04 media export selection ----------
@router.get("/me/export/media")
def export_media(kinds: str = "image,video,audio,file", fromMs: int | None = None, toMs: int | None = None,
                 u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Pick which of your own uploads to download: by kind and date range. Snap (view-once) media is never listed.
    Returns links you can open while signed in, with the total size, so you can export in parts."""
    K.require_on(db, ITEM["mediaExport"], "glow")
    from .routes_uploads import ALLOWED
    want = {k.strip() for k in kinds.split(",") if k.strip() in ("image", "video", "audio", "file")}
    if not want: from fastapi import HTTPException; raise HTTPException(400, "Choose image, video, audio or file")
    ext_of = {}
    for ext, (_, mime, _sig) in ALLOWED.items(): ext_of.setdefault(mime, ext)
    q = select(M.MediaFile).where(M.MediaFile.owner_id == u.id, M.MediaFile.kind.in_(want), M.MediaFile.view_once == False)  # noqa: E712
    if fromMs: q = q.where(M.MediaFile.at >= fromMs)
    if toMs: q = q.where(M.MediaFile.at <= toMs)
    rows = db.scalars(q.order_by(M.MediaFile.at.desc()).limit(5000)).all()
    items = [{"url": f"/media/{m.id}.{ext_of.get(m.mime, 'bin')}", "kind": m.kind, "size": m.size, "at": m.at, "name": m.name} for m in rows]
    audit(db, u.handle, "export.media_list", f"{','.join(sorted(want))} {len(items)}"); db.commit()
    return {"count": len(items), "totalBytes": sum(i["size"] for i in items), "items": items, "truncated": len(rows) == 5000}
