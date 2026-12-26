"""R49/R125 dubbing: a posted video's speech in another Indian language (or English), made only by our own tools on our own server:
whisper (speech to text, captions.py) → our translation model (local_ai.translate_text, vl2-translate) → a Piper voice per sentence (local_ai.voice)
→ FFmpeg puts each spoken sentence at its own time over the original sound, turned down. The result is a separate audio track the
author listens to and checks (every sentence is shown in both languages, marked "made by a machine") before using it; nothing on the
post changes here. No paid service, nothing leaves the server.

Switch features.autoDub (OFF; needs videoTimeline and autoEdits, like the other video jobs). The minutes count against the same
monthly limit as automatic edits (video_ops.reserve/settle). Only languages with BOTH a translation model and an installed voice are
offered (GET /dub/languages); any other language is refused before anything is queued.
  GET  /dub/languages                 → {languages: [code…], why}
  POST /posts/{pid}/dub {lang}        → {status}
  GET  /posts/{pid}/dub               → {status, lang, url (private, signed), lines: [{at, until, said, dubbed}], error, usage}"""
import json, logging, os, secrets, subprocess
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .config_resolver import BASE
from .security import audit, current_user

router = APIRouter()
BASE["features"].setdefault("autoDub", False)
NS = "vdub"
MAX_LINES = 400          # sentences per video
DUCK = 0.25              # the original sound under the voice
log = logging.getLogger("vibeloop.dubbing")


def _need(db: Session, u: M.User):
    from .realtime import feature
    if not (feature(db, u, "videoTimeline") and feature(db, u, "autoEdits") and feature(db, u, "autoDub")):
        raise HTTPException(403, "Dubbing isn't available right now")


def languages() -> list[str]:
    """The languages that can really be dubbed here: a translation engine is set and a voice for that language is installed."""
    from .local_ai import CODES, voice, piper_bin, lt_url
    if not (piper_bin() and lt_url()): return []
    return [c for c in CODES if voice(c)]


def capable() -> bool:
    from .render import FFMPEG
    from .captions import capable as can_hear
    return bool(FFMPEG and can_hear() and languages())


def plan_lines(caps: list[dict], translate) -> list[dict]:
    """Pure: whisper's timed sentences → [{at, until, said, dubbed}]; `translate(text) -> str` is our model. Empty or failed sentences are left
    out (their time stays original sound), so a missing word never shifts the others."""
    out = []
    for c in caps[:MAX_LINES]:
        said = " ".join((c.get("text") or "").split())
        if not said: continue
        try: dubbed = " ".join((translate(said) or "").split())
        except HTTPException: raise                       # the engine is gone or the language isn't there: the whole job says so
        except Exception: dubbed = ""
        if dubbed: out.append({"at": round(float(c.get("at", 0)), 2), "until": round(float(c.get("until", 0)), 2), "said": said[:500], "dubbed": dubbed[:500]})
    return out


def mix_cmd(ff: str, original: str, voices: list[tuple[str, float]], out: str) -> list[str]:
    """Pure: the original sound turned down to DUCK, and each voice clip placed at its start (seconds) on top. Audio only (.m4a)."""
    cmd = [ff, "-y", "-loglevel", "error", "-i", original]
    for f, _ in voices: cmd += ["-i", f]
    parts = [f"[0:a]volume={DUCK}[o]"] + [f"[{i + 1}:a]adelay={int(at * 1000)}|{int(at * 1000)}[v{i}]" for i, (_, at) in enumerate(voices)]
    mix = "[o]" + "".join(f"[v{i}]" for i in range(len(voices))) + f"amix=inputs={len(voices) + 1}:duration=first:normalize=0[a]"
    return cmd + ["-filter_complex", ";".join(parts + [mix]), "-map", "[a]", "-c:a", "aac", "-b:a", "128k", out]


class DubIn(BaseModel):
    lang: str = Field(pattern=r"^[a-z]{2,3}$")


def _drop_file(db: Session, v: dict):
    """The result of an earlier job: its MediaFile row and the file itself."""
    f = v.get("file") or ""; mid = f.rsplit("/", 1)[-1].split(".", 1)[0] if f.startswith("/media/") else ""
    if not mid: return
    m = db.get(M.MediaFile, mid)
    if m: db.delete(m)
    from .render import media_dir
    try: os.remove(os.path.join(media_dir(), f.rsplit("/", 1)[-1]))
    except OSError: pass


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden or p.media_kind != "video": raise HTTPException(404, "Post not found")
    return p


@router.get("/dub/languages")
def dub_languages(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u)
    ls = languages()
    return {"languages": ls, "why": None if ls else "Dubbing needs a translation engine and at least one voice on this server."}


@router.post("/posts/{pid}/dub")
def request(pid: str, b: DubIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); p = _mine(db, pid, u)
    from .ai_stop import refuse; refuse(db)          # the AI emergency stop refuses a new job before anything is written
    if b.lang not in languages(): raise HTTPException(422, "This language can't be dubbed here yet.")
    if not capable(): raise HTTPException(503, "Dubbing isn't installed on this server.")
    j = db.get(M.KV, (NS, p.id))
    if j and (j.value or {}).get("status") in ("queued", "running"): return {"status": j.value["status"]}
    if j: _drop_file(db, j.value or {})                # asked again: the earlier result goes, nothing is left behind
    from . import render as R, video_ops as V
    from .routes_uploads import probe_duration
    path = R.path_of(p.media_url or "")
    est = max(int(probe_duration(path) or 0) if path else 0, 1)
    V.reserve(db, u, est)                            # the same monthly minutes as automatic edits
    db.merge(M.KV(ns=NS, key=p.id, value={"status": "queued", "by": u.id, "src": p.media_url, "lang": b.lang, "at": M.now_ms(), "held": est, "month": V._month()}))
    audit(db, u.handle, "video.dub", f"{p.id} {b.lang}"); db.commit(); return {"status": "queued"}


@router.get("/posts/{pid}/dub")
def result(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); p = _mine(db, pid, u); j = db.get(M.KV, (NS, p.id)); v = (j.value if j else None) or {"status": "none"}
    from . import video_ops as V
    url = None
    if v.get("status") == "done" and v.get("file"):
        from .routes_media import signed_attachment
        url = signed_attachment({"url": v["file"]})["url"]      # never public: only the author's signed link
    return {"status": v.get("status"), "lang": v.get("lang"), "url": url, "lines": v.get("lines") or [], "error": v.get("error"),
            "usage": {"usedSec": V.used_sec(db, u.id), "limitSec": V.limit_sec(db, u)}}


def process(db: Session, row: M.KV) -> str:
    """One job on the render worker. Every way out goes through finish(), so the held minutes are always released."""
    from . import render as R, video_ops as V
    from .captions import whisper_bin, whisper_model, parse_whisper_json, THREADS
    from .local_ai import translate_text, voice, piper_bin
    v = dict(row.value or {})
    def finish(status, charge: int | None = None, **kw):
        V.settle(db, v["by"], int(v.get("held", 0)), charge, v.get("month"))
        row.value = {**v, "status": status, "held": 0, **kw}; db.commit(); return status
    p = db.get(M.Post, row.key); a = db.get(M.User, v.get("by") or "")
    from .leaving import gone_for
    if not p or p.hidden or gone_for(None, a): return finish("failed", error="This Drop isn't available any more")   # hidden, or the author is leaving or erased: nothing is made
    if not capable(): return finish("unavailable", error="Dubbing isn't installed on this server.")
    lang = v.get("lang") or ""; vo = voice(lang)
    if not vo: return finish("unavailable", error="There's no voice for this language here yet.")
    src = R.path_of(v.get("src") or "")
    if not src: return finish("failed", error="The video file isn't here")
    if not R.has_audio(src): R.release(src); return finish("done", charge=1, lines=[], error="This video has no sound to dub")
    tmp = os.path.join(R.media_dir(), f"dub-{secrets.token_hex(6)}"); made: list[str] = [tmp + ".wav", tmp + ".json"]
    try:
        subprocess.run([R.FFMPEG, "-y", "-loglevel", "error", "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", tmp + ".wav"], check=True, timeout=120, capture_output=True)
        subprocess.run([whisper_bin(), "-m", whisper_model(), "-f", tmp + ".wav", "-oj", "-of", tmp, "-l", "auto", "-t", str(THREADS), "-np"], check=True, timeout=900, capture_output=True)
        with open(tmp + ".json", encoding="utf-8") as fh: caps = parse_whisper_json(json.load(fh))
        lines = plan_lines(caps, lambda t: translate_text(t, lang)["text"])
        if not lines: return finish("done", charge=1, lines=[], error="No speech found to dub")
        clips = []
        for i, ln in enumerate(lines):
            f = f"{tmp}-{i}.wav"; made.append(f)
            subprocess.run([piper_bin(), "--model", vo, "--output_file", f], input=ln["dubbed"], text=True, check=True, timeout=60, capture_output=True)
            clips.append((f, ln["at"]))
        mid = secrets.token_hex(12); out = os.path.join(R.media_dir(), f"{mid}.m4a"); made.append(out)   # removed with the rest unless it is kept below
        subprocess.run(mix_cmd(R.FFMPEG, src, clips, out), check=True, timeout=600, capture_output=True)
        db.add(M.MediaFile(id=mid, owner_id=v["by"], mime="audio/mp4", size=os.path.getsize(out), kind="audio", scan_status="clean", name=f"dub-{lang}.m4a"))
        from .avatar_use import pass_on
        pass_on(db, v["by"], mid, v.get("src"))
        from .routes_uploads import probe_duration
        dur = probe_duration(src) or 0
        made.remove(out)                                   # registered: it stays
    except HTTPException as e:                                    # the translation engine is missing or doesn't know the language
        db.rollback(); return finish("unavailable", error=str(e.detail))
    except subprocess.TimeoutExpired:
        db.rollback(); return finish("failed", error="The video took too long to dub")
    except Exception:
        db.rollback(); log.exception("dub job %s", row.key); return finish("failed", error="Dubbing didn't work. Try again.")
    finally:
        for f in made:
            try: os.remove(f)
            except OSError: pass
        R.release(src)
    return finish("done", charge=max(1, int(dur or 1)), lines=lines, file=f"/media/{mid}.m4a")


STALE_MS = (900 + 600 + 300) * 1000


def reap(db: Session) -> int:
    """A job left running by a crashed worker: the hold is released, nothing is charged, and it can be asked again."""
    from . import video_ops as V
    n = 0; cut = M.now_ms() - STALE_MS
    for row in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "running").with_for_update(skip_locked=True).limit(50)).all():
        v = dict(row.value or {})
        if int(v.get("started", 0)) > cut: continue
        V.settle(db, v["by"], int(v.get("held", 0)), None, v.get("month"))
        row.value = {**v, "status": "failed", "held": 0, "error": "Dubbing stopped. Try again."}; n += 1
    db.commit(); return n


def _claim(db: Session) -> M.KV | None:
    row = db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "queued").with_for_update(skip_locked=True).limit(1))
    if not row: return None
    row.value = {**row.value, "status": "running", "started": M.now_ms()}; db.commit(); return row


def run_pending(limit: int = 1) -> int:
    db = SessionLocal(); n = 0
    try:
        reap(db)
        from .ai_stop import stopped
        while n < limit and not stopped(db) and (row := _claim(db)): process(db, row); n += 1   # the AI emergency stop: no new job is claimed; waiting jobs keep their place (as render.py)   # the AI stop: waiting jobs keep their place
        return n
    finally: db.close()
