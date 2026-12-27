"""R49 (vibeloop2 lane): the edit document of a video Drop, and caption export. Everything OFF by default; no model, no download.

The edit document is a multi-track timeline (owner pictures 1–2) kept as data beside Post.edit, rendered later by the existing worker:
  GET  /posts/{pid}/timeline                 author only: {version, tracks, at}; an empty document when none was saved
  PUT  /posts/{pid}/timeline {version, tracks}   the version you read (409 if someone saved since: never a silent overwrite)
  GET  /posts/{pid}/timeline/history         the last 20 saved versions (undo / restore across sessions)
  POST /posts/{pid}/timeline/restore {version}   a saved version comes back as a NEW version (nothing is lost)
  POST /posts/{pid}/timeline/render {version}    puts the saved edit on the video (cuts, music, captions), always from the video as it was before
       any timeline edit, so nothing is applied twice; GET says how far it is
Tracks: video, voice, captions, translation, gfx, broll, music, sfx, overlay; each {id, kind, hidden, locked, items:[{id, at, until, …}]}.
A locked track can't be changed by a save (the app unlocks it first). Limits: 12 tracks, 500 items, 0–3600 s, at < until.
Switch: features.videoTimeline (OFF).

Captions out (sec 7): GET /posts/{pid}/captions.srt and .vtt, author only, features.captionExport (OFF). A caption may carry `alt`, a
second line (e.g. Tanglish under Tamil): both lines go into the file, so a bilingual track is one export."""
import json
from typing import Literal
from fastapi import APIRouter, Body, Depends, HTTPException, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
from .security import audit, current_user

router = APIRouter()
BASE["features"].setdefault("videoTimeline", False)
BASE["features"].setdefault("captionExport", False)
NS, HIST = "timeline", "timelineHist"
KINDS = ("video", "voice", "captions", "translation", "gfx", "broll", "music", "sfx", "overlay")
MAX_TRACKS, MAX_ITEMS, MAX_SEC, KEEP = 12, 500, 3600.0, 20
MAX_DOC, MAX_HIST = 256_000, 2_000_000   # bytes of one document, and of all kept versions together (oldest go first)


def _need(db: Session, u: M.User, flag: str):
    from .realtime import feature
    on = feature(db, u, "videoTimeline") if flag == "videoTimeline" else feature(db, u, "duckCurve") if flag == "duckCurve" else feature(db, u, "captionExport")   # literal names (switch registry)
    if not on: raise HTTPException(403, "Video editing isn't available right now")


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    if p.media_kind != "video": raise HTTPException(400, "The timeline is for video Drops")
    return p


class Item(BaseModel):
    model_config = {"extra": "allow"}
    id: str = Field(min_length=1, max_length=40); at: float = Field(ge=0, le=MAX_SEC); until: float = Field(gt=0, le=MAX_SEC)
    @model_validator(mode="after")
    def _order(self):
        if self.until <= self.at: raise ValueError("an item ends after it starts")
        if len(json.dumps(self.model_extra or {})) > 4000: raise ValueError("an item's settings are too big")
        return self


class Track(BaseModel):
    id: str = Field(min_length=1, max_length=40); kind: Literal[KINDS]  # type: ignore[valid-type]
    hidden: bool = False; locked: bool = False; items: list[Item] = Field(default_factory=list, max_length=MAX_ITEMS)


class DocIn(BaseModel):
    version: int = Field(ge=0); tracks: list[Track] = Field(max_length=MAX_TRACKS)
    @model_validator(mode="after")
    def _ids(self):
        if len({t.id for t in self.tracks}) != len(self.tracks): raise ValueError("track ids must differ")
        if sum(len(t.items) for t in self.tracks) > MAX_ITEMS: raise ValueError(f"at most {MAX_ITEMS} items in all")
        return self


def _doc(db: Session, pid: str) -> dict:
    r = db.get(M.KV, (NS, pid)); return dict(r.value) if r and r.value else {"version": 0, "tracks": [], "at": None}


@router.get("/posts/{pid}/timeline")
def get_timeline(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "videoTimeline"); p = _mine(db, pid, u); s = _state(p); out = _doc(db, p.id) | s | {"seconds": _seconds(db, s["base"])}
    j = db.get(M.KV, ("render", p.id))      # R187 G7: how far a render is (0..0.99) while it runs; the job retries by itself (render.MAX_ATTEMPTS)
    out["renderProgress"] = (j.value or {}).get("progress") if j and (j.value or {}).get("status") == "running" else None
    db.commit(); return out


def _seconds(db: Session, url: str | None) -> float | None:
    """The video's real length; measured once when the upload didn't say (a guess would move every item that lies after it)."""
    mf = db.get(M.MediaFile, (url or "").split("/")[-1].split(".")[0])
    if mf and not mf.duration_sec:
        from . import render as R
        from .routes_uploads import probe_duration
        path = R.path_of(url or "")
        if path:
            try: sec = probe_duration(path)
            finally: R.release(path)
            if sec: mf.duration_sec = sec      # the caller commits: render_edit holds the post's row here
    return float(mf.duration_sec) if mf and mf.duration_sec else None


def _state(p: M.Post) -> dict:
    """render: queued|running|done|failed…; shown: the version the video now has (0 = none); base: the video the timeline's times belong to."""
    e = p.edit or {}; tl = e.get("tl") or {}; on = tl.get("out") == p.media_url
    return {"render": e.get("render"), "shown": int(tl.get("version") or 0) if on else 0, "base": (e.get("source") if on else None) or p.media_url,
            "captionsNotBurned": int(tl.get("captionsNotBurned") or 0) if on else 0}      # >0: "Some captions are only in the subtitle file"


def _save(db: Session, p: M.Post, u: M.User, tracks: list, why: str) -> dict:
    cur = _doc(db, p.id); new = {"version": cur["version"] + 1, "tracks": tracks, "at": M.now_ms()}
    db.merge(M.KV(ns=NS, key=p.id, value=new))
    h = db.get(M.KV, (HIST, p.id)); rows = list((h.value if h else None) or [])
    rows = [new, *rows][:KEEP]
    while len(rows) > 1 and len(json.dumps(rows)) > MAX_HIST: rows = rows[:-1]          # the kept versions stay bounded: oldest go first
    db.merge(M.KV(ns=HIST, key=p.id, value=rows))
    audit(db, u.handle, "timeline.save", f"{p.id} v{new['version']} {why}"[:200]); db.commit()
    return new


@router.put("/posts/{pid}/timeline")
def put_timeline(pid: str, b: DocIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "videoTimeline")
    p = db.get(M.Post, pid[:40], with_for_update=True)       # two saves at once: one waits and then sees the newer version
    if not p or p.author_id != u.id or p.hidden or p.media_kind != "video": raise HTTPException(404, "Post not found")
    cur = _doc(db, p.id)
    if b.version != cur["version"]: raise HTTPException(409, "This edit was saved somewhere else meanwhile — here is the newer one")
    old = {t["id"]: t for t in cur["tracks"]}; new = {t.id: t.model_dump() for t in b.tracks}
    for tid, o in old.items():
        if not o.get("locked"): continue
        n = new.get(tid)
        if n is None: raise HTTPException(409, f"Track {tid} is locked")                          # a locked track can't be removed
        if {**n, "locked": True} != o: raise HTTPException(409, f"Track {tid} is locked")          # nor changed, also not in the save that unlocks it
    tracks = [t.model_dump() for t in b.tracks]
    if len(json.dumps(tracks)) > MAX_DOC: raise HTTPException(413, "This edit is too big to keep — split it into shorter pieces")
    return _save(db, p, u, tracks, "edit")


@router.put("/posts/{pid}/timeline/duck")
def put_duck(pid: str, level: Literal["light", "normal", "strong"] = Body(..., embed=True), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R72 (features.duckCurve, OFF): how far the music goes down under the voice when this video is rendered. KV ns "duckcurve" (erased with the Drop's author)."""
    _need(db, u, "videoTimeline"); _need(db, u, "duckCurve")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden or p.media_kind != "video": raise HTTPException(404, "Post not found")
    db.merge(M.KV(ns="duckcurve", key=p.id, value={"level": level})); db.commit(); return {"level": level}


@router.get("/posts/{pid}/timeline/duck")
def get_duck(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "videoTimeline"); _need(db, u, "duckCurve")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    r = db.get(M.KV, ("duckcurve", p.id)); return {"level": (r.value or {}).get("level") if r else "normal"}


@router.get("/posts/{pid}/timeline/history")
def history(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "videoTimeline"); p = _mine(db, pid, u)
    h = db.get(M.KV, (HIST, p.id)); return [{"version": r["version"], "at": r["at"], "tracks": len(r["tracks"])} for r in ((h.value if h else None) or [])]


class RestoreIn(BaseModel): version: int = Field(ge=1)


@router.post("/posts/{pid}/timeline/restore")
def restore(pid: str, b: RestoreIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "videoTimeline")
    p = db.get(M.Post, pid[:40], with_for_update=True)
    if not p or p.author_id != u.id or p.hidden or p.media_kind != "video": raise HTTPException(404, "Post not found")
    h = db.get(M.KV, (HIST, p.id)); old = next((r for r in ((h.value if h else None) or []) if r["version"] == b.version), None)
    if not old: raise HTTPException(404, "That version isn't kept any more")
    return _save(db, p, u, old["tracks"], f"restore v{b.version}")


class RenderIn(BaseModel): version: int = Field(ge=1)


@router.post("/posts/{pid}/timeline/render/cancel")
def render_cancel(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R187 G7: stop the author's own render. Queued: cancelled at once. Running: the worker stops FFmpeg within about a second
    (render._reporter) and ends the job as cancelled. Nothing changes on the post: the video people see stays as it was."""
    _need(db, u, "videoTimeline")
    p = db.get(M.Post, pid[:40], with_for_update=True)
    if not p or p.author_id != u.id or p.hidden or p.media_kind != "video": raise HTTPException(404, "Post not found")
    j = db.get(M.KV, ("render", p.id), with_for_update=True); v = dict((j.value or {}) if j else {})
    if v.get("status") == "queued":
        j.value = {**v, "status": "cancelled", "error": "Stopped. The video people see is unchanged."}; p.edit = {**(p.edit or {}), "render": "cancelled"}
    elif v.get("status") == "running": j.value = {**v, "cancel": True}
    else: raise HTTPException(409, "Nothing is being made right now")
    audit(db, u.handle, "timeline.render_cancel", p.id); db.commit()
    return _state(p) | {"renderProgress": None}


@router.post("/posts/{pid}/timeline/render")
def render_edit(pid: str, b: RenderIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "videoTimeline")
    from . import render as R, timeline_render as TR
    p = db.get(M.Post, pid[:40], with_for_update=True)
    if not p or p.author_id != u.id or p.hidden or p.media_kind != "video" or not p.media_url: raise HTTPException(404, "Post not found")
    e = p.edit or {}; doc = _doc(db, p.id)
    if b.version != doc["version"]: raise HTTPException(409, "This edit was saved somewhere else meanwhile — here is the newer one")
    if e.get("duetOf"): raise HTTPException(400, "A duet can't be edited on the timeline")
    if e.get("render") in ("queued", "running"): raise HTTPException(409, "The video is still being prepared. Try again in a minute")
    if not R.enabled(db, u): raise HTTPException(403, "Video editing isn't available right now")
    if not e.get("rendered") and (e.get("trimStart") or e.get("trimEnd") or e.get("denoise") or e.get("loudness") or e.get("noise") in ("less", "least") or any(e.get("eq") or []) or e.get("picture") or float(e.get("speed") or 1) != 1):   # its trim and sound must be in the file first, or it would come back
        R.enqueue(db, p, u); db.commit(); raise HTTPException(409, "The video is still being prepared. Try again in a minute")
    cuts = TR.cuts_of(doc); base = _state(p)["base"]
    if len(cuts) > TR.MAX_CUTS: raise HTTPException(400, f"At most {TR.MAX_CUTS} cuts in one video")
    sec = _seconds(db, base)
    if cuts and sec and TR.after(sec, cuts) < 1: raise HTTPException(400, "These cuts leave nothing of the video")
    # on the post itself, so an approval given to the old version (ads) no longer fits from this moment
    p.edit = {**e, "tl": {**(e.get("tl") or {}), "asked": [doc["version"], M.now_ms()]}}
    R.enqueue(db, p, u, src=base, timeline={"version": doc["version"], "tracks": doc["tracks"]})
    audit(db, u.handle, "timeline.render", f"{p.id} v{doc['version']}"); db.commit()
    return _state(p)


# ---------------- captions out ----------------
def _ts(sec: float, sep: str) -> str:
    ms = int(round(max(0.0, sec) * 1000)); h, ms = divmod(ms, 3_600_000); m, ms = divmod(ms, 60_000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _clean(t: str) -> str: return " ".join(str(t or "").replace("-->", "→").split())
def _vtt_text(t: str) -> str: return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")   # no tags or entities pass through


def cues(caps: list) -> list[tuple[float, float, list[str]]]:
    out = []; caps = sorted(caps or [], key=lambda c: c.get("at", 0))      # the next cue is the next in time
    for i, c in enumerate(caps):
        at = float(c.get("at") or 0); until = c.get("until")
        nxt = float(caps[i + 1].get("at")) if i + 1 < len(caps) and caps[i + 1].get("at") is not None else at + 3
        end = float(until) if until is not None and float(until) > at else max(at + 0.5, min(nxt, at + 5))
        lines = [x for x in (_clean(c.get("text")), _clean(c.get("alt"))) if x]
        if lines: out.append((at, end, lines))
    return out


def srt(caps: list) -> str:
    return "\n".join(f"{i}\n{_ts(a, ',')} --> {_ts(b, ',')}\n" + "\n".join(ls) + "\n" for i, (a, b, ls) in enumerate(cues(caps), 1))


def vtt(caps: list) -> str:
    return "WEBVTT\n\n" + "\n".join(f"{_ts(a, '.')} --> {_ts(b, '.')}\n" + "\n".join(_vtt_text(x) for x in ls) + "\n" for a, b, ls in cues(caps))


@router.get("/posts/{pid}/captions.{fmt}")
def export(pid: str, fmt: Literal["srt", "vtt"], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "captionExport"); p = _mine(db, pid, u)
    caps = (p.edit or {}).get("captions") or []
    body = srt(caps) if fmt == "srt" else vtt(caps)
    return Response(body, media_type="application/x-subrip; charset=utf-8" if fmt == "srt" else "text/vtt; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{p.id}.{fmt}"'})
