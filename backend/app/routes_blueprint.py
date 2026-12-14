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
    # EM-03-023..058: the rest of the spec's component list. Each is a native renderer in the app (vibeloop2 #307);
    # content cards point at real objects by id (the app loads them with the viewer's own permissions, never inline data).
    "text":        {"body": ("text", True, 1000), "style": ("enum", False, ("body", "small", "title", "caption"))},
    "image":       {"src": ("media", True, None), "alt": ("text", True, 200), "action": ("action", False, None)},
    "video":       {"src": ("media", True, None), "caption": ("text", False, 200), "autoplay": ("bool", False, None)},
    "audio":       {"src": ("media", True, None), "title": ("text", True, 80)},
    "iconButton":  {"icon": ("icon", True, None), "label": ("text", True, 40), "action": ("action", True, None)},
    "profileCard": {"handle": ("handle", True, None)},
    "contentCard": {"postId": ("ref", True, None)},
    "storyCard":   {"userHandle": ("handle", True, None)},
    "reelCard":    {"postId": ("ref", True, None)},
    "adCard":      {"slot": ("enum", True, ("feed", "explore", "flicks"))},          # Glow only: Hush stays ad-free
    "businessCard": {"brandId": ("ref", True, None)},
    "jobCard":     {"jobId": ("ref", True, None)},
    "grid":        {"source": ("enum", True, ("explore", "creators", "hoods", "festcraft")), "columns": ("int", False, (2, 4))},
    "list":        {"source": ("enum", True, ("notifications", "following", "hoods", "channels", "saved")), "limit": ("int", False, (3, 50))},
    "searchBar":   {"placeholder": ("text", False, 60), "scope": ("enum", False, ("all", "people", "posts", "tags", "hoods", "sounds"))},
    "filters":     {"options": ("labels", True, 8)},
    "tabs":        {"options": ("labels", True, 6)},
    "footer":      {"text": ("text", True, 200)},
    "bottomSheet": {"title": ("text", True, 80), "body": ("text", False, 400), "buttons": ("buttons", False, 3)},
    "dialog":      {"title": ("text", True, 80), "body": ("text", True, 400), "confirm": ("text", False, 30), "action": ("action", False, None)},
    "toast":       {"text": ("text", True, 120), "tone": ("enum", False, ("info", "success", "warning"))},
    "badge":       {"text": ("text", True, 20), "tone": ("enum", False, ("info", "success", "warning", "brand"))},
    "progress":    {"label": ("text", False, 60), "value": ("int", True, (0, 100))},
    "leadForm":    {"formId": ("ref", True, None)},                                  # input forms = a published lead form (#269)
    "expandable":  {"title": ("text", True, 80), "body": ("text", True, 1000)},
    "fab":         {"icon": ("icon", True, None), "label": ("text", True, 40), "action": ("action", True, None)},
    "helpWidget":  {"topic": ("text", True, 60)},
    "skeleton":    {"rows": ("int", True, (1, 12))},
    "offline":     {"title": ("text", True, 80), "body": ("text", False, 240)},
}
GLOW_ONLY = {"adCard", "businessCard", "jobCard"}   # owner decision: no ads or business promotion inside Hush
REF_RX = re.compile(r"^[A-Za-z0-9_-]{2,40}$")   # real ids include short seeded ones like p9
HANDLE_RX = re.compile(r"^@?[a-z0-9._]{3,30}$")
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

SCREEN_KEYS = {"sections", "theme", "title", "description", "access", "errors", "minAppVersion"}
VERSION_RX = re.compile(r"^\d{1,3}\.\d{1,3}\.\d{1,4}$")

def validate_spec(spec: dict, platform: str | None = None) -> dict:
    """Returns a clean copy; raises 400 naming the first problem. Unknown keys are refused, not dropped silently.
    Screen level (EM-03-007/008/010/017/019/068): title, description, theme.background, access {minAge, signedIn},
    error messages by code, and the oldest app version that may render this layout (older apps keep the built-in screen)."""
    if not isinstance(spec, dict) or set(spec) - SCREEN_KEYS: raise HTTPException(400, f"spec keys: {sorted(SCREEN_KEYS)}")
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
        if platform == "hush" and comp in GLOW_ONLY: raise HTTPException(400, f"{path}: {comp} is Glow only — Hush has no ads or business promotion")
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
            elif typ == "bool":
                if not isinstance(v, bool): raise HTTPException(400, f"{p}: true or false")
                clean[k] = v
            elif typ == "ref":
                if not isinstance(v, str) or not REF_RX.match(v): raise HTTPException(400, f"{p}: an id")
                clean[k] = v
            elif typ == "handle":
                if not isinstance(v, str) or not HANDLE_RX.match(v.lower()): raise HTTPException(400, f"{p}: an @handle")
                clean[k] = "@" + v.lower().lstrip("@")
            elif typ == "labels":
                if not isinstance(v, list) or not 1 <= len(v) <= extra or any(not isinstance(x, str) or not 1 <= len(x.strip()) <= 30 or "<" in x for x in v): raise HTTPException(400, f"{p}: 1–{extra} labels, 30 characters each")
                if len({x.strip().lower() for x in v}) != len(v): raise HTTPException(400, f"{p}: labels must be different")
                clean[k] = [x.strip() for x in v]
            elif typ == "buttons":
                if not isinstance(v, list) or not 1 <= len(v) <= extra: raise HTTPException(400, f"{p}: 1–{extra} buttons")
                clean[k] = []
                for j, btn in enumerate(v):
                    if not isinstance(btn, dict) or not isinstance(btn.get("label"), str) or not 1 <= len(btn["label"].strip()) <= 30: raise HTTPException(400, f"{p}[{j}]: label 1–30 characters")
                    clean[k].append({"label": btn["label"].strip(), "action": _action(btn.get("action"), f"{p}[{j}]")})
        out.append({"id": sid, "component": comp, "props": clean, "visible": s.get("visible", True) is not False})
    theme = spec.get("theme") or {}
    if not isinstance(theme, dict) or set(theme) - {"accent", "background"} or any(not re.match(COLOR, str(v)) for v in theme.values()): raise HTTPException(400, "theme: accent/background colours only")
    res = {"sections": out, **({"theme": theme} if theme else {})}
    for k, n in (("title", 60), ("description", 240)):
        if (v := spec.get(k)) is not None:
            if not isinstance(v, str) or not v.strip() or len(v) > n or "<" in v: raise HTTPException(400, f"{k}: text up to {n} characters, no markup")
            res[k] = v.strip()
    if (acc := spec.get("access")) is not None:
        if not isinstance(acc, dict) or set(acc) - {"minAge", "signedIn"}: raise HTTPException(400, "access: minAge and/or signedIn")
        if "minAge" in acc and acc["minAge"] not in (13, 16, 18): raise HTTPException(400, "access.minAge: 13, 16 or 18")
        if "signedIn" in acc and not isinstance(acc["signedIn"], bool): raise HTTPException(400, "access.signedIn: true or false")
        res["access"] = dict(acc)
    if (errs := spec.get("errors")) is not None:
        if not isinstance(errs, dict) or len(errs) > 10 or any(k not in ("offline", "timeout", "notFound", "forbidden", "server") or not isinstance(v, str) or not 1 <= len(v.strip()) <= 160 or "<" in v for k, v in errs.items()):
            raise HTTPException(400, "errors: up to 10 of offline/timeout/notFound/forbidden/server, 160 characters each")
        res["errors"] = {k: v.strip() for k, v in errs.items()}
    if (mv := spec.get("minAppVersion")) is not None:
        if not isinstance(mv, str) or not VERSION_RX.match(mv): raise HTTPException(400, "minAppVersion: like 1.4.0")
        res["minAppVersion"] = mv
    return res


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

@router.get("/admin/blueprint/components")
def components(a: M.User = Depends(CFG)):
    """What the visual editor offers: every block and its fields."""
    return {k: {"glowOnly": k in GLOW_ONLY, "props": {p: {"type": t, "required": req, "extra": x} for p, (t, req, x) in v.items()}} for k, v in COMPONENTS.items()}

@router.post("/admin/blueprint/validate")
def validate(b: DraftIn, a: M.User = Depends(CFG)):
    return {"ok": True, "spec": validate_spec(b.spec, b.platform)}

@router.post("/admin/blueprint")
def create_draft(b: DraftIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    spec = validate_spec(b.spec, b.platform)
    v = (db.scalar(select(func.max(Layout.version)).where(Layout.screen == b.screen, Layout.platform == b.platform)) or 0) + 1
    x = Layout(screen=b.screen, platform=b.platform, version=v, spec=spec, note=b.note, created_by=a.id)
    db.add(x); db.flush(); audit(db, a.handle, "blueprint.draft", f"{x.screen}/{x.platform} v{v}"); db.commit(); return _json(x)

@router.get("/admin/blueprint")
def history(screen: str = Query(pattern=SCREEN_RX.pattern), platform: Literal["hush", "glow"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    return [_json(x) for x in db.scalars(select(Layout).where(Layout.screen == screen, Layout.platform == platform).order_by(Layout.version.desc()).limit(100))]

class PublishIn(BaseModel):
    publishAt: int | None = None; rolloutPct: int = Field(default=100, ge=0, le=100); rolloutUsers: list[str] = Field(default_factory=list, max_length=500)
    testers: bool = False   # add the internal testing accounts (PUT /admin/blueprint/testers) to rolloutUsers

@router.post("/admin/blueprint/{lid}/publish")
def publish(lid: str, b: PublishIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    x = db.get(Layout, lid)
    if not x: raise HTTPException(404, "Layout not found")
    if x.status not in ("draft", "scheduled"): raise HTTPException(409, f"This version is {x.status}")
    if x.created_by == a.id: raise HTTPException(403, "Another staff member must publish this (two-person rule)")
    if b.publishAt is not None and b.publishAt <= now_ms(): raise HTTPException(400, "publishAt must be in the future")
    users = sorted(set(b.rolloutUsers) | (set(testers(db)) if b.testers else set()))
    x.rollout_pct, x.rollout_users, x.publish_at, x.published_by = b.rolloutPct, users, b.publishAt, a.id
    x.status = "scheduled" if b.publishAt else "published"
    from .media_publish import files_in, goes_live
    for f in files_in(x.spec): goes_live(db, f, x.created_by, "A picture in this layout")      # the maker's own files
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

# ---------- EM-03-064 internal testers, EM-03-069..071 last-known-good + emergency rollback, EM-03-061..063 promotion ----------
def testers(db: Session) -> list[str]:
    r = db.get(M.KV, ("blueprint", "testers")); return list(((r.value if r else None) or {}).get("users", []))

class TestersIn(BaseModel): users: list[str] = Field(max_length=200)

@router.put("/admin/blueprint/testers")
def put_testers(b: TestersIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """Internal testing accounts: a version published with rolloutPct=0 and testers=true reaches only these users."""
    ids = sorted({x for x in b.users if re.match(r"^[\w-]{2,40}$", x)})
    known = set(db.scalars(select(M.User.id).where(M.User.id.in_(ids or [""]))))
    if (miss := [x for x in ids if x not in known]): raise HTTPException(400, f"Unknown users: {miss[:5]}")
    r = db.get(M.KV, ("blueprint", "testers"))
    if r: r.value = {"users": ids}
    else: db.add(M.KV(ns="blueprint", key="testers", value={"users": ids}))
    audit(db, a.handle, "blueprint.testers", str(len(ids))); db.commit(); return {"users": ids}

@router.get("/admin/blueprint/testers")
def get_testers(a: M.User = Depends(CFG), db: Session = Depends(get_db)): return {"users": testers(db)}

@router.post("/admin/blueprint/rollback")
def emergency_rollback(screen: str = Query(pattern=SCREEN_RX.pattern), platform: Literal["hush", "glow"] = "glow",
                       reason: str = Query(min_length=5, max_length=200), a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """One person, immediately (it only ever goes backwards): every live or scheduled version newer than the
    last-known-good one is archived, so everyone falls back to it, or to the app's built-in screen if there is none."""
    rows = db.scalars(select(Layout).where(Layout.screen == screen, Layout.platform == platform, Layout.status.in_(("published", "scheduled")))
                      .order_by(Layout.version.desc())).all()
    lkg = next((x for x in rows if x.status == "published" and x.note.startswith("lkg")), None)
    gone = [x for x in rows if not lkg or x.version > lkg.version]
    if not lkg and rows: gone = [rows[0]]    # no marked good version: drop only the newest live one
    for x in gone: x.status = "archived"
    audit(db, a.handle, "blueprint.emergency_rollback", f"{screen}/{platform} archived {[x.version for x in gone]} -> {lkg.version if lkg else 'previous'}: {reason}")
    db.commit()
    now_live = resolve(db, screen, platform, "usr_rollback_probe")
    return {"archived": [x.version for x in gone], "lastKnownGood": lkg.version if lkg else None, "liveForEveryoneNow": now_live.version if now_live and now_live.rollout_pct >= 100 else None}

@router.post("/admin/blueprint/{lid}/mark-good")
def mark_good(lid: str, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """Last-known-good: mark a published version that has been healthy in production; emergency rollback returns here."""
    x = db.get(Layout, lid)
    if not x or x.status != "published": raise HTTPException(409, "Only a published version can be last-known-good")
    for o in db.scalars(select(Layout).where(Layout.screen == x.screen, Layout.platform == x.platform, Layout.note.like("lkg%"))):
        o.note = o.note[3:].lstrip(" ·")
    x.note = ("lkg · " + x.note)[:200]; audit(db, a.handle, "blueprint.mark_good", f"{x.screen}/{x.platform} v{x.version}"); db.commit(); return _json(x)

@router.get("/admin/blueprint/export")
def export(screen: str = Query(pattern=SCREEN_RX.pattern), platform: Literal["hush", "glow"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """Promote dev -> staging -> prod: export the newest live spec here, import it as a draft in the next environment
    (it is validated again there and still needs a second person to publish)."""
    x = resolve(db, screen, platform, "usr_export_probe") or db.scalar(select(Layout).where(Layout.screen == screen, Layout.platform == platform).order_by(Layout.version.desc()))
    if not x: raise HTTPException(404, "Nothing to export")
    return {"format": "vibeloop.blueprint/1", "screen": x.screen, "platform": x.platform, "sourceVersion": x.version, "spec": x.spec}

class ImportIn(BaseModel):
    format: Literal["vibeloop.blueprint/1"]; screen: str = Field(pattern=SCREEN_RX.pattern); platform: Literal["hush", "glow"]; sourceVersion: int = 0; spec: dict

@router.post("/admin/blueprint/import")
def import_layout(b: ImportIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    spec = validate_spec(b.spec, b.platform)
    v = (db.scalar(select(func.max(Layout.version)).where(Layout.screen == b.screen, Layout.platform == b.platform)) or 0) + 1
    x = Layout(screen=b.screen, platform=b.platform, version=v, spec=spec, note=f"imported (source v{b.sourceVersion})", created_by=a.id)
    db.add(x); db.flush(); audit(db, a.handle, "blueprint.import", f"{b.screen}/{b.platform} v{v}"); db.commit(); return _json(x)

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
def screen_for_me(screen: str, platform: Literal["hush", "glow"] = "glow", appVersion: str | None = Query(None, max_length=20),
                  u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The layout for this user, or null = keep the app's built-in screen. Null too when the layout needs a newer app
    (minAppVersion; an app that doesn't say its version is treated as too old) or the user is under access.minAge."""
    from .realtime import feature
    if not SCREEN_RX.match(screen): raise HTTPException(404, "No such screen")
    if not feature(db, u, "blueprint"): return {"layout": None}
    x = resolve(db, screen, platform, u.id)
    if x and not _allowed_for(x.spec, u, appVersion): x = None
    return {"layout": {"id": x.id, "version": x.version, "spec": x.spec} if x else None, "components": sorted(COMPONENTS)}

def _ver(v: str) -> tuple:
    return tuple(int(p) for p in v.split(".")) if v and VERSION_RX.match(v) else (0, 0, 0)

def _allowed_for(spec: dict, u: M.User, app_version: str | None) -> bool:
    if (mv := spec.get("minAppVersion")) and _ver(app_version or "") < _ver(mv): return False
    min_age = (spec.get("access") or {}).get("minAge")
    if min_age:
        prof = u.profile or {}      # L1478: from the birth date only; no birth date = not known to be old enough (never assumed)
        from .adult import birth_of
        from .routes_trust import age_of
        b = birth_of(u)
        if prof.get("teen") or b is None or age_of(b) < min_age: return False
    return True
