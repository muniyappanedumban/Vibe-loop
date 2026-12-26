"""Post extras (owner yes 21 Dec, ideas preview): three parts, each its own switch, all OFF; per person through the Feature Center.
  captionLangs   the author writes the caption in more languages; each viewer sees the one in their own language (RAJI drafts, the author checks)
  beforeAfter    a post of exactly two photos shown as one picture with a line to drag between before and after
  festivalFrame  a story or post wears the border of the festival live in the author's state (the staff's theme campaigns), never a paid asset
Stored in kv (ns postx, one row per post), read in one query per feed page (serial.preload_posts). Only the author writes.
  PUT /posts/{pid}/extras {captions?: {lang: text}, layout?: "beforeAfter" | null, frame?: bool}
  GET /me/festival-frame   the frame the author may use now, or null"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

router = APIRouter(tags=["post-extras"])
NS = "postx"; PARTS = ("captionLangs", "beforeAfter", "festivalFrame")
for _k in PARTS + ("lookIcons", "lookCorners", "lookColourSafe", "lookReading", "lookShare", "seenSkip", "staffBuild", "homeArrange", "recentOpened", "cartSaveLater", "adminSavedFilters", "unsavedMore"): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("glow", "vibeloop7", "normal", []))
# UX lane 1 (vibeloop8, owner yes 26 Dec): app-only parts, each its own switch, OFF; the app reads features.<key> === true
#   keptPlace: Notifications, Search and shop lists keep their filters, words and scroll · lookDensity: Comfortable/Compact spacing
#   lessMotion: one Less motion choice for the person · noticeSides: Glow and Hush tabs on Pings · noticeGone: a ping whose page is gone says so
#   newMark: a small NEW mark on new parts, shown once
for _k in ("keptPlace", "lookDensity", "lessMotion", "noticeSides", "noticeGone", "newMark"): BASE["features"].setdefault(_k, False); META[_k] = ("both", "vibeloop8", "normal", [])
LANGS = {"en", "hi", "ta", "te", "kn", "ml", "mr", "bn", "gu", "pa", "or", "ur", "as"}

def _on(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def extras(db: Session, ids: list[str]) -> dict[str, dict]:
    return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids))) if isinstance(r.value, dict)} if ids else {}

def shown(db: Session, me: M.User | None, p: M.Post, x: dict | None) -> dict:
    """What the viewer gets: the caption in their language, the layout, the frame. A part switched off for this viewer is left out."""
    if not x or me is None: return {}
    out = {}
    if x.get("captions") and _on(db, me, "captionLangs"):
        lang = str((me.settings or {}).get("lang") or (me.profile or {}).get("lang") or "en")[:2]
        if t := x["captions"].get(lang): out["captionLang"], out["captionShown"] = lang, t
        out["captionLangs"] = sorted(x["captions"])
    if x.get("layout") == "beforeAfter" and _on(db, me, "beforeAfter") and len(p.media or []) == 2: out["layout"] = "beforeAfter"
    if x.get("frame") and _on(db, me, "festivalFrame"): out["frame"] = x["frame"]
    if x.get("place") and _on(db, me, "placeCard"): out["place"] = x["place"]      # vl5 profile_post_more.put_place
    return out

def festival_now(db: Session, u: M.User) -> dict | None:
    from . import config_resolver as R
    camps = (R.kv(db, "appcfg", "themeCampaigns") or {}).get("items", [])
    c = R.active_campaign(camps, R.zone_for("IN", R.zones(db), u.state or ""), None)
    from .festival_looks import current      # no theme made by hand: the day's own festival, while festivalLooks is on
    from .realtime import feature
    f = current(db, u)
    if c and (not feature(db, u, "festivalLooks") or f and f.get("hand")): return {"key": c["key"], "name": c.get("name") or c["key"], "endAt": c["endAt"], "colors": (c.get("theme") or {}).get("colors") or {}}
    return {"key": f["id"], "name": f["name"], "endAt": f["endAt"], "colors": {"accent": f["colors"][0], "second": f["colors"][1]}, "art": f["art"], "pat": f["pat"], "frame": f["frame"]} if f else None

@router.get("/me/festival-frame")
def my_frame(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "festivalFrame"): raise HTTPException(404, "Not found")
    return {"frame": festival_now(db, u)}

class ExtrasIn(BaseModel):
    captions: dict[str, str] | None = Field(None, max_length=6); layout: str | None = Field(None, pattern=r"^beforeAfter$"); frame: bool | None = None

@router.put("/posts/{pid}/extras")
def put_extras(pid: str, b: ExtrasIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    from .kvutil import kv_lock
    r = kv_lock(db, NS, p.id); v = dict(r.value or {})
    if b.captions is not None:
        if not _on(db, u, "captionLangs"): raise HTTPException(404, "Not found")
        bad = [k for k in b.captions if k not in LANGS]
        if bad: raise HTTPException(422, f"Unknown language: {bad[0][:8]}")
        v["captions"] = {k: t.strip()[:2200] for k, t in b.captions.items() if t.strip()}
    if "layout" in b.model_fields_set:
        if b.layout and not _on(db, u, "beforeAfter"): raise HTTPException(404, "Not found")
        if b.layout and len(p.media or []) != 2: raise HTTPException(422, "Before and after needs exactly two photos")
        v["layout"] = b.layout
    if b.frame is not None:
        if not _on(db, u, "festivalFrame"): raise HTTPException(404, "Not found")
        f = festival_now(db, u) if b.frame else None
        if b.frame and not f: raise HTTPException(409, "No festival in your state right now")
        v["frame"] = f
    r.value = v; db.commit(); return {"ok": True, **shown(db, u, p, v)}
