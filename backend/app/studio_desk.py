"""Creator Studio 1.0, the staff side (Admin > Studio Tools): the work on the server, its safe limits, the engines, numbers per person, and one stop button.

Staff see numbers here, never a film, a project's words or a file's address. What is on for whom is ordinary config (studioTools.project in a layer: everyone, one app, one
plan, one kind of account), so every change is kept in the settings history and can be undone there. Here is only what the server itself needs (KV appcfg/studiodesk):
  GET /admin/studio/desk · PUT /admin/studio/desk · POST /admin/studio/work/{jid}/{stop|again} · POST /admin/studio/stop · POST /admin/studio/measure
  GET /admin/studio/people?q="""
import os, shutil, subprocess, tempfile, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, func, literal_column, or_, select
from sqlalchemy.orm import Session
from . import models as M
from . import studio_jobs as SJ
from .db import get_db
from .kvutil import kv_ms
from .perms import perm
from .security import audit

router = APIRouter(tags=["studio"])
KEY = ("appcfg", "studiodesk")
RULES = {"stopped": False, "atOnce": 2, "cpuMost": 0, "diskLeftGb": 5,
         "people3dNight": True, "people3dPerDay": 10, "people3dMaxMin": 20, "people3dMemoryGb": 6, "people3dDevice": "cpu", "people3dSamples": 96, "people3dSide": 900, "people3dMostMb": 200, "people3dTotalGb": 10}      # the 3D workshop (people3d.py), staff only
LIMITS = {"people3dPerDay": (1, 100), "people3dMaxMin": (1, 60), "people3dMemoryGb": (2, 64), "people3dSamples": (16, 256), "people3dSide": (256, 2048), "people3dMostMb": (10, 2000), "people3dTotalGb": (3, 500)}
def _n(k: str): return Field(default=None, ge=LIMITS[k][0], le=LIMITS[k][1], strict=True)
WHAT = {"project": "A film", "project_look": "Looking through a video", "export": "Download video", "convert_audio": "Video to audio", "tts": "Text to audio", "cut_video": "Video cutter", "cut_audio": "Audio cutter", "import": "Own video", "photos": "Video to photos",
        "colour": "Video colour", "shrink": "Smaller video", "gif": "Moving picture", "photo_change": "Change photos", "photos_pdf": "Photos to PDF", "people3d": "3D person"}


def rules(db: Session) -> dict:
    r = db.get(M.KV, KEY); return {**RULES, **{k: v for k, v in ((r.value if r else None) or {}).items() if k in RULES}}


def busy() -> float:
    """How much of the server's processor is asked for, in percent (one minute). More than 100: work is queueing."""
    try: return round(os.getloadavg()[0] / max(1, os.cpu_count() or 1) * 100, 1)
    except OSError: return 0.0


def free_gb() -> float:
    from .render import media_dir
    try: return round(shutil.disk_usage(media_dir()).free / 1024 ** 3, 1)
    except OSError: return 0.0


def waits(db: Session, lane: str | None = None) -> str | None:
    """Why no new film work starts now; None: it may. Asked by the queue each time (studio_jobs.run_once); what waits is never lost."""
    r = rules(db)
    if r["stopped"]: return "stopped"
    if r["cpuMost"] and busy() > r["cpuMost"]: return "processor"      # 0: not set yet
    if free_gb() < r["diskLeftGb"]: return "space"
    n = db.scalar(select(func.count()).select_from(M.KV).where(*SJ._where("status", "running"), *SJ._lane(lane), SJ._others())) or 0
    return "full" if n >= (1 if lane == "voice" else r["atOnce"]) else None      # voices: one after the other, beside the films; 3D work has its own place


def engines(db: Session) -> list[dict]:
    """Only what is really used here, whether it is installed, and how fast it was when measured on this server."""
    from . import captions as CP, studio_ffmpeg as SF
    r = db.get(M.KV, KEY); sp = ((r.value if r else None) or {}).get("speed") or {}; b = SF.binary()
    def have(x: str) -> bool:
        import importlib.util
        return importlib.util.find_spec(x) is not None
    return [{"key": "ffmpeg", "name": "FFmpeg", "does": "Cut, join, sound, saving", "licence": "GPL or LGPL, by how it was built", "here": bool(b), "speed": sp.get("ffmpeg")},
            {"key": "whisper", "name": "whisper.cpp", "does": "Words from speech", "licence": "MIT", "here": bool(CP.capable()), "speed": None},
            {"key": "pillow", "name": "Pillow", "does": "Captions, titles and stickers", "licence": "MIT-CMU", "here": have("PIL"), "speed": None},
            {"key": "opencv", "name": "OpenCV", "does": "Background away from a photo", "licence": "Apache 2.0", "here": have("cv2"), "speed": None},
            {"key": "blender", "name": "Blender", "does": "3D people for staff", "licence": "GPL 3 or later, a separate program", "here": _blender(db), "speed": None}]


def _blender(db: Session) -> bool:
    from .people3d import can
    from .rji_studio import config
    return can(config(db)) is not None


def took(db: Session, a: int, b: int) -> list[dict]:
    """What the server worked on from a to b: how many of each kind, for how many minutes, how many did not work. Finished films, RAJI clips and 3D people; nothing about whom."""
    out: dict = {}
    def add(what, v):
        s, e = int(v.get("startedAt") or 0), int(v.get("doneAt") or 0); ms = float(v["workSec"]) * 1000 if v.get("workSec") is not None else max(0, e - s) if s and e else 0      # work from before 26 Dec has only its start and end
        x = out.setdefault(what, {"what": what, "n": 0, "min": 0.0, "failed": 0}); x["n"] += 1; x["failed"] += v.get("status") == "failed"; x["min"] += ms / 60000
    ended = or_(M.KV.value["status"].as_string().in_(("done", "failed")), (M.KV.value["status"].as_string() == "cancelled") & M.KV.value["workSec"].as_string().is_not(None))      # stopped half way: that was work too
    for (v,) in db.execute(select(M.KV.value).where(M.KV.ns == SJ.NS, ended, kv_ms("at") >= a, kv_ms("at") < b)): add(WHAT.get(str(v.get("type")), "Magic Edit" if str(v.get("type")).startswith("magic_") else "Studio work"), v)
    for (v,) in db.execute(select(M.KV.value).where(M.KV.ns == "rji", M.KV.key.like("studio:%"), ended, kv_ms("at") >= a, kv_ms("at") < b)): add("RAJI pictures" if v.get("kind") == "picture" else "RAJI clips", v)
    return sorted(({**x, "min": round(x["min"], 1)} for x in out.values()), key=lambda x: (-x["min"], x["what"]))


@router.get("/admin/studio/desk")
def desk(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .studio_project import PARTS
    day = M.now_ms() - 86_400_000; status = literal_column("(kv.value ->> 'status')", String)
    by = dict(db.execute(select(status, func.count()).where(M.KV.ns == SJ.NS, kv_ms("at") > day).group_by(status)).all())
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == SJ.NS, or_(status.in_(("queued", "running")), (status == "failed") & (kv_ms("at") > day))).order_by(kv_ms("at").desc()).limit(100))]
    now = [{"id": j["id"], "what": WHAT.get(str(j.get("type")), "Magic Edit" if str(j.get("type")).startswith("magic_") else "Studio work"), "quality": (j.get("params") or {}).get("quality"), "side": j.get("side"), "status": j.get("status"), "progress": j.get("progress"), "tries": int(j.get("tries") or 0), "at": j.get("at"), "why": j.get("error")} for j in rows]
    return {"engine": SJ.ENGINE["name"], "today": by, "busy": busy(), "freeGb": free_gb(), "waits": waits(db), "rules": rules(db), "work": now, "engines": engines(db), "parts": [{"key": k, "label": v} for k, v in PARTS.items()]}


class RulesIn(BaseModel):
    stopped: bool | None = None; atOnce: int | None = Field(default=None, ge=1, le=16); cpuMost: int | None = Field(default=None, ge=0, le=400); diskLeftGb: int | None = Field(default=None, ge=2, le=2000)
    people3dNight: bool | None = None; people3dPerDay: int | None = _n("people3dPerDay"); people3dMaxMin: int | None = _n("people3dMaxMin"); people3dMemoryGb: int | None = _n("people3dMemoryGb"); people3dDevice: Literal["cpu", "gpu"] | None = None
    people3dSamples: int | None = _n("people3dSamples"); people3dSide: int | None = _n("people3dSide"); people3dMostMb: int | None = _n("people3dMostMb"); people3dTotalGb: int | None = _n("people3dTotalGb")


def _put(db: Session, v: dict) -> None:
    from .kvutil import kv_lock
    r = kv_lock(db, *KEY); r.value = {**(r.value or {}), **v}


@router.put("/admin/studio/desk")
def put(b: RulesIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    v = b.model_dump(exclude_none=True); _put(db, v); audit(db, a.handle, "studio.rules", str(v)[:200]); db.commit(); return desk(a, db)


def _end(r) -> None: r.value = {**r.value, "status": "cancelled", "doneAt": M.now_ms(), "progress": None}


@router.post("/admin/studio/stop")
def stop_all(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Nothing new starts, and films being made end within seconds. What waits stays in its place until staff start the work again; saved projects and finished films are not touched."""
    _put(db, {"stopped": True}); n = 0
    for r in db.scalars(select(M.KV).where(*SJ._where("status", "running")).with_for_update(skip_locked=True)):
        if r.value.get("type") in ("project", SJ.WORKSHOP): r.value = {**r.value, "status": "queued", "startedAt": None, "progress": None}; n += 1      # the worker sees it is no longer its own and stops; it is made again later
    audit(db, a.handle, "studio.stop", f"{n} films back to waiting"); db.commit(); return {"stopped": True, "back": n}


@router.post("/admin/studio/work/{jid}/{do}")
def work(jid: str, do: Literal["stop", "again"], a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (SJ.NS, jid[:40]), with_for_update=True)
    if not r: raise HTTPException(404, "Not found")
    v = r.value; magic = str(v.get("type")).startswith("magic_")
    if do == "stop":
        if v.get("status") not in ("queued", "running"): raise HTTPException(409, "It has already ended")
        if magic or (v.get("status") == "running" and v.get("type") not in ("project", SJ.WORKSHOP)): raise HTTPException(409, "This one is nearly done and can't be stopped")
        _end(r)
        from .studio_project import DOC
        if x := db.get(M.KV, (DOC, v["id"])): db.delete(x)
    else:
        if v.get("status") != "failed" or magic or v.get("type") == "project": raise HTTPException(409, "The person has to start this one again")      # a film's plan is deleted when it ends
        if v.get("type") == SJ.WORKSHOP:      # the same questions as for a new one, and it counts for today
            from . import people3d
            from .kvutil import kv_lock
            kv_lock(db, *KEY); people3d.allow(db, v["params"]); people3d.one_more(db, v["params"]); v = {**v, "at": M.now_ms()}
        r.value = {**v, "status": "queued", "tries": 0, "error": None}
    audit(db, a.handle, f"studio.work.{do}", v["id"]); db.commit(); return desk(a, db)


@router.post("/admin/studio/measure")
def measure(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Makes ten seconds of a moving test picture at 1080 and says how long it took here: a real number, not a guess."""
    from . import studio_ffmpeg as SF
    from .studio_render import encoder
    b = SF.binary()
    if not b: raise HTTPException(409, "No film engine is installed on this server")
    if waits(db) not in (None, "stopped"): raise HTTPException(409, "The server is busy. Try again later")
    with tempfile.TemporaryDirectory(prefix="studio-m-") as t:
        at = time.monotonic()
        p = subprocess.run([b, "-hide_banner", "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=10", "-pix_fmt", "yuv420p", *encoder(b, False), os.path.join(t, "m.mp4")], capture_output=True, timeout=300)
        sec = time.monotonic() - at
    if p.returncode: raise HTTPException(503, "The engine couldn't make the test film")
    v = {"at": M.now_ms(), "filmSec": 10, "tookSec": round(sec, 1), "busy": busy()}; _put(db, {"speed": {"ffmpeg": v}}); audit(db, a.handle, "studio.measure", str(v)[:200]); db.commit(); return desk(a, db)


@router.get("/admin/studio/people")
def people(q: str = Query(min_length=2, max_length=60), a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Numbers of one person: films today, projects kept, room used. Never what is in them."""
    from .realtime import feature
    from .routes_drafts import Draft
    x = q.strip().lstrip("@"); us = db.scalars(select(M.User).where(or_(M.User.id == x, func.lower(M.User.handle).in_((x.lower(), "@" + x.lower())), M.User.name.istartswith(x, autoescape=True))).limit(10)).all(); day = M.now_ms() - 86_400_000; out = []
    for u in us:
        js = [r.value for r in db.scalars(select(M.KV).where(*SJ._where("owner", u.id), kv_ms("at") > day).limit(1001))]
        out.append({"id": u.id, "name": u.name, "handle": u.handle, "films": sum(1 for j in js if j.get("type") == "project"), "other": sum(1 for j in js if j.get("type") not in ("project", "project_look", SJ.WORKSHOP)),
                    "projects": db.scalar(select(func.count()).select_from(Draft).where(Draft.user_id == u.id, Draft.kind == "studio")) or 0, "mb": round((db.scalar(select(func.coalesce(func.sum(M.MediaFile.size), 0)).where(M.MediaFile.owner_id == u.id)) or 0) / 1048576, 1),
                    "on": feature(db, u, "studioProjects") is True, "smart": feature(db, u, "studioSmart") is True})
    return {"items": out}
