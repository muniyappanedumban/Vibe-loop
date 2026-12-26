"""Media rights registry (owner: open-source / copyright-safe media). See docs/media/ASSET_RIGHTS_POLICY.md and
docs/media/ASSET_REGISTRY_SCHEMA.md.

Every library asset the platform offers (library sounds, admin filter presets, stickers, fonts, images) has a rights record.
New records start PENDING_REVIEW; a rights reviewer (not the person who filed it) approves or rejects them. Only APPROVED,
in-term records with in-app permission make an asset selectable (`usable()`), enforced in the Sound library and the
filter presets served in /app-config. Licence rules are checked on approval:
  * NonCommercial licences (CC BY-NC*) are rejected while the platform is commercial (KV rights/settings.platformCommercial,
    default true) and can never carry commercial permission.
  * NoDerivatives licences (CC BY-ND*) are rejected for editing, and for asset types the app edits (sounds are trimmed,
    presets/stickers are composited).
  * Sounds track composition (song-writing/publishing) and recording (master) rights separately; both must be cleared.
Every change is an append-only event in asset_rights_events and in the audit log.
What we ship ourselves is written down in data/shipped_assets.json (backend/scripts/shipped_assets.py); file_shipped() files a record for each line, never approves one, and
notes a new version when the files change. RETIRED: no longer offered; only an edit and a new review bring it back."""
import json, pathlib, re
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, Text, select, func, or_
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
RIGHTS = perm("rights")
TYPES = ("sound", "preset", "sticker", "font", "image", "video", "other", "model3d", "texture", "movement", "avatar")
SOURCES = ("own", "commissioned", "licensed", "open_license", "public_domain", "creator_upload")
STATUSES = ("PENDING_REVIEW", "APPROVED", "REJECTED", "SUSPENDED", "RETIRED")
EDITED_TYPES = {"sound", "preset", "sticker", "avatar"}      # an avatar person: the ground and the frame are changed in the app


class MediaAsset(Base):
    __tablename__ = "media_assets"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("ast"))
    type: Mapped[str] = mapped_column(String(10), index=True); ref_id: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(160)); rights_holder: Mapped[str] = mapped_column(String(160))
    source: Mapped[str] = mapped_column(String(16))
    license_name: Mapped[str] = mapped_column(String(80)); license_version: Mapped[str] = mapped_column(String(20), default="")
    license_url: Mapped[str] = mapped_column(String(300), default=""); evidence_ref: Mapped[str] = mapped_column(String(300), default="")
    ownership_declaration: Mapped[str] = mapped_column(Text, default="")
    perm_commercial: Mapped[bool] = mapped_column(Boolean, default=False); perm_edit: Mapped[bool] = mapped_column(Boolean, default=False)
    perm_in_app: Mapped[bool] = mapped_column(Boolean, default=False); perm_redistribute: Mapped[bool] = mapped_column(Boolean, default=False)
    attribution: Mapped[str] = mapped_column(String(300), default=""); territory: Mapped[str] = mapped_column(String(60), default="WORLD")
    starts_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); expires_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    restrictions: Mapped[str] = mapped_column(Text, default="")
    composition: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # sounds: {holder, license, evidenceRef}
    recording: Mapped[dict | None] = mapped_column(JSON, nullable=True)    # sounds: {holder, license, evidenceRef}
    status: Mapped[str] = mapped_column(String(16), default="PENDING_REVIEW", index=True)
    reviewer: Mapped[str | None] = mapped_column(String(120), nullable=True); reviewed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    reason: Mapped[str] = mapped_column(String(300), default="")
    created_by: Mapped[str] = mapped_column(String(40)); created_handle: Mapped[str] = mapped_column(String(120))
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True); updated_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class AssetRightsEvent(Base):
    __tablename__ = "asset_rights_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset_id: Mapped[str] = mapped_column(String(40), index=True); action: Mapped[str] = mapped_column(String(20))
    by: Mapped[str] = mapped_column(String(120)); detail: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("rights", "settings")); return {"enforce": True, "platformCommercial": True, "uploadReview": True, "strikeLimit": 3, **((r.value if r else None) or {})}

def is_nc(lic: str) -> bool: return bool(re.search(r"(^|[\s-])NC([\s-]|$)", (lic or "").upper().replace("_", "-")))
def is_nd(lic: str) -> bool: return bool(re.search(r"(^|[\s-])ND([\s-]|$)", (lic or "").upper().replace("_", "-")))

def problems(db: Session, a: MediaAsset) -> list[str]:
    """Why this record can't be approved (empty = OK)."""
    out, s = [], settings(db)
    if not a.rights_holder.strip(): out.append("rights holder is required")
    if not a.license_name.strip(): out.append("licence name is required")
    if a.source not in ("own", "public_domain") and not (a.license_url or a.evidence_ref): out.append("a licence URL or evidence reference is required")
    if not a.perm_in_app: out.append("in-app use isn't permitted")
    for lic in [a.license_name] + [x.get("license", "") for x in (a.composition, a.recording) if x]:
        if is_nc(lic):
            if a.perm_commercial: out.append(f"{lic} is NonCommercial — commercial permission can't be granted")
            if s["platformCommercial"]: out.append(f"{lic} is NonCommercial — rejected for commercial use (LoopVib is a commercial platform)")
        if is_nd(lic):
            if a.perm_edit: out.append(f"{lic} is NoDerivatives — edit permission can't be granted")
            if a.type in EDITED_TYPES: out.append(f"{lic} is NoDerivatives — rejected for editing ({a.type}s are edited in the app)")
    if a.type in EDITED_TYPES and not a.perm_edit: out.append(f"{a.type}s are edited in the app — edit permission is required")
    if a.type == "sound":
        for side, x in (("composition", a.composition), ("recording", a.recording)):
            if not x or not (x.get("holder") or "").strip() or not (x.get("license") or "").strip(): out.append(f"{side} rights (holder + licence) are required for sounds")
    from .film_songs import missing
    out += missing(db, a)
    if a.expires_at and a.expires_at <= M.now_ms(): out.append("the licence has expired")
    if a.starts_at and a.expires_at and a.expires_at <= a.starts_at: out.append("expiry must be after the start")
    return list(dict.fromkeys(out))

def _in_term(a: MediaAsset, now: int) -> bool: return (not a.starts_at or a.starts_at <= now) and (not a.expires_at or a.expires_at > now)

def usable_ids(db: Session, type_: str) -> set[str]:
    now = M.now_ms()
    rows = db.scalars(select(MediaAsset).where(MediaAsset.type == type_, MediaAsset.status == "APPROVED", MediaAsset.perm_in_app == True, MediaAsset.ref_id.is_not(None))).all()  # noqa: E712
    return {a.ref_id for a in rows if _in_term(a, now)}

def usable(db: Session, type_: str, ref_id: str) -> bool:
    return not settings(db)["enforce"] or ref_id in usable_ids(db, type_)

def _event(db: Session, a: MediaAsset, action: str, by: str, detail: dict | None = None):
    db.add(AssetRightsEvent(asset_id=a.id, action=action, by=by, detail=detail or {})); audit(db, by, f"rights.{action}", f"{a.id} {a.type}:{a.ref_id or '-'} {a.title}"[:300])

def _findings(a: MediaAsset) -> list[dict]: return [c for c in (shipped_of(a) or {}).get("checks") or [] if c["ok"] is not True]
def _one_by_one(a: MediaAsset) -> bool: return a.type == "avatar" or bool(_findings(a))      # a person has to be looked at, and so has whatever a check found

def aj(a: MediaAsset, db: Session | None = None, full: bool = False) -> dict:
    d = {"id": a.id, "findings": len(_findings(a)), "oneByOne": _one_by_one(a), "type": a.type, "refId": a.ref_id, "title": a.title, "rightsHolder": a.rights_holder, "source": a.source,
         "license": {"name": a.license_name, "version": a.license_version, "url": a.license_url}, "evidenceRef": a.evidence_ref,
         "ownershipDeclaration": a.ownership_declaration,
         "permissions": {"commercial": a.perm_commercial, "edit": a.perm_edit, "inApp": a.perm_in_app, "redistribute": a.perm_redistribute},
         "attribution": a.attribution, "territory": a.territory, "startsAt": a.starts_at, "expiresAt": a.expires_at, "restrictions": a.restrictions,
         "composition": a.composition, "recording": a.recording, "status": a.status, "reviewer": a.reviewer, "reviewedAt": a.reviewed_at,
         "reason": a.reason, "createdBy": a.created_handle, "at": a.at, "updatedAt": a.updated_at}
    if full and db is not None:
        d["version"] = version_of(db, a); s = shipped_of(a); d["pictures"] = len(pictures_of(s)); d["checks"] = (s or {}).get("checks") or []
        d["problems"] = problems(db, a)
        d["history"] = [{"action": e.action, "by": e.by, "detail": e.detail, "at": e.at} for e in db.scalars(select(AssetRightsEvent).where(AssetRightsEvent.asset_id == a.id).order_by(AssetRightsEvent.id))]
    return d


class Side(BaseModel): holder: str = Field(min_length=1, max_length=160); license: str = Field(min_length=1, max_length=80); evidenceRef: str = Field(default="", max_length=300)
class Perms(BaseModel): commercial: bool = False; edit: bool = False; inApp: bool = False; redistribute: bool = False
class AssetIn(BaseModel):
    type: str = Field(pattern="^(" + "|".join(TYPES) + ")$"); refId: str | None = Field(default=None, max_length=60)
    title: str = Field(min_length=1, max_length=160); rightsHolder: str = Field(min_length=1, max_length=160)
    source: str = Field(pattern="^(" + "|".join(SOURCES) + ")$")
    licenseName: str = Field(min_length=1, max_length=80); licenseVersion: str = Field(default="", max_length=20)
    licenseUrl: str = Field(default="", max_length=300, pattern=r"^(https?://.*)?$"); evidenceRef: str = Field(default="", max_length=300)
    ownershipDeclaration: str = Field(default="", max_length=4000); permissions: Perms = Field(default_factory=Perms)
    attribution: str = Field(default="", max_length=300); territory: str = Field(default="WORLD", pattern=r"^(WORLD|[A-Z]{2}(,[A-Z]{2})*)$")
    startsAt: int | None = Field(default=None, ge=0); expiresAt: int | None = Field(default=None, ge=0); restrictions: str = Field(default="", max_length=2000)
    composition: Side | None = None; recording: Side | None = None

def _apply(a: MediaAsset, b: AssetIn):
    a.type, a.ref_id, a.title, a.rights_holder, a.source = b.type, b.refId, b.title.strip(), b.rightsHolder.strip(), b.source
    a.license_name, a.license_version, a.license_url, a.evidence_ref = b.licenseName.strip(), b.licenseVersion, b.licenseUrl, b.evidenceRef
    a.ownership_declaration = b.ownershipDeclaration
    a.perm_commercial, a.perm_edit, a.perm_in_app, a.perm_redistribute = b.permissions.commercial, b.permissions.edit, b.permissions.inApp, b.permissions.redistribute
    a.attribution, a.territory, a.starts_at, a.expires_at, a.restrictions = b.attribution, b.territory, b.startsAt, b.expiresAt, b.restrictions
    a.composition = b.composition.model_dump() if b.composition else None; a.recording = b.recording.model_dump() if b.recording else None
    a.updated_at = M.now_ms()

def _get(db: Session, aid: str) -> MediaAsset:
    a = db.get(MediaAsset, aid, with_for_update=True)
    if not a: raise HTTPException(404, "Asset not found")
    return a

@router.get("/admin/rights/assets")
def list_assets(status: str | None = None, type: str | None = None, q: str | None = Query(None, max_length=80), limit: int = Query(200, ge=1, le=1000),
                a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    s = select(MediaAsset).order_by(MediaAsset.at.desc()).limit(limit)
    if status: s = s.where(MediaAsset.status == status)
    if type: s = s.where(MediaAsset.type == type)
    if q: s = s.where(or_(MediaAsset.title.ilike(f"%{q}%"), MediaAsset.rights_holder.ilike(f"%{q}%"), MediaAsset.ref_id == q, MediaAsset.id == q))
    counts = dict(db.execute(select(MediaAsset.status, func.count()).group_by(MediaAsset.status)).all())
    return {"counts": counts, "assets": [aj(x) for x in db.scalars(s)], "settings": settings(db)}

@router.get("/admin/rights/assets/{aid}")
def get_asset(aid: str, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    x = db.get(MediaAsset, aid)
    if not x: raise HTTPException(404, "Asset not found")
    return aj(x, db, True)

@router.post("/admin/rights/assets")
def create_asset(b: AssetIn, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    x = MediaAsset(created_by=a.id, created_handle=a.handle); _apply(x, b); db.add(x); db.flush()
    _event(db, x, "create", a.handle, {"status": x.status}); db.commit(); return aj(x, db, True)

@router.put("/admin/rights/assets/{aid}")
def edit_asset(aid: str, b: AssetIn, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    x = _get(db, aid); before = x.status
    _apply(x, b); x.status, x.reviewer, x.reviewed_at = "PENDING_REVIEW", None, None  # any change needs a fresh review
    _event(db, x, "edit", a.handle, {"from": before}); db.commit(); return aj(x, db, True)

class ReasonIn(BaseModel): reason: str = Field(default="", max_length=300)

@router.post("/admin/rights/assets/{aid}/approve")
def approve(aid: str, b: ReasonIn | None = None, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    x = _get(db, aid)
    if x.status not in ("PENDING_REVIEW", "SUSPENDED"): raise HTTPException(409, f"Asset is {x.status}")
    last_editor = db.scalar(select(AssetRightsEvent.by).where(AssetRightsEvent.asset_id == x.id, AssetRightsEvent.action.in_(("create", "edit"))).order_by(AssetRightsEvent.id.desc()))
    if last_editor in {a.handle, *db.scalars(select(M.HandleChange.old).where(M.HandleChange.user_id == a.id))}: raise HTTPException(403, "Another rights reviewer must approve what you filed or edited")
    if (p := problems(db, x)): raise HTTPException(400, {"message": "Can't approve", "problems": p})
    x.status, x.reviewer, x.reviewed_at, x.reason = "APPROVED", a.handle, M.now_ms(), (b.reason if b else "")[:300]
    _event(db, x, "approve", a.handle); db.commit(); return aj(x, db, True)

class ManyIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=100); reason: str = Field(default="", max_length=300)

@router.post("/admin/rights/approve-many")
def approve_many(b: ManyIn, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    """Each one goes through approve(): its rules and the second person count for every record. One that can't be approved stops nobody else. People and records with a finding are never approved in bulk."""
    n, left = 0, []
    for i in dict.fromkeys(b.ids):
        if (x := db.get(MediaAsset, i)) and _one_by_one(x): left.append({"id": i, "why": "open it and look first"}); continue
        try: approve(i, ReasonIn(reason=b.reason), a, db); n += 1
        except HTTPException as e: db.rollback(); d = e.detail; left.append({"id": i, "why": ", ".join(d["problems"]) if isinstance(d, dict) else str(d)})
    return {"approved": n, "left": left}

@router.get("/admin/rights/assets/{aid}/picture")
def asset_picture(aid: str, n: int = Query(0, ge=0, le=500), a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    """One picture of a record we ship ourselves, for the reviewer. Only names in the written list are ever opened."""
    x = db.get(MediaAsset, aid); return shipped_picture(shipped_of(x) if x else None, n)

@router.post("/admin/rights/assets/{aid}/{action}")
def decide(aid: str, action: str, b: ReasonIn, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    if action not in ("reject", "suspend", "retire"): raise HTTPException(404, "Unknown action")
    if len(b.reason.strip()) < 3: raise HTTPException(400, "Give a reason")
    x = _get(db, aid)
    if action == "reject" and x.status != "PENDING_REVIEW": raise HTTPException(409, f"Asset is {x.status}")
    if action == "suspend" and x.status != "APPROVED": raise HTTPException(409, f"Asset is {x.status}")
    if action == "retire" and x.status == "RETIRED": raise HTTPException(409, "Asset is RETIRED")
    x.status = {"reject": "REJECTED", "suspend": "SUSPENDED", "retire": "RETIRED"}[action]; x.reviewer, x.reviewed_at, x.reason = a.handle, M.now_ms(), b.reason.strip()
    _event(db, x, action, a.handle, {"reason": x.reason}); db.commit(); return aj(x, db, True)

# ---------- what we ship ourselves: data/shipped_assets.json, written by backend/scripts/shipped_assets.py ----------
_APP = pathlib.Path(__file__).resolve().parent; SHIPPED = _APP / "data/shipped_assets.json"; NO_LONGER = "No longer shipped"; SYS = "system"
_kept: dict = {"at": None, "v": {"v": "", "rule": "", "assets": []}}
PICTURE = {".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg"}

def shipped() -> dict:
    """The written list; empty while nobody has written it yet."""
    try: at = SHIPPED.stat().st_mtime_ns
    except OSError: return {"v": "", "rule": "", "assets": []}
    if _kept["at"] != at: _kept.update(v=json.loads(SHIPPED.read_text("utf-8")), at=at)
    return _kept["v"]

def shipped_of(a: MediaAsset) -> dict | None: return next((x for x in shipped()["assets"] if x["id"] == a.ref_id and x["type"] == a.type), None) if a.created_by == SYS else None

def pictures_of(x: dict | None) -> list[pathlib.Path]:
    """The files of a line that lie on this server; the pictures of the phone app and of the websites are not here."""
    out = []
    for f in (x or {}).get("files", []):
        if not f["file"].startswith("backend/app/") or pathlib.PurePosixPath(f["file"]).suffix not in PICTURE: continue
        p = (_APP / f["file"][len("backend/app/"):]).resolve()
        if p.is_relative_to(_APP) and p.is_file(): out.append(p)
    return out

def shipped_picture(x: dict | None, n: int) -> FileResponse:
    ps = pictures_of(x)
    if n >= len(ps): raise HTTPException(404, "In the app only")
    return FileResponse(ps[n], media_type=PICTURE[ps[n].suffix], headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})

def version_of(db: Session, a: MediaAsset) -> dict | None:
    e = db.scalar(select(AssetRightsEvent).where(AssetRightsEvent.asset_id == a.id, AssetRightsEvent.action == "version").order_by(AssetRightsEvent.id.desc()).limit(1)); return {**e.detail, "at": e.at} if e else None

def set_version(db: Session, a: MediaAsset, line: dict, by: str) -> int:
    """A version is an event: number, fingerprint of all files, and the files. Older ones stay in the history."""
    n = ((version_of(db, a) or {}).get("n") or 0) + 1; _event(db, a, "version", by, {"n": n, "sha256": line["sha256"], "facts": _facts(line), "files": line["files"]}); db.flush(); return n

def _facts(x: dict) -> str:
    import hashlib
    return hashlib.sha256(json.dumps({k: x.get(k) for k in ("title", "holder", "source", "licence", "licenceUrl", "credit", "evidence", "note", "says", "age")}, sort_keys=True).encode()).hexdigest()[:16]

def _write(a: MediaAsset, x: dict, rule: str) -> None:
    known = x["licence"] != "unknown"; side = {"holder": x["holder"], "license": x["licence"], "evidenceRef": x["evidence"]} if x["type"] == "sound" else None
    a.title, a.rights_holder, a.source, a.license_name, a.license_url, a.evidence_ref, a.attribution = x["title"], x["holder"], x["source"], x["licence"], x["licenceUrl"], x["evidence"], x["credit"]
    a.restrictions = x["note"]; a.ownership_declaration = rule; a.composition, a.recording = side, side; a.perm_commercial = a.perm_edit = a.perm_in_app = a.perm_redistribute = known

def file_shipped(db: Session) -> dict:
    """A record for each line of the list, always filed by "system", so any reviewer may decide about it. Never approves. Changed files: a new version and, unless a person retired, rejected or
    suspended it, a new review. A line that is gone: retired; the same line again later: back to review. What a person decided or wrote is never undone here."""
    s = shipped(); n = {"new": 0, "changed": 0, "retired": 0, "back": 0}
    if not s["assets"]: return n
    from .kvutil import kv_lock
    kv_lock(db, "rights", "shipped")      # the worker and the button at the same moment: one after the other
    ours = {e.asset_id for e in db.scalars(select(AssetRightsEvent).where(AssetRightsEvent.action == "create", AssetRightsEvent.by == SYS)) if (e.detail or {}).get("shipped")}
    have = {(a.type, a.ref_id): a for a in sorted(db.scalars(select(MediaAsset).where(MediaAsset.ref_id.is_not(None)).order_by(MediaAsset.at).execution_options(populate_existing=True)), key=lambda a: a.id in ours)}      # our own record wins over one filed by hand for the same id
    def review(a): a.status, a.reviewer, a.reviewed_at, a.reason, a.updated_at = "PENDING_REVIEW", None, None, "", M.now_ms()
    now = set()
    for x in s["assets"]:
        a = have.get((x["type"], x["id"])); now.add((x["type"], x["id"]))
        if a is None:
            a = MediaAsset(type=x["type"], ref_id=x["id"], created_by=SYS, created_handle=SYS); _write(a, x, s["rule"]); db.add(a); db.flush(); _event(db, a, "create", SYS, {"shipped": True}); set_version(db, a, x, SYS); n["new"] += 1; continue
        if a.id not in ours: continue      # a person filed this one by hand: theirs
        last = db.scalar(select(AssetRightsEvent).where(AssetRightsEvent.asset_id == a.id, AssetRightsEvent.action == "retire").order_by(AssetRightsEvent.id.desc()).limit(1))
        if a.status == "RETIRED" and last and last.by == SYS: review(a); _event(db, a, "back", SYS); n["back"] += 1
        v = version_of(db, a) or {}
        if v.get("sha256") == x["sha256"] and v.get("facts") == _facts(x): continue
        if v.get("facts") != _facts(x) and not db.scalar(select(AssetRightsEvent.id).where(AssetRightsEvent.asset_id == a.id, AssetRightsEvent.action == "edit").limit(1)): _write(a, x, s["rule"])      # edited by staff: their words stay
        was = a.status; set_version(db, a, x, SYS); n["changed"] += 1
        if was in ("APPROVED", "PENDING_REVIEW"): review(a)
    for a in have.values():
        if a.id in ours and (a.type, a.ref_id) not in now and a.status in ("APPROVED", "PENDING_REVIEW"): a.status, a.reason, a.updated_at = "RETIRED", NO_LONGER, M.now_ms(); _event(db, a, "retire", SYS, {"reason": NO_LONGER}); n["retired"] += 1
    db.flush(); return n

def backfill(db: Session, by: str) -> dict:
    """File PENDING_REVIEW records (never approved) for library sounds and admin presets that have none. Idempotent."""
    from .models_sounds import Sound
    from . import media_presets
    have = {(t, r) for t, r in db.execute(select(MediaAsset.type, MediaAsset.ref_id).where(MediaAsset.ref_id.is_not(None))).all()}
    todo = [("sound", s.id, s.title, s.artist) for s in db.scalars(select(Sound).where(Sound.source == "library"))]
    todo += [("preset", p["id"], p.get("name") or p["id"], "") for p in media_presets.stored(db)]
    n = {"sound": 0, "preset": 0}
    for t, rid, title, holder in todo:
        if (t, rid) in have: continue
        x = MediaAsset(type=t, ref_id=rid, title=(title or rid)[:160], rights_holder=(holder or "unknown")[:160], source="licensed", license_name="unknown",
                       restrictions="Backfilled: origin unknown — needs evidence before approval", created_by="system", created_handle=by)
        db.add(x); db.flush(); _event(db, x, "create", by, {"backfill": True}); n[t] += 1
    return {**n, **{k: v for k, v in file_shipped(db).items() if v}}

@router.post("/admin/rights/backfill")
def run_backfill(a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    n = backfill(db, a.handle); audit(db, a.handle, "rights.backfill", str(n)); db.commit(); return {"filed": n}

@router.get("/admin/rights/check")
def check(type: str = Query(..., pattern="^(" + "|".join(TYPES) + ")$"), refId: str = Query(..., max_length=60), a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    return {"type": type, "refId": refId, "usable": usable(db, type, refId), "enforced": settings(db)["enforce"]}

@router.put("/admin/rights/settings")
def put_settings(b: dict, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    s = settings(db)
    for k, v in b.items():
        if k == "strikeLimit":
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 20: raise HTTPException(400, "strikeLimit is 1–20")
        elif k not in ("enforce", "platformCommercial", "uploadReview") or not isinstance(v, bool): raise HTTPException(400, "Settings: enforce, platformCommercial, uploadReview (true/false), strikeLimit")
        s[k] = v
    cur = settings(db)
    if (cur["enforce"] and not s["enforce"]) or (cur["uploadReview"] and not s["uploadReview"]) or (cur["platformCommercial"] and not s["platformCommercial"]) \
            or s["strikeLimit"] > cur["strikeLimit"]:
        from . import makerchecker as MC  # loosening any of these needs a second person when maker-checker is on
        if (g := MC.gate(db, a, "policy", "rights.settings", b, 0, f"rights settings {b}")): return g
    db.merge(M.KV(ns="rights", key="settings", value=s))
    from .routes_config import bump
    bump(db); audit(db, a.handle, "rights.settings", str(b)); db.commit(); return s

def _register():
    from . import makerchecker as MC
    MC.register("rights.settings")(lambda db, p, ap: put_settings(p, ap, db))
_register()
