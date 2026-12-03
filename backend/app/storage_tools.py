"""CAT10K M023 Storage (catalogue 02201-02300) — extends Hush Control Room storage (routes_hush_settings.storage_of / autoDownload),
no duplicate settings. GET /me/storage (per-chat breakdown) is curated #078 in PR #428 — not repeated. Adds: per-kind totals + warning (/me/storage/status), large-file finder, duplicate finder (sha256), storage warning threshold, and
per-chat / per-contact / per-group auto-download overrides resolved on the server (GET /me/storage/autodownload?convId=)."""
from fastapi import APIRouter, Depends, HTTPException, Body, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user
from .routes_hush_settings import hush_of, storage_of

router = APIRouter()
AREA = {"photos": 1, "videos": 2, "wifi": 3, "summary": 4, "large": 5, "dupes": 6, "cache": 7, "queue": 8, "location": 9, "warning": 10}
def on(db, k, p=1):
    st = CAT.state(db); i = CAT.item_id(23, AREA[k], p); return CAT.enabled(st, i, "hush") or CAT.enabled(st, i, "glow")
def need(db, k, p=1):
    if not on(db, k, p): raise HTTPException(403, f"Feature {CAT.item_id(23, AREA[k], p)} is turned off")
def prefs(u):
    import copy; return {"warnBytes": None, "overrides": {}, **copy.deepcopy((u.settings or {}).get("storageTools") or {})}

@router.get("/me/storage/status")
def summary(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "summary")
    rows = db.execute(select(M.MediaFile.kind, func.count(), func.coalesce(func.sum(M.MediaFile.size), 0)).where(M.MediaFile.owner_id == u.id, __import__("app.wm_copy", fromlist=["own_files"]).own_files()).group_by(M.MediaFile.kind)).all()
    tot = storage_of(db, u); p = prefs(u)
    warn = bool(p["warnBytes"]) and on(db, "warning") and tot["bytes"] >= p["warnBytes"]
    return {**tot, "byKind": {k: {"count": int(n), "bytes": int(b)} for k, n, b in rows}, "warnBytes": p["warnBytes"], "warning": warn}

@router.get("/me/storage/large")
def large(minMb: int = Query(10, ge=1, le=1024), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "large")
    q = select(M.MediaFile).where(M.MediaFile.owner_id == u.id, M.MediaFile.size >= minMb * 1048576, __import__("app.wm_copy", fromlist=["own_files"]).own_files()).order_by(M.MediaFile.size.desc()).limit(100)
    return {"items": [{"id": m.id, "kind": m.kind, "name": m.name, "size": m.size, "at": m.at, "public": m.public} for m in db.scalars(q)]}

@router.get("/me/storage/duplicates")
def dupes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "dupes")
    hs = db.execute(select(M.MediaFile.sha256, func.count()).where(M.MediaFile.owner_id == u.id, M.MediaFile.sha256.is_not(None))
                    .group_by(M.MediaFile.sha256).having(func.count() > 1).limit(100)).all()
    out = []
    for h, _ in hs:
        fs = db.scalars(select(M.MediaFile).where(M.MediaFile.owner_id == u.id, M.MediaFile.sha256 == h).order_by(M.MediaFile.at)).all()
        out.append({"sha256": h, "size": fs[0].size, "wastedBytes": fs[0].size * (len(fs) - 1), "files": [{"id": f.id, "name": f.name, "at": f.at} for f in fs]})
    return {"groups": out, "wastedBytes": sum(g["wastedBytes"] for g in out)}

@router.put("/me/storage/prefs")
def put_prefs(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)
    p = prefs(u)
    if "warnBytes" in b:
        need(db, "warning", 2); w = b["warnBytes"]
        if w is not None and (not isinstance(w, int) or not 50 * 1048576 <= w <= 100 * 1073741824): raise HTTPException(400, "warnBytes 50 MB–100 GB")
        p["warnBytes"] = w
    if "override" in b:  # {"scope": "chat"|"contact"|"group", "id": "...", "photos": bool, "videos": bool} or {"scope","id","clear":true}
        o = b["override"] or {}; scope = o.get("scope"); pat = {"chat": 3, "contact": 4, "group": 5}.get(scope)
        if not pat or not isinstance(o.get("id"), str) or not 0 < len(o["id"]) <= 64: raise HTTPException(400, "override: scope chat|contact|group + id")
        for k in ("photos", "videos"):
            if k in o: need(db, k, pat)
        key = f"{scope}:{o['id']}"
        if o.get("clear"): p["overrides"].pop(key, None)
        else:
            vals = {k: bool(o[k]) for k in ("photos", "videos") if k in o}
            if not vals: raise HTTPException(400, "photos and/or videos")
            if len(p["overrides"]) >= 500 and key not in p["overrides"]: raise HTTPException(400, "override limit")
            p["overrides"][key] = vals
    u.settings = {**(u.settings or {}), "storageTools": p}; db.commit(); return p

@router.get("/me/storage/autodownload")
def effective(convId: str | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the app should auto-download in this chat: Hush defaults, then group/contact, then chat override (most specific wins)."""
    base = hush_of(u).get("autoDownload") or {"wifi": True, "cellular": False}
    eff = {"photos": {"wifi": bool(base.get("wifi")) and on(db, "photos"), "cellular": bool(base.get("cellular")) and on(db, "photos")},
           "videos": {"wifi": bool(base.get("wifi")) and on(db, "videos"), "cellular": bool(base.get("cellular")) and on(db, "videos")}}
    if not on(db, "wifi"): eff = {k: {"wifi": v["wifi"] or v["cellular"], "cellular": v["cellular"]} for k, v in eff.items()}
    src = "default"
    if convId:
        c = db.get(M.Conv, convId)
        if not c or u.id not in (c.members or []): raise HTTPException(404, "Chat not found")
        ov = prefs(u)["overrides"]; keys = []
        if c.group: keys.append(f"group:{c.id}")
        else: keys += [f"contact:{m}" for m in c.members if m != u.id]
        keys.append(f"chat:{c.id}")
        for k in keys:
            for kind, val in (ov.get(k) or {}).items():
                eff[kind] = {"wifi": val, "cellular": val}; src = k.split(":")[0]  # override: always / never for this chat
    return {"autoDownload": eff, "source": src}
