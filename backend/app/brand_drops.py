"""Brand Drops (Social roadmap SOC-122): product / service launches posted by a brand on the brand page and a Glow rail.
Always labelled as brand content; never shown in Hush. Marketing staff; when a brand has assigned admins, only they (or the
owner) post for it — same rule as promotions. Public reads need features.brandDrops (off by default); admins can prepare drops before it's on. Stored in KV ns "branddrops" (one list per brand, ≤200 not archived, and the newest 800 archived), no new tables.

  POST /admin/brands/{bid}/drops            {title, body, mediaUrl?, link?, launchAt?}  → scheduled (launchAt future) or live
  PUT  /admin/brands/{bid}/drops/{did}      edit (not once archived)
  POST /admin/brands/{bid}/drops/{did}/archive
  GET  /admin/brands/{bid}/drops            all, incl. scheduled/archived
  GET  /brands/{bid}/drops                  public: live drops of an active brand, newest first
  GET  /glow/brand-drops?limit=             public Glow rail: latest live drops across active brands
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .brands import Brand
from .perms import perm
from .security import audit

router = APIRouter(tags=["brands"])
MKT = perm("marketing")  # same guard as brands.py, declared here so the admin-route permission check sees it
NS = "branddrops"


class DropIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); body: str = Field(default="", max_length=1000)
    mediaUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$"); link: str | None = Field(default=None, max_length=300, pattern=r"^https://\S+$")
    launchAt: int | None = None


def _brand(db: Session, bid: str, a: M.User | None = None) -> Brand:
    b = db.get(Brand, bid)
    if not b: raise HTTPException(404, "Brand not found")
    if a is not None:
        if b.status != "active": raise HTTPException(409, "Brand is archived")
        if b.admins and a.id not in b.admins and a.role != "owner": raise HTTPException(403, "Only this brand's admins can post for it")
    return b


def _list(db: Session, bid: str) -> list:
    r = db.get(M.KV, (NS, bid)); return [dict(x) for x in (r.value if r else [])]


def _save(db: Session, bid: str, rows: list):
    r = db.get(M.KV, (NS, bid))
    if r: r.value = rows
    else: db.add(M.KV(ns=NS, key=bid, value=rows))


def _state(d: dict, now: int) -> str:
    if d.get("archived"): return "archived"
    return "scheduled" if d["launchAt"] > now else "live"


def _media_ok(db: Session, url: str | None, uid: str):
    if not url: return
    f = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if not f or f.scan_status != "clean" or f.kind not in ("image", "video"): raise HTTPException(400, "mediaUrl must be an uploaded, scanned image or video")
    from .media_publish import publish
    publish(db, f, uid)


LIVE_MAX, KEPT_MAX = 200, 800

def _on(db: Session) -> bool:
    from . import config_resolver as R
    return bool(R.resolve(db, None)["features"].get("brandDrops"))


def _out(d: dict, b: Brand, now: int) -> dict:
    return {**{k: d.get(k) for k in ("id", "title", "body", "mediaUrl", "link", "launchAt")}, "state": _state(d, now), "label": "Brand drop",
            "brand": {"id": b.id, "name": b.name, "logoUrl": b.logo_url, "verified": b.verified}}


@router.post("/admin/brands/{bid}/drops")
def create(bid: str, x: DropIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    b = _brand(db, bid, a); rows = _list(db, bid); now = M.now_ms()
    if sum(not r.get("archived") for r in rows) >= LIVE_MAX: raise HTTPException(400, "This brand has 200 drops — archive old ones first")
    from . import makerchecker as MC
    if (g := MC.gate(db, a, "publish", "drops.add", {"bid": bid, "x": x.model_dump(), "by": a.id}, 0, f"brand drop of {b.name}: {x.title}")): return g
    _media_ok(db, x.mediaUrl, a.id)
    d = {"id": M.nid("drop"), **x.model_dump(), "launchAt": max(x.launchAt or now, now), "by": a.handle, "at": now}
    old = [r for r in rows if r.get("archived")][KEPT_MAX:]      # newest first: only the oldest archived ones go
    _save(db, bid, [d, *(r for r in rows if r not in old)]); audit(db, a.handle, "brand.drop", f"{bid} {d['id']} {x.title[:60]}"); db.commit()
    return _out(d, b, now)


@router.put("/admin/brands/{bid}/drops/{did}")
def edit(bid: str, did: str, x: DropIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    b = _brand(db, bid, a); rows = _list(db, bid); now = M.now_ms()
    d = next((r for r in rows if r["id"] == did), None)
    if not d: raise HTTPException(404, "Drop not found")
    if d.get("archived"): raise HTTPException(409, "Archived drops can't be edited")
    from . import makerchecker as MC
    if (g := MC.gate(db, a, "publish", "drops.edit", {"bid": bid, "did": did, "x": x.model_dump(), "by": a.id}, 0, f"change brand drop of {b.name}: {x.title}")): return g
    _media_ok(db, x.mediaUrl, a.id)
    d.update({**x.model_dump(), "launchAt": d["launchAt"] if x.launchAt is None else max(x.launchAt, now), "editedBy": a.handle, "editedAt": now})
    _save(db, bid, rows); audit(db, a.handle, "brand.drop_edit", f"{bid} {did}"); db.commit()
    return _out(d, b, now)


def _register():
    from . import makerchecker as MC
    MC.register("drops.add")(lambda db, p, ap: create(p["bid"], DropIn(**p["x"]), MC.asker(db, p, "marketing.write"), db))
    MC.register("drops.edit")(lambda db, p, ap: edit(p["bid"], p["did"], DropIn(**p["x"]), MC.asker(db, p, "marketing.write"), db))
_register()


@router.post("/admin/brands/{bid}/drops/{did}/archive")
def archive(bid: str, did: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    _brand(db, bid, a); rows = _list(db, bid)
    d = next((r for r in rows if r["id"] == did), None)
    if not d: raise HTTPException(404, "Drop not found")
    d["archived"] = True; _save(db, bid, rows); audit(db, a.handle, "brand.drop_archive", f"{bid} {did}"); db.commit()
    return {"ok": True}


@router.get("/admin/brands/{bid}/drops")
def admin_list(bid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    b = _brand(db, bid); now = M.now_ms(); return [_out(d, b, now) for d in _list(db, bid)]


@router.get("/brands/{bid}/drops")
def public_list(bid: str, db: Session = Depends(get_db)):
    b = db.get(Brand, bid)
    if not b or b.status != "active": raise HTTPException(404, "Brand not found")
    if not _on(db): return []
    now = M.now_ms(); return [_out(d, b, now) for d in _list(db, bid) if _state(d, now) == "live"]


@router.get("/glow/brand-drops")
def rail(limit: int = Query(20, ge=1, le=50), db: Session = Depends(get_db)):
    if not _on(db): return []
    now = M.now_ms(); out = []
    brands = {b.id: b for b in db.scalars(select(Brand).where(Brand.status == "active"))}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(list(brands) or [""]))):
        out += [_out(d, brands[r.key], now) for d in r.value or [] if _state(d, now) == "live"]
    out.sort(key=lambda d: -d["launchAt"]); return out[:limit]
