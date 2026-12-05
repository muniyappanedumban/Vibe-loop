"""R49 (vibeloop2 lane) render ops, part 2: automatic edit SUGGESTIONS from the video itself (FFmpeg, self-hosted, no model, no download).
- silence: `silencedetect` finds pauses longer than a minimum → suggested cuts;
- scenes:  `select='gt(scene,T)',showinfo` finds scene changes → suggested split points.
Nothing is applied: each suggestion is an edit the person adds to their timeline (so it stays undoable).
Switches: features.videoTimeline AND features.autoEdits (both OFF). Usage: seconds of video analysed per person per month (IST), counted
ONLY when the job finished (a failure restores nothing because nothing was taken); the limit is the plan's (feature key auto_edits →
limits.autoEditMinutesPlus) or the free one (limits.autoEditMinutes). Jobs run on the render worker; one per Drop at a time.
  POST /posts/{pid}/suggest {kind: silence|scenes, minSilenceSec?, noiseDb?, sceneThreshold?}   → {status}
  GET  /posts/{pid}/suggest                                                                  → {status, kind, cuts|splits, usage}
  GET  /me/video/usage                                                                       → {usedSec, limitSec, month}"""
import logging, re, subprocess
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .config_resolver import BASE
from .security import audit, current_user

router = APIRouter()
BASE["features"].setdefault("autoEdits", False)
BASE["features"].setdefault("autoEditOneTap", False)
BASE["features"].setdefault("autoLook", False)   # R125: one or two of our existing looks suggested from the clip's light and colour; needs autoEdits, OFF   # R125: one tap → one edit plan (silences + scenes, splits on the beat); needs autoEdits, OFF
NS = "vsuggest"
SIL_START, SIL_END = re.compile(r"silence_start: (-?[\d.]+)"), re.compile(r"silence_end: (-?[\d.]+)")
SCENE = re.compile(r"pts_time:([\d.]+)")


def parse_silences(stderr: str, min_sec: float) -> list[dict]:
    out, start = [], None
    for line in stderr.splitlines():
        if (m := SIL_START.search(line)): start = max(0.0, float(m.group(1)))
        elif (m := SIL_END.search(line)) and start is not None:
            end = float(m.group(1))
            if end - start >= min_sec: out.append({"at": round(start, 2), "until": round(end, 2)})
            start = None
    return out[:500]


def parse_scenes(stderr: str) -> list[float]:
    return sorted({round(float(m.group(1)), 2) for m in SCENE.finditer(stderr)})[:500]


PAD = 0.0         # no trim here: the app leaves the air around each pause itself (lib/timeline.ts addSuggested), so it isn't trimmed twice
SNAP = 0.25       # a scene split moves to a beat this close


def plan_of(cuts: list[dict], splits: list[float], beats: list[float], dur: float, min_cut: float = 0.8) -> dict:
    """R125 one-tap edit, pure: the pauses worth cutting (not trimmed: PAD is 0 because the app keeps the air; at least min_cut long), and the scene
    splits, each moved to the nearest beat within SNAP seconds. The beat finder reads only the first 180 s of sound, so later splits stay where they are. Nothing here touches the video: the app adds the plan to the timeline as one
    step the person can undo. Splits inside a cut are dropped, and so are two splits closer than half a second."""
    out_cuts = []
    for c in cuts:
        a, b = round(c["at"] + PAD, 2), round(c["until"] - PAD, 2)
        if dur and b > dur: b = round(dur, 2)
        if b - a >= min_cut - 2 * PAD and b > a: out_cuts.append({"at": a, "until": b})
    def near(t: float) -> float:
        best = min(beats, key=lambda x: abs(x - t), default=None)
        return round(best, 2) if best is not None and abs(best - t) <= SNAP else t
    out_splits, onbeat = [], 0
    for t in sorted(splits):
        s = near(t)
        if any(c["at"] <= s <= c["until"] for c in out_cuts) or (dur and not 0 < s < dur): continue
        if out_splits and s - out_splits[-1] < 0.5: continue
        out_splits.append(s); onbeat += s != t        # counted only for a split that is kept
    kept = (dur - sum(c["until"] - c["at"] for c in out_cuts)) if dur else None
    return {"cuts": out_cuts[:300], "splits": out_splits[:300], "onBeat": onbeat, "keptSec": round(kept, 2) if kept is not None else None}


STAT = re.compile(r"lavfi\.signalstats\.(YAVG|SATAVG|UAVG|VAVG)=([\d.]+)")


def look_cmd(ff: str, src: str) -> list[str]:
    """One small frame a second, its light and colour printed (signalstats); the sound isn't read."""
    return [ff, "-hide_banner", "-nostats", "-i", src, "-an", "-vf", "fps=1,scale=160:-2,signalstats,metadata=print", "-f", "null", "-"]


def means(text: str) -> tuple[float, float, float, float]:
    """The clip's average brightness (Y), saturation, blue-difference (U) and red-difference (V), 0–255; 128 is neutral for U and V."""
    acc: dict[str, list[float]] = {"YAVG": [], "SATAVG": [], "UAVG": [], "VAVG": []}
    for k, v in STAT.findall(text): acc[k].append(float(v))
    m = lambda k, d: round(sum(acc[k]) / len(acc[k]), 1) if acc[k] else d
    return m("YAVG", 128.0), m("SATAVG", 40.0), m("UAVG", 128.0), m("VAVG", 128.0)


def look_of(y: float, sat: float, u: float, v: float) -> list[dict]:
    """R125, pure: at most two of OUR existing looks (mobile/src/components/Lens.tsx), each with why it suits this clip. The looks are colour
    overlays, so the words say "suits", never that a look repairs the video."""
    out: list[dict] = []
    def add(lens: str, why: str):
        if len(out) < 2 and all(x["lens"] != lens for x in out): out.append({"lens": lens, "why": why})
    if y < 75: add("neon", "dark")
    elif y > 185: add("natural", "bright")
    if sat < 30: add("cinematic", "muted")
    if v > u + 8: add("warm", "warm")
    elif u > v + 8: add("cool", "cool")
    if not out: add("portrait", "balanced")
    return out


def silence_cmd(ff: str, src: str, noise_db: int, min_sec: float) -> list[str]:
    return [ff, "-hide_banner", "-nostats", "-i", src, "-af", f"silencedetect=noise={noise_db}dB:d={min_sec}", "-f", "null", "-"]


def scene_cmd(ff: str, src: str, thr: float) -> list[str]:
    return [ff, "-hide_banner", "-nostats", "-i", src, "-an", "-vf", f"select='gt(scene,{thr})',showinfo", "-f", "null", "-"]


def _need(db: Session, u: M.User):
    from .realtime import feature
    if not (feature(db, u, "videoTimeline") and feature(db, u, "autoEdits")): raise HTTPException(403, "Automatic edits aren't available right now")


def _month() -> str:
    import datetime as dt
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m")


def limit_sec(db: Session, u: M.User) -> int:
    from .user_app import setting
    from .entitlements import has
    key = "limits.autoEditMinutesPlus" if has(db, u, "auto_edits") else "limits.autoEditMinutes"
    v = setting(db, key, u); return int(v) * 60 if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else 0


def used_sec(db: Session, uid: str) -> int:
    r = db.get(M.KV, ("vusage", f"{uid}:{_month()}")); return (int((r.value or {}).get("sec", 0)) + int((r.value or {}).get("held", 0))) if r else 0


def _row(db: Session, uid: str, month: str | None = None) -> M.KV:
    """The person's usage row for a month (default: this one), locked (one lock per person for reserve, charge and release).
    Two first requests at once: the insert is ON CONFLICT DO NOTHING, then both read the one row under the lock."""
    k = f"{uid}:{month or _month()}"; r = db.get(M.KV, ("vusage", k), with_for_update=True)
    if not r:
        ins = (__import__("sqlalchemy.dialects.postgresql", fromlist=["insert"]).insert if db.bind.dialect.name == "postgresql"
               else __import__("sqlalchemy.dialects.sqlite", fromlist=["insert"]).insert)
        db.execute(ins(M.KV).values(ns="vusage", key=k, value={"sec": 0, "held": 0}).on_conflict_do_nothing())
        r = db.get(M.KV, ("vusage", k), with_for_update=True, populate_existing=True)
    return r


def reserve(db: Session, u: M.User, sec: int):
    """At queue time: the estimate is held against the limit under the person's lock, so several queued jobs can't pass together."""
    r = _row(db, u.id); v = dict(r.value or {})
    if int(v.get("sec", 0)) + int(v.get("held", 0)) + sec > limit_sec(db, u): raise HTTPException(402, "You've used this month's automatic-edit time")
    v["held"] = int(v.get("held", 0)) + sec; r.value = v


def settle(db: Session, uid: str, held: int, real: int | None, month: str | None = None):
    """In the worker, under the same lock: the hold is released from the month it was placed in; the real seconds are charged only when the job finished."""
    r = _row(db, uid, month); v = dict(r.value or {})
    v["held"] = max(0, int(v.get("held", 0)) - held)
    if real is not None: v["sec"] = int(v.get("sec", 0)) + real
    r.value = v


log = logging.getLogger("vibeloop.video_ops")


class SuggestIn(BaseModel):
    kind: Literal["silence", "scenes", "auto", "look"]; minSilenceSec: float = Field(default=0.6, ge=0.2, le=5)
    noiseDb: int = Field(default=-35, ge=-60, le=-10); sceneThreshold: float = Field(default=0.35, ge=0.1, le=0.9)


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden or p.media_kind != "video": raise HTTPException(404, "Post not found")
    return p


@router.post("/posts/{pid}/suggest")
def request(pid: str, b: SuggestIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); p = _mine(db, pid, u)
    if b.kind in ("auto", "look"):
        from .realtime import feature
        if b.kind == "look" and not feature(db, u, "autoLook"): raise HTTPException(403, "Look suggestions aren't available right now")
        if b.kind == "auto" and not feature(db, u, "autoEditOneTap"): raise HTTPException(403, "One-tap editing isn't available right now")
    from .ai_stop import refuse; refuse(db)   # R114 ai_stop port: the emergency stop refuses a new video/AI job before anything is written
    j = db.get(M.KV, (NS, p.id))
    if j and (j.value or {}).get("status") in ("queued", "running"): return {"status": j.value["status"]}
    from . import render as R
    from .routes_uploads import probe_duration
    from .video_edit import _state
    src = _state(p)["base"]                                      # the video the timeline's times belong to, not the one already cut
    db.commit()      # nothing is held while the file is fetched and read
    path = R.path_of(src or "")
    est = int(probe_duration(path) or 0) if path else 0          # the server's own measure of the file, not the app's word
    est = max(est, 1)
    reserve(db, u, est)
    db.merge(M.KV(ns=NS, key=p.id, value={"status": "queued", "by": u.id, "src": src, "req": b.model_dump(), "at": M.now_ms(), "held": est, "month": _month()}))
    audit(db, u.handle, "video.suggest", f"{p.id} {b.kind}"); db.commit(); return {"status": "queued"}


@router.get("/posts/{pid}/suggest")
def result(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); p = _mine(db, pid, u); j = db.get(M.KV, (NS, p.id)); v = (j.value if j else None) or {"status": "none"}
    return {k: v.get(k) for k in ("status", "kind", "cuts", "splits", "plan", "looks", "error")} | {"usage": {"usedSec": used_sec(db, u.id), "limitSec": limit_sec(db, u)}}


@router.get("/me/video/usage")
def usage(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); r = db.get(M.KV, ("vusage", f"{u.id}:{_month()}")); v = (r.value if r else None) or {}
    return {"usedSec": int(v.get("sec", 0)), "heldSec": int(v.get("held", 0)), "limitSec": limit_sec(db, u), "month": _month()}


def process(db: Session, row: M.KV) -> str:
    """One job, on the render worker. Usage is counted only when it finished."""
    from . import render as R
    v = dict(row.value or {}); req = v.get("req") or {}
    def finish(status, charge: int | None = None, **kw):
        settle(db, v["by"], int(v.get("held", 0)), charge, v.get("month"))       # the hold goes; the real seconds only when done
        row.value = {**v, "status": status, "kind": req.get("kind"), "held": 0, **kw}; db.commit(); return status
    if not R.FFMPEG: return finish("unavailable", error="FFmpeg isn't installed on this server")
    src = R.path_of(v.get("src") or "")
    if not src: return finish("failed", error="The video file isn't here")
    try:
        if req.get("kind") == "look":
            r = subprocess.run(look_cmd(R.FFMPEG, src), capture_output=True, text=True, timeout=600)
            if r.returncode == 0: out = {"looks": look_of(*means(r.stdout + r.stderr))}
        elif req.get("kind") == "auto":
            ms = float(req.get("minSilenceSec", 0.6))
            r = subprocess.run(silence_cmd(R.FFMPEG, src, int(req.get("noiseDb", -35)), ms), capture_output=True, text=True, timeout=600)
            if r.returncode == 0:
                cuts = parse_silences(r.stderr, ms)
                r = subprocess.run(scene_cmd(R.FFMPEG, src, float(req.get("sceneThreshold", 0.35))), capture_output=True, text=True, timeout=600)
            if r.returncode == 0:
                from .routes_uploads import probe_duration
                try:
                    from .studio_fx import beats_of
                    beats = beats_of(src)["beats"]
                except Exception: beats = []                    # a clip without sound, or sound FFmpeg can't read: plan without beats
                out = {"cuts": cuts, "splits": parse_scenes(r.stderr), "plan": plan_of(cuts, parse_scenes(r.stderr), beats, float(probe_duration(src) or 0))}
        elif req.get("kind") == "silence":
            r = subprocess.run(silence_cmd(R.FFMPEG, src, int(req.get("noiseDb", -35)), float(req.get("minSilenceSec", 0.6))), capture_output=True, text=True, timeout=600)
            out = {"cuts": parse_silences(r.stderr, float(req.get("minSilenceSec", 0.6)))}
        else:
            r = subprocess.run(scene_cmd(R.FFMPEG, src, float(req.get("sceneThreshold", 0.35))), capture_output=True, text=True, timeout=600)
            out = {"splits": parse_scenes(r.stderr)}
        if r.returncode != 0:      # FFmpeg's own words name the server's files: for the log, never for the person
            log.warning("video_ops job %s: %s", row.key, (r.stderr or "")[-400:]); return finish("failed", error="The analysis didn't work. Try again.")
        from .routes_uploads import probe_duration
        dur = probe_duration(src) or 0
    except subprocess.TimeoutExpired: return finish("failed", error="The video took too long to analyse")
    except Exception:                                            # any other error: the hold is still released, never left "running"
        db.rollback(); log.exception("video_ops job %s", row.key); return finish("failed", error="The analysis didn't work. Try again.")
    return finish("done", charge=max(1, int(dur or 1)), **out)


STALE_MS = (600 + 300) * 1000   # the FFmpeg timeout plus a margin: a job running longer belongs to a worker that died


def reap(db: Session) -> int:
    """Jobs left "running" by a crashed worker: the hold is released (nothing charged) and the job shows failed, so it can be asked again."""
    n = 0; cut = M.now_ms() - STALE_MS
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "running").with_for_update(skip_locked=True).limit(50)).all()
    for row in rows:
        v = dict(row.value or {})
        if int(v.get("started", 0)) > cut: continue
        settle(db, v["by"], int(v.get("held", 0)), None, v.get("month"))
        row.value = {**v, "status": "failed", "held": 0, "error": "The analysis stopped. Try again."}; n += 1
    db.commit(); return n


def _claim(db: Session) -> M.KV | None:
    """One job per transaction: taken under SKIP LOCKED, marked running and committed before any work, so no other worker takes it."""
    row = db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "queued").with_for_update(skip_locked=True).limit(1))
    if not row: return None
    row.value = {**row.value, "status": "running", "started": M.now_ms()}; db.commit(); return row


def run_pending(limit: int = 2) -> int:
    db = SessionLocal(); n = 0
    try:
        reap(db)
        while n < limit and (row := _claim(db)): process(db, row); n += 1
        return n
    finally: db.close()
