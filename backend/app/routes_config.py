"""Server-driven app config: public resolver + owner admin for layers, zones, slabs, languages."""
import jwt, json, hashlib
from fastapi.responses import Response
from fastapi import APIRouter, Depends, HTTPException, Header, Body, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from .db import get_db
from . import models as M
from .security import require, audit
from . import config_resolver as R

router = APIRouter()
from . import media_presets as _MP  # noqa: E402
router.include_router(_MP.router)
from . import i18n_admin as _I18N  # noqa: E402  ADMIN-1 translations (PUT /keys declared before /{lang})
router.include_router(_I18N.router)
from .perms import perm
STAFF = perm("config")
def optional_user(db: Session, authorization: str) -> M.User | None:
    if not authorization.startswith("Bearer "): return None
    from .security import decode_access
    try: data = decode_access(authorization[7:])
    except jwt.PyJWTError: return None
    u = db.get(M.User, data.get("sub"))
    return u if u and not u.suspended and data.get("tv", 0) == (u.token_version or 0) else None

@router.get("/app-config")
def app_config(req: Request, country: str | None = None, lang: str | None = None, authorization: str = Header(default=""), x_country: str | None = Header(default=None),
               if_none_match: str | None = Header(default=None), db: Session = Depends(get_db)):
    if country and (len(country) != 2 or not country.isalpha()): raise HTTPException(400, "country must be ISO2")
    if lang and (not 2 <= len(lang) <= 3 or not lang.isalpha()): raise HTTPException(400, "lang must be a 2–3 letter code")
    u = optional_user(db, authorization)
    hdr = x_country if x_country and len(x_country) == 2 and x_country.isalpha() else None
    c = country or ((u.profile or {}).get("country") if u else None) or hdr
    cfg = R.resolve(db, u, country=c, lang=lang)
    from . import media_presets as MP  # ADMIN-5: per-zone, teen-aware presets
    from . import pay_methods as PMx  # ADMIN-4: enabled payment methods for the app
    from . import i18n_admin as I18Nx  # ADMIN-1: per-pack coverage / source / reviewed for the language picker
    cfg = {**cfg, "languages": {**(cfg.get("languages") or {}), "meta": I18Nx.all_meta(db)}}
    from . import promo_settings as PSx  # Promotion Centre: kill switch + format switches (contract §4)
    cfg = {**cfg, "promotions": PSx.public(db)}
    cfg = {**cfg, "payments": {**(cfg.get("payments") or {}), "methods": PMx.public(db)}, "media": {**(cfg.get("media") or {}), "presets": MP.for_client(db, (cfg.get("resolvedFor") or {}).get("zone"), bool(u and (u.profile or {}).get("teen")))}}
    # Share links (#169): the public site's origin (SITE_URL, else this API's /_site). The app builds
    # {site}/p/<id> and {site}/@<handle> from it and never hardcodes a domain.
    from .public_site import cfg as site_cfg
    site = site_cfg(req)["base"]
    cfg = {**cfg, "links": {"site": site, "post": site + "/p/{id}", "profile": site + "/@{handle}"}}
    body = json.dumps(cfg, separators=(",", ":"), ensure_ascii=False).encode()
    etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
    hdr = {"ETag": etag, "Cache-Control": "private, no-cache", "Vary": "Authorization, X-Country"}
    if if_none_match and etag in [x.strip() for x in if_none_match.split(",")]: return Response(status_code=304, headers=hdr)
    return Response(body, media_type="application/json", headers=hdr)

def bump(db: Session) -> int:
    R.invalidate(db)
    v = R.version(db) + 1; db.merge(M.KV(ns="config_meta", key="version", value={"v": v})); return v

@router.get("/admin/config/layers")
def get_layers(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return {"version": R.version(db), "layers": R.layers(db)}

HIST_NS, HIST_KEEP = "config_hist", 50

def _record(db: Session, layer_key: str, before, after, v: int, by: str, why: str = ""):
    """Version history per layer (EM-24-010 / admin version history): what it was, what it became, who, when."""
    db.add(M.KV(ns=HIST_NS, key=f"{layer_key}:{v}"[:80], value={"layer": layer_key, "v": v, "before": before, "after": after, "by": by, "at": M.now_ms(), "why": why}))
    rows = sorted(db.scalars(select(M.KV).where(M.KV.ns == HIST_NS, M.KV.key.like(f"{layer_key}:%"))).all(), key=lambda r: r.value.get("v", 0))
    for r in rows[:-HIST_KEEP]: db.delete(r)

@router.put("/admin/config/{layer_key}")
def put_layer(layer_key: str, override: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if err := R.validate_layer(layer_key, override, R.layers(db)): raise HTTPException(400, err)
    if err := R.validate_theme_layer(layer_key, override, R.layers(db)): raise HTTPException(422, err)
    old = db.get(M.KV, ("config", layer_key)); before = dict(old.value) if old else None
    db.merge(M.KV(ns="config", key=layer_key, value=override)); v = bump(db); _record(db, layer_key, before, override, v, a.handle)
    audit(db, a.handle, "config.layer_put", f"{layer_key} v{v}"); db.commit(); return {"ok": True, "version": v}

@router.get("/admin/config/{layer_key}/history")
def layer_history(layer_key: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == HIST_NS, M.KV.key.like(f"{layer_key}:%"))).all()
    return {"layer": layer_key, "items": sorted((r.value for r in rows), key=lambda x: -x.get("v", 0))}

class RollbackIn(BaseModel): toVersion: int; reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/config/{layer_key}/rollback")
def rollback_layer(layer_key: str, b: RollbackIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Restore the layer exactly as it was right after config version `toVersion` (validated like any edit; recorded as a new version)."""
    h = db.get(M.KV, (HIST_NS, f"{layer_key}:{b.toVersion}"[:80]))
    if not h: raise HTTPException(404, "No such version for this layer")
    target = h.value.get("after"); old = db.get(M.KV, ("config", layer_key)); before = dict(old.value) if old else None
    if target is None:
        if layer_key == "base": raise HTTPException(400, "The base layer can't be removed")
        if old: db.delete(old)
    else:
        rest = {**R.layers(db), layer_key: target}
        if err := R.validate_layer(layer_key, target, rest): raise HTTPException(400, f"That version no longer validates: {err}")
        db.merge(M.KV(ns="config", key=layer_key, value=target))
    v = bump(db); _record(db, layer_key, before, target, v, a.handle, f"rollback to v{b.toVersion}: {b.reason}")
    audit(db, a.handle, "config.layer_rollback", f"{layer_key} → v{b.toVersion} (now v{v}) · {b.reason[:120]}"); db.commit()
    return {"ok": True, "version": v, "restoredFrom": b.toVersion}

@router.delete("/admin/config/{layer_key}")
def del_layer(layer_key: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if layer_key == "base": raise HTTPException(400, "The base layer can't be deleted")
    r = db.get(M.KV, ("config", layer_key))
    if not r: raise HTTPException(404, "No such layer")
    rest = {k: v for k, v in R.layers(db).items() if k != layer_key}
    if "base" in rest and (err := R.validate_layer("base", rest["base"], rest)): raise HTTPException(400, err)
    before = dict(r.value); db.delete(r); v = bump(db); _record(db, layer_key, before, None, v, a.handle)
    audit(db, a.handle, "config.layer_delete", f"{layer_key} v{v}"); db.commit(); return {"ok": True, "version": v}

@router.get("/admin/config/preview")
def preview(country: str = "IN", slab: str | None = None, lang: str = "en", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return R.resolve(db, None, country=country[:2], lang=lang[:3], slab=slab[:30] if slab else None)

@router.get("/admin/theme/presets")
def theme_presets(a: M.User = Depends(STAFF)):
    return {m: [{"key": k, "default": k == R.THEME_DEFAULT[m], **v} for k, v in ps.items()] for m, ps in R.THEME_PRESETS.items()}

@router.get("/admin/zones")
def get_zones(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return R.zones(db)
@router.put("/admin/zones")
def put_zones(z: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    for k, v in z.items():
        if not isinstance(v, dict) or not isinstance(v.get("countries", []), list) or len(k) > 30: raise HTTPException(400, f"Zone {k} is invalid")
    db.merge(M.KV(ns="appcfg", key="zones", value=z)); bump(db); audit(db, a.handle, "config.zones", ",".join(z)); db.commit(); return z

@router.get("/admin/slabs")
def get_slabs(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return R.slabs(db)
@router.put("/admin/slabs")
def put_slabs(s: list = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not s or any(not isinstance(x, dict) or not isinstance(x.get("key"), str) or not isinstance(x.get("minFollowers", 0), int) for x in s): raise HTTPException(400, "Each slab needs key and minFollowers")
    db.merge(M.KV(ns="appcfg", key="slabs", value={"items": s})); bump(db); audit(db, a.handle, "config.slabs", ",".join(x["key"] for x in s)); db.commit(); return s

@router.get("/admin/languages")
def get_langs(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return R.languages(db)
@router.put("/admin/languages")
def put_langs(l: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    av = l.get("available")
    if not isinstance(av, list) or not av or any(not isinstance(x, str) or not 2 <= len(x) <= 3 for x in av) or l.get("default") not in av: raise HTTPException(400, "available must list codes and include default")
    v = {"available": av, "default": l["default"]}
    db.merge(M.KV(ns="appcfg", key="languages", value=v)); bump(db); audit(db, a.handle, "config.languages", ",".join(av)); db.commit(); return v
