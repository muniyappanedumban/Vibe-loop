"""EM-03 "Blueprint": server-driven screens (owner spec "Master Enterprise" §03, "Master Remaining" §9).

Admins compose a screen from an allowlisted set of native components; the app renders only those components with
typed, validated props. No remote code, no arbitrary HTML, links only to app screens or https URLs.

Lifecycle per screen + platform (hush | glow): draft -> (validate, preview) -> published now or at a scheduled time
-> archived when a newer version publishes. Every version is kept; "restore" republishes an old one as a new version.
Publishing needs a second staff member (the author can't publish their own draft). Rollout: a percentage of users
(stable hash of user id + version) and/or a list of user ids; everyone else keeps the previous published version,
and the app keeps its built-in screen when nothing is published (offline fallback = last-known-good on the device).
Admin switch: features.blueprint (off by default; app ignores layouts when off)."""
import hashlib, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, ForeignKey, JSON, Index, UniqueConstraint, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .models import now_ms, nid
from .security import current_user, audit
from .perms import perm

router = APIRouter()
CFG = perm("config")
SCREEN_RX = re.compile(r"^[A-Z][A-Za-z0-9]{1,40}$")

# Component registry: name -> {prop: (type, required, extra)}. The app has one native renderer per entry.
COLOR = r"^(#[0-9A-Fa-f]{6}|token:[a-z][a-zA-Z0-9]{1,30})$"
COMPONENTS: dict[str, dict[str, tuple]] = {
    "header":   {"title": ("text", True, 60), "subtitle": ("text", False, 120)},
    "banner":   {"title": ("text", True, 80), "body": ("text", False, 240), "image": ("media", False, None), "tone": ("enum", False, ("info", "success", "warning", "brand")), "action": ("action", False, None)},
    "card":     {"title": ("text", True, 80), "body": ("text", False, 400), "icon": ("icon", False, None), "action": ("action", False, None)},
    "buttons":  {"items": ("buttons", True, 4)},
    "feed":     {"source": ("enum", True, ("forYou", "circle", "trending", "fresh", "interest", "local")), "pageSize": ("int", False, (5, 50))},
    "carousel": {"source": ("enum", True, ("creators", "hoods", "sounds", "festcraft")), "title": ("text", False, 60)},
    "empty":    {"title": ("text", True, 80), "body": ("text", False, 240), "action": ("action", False, None)},
    "loading":  {"style": ("enum", True, ("skeleton", "spinner", "shimmer")), "rows": ("int", False, (1, 12))},
    "error":    {"title": ("text", True, 80), "retryLabel": ("text", False, 30)},
    "spacer":   {"size": ("int", True, (4, 64))},
    "divider":  {"color": ("color", False, None)},
}
ICON_RX = re.compile(r"^[a-z][a-z0-9-]{1,30}$")
MEDIA_RX = re.compile(r"^/media/[\w.-]+$")

def _action(a, path: str) -> dict:
    if not isinstance(a, dict) or a.get("type") not in ("navigate", "url"): raise HTTPException(400, f"{path}: action type must be navigate or url")
    if a["type"] == "navigate":
        if not SCREEN_RX.match(str(a.get("screen", ""))): raise HTTPException(400, f"{path}: navigate needs a screen name")
        params = a.get("params") or {}
        if not isinstance(params, dict) or len(params) > 5 or any(not isinstance(v, (str, int)) or len(str(v)) > 60 for v in params.values()): raise HTTPException(400, f"{path}: bad params")
        return {"type": "navigate", "screen": a["screen"], "params": params}
    url = str(a.get("url", ""))
    if not url.startswith("https://") or len(url) > 300 or any(ch in url for ch in ' "<>'): raise HTTPException(400, f"{path}: url must be https")
    return {"type": "url", "url": url}

def validate_spec(spec: dict) -> dict:
    """Returns a clean copy; raises 400 naming the first problem. Unknown keys are refused, not dropped silently."""
    if not isinstance(spec, dict) or set(spec) - {"sections", "theme"}: raise HTTPException(400, "spec has only 'sections' and optional 'theme'")
    secs = spec.get("sections")
    if not isinstance(secs, list) or not 1 <= len(secs) <= 30: raise HTTPException(400, "1 to 30 sections")
    out, ids = [], set()
    for i, s in enumerate(secs):
        path = f"sections[{i}]"
        if not isinstance(s, dict) or set(s) - {"id", "component", "props", "visible"}: raise HTTPException(400, f"{path}: only id, component, props, visible")
        sid = str(s.get("id", ""))
        if not re.match(r"^[a-z0-9_-]{1,32}$", sid) or sid in ids: raise HTTPException(400, f"{path}: id must be unique, a-z 0-9 _ -")
        ids.add(sid); comp = s.get("component")
        if comp not in COMPONENTS: raise HTTPException(400, f"{path}: unknown component {comp!r}")
        props, schema, clean = s.get("props") or {}, COMPONENTS[comp], {}
        if not isinstance(props, dict) or set(props) - set(schema): raise HTTPException(400, f"{path}: unknown props {sorted(set(props) - set(schema))}")
        for k, (typ, req, extra) in schema.items():
            v = props.get(k)
            if v is None:
                if req: raise HTTPException(400, f"{path}.{k} is required")
                continue
            p = f"{path}.{k}"
            if typ == "text":
                if not isinstance(v, str) or not v.strip() or len(v) > extra or "<" in v: raise HTTPException(400, f"{p}: text up to {extra} characters, no markup")
                clean[k] = v.strip()
            elif typ == "enum":
                if v not in extra: raise HTTPException(400, f"{p}: one of {extra}")
                clean[k] = v
            elif typ == "int":
                if not isinstance(v, int) or not extra[0] <= v <= extra[1]: raise HTTPException(400, f"{p}: number {extra[0]}–{extra[1]}")
                clean[k] = v
            elif typ == "icon":
                if not isinstance(v, str) or not ICON_RX.match(v): raise HTTPException(400, f"{p}: icon name")
                clean[k] = v
            elif typ == "media":
                if not isinstance(v, str) or not MEDIA_RX.match(v): raise HTTPException(400, f"{p}: our own /media/ file")
                clean[k] = v
            elif typ == "color":
                if not isinstance(v, str) or not re.match(COLOR, v): raise HTTPException(400, f"{p}: #RRGGBB or token:name")
                clean[k] = v
            elif typ == "action": clean[k] = _action(v, p)
            elif typ == "buttons":
                if not isinstance(v, list) or not 1 <= len(v) <= extra: raise HTTPException(400, f"{p}: 1–{extra} buttons")
                clean[k] = []
                for j, btn in enumerate(v):
                    if not isinstance(btn, dict) or not isinstance(btn.get("label"), str) or not 1 <= len(btn["label"].strip()) <= 30: raise HTTPException(400, f"{p}[{j}]: label 1–30 characters")
                    clean[k].append({"label": btn["label"].strip(), "action": _action(btn.get("action"), f"{p}[{j}]")})
        out.append({"id": sid, "component": comp, "props": clean, "visible": s.get("visible", True) is not False})
    theme = spec.get("theme") or {}
    if not isinstance(theme, dict) or set(theme) - {"accent", "background"} or any(not re.match(COLOR, str(v)) for v in theme.values()): raise HTTPException(400, "theme: accent/background colours only")
    return {"sections": out, **({"theme": theme} if theme else {})}


class Layout(Base):
    __tablename__ = "ui_layouts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ui"))
    screen: Mapped[str] = mapped_column(String(42)); platform: Mapped[str] = mapped_column(String(5))
    version: Mapped[int] = mapped_column(Integer); status: Mapped[str] = mapped_column(String(10), default="draft")   # draft|scheduled|published|archived
    spec: Mapped[dict] = mapped_column(JSON); note: Mapped[str] = mapped_column(String(200), default="")
    rollout_pct: Mapped[int] = mapped_column(Integer, default=100); rollout_users: Mapped[list] = mapped_column(JSON, default=list)
    publish_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id")); published_by: Mapped[str | None] = mapped_column(String(40), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (UniqueConstraint("screen", "platform", "version", name="uq_ui_layouts_version"), Index("ix_ui_layouts_screen", "screen", "platform", "status"))

def _json(x: Layout) -> dict:
    return {"id": x.id, "screen": x.screen, "platform": x.platform, "version": x.version, "status": x.status, "spec": x.spec, "note": x.note,
            "rolloutPct": x.rollout_pct, "rolloutUsers": x.rollout_users, "publishAt": x.publish_at, "createdBy": x.created_by, "publishedBy": x.published_by, "at": x.at}

class DraftIn(BaseModel):
    screen: str = Field(pattern=SCREEN_RX.pattern); platform: Literal["hush", "glow"]; spec: dict; note: str = Field(default="", max_length=200)

@router.post("/admin/blueprint/validate")
def validate(b: DraftIn, a: M.User = Depends(CFG)):
    return {"ok": True, "spec": validate_spec(b.spec)}

@router.post("/admin/blueprint")
def create_draft(b: DraftIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    spec = validate_spec(b.spec)
    v = (db.scalar(select(func.max(Layout.version)).where(Layout.screen == b.screen, Layout.platform == b.platform)) or 0) + 1
    x = Layout(screen=b.screen, platform=b.platform, version=v, spec=spec, note=b.note, created_by=a.id)
    db.add(x); db.flush(); audit(db, a.handle, "blueprint.draft", f"{x.screen}/{x.platform} v{v}"); db.commit(); return _json(x)

@router.get("/admin/blueprint")
def history(screen: str = Query(pattern=SCREEN_RX.pattern), platform: Literal["hush", "glow"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    return [_json(x) for x in db.scalars(select(Layout).where(Layout.screen == screen, Layout.platform == platform).order_by(Layout.version.desc()).limit(100))]

class PublishIn(BaseModel):
    publishAt: int | None = None; rolloutPct: int = Field(default=100, ge=0, le=100); rolloutUsers: list[str] = Field(default_factory=list, max_length=500)

@router.post("/admin/blueprint/{lid}/publish")
def publish(lid: str, b: PublishIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    x = db.get(Layout, lid)
    if not x: raise HTTPException(404, "Layout not found")
    if x.status not in ("draft", "scheduled"): raise HTTPException(409, f"This version is {x.status}")
    if x.created_by == a.id: raise HTTPException(403, "Another staff member must publish this (two-person rule)")
    if b.publishAt is not None and b.publishAt <= now_ms(): raise HTTPException(400, "publishAt must be in the future")
    x.rollout_pct, x.rollout_users, x.publish_at, x.published_by = b.rolloutPct, b.rolloutUsers, b.publishAt, a.id
    x.status = "scheduled" if b.publishAt else "published"
    audit(db, a.handle, "blueprint.publish", f"{x.screen}/{x.platform} v{x.version} {x.status} pct={x.rollout_pct}"); db.commit(); return _json(x)

@router.post("/admin/blueprint/{lid}/restore")
def restore(lid: str, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """Copy an old version into a new draft (history is never rewritten); it still needs a second person to publish."""
    old = db.get(Layout, lid)
    if not old: raise HTTPException(404, "Layout not found")
    v = (db.scalar(select(func.max(Layout.version)).where(Layout.screen == old.screen, Layout.platform == old.platform)) or 0) + 1
    x = Layout(screen=old.screen, platform=old.platform, version=v, spec=old.spec, note=f"restore of v{old.version}", created_by=a.id)
    db.add(x); db.flush(); audit(db, a.handle, "blueprint.restore", f"{x.screen}/{x.platform} v{old.version} -> v{v}"); db.commit(); return _json(x)

@router.post("/admin/blueprint/{lid}/archive")
def archive(lid: str, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    x = db.get(Layout, lid)
    if not x: raise HTTPException(404, "Layout not found")
    x.status = "archived"; audit(db, a.handle, "blueprint.archive", f"{x.screen}/{x.platform} v{x.version}"); db.commit(); return _json(x)

def _in_rollout(x: Layout, uid: str) -> bool:
    """rolloutUsers always get it; everyone else by rolloutPct (0 = selected users only, 100 = everyone)."""
    if uid in (x.rollout_users or []): return True
    if x.rollout_pct >= 100: return True
    if x.rollout_pct <= 0: return False
    return int(hashlib.sha256(f"{x.id}:{uid}".encode()).hexdigest()[:8], 16) % 100 < x.rollout_pct

def resolve(db: Session, screen: str, platform: str, uid: str, now: int | None = None) -> Layout | None:
    """Newest live version this user is in; scheduled versions go live at publishAt. Older live versions are the fallback."""
    now = now or now_ms()
    rows = db.scalars(select(Layout).where(Layout.screen == screen, Layout.platform == platform, Layout.status.in_(("published", "scheduled")))
                      .order_by(Layout.version.desc()).limit(20)).all()
    for x in rows:
        if x.status == "scheduled" and (x.publish_at or 0) > now: continue
        if _in_rollout(x, uid): return x
    return None

@router.get("/admin/blueprint/preview")
def preview(screen: str = Query(pattern=SCREEN_RX.pattern), platform: Literal["hush", "glow"] = "glow", userId: str = Query(max_length=40),
            at: int | None = None, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """What a given user would get at a given time (default now)."""
    x = resolve(db, screen, platform, userId, at)
    return {"layout": _json(x) if x else None}

@router.get("/ui/screens/{screen}")
def screen_for_me(screen: str, platform: Literal["hush", "glow"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not SCREEN_RX.match(screen): raise HTTPException(404, "No such screen")
    if not feature(db, u, "blueprint"): return {"layout": None}
    x = resolve(db, screen, platform, u.id)
    return {"layout": {"id": x.id, "version": x.version, "spec": x.spec} if x else None, "components": sorted(COMPONENTS)}
