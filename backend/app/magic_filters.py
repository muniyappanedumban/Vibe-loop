"""Magic filters (owner device test #10 / vlq #329, extends Vibe Lenses): looks applied to a photo by our own FFmpeg, so
everyone sees the same result (lenses are only on-screen overlays). Works for Drops, Hush photos and Moments.

  GET  /media/magic/filters             the filters admins left on
  POST /media/magic {url, filter, strength?}  your own uploaded photo → a NEW unpublished photo with the look baked in (NOT access-controlled: until it is used, anyone with its exact URL can open it, like any fresh upload)
                                              (the original is untouched; use the new url when you post or send)
  PUT  /admin/magic/filters {off: [...]}      turn individual filters off (config permission)
Switch: features.magicFilters (off by default). Photos only, ≤ 4096 px; the output keeps the sender as owner.
"""
import os, re, secrets, subprocess
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, render
from .config_resolver import BASE
from .db import get_db
from .perms import perm
from .security import current_user, audit

BASE["features"]["magicFilters"] = False
router = APIRouter(tags=["media"])
# name → (label, ffmpeg filter with {s} = strength 0.2–1.0)
FILTERS = {
    "noir":     ("Midnight Ink", "hue=s=0,eq=contrast={c}"),
    "sepia":    ("Old Letter", "colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131"),
    "vivid":    ("Rangoli", "eq=saturation={sat}:contrast={c}"),
    "vintage":  ("Attic Light", "curves=preset=vintage,vignette=PI/5"),
    "warm":     ("Sandhya", "colorbalance=rs={s}:gs=0.05:bs=-{s}"),
    "cool":     ("First Rain", "colorbalance=rs=-{s}:gs=0:bs={s}"),
    "dream":    ("Moonmilk", "split[a][b];[b]gblur=sigma=12[bb];[a][bb]blend=all_mode=screen:all_opacity={s}"),
    "sketch":   ("Pencil Line", "edgedetect=mode=colormix:high=0.2,hue=s=0"),
    "pop":      ("Mela", "eq=saturation=1.8:brightness=0.03,unsharp=5:5:0.8"),
    "fade":     ("Washed Cotton", "curves=all='0/0.12 1/0.92',eq=saturation=0.75"),
    # owner 17 Dec 2026: twelve more, for story pictures too
    "golden":   ("Golden Hour", r"colorbalance=rs={s}:gs=0.08:bs=-{s}:rh=0.12:bh=-0.10,eq=saturation=1.15:gamma=1.06"),
    "neon":     ("Neon Bazaar", r"eq=saturation={sat}:contrast={c},hue=h=18,colorbalance=bs={s}:rm=0.10"),
    "duotone":  ("Indigo Dye", r"hue=s=0,eq=contrast={c},curves=r='0/0.10 1/1':g='0/0.06 1/0.86':b='0/0.36 1/0.74'"),
    "comic":    ("Comic Page", r"split[a][b];[b]hue=s=0,edgedetect=mode=wires:low=0.10:high=0.25,negate,format=gbrp[e];[a]median=radius=3,eq=saturation={sat}:contrast={c},format=gbrp[p];[p][e]blend=all_mode=multiply,format=yuv420p"),
    "oil":      ("Oil Canvas", r"median=radius=7,unsharp=7:7:1.4,eq=saturation={sat}"),
    "pixel":    ("Pixel Play", r"scale=trunc(iw/10):-1:flags=area,scale=iw*10:-1:flags=neighbor,eq=saturation={sat}"),
    "film":     ("Cinema Night", r"colorbalance=rs=-{s}:bs={s}:rh={s}:bh=-{s},eq=contrast={c}:saturation=0.95,noise=alls=10:allf=t,vignette=PI/4.5"),
    "glow":     ("Diya Glow", r"format=gbrp,split[a][b];[b]gblur=sigma=26,colorchannelmixer=rr=1.8:gg=1.2:bb=0.4[g];[a][g]blend=all_mode=screen:all_opacity={s},format=yuv420p"),
    "ghost":    ("Colour Echo", r"rgbashift=rh=-14:bh=14:gv=5,eq=contrast={c}"),
    "mirror":   ("Mirror Pond", r"split[a][b];[a]crop=iw/2:ih:0:0[l];[b]crop=iw/2:ih:0:0,hflip[r];[l][r]hstack"),
    "spot":     ("Spotlight", r"scale=min(2048\,iw):-1,split[a][b];[b]hue=s=0,eq=brightness=-0.12[g];[a][g]blend=all_expr='A*(1-clip((hypot(X-W/2\,Y-H/2)/hypot(W/2\,H/2)-0.35)*2.5\,0\,1))+B*clip((hypot(X-W/2\,Y-H/2)/hypot(W/2\,H/2)-0.35)*2.5\,0\,1)'"),
    "frost":    ("Hill Mist", r"eq=saturation=0.7:brightness=0.06,colorbalance=bs={s}:bh=0.12,split[a][b];[b]gblur=sigma=20[bb];[a][bb]blend=all_mode=lighten:all_opacity=0.5"),
}

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "magicFilters"): raise HTTPException(404, "Not available")

def disabled(db: Session) -> set[str]:
    r = db.get(M.KV, ("magic_filters", "off")); return set((r.value or {}).get("off", [])) if r else set()

# The new list (filter_catalog, 26 Dec) has these as a colour look or as a photo filter, so while it is on they are not offered a second time.
AS_LOOK = {"noir", "sepia", "vivid", "vintage", "warm", "cool", "pop", "fade", "golden", "neon", "duotone", "film"}
AS_ART = {"sketch", "comic", "oil"}
PLAY = {"pixel", "ghost", "mirror"}      # jokes, not photo work (owner 27 Dec): not beside the new list

def retired(db: Session, u: M.User) -> set[str]:
    from .realtime import feature
    if not feature(db, u, "trueFilters"): return set()
    return AS_LOOK | PLAY | (AS_ART if feature(db, u, "artFilters") else set())

@router.get("/media/magic/filters")
def list_filters(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); off = disabled(db) | retired(db, u)
    return [{"id": k, "label": v[0]} for k, v in FILTERS.items() if k not in off]

@router.get("/admin/magic/filters")
def all_filters(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    off = disabled(db); return [{"id": k, "label": v[0], "on": k not in off} for k, v in FILTERS.items()]

class OffIn(BaseModel): off: list[str] = Field(default_factory=list, max_length=len(FILTERS))
@router.put("/admin/magic/filters")
def set_off(b: OffIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    bad = [x for x in b.off if x not in FILTERS]
    if bad: raise HTTPException(400, f"Unknown filter {bad[0]}")
    from .kvutil import kv_lock
    kv_lock(db, "magic_filters", "off").value = {"off": sorted(set(b.off))}      # locked: no lost update against PUT /admin/filters
    audit(db, a.handle, "magic.filters_off", ",".join(b.off)); db.commit()
    return {"off": sorted(set(b.off))}

def vf(name: str, strength: float) -> str:
    s = max(0.2, min(1.0, strength))
    f = FILTERS[name][1]
    if "{" not in f and "[" not in f and s < 1:      # a fixed look: mixed with the original by the strength, so Light/Medium are real for every filter
        return f"format=gbrp,split[a][b];[b]{f},format=gbrp[f];[a][f]blend=all_mode=normal:all_opacity={round(s, 3)}"
    return f.format(s=round(0.35 * s, 3), c=round(1 + 0.3 * s, 3), sat=round(1 + 0.8 * s, 3))

class MagicIn(BaseModel):
    url: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$"); filter: str = Field(max_length=20); strength: float = Field(default=0.7, ge=0.2, le=1.0)
    use: str | None = Field(default=None, pattern=r"^(post|blink|chat|ads)$"); pay: int = Field(default=0, ge=0, le=100_000)      # from the Magic Edit screen: its place, its day's count

@router.post("/media/magic")
def apply(b: MagicIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .ai_stop import refuse; refuse(db)   # R114 ai_stop port: the emergency stop refuses a new video/AI job before anything is written
    if b.filter not in FILTERS or b.filter in disabled(db): raise HTTPException(400, "That filter isn't available")
    mf = db.get(M.MediaFile, b.url.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id: raise HTTPException(404, "Photo not found")
    if mf.kind != "image" or mf.view_once: raise HTTPException(400, "Magic filters work on your own photos")
    if not render.FFMPEG: raise HTTPException(503, "Photo tools aren't available right now")
    got = None
    if b.use:
        from . import magic_edit as ME
        got = ME.take(db, u, "filters", ME.gate(db, u, "filters", b.use), b.use, 1, b.pay)
    db.commit()      # nothing is held while the file is fetched and FFmpeg works
    src = render.path_of(b.url)
    if not src:
        if got: ME.give_back(db, u.id, got)
        raise HTTPException(404, "Photo not found")
    tmp = os.path.join(render.media_dir(), f"magic-{secrets.token_hex(6)}.jpg")
    filt = vf(b.filter, b.strength); graph = "-filter_complex" if "[" in filt else "-vf"
    try: render.run([render.FFMPEG, "-y", "-v", "error", "-i", src, graph, f"scale='min(4096,iw)':-1,{filt}" if graph == "-vf" else f"[0:v]scale='min(4096,iw)':-1,{filt}", "-frames:v", "1", "-q:v", "3", tmp])
    except RuntimeError as e: import logging; logging.getLogger("vibeloop.magic").warning("magic filter failed: %s", e); got and ME.give_back(db, u.id, got); raise HTTPException(422, "Couldn't apply that filter to this photo")
    finally: render.release(src)
    out, url = render._new_media(db, u.id, tmp, "image", "image/jpeg", "jpg", mf)
    out.public = False
    if got: ME.done(db, u.id, got)
    db.commit()
    from . import storage
    storage.commit(os.path.join(render.media_dir(), url.split("/")[-1]), url.split("/")[-1], "image/jpeg")
    from .media_links import view      # private until it is posted: the owner's own short link to look at it
    return {"url": url, "filter": b.filter, "strength": b.strength, "view": view(db, url, u.id)}
