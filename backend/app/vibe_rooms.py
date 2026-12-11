"""R167.14 VibeRooms (tab vibeloop9 server; tab vibeloop2 the Hush room screens): themed rooms as ONE layer over the rooms that exist —
group rooms and room templates (routes_groups), always-on voice rooms and the stage (group_stage), Hood rooms. No new room engine.

A theme = {id, name, mark (a VL_* id from data/vibemarks.json), colours {bg, fg}, rules {slowModeSec, onlyAdminsPost, voiceRoom, stage}}.
The admin keeps the list (kv "vibeRooms"/"themes", config permission, audited). A group's owner or admins apply one: its rules are written
into the group's existing settings in one step (_g.slowModeSec, _g.onlyAdminsPost, _g.voiceRoom), and _g.theme names it for the screens;
"stage" is stored as the group's default for new calls (_g.stageDefault). Applying needs features.vibeRooms, asked through
feature_center.may, so the admin's targeting and the person's own "off" both count. OFF by default."""
import re
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("vibeRooms", False); META["vibeRooms"] = ("core", "vibeloop9", "normal", [])
router = APIRouter()
STAFF = perm("config")
NS, KEY, MAX_THEMES = "vibeRooms", "themes", 40
ID = re.compile(r"^[a-z0-9-]{2,24}$"); COLOUR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _may(db: Session, u: M.User) -> bool:
    from .feature_center import may
    return may(db, u, "vibeRooms")


def themes(db: Session) -> list[dict]:
    r = db.get(M.KV, (NS, KEY)); return list((r.value or {}).get("items", [])) if r else []


def _clean(t: dict) -> dict:
    from .routes_groups import SLOW
    if not isinstance(t, dict) or not ID.match(str(t.get("id") or "")): raise HTTPException(400, "Each theme needs an id (a-z, 0-9, -, 2-24)")
    name = " ".join(str(t.get("name") or "").split())
    if not 2 <= len(name) <= 40: raise HTTPException(400, "A theme's name is 2-40 characters")
    mark = str(t.get("mark") or "")
    if mark and not re.match(r"^VL_[A-Z0-9_]{2,60}$", mark): raise HTTPException(400, "mark must be a VL_* id from the mark library")
    col = t.get("colours") or {}
    if any(k not in ("bg", "fg") or not COLOUR.match(str(v)) for k, v in col.items()): raise HTTPException(400, "colours are {bg, fg} as #RRGGBB")
    r = t.get("rules") or {}
    if (s := r.get("slowModeSec", 0)) not in SLOW: raise HTTPException(400, f"slowModeSec is one of {list(SLOW)}")
    return {"id": t["id"], "name": name, "mark": mark or None, "colours": {k: str(v) for k, v in col.items()},
            "rules": {"slowModeSec": s, "onlyAdminsPost": bool(r.get("onlyAdminsPost")), "voiceRoom": bool(r.get("voiceRoom")), "stage": bool(r.get("stage"))}}


@router.get("/admin/vibe-rooms/themes")
def admin_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {"items": themes(db)}


@router.put("/admin/vibe-rooms/themes")
def admin_put(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    items = b.get("items")
    if not isinstance(items, list) or len(items) > MAX_THEMES: raise HTTPException(400, f"items: up to {MAX_THEMES} themes")
    clean = [_clean(t) for t in items]
    if len({t["id"] for t in clean}) != len(clean): raise HTTPException(400, "Theme ids must differ")
    db.merge(M.KV(ns=NS, key=KEY, value={"items": clean})); audit(db, a.handle, "vibe_rooms.themes", f"{len(clean)} themes"); db.commit()
    return {"items": clean}


@router.get("/vibe-rooms/themes")
def list_themes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _may(db, u): raise HTTPException(404, "Not available")
    return {"items": themes(db)}


@router.put("/conv/{cid}/theme")
def apply(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"theme": id | null}: the group's owner or admins. null takes the theme name away and leaves the rules as they are now."""
    if not _may(db, u): raise HTTPException(404, "Not available")
    from .routes_groups import group, need_admin, save, changed
    c = group(db, cid, u); need_admin(c, u); g = dict((c.state or {}).get("_g") or {}); tid = b.get("theme")
    if tid is None:
        g.pop("theme", None); save(c, g); changed(db, c, u, f"{u.name} took the group's theme away"); return {"theme": None}
    t = next((x for x in themes(db) if x["id"] == tid), None)
    if not t: raise HTTPException(404, "No such theme")
    r = t["rules"]; g.update({"theme": t["id"], "slowModeSec": r["slowModeSec"], "onlyAdminsPost": r["onlyAdminsPost"], "stageDefault": r["stage"]})
    from .realtime import feature
    if feature(db, u, "voiceRooms"): g["voiceRoom"] = r["voiceRoom"]      # only where voice rooms are on; otherwise the group keeps what it had
    save(c, g); changed(db, c, u, f"{u.name} set the room theme {t['name']}")
    return {"theme": t, "applied": {k: g.get(k) for k in ("slowModeSec", "onlyAdminsPost", "stageDefault", "voiceRoom")}}
