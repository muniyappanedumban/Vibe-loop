"""Cutroom join (PH2-F #49, first real step): stitch 2–10 of your own uploaded video clips — each with its own in/out
points — into one MP4 on the server, so a multi-clip Flick is a real file and not a playback trick.

  POST /cutroom/jobs {clips: [{mediaUrl, start?, end?}], speed?: 0.5–2}  → {id, status: queued}
  GET  /cutroom/jobs/{id}                                                 → {status: queued|running|done|failed|skipped, mediaUrl?, error?}

The result is a new private upload of yours (not public until you post it as a Drop, which marks it public like any
upload). Uses the render worker's FFmpeg helpers (render.py: path_of/release/run/atempo/_new_media) without changing it.
Every clip is scaled/padded to 720×1280 (or the chosen shape) at 30 fps and re-encoded H.264/AAC (+faststart); clips without sound get
silence so the concat never fails. Jobs live in KV ns "cutroom" (no table); one background thread per job, at most
CONCURRENCY at a time. Admin switch: features.videoRender (same as the render worker). Without ffmpeg → "skipped".
"""
import os, subprocess, tempfile, threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .ratelimit import write_limit
from .security import current_user

router = APIRouter()
NS = "cutroom"
CONCURRENCY = 2
_slots = threading.BoundedSemaphore(CONCURRENCY)
MAX_TOTAL_SEC = 180


class ClipIn(BaseModel):
    mediaUrl: str = Field(pattern=r"^/media/[\w.-]+$"); start: float = Field(default=0, ge=0, le=600); end: float | None = Field(default=None, ge=0.1, le=600)

class AudioIn(BaseModel):
    """Music or a recorded voice-over laid over the joined video (your own audio upload). keepOriginal mixes it with the clips' sound."""
    mediaUrl: str = Field(pattern=r"^/media/[\w.-]+$"); volume: float = Field(default=0.8, ge=0.05, le=1.5); keepOriginal: bool = True

class MusicIn(BaseModel):
    """#299 mixing: a library sound (rights-cleared only) or one of your own sounds/uploads, from startSec, at volume."""
    soundId: str | None = Field(default=None, max_length=40); mediaUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$")
    volume: float = Field(default=0.5, ge=0.05, le=1.5); startSec: float = Field(default=0, ge=0, le=600)
    fadeSec: float = Field(default=0, ge=0, le=10)      # RA2: the music comes in and goes out softly over this many seconds

class VoiceIn(BaseModel):
    mediaUrl: str = Field(pattern=r"^/media/[\w.-]+$"); volume: float = Field(default=1.0, ge=0.05, le=2.0)

class JobIn(BaseModel):
    clips: list[ClipIn] = Field(min_length=2, max_length=10); speed: float = Field(default=1.0, ge=0.5, le=2.0); audio: AudioIn | None = None
    # #299 music + voice-over mixing (admin switch features.cutroomMix, off by default). Separate tracks; music ducks under
    # the voice; the final mix is loudness-normalised (EBU R128, -14 LUFS, -1.5 dBTP). keepOriginal keeps the clips' sound.
    music: MusicIn | None = None; voiceOver: VoiceIn | None = None; keepOriginal: bool = True; duck: bool = True
    originalVolume: float = Field(default=1.0, ge=0, le=1.5)      # RA2: the clips' own sound, beside the music and the voice
    # ONE LIST 579 (admin switch features.cutroomLooks, OFF): what happens between two clips, and the shape of the video.
    transition: Literal["none", "fade", "black", "slide", "wipe", "punch", "whip", "flash", "split"] = "none"; shape: Literal["9:16", "1:1", "16:9"] = "9:16"


XFADE = {"fade": "fade", "black": "fadeblack", "slide": "slideleft", "wipe": "wiperight", "punch": "zoomin", "whip": "smoothleft", "flash": "fadewhite", "split": "hlslice"}
BEAT_CUTS, BEAT_SEC = ("punch", "whip", "flash", "split"), 0.2      # features.beatCuts (OFF): quick ones, made for a cut on the drum
SHAPES = {"9:16": (720, 1280), "1:1": (720, 720), "16:9": (1280, 720)}
XFADE_SEC = 0.5

def _own_audio(db: Session, u: M.User, url: str) -> M.MediaFile:
    af = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if not af or af.owner_id != u.id or not ((af.mime or "").startswith("audio/") or af.kind == "audio"): raise HTTPException(400, "Use your own uploaded audio")
    if af.scan_status == "blocked": raise HTTPException(400, "This file can't be used")
    return af


def music_url(db: Session, u: M.User, m: MusicIn) -> str:
    """Library sounds only when rights-cleared (rights registry, routes_sounds.rights_ok) and active; otherwise your own audio."""
    if bool(m.soundId) == bool(m.mediaUrl): raise HTTPException(400, "Pick a sound or your own audio for music")
    if m.mediaUrl: _own_audio(db, u, m.mediaUrl); return m.mediaUrl
    from sqlalchemy import select
    from .models_sounds import Sound
    from .routes_sounds import rights_ok
    s = db.get(Sound, m.soundId)
    if not s or s.status != "active": raise HTTPException(400, "That sound isn't available")
    if s.source == "library" and not db.scalar(select(Sound.id).where(Sound.id == s.id, rights_ok(db, u))): raise HTTPException(400, "That sound isn't cleared for use yet")
    if s.source != "library" and s.created_by != u.id: raise HTTPException(400, "Only library sounds or your own sounds can be mixed in")
    return s.url


def _job(db: Session, jid: str) -> M.KV | None: return db.get(M.KV, (NS, jid))


@router.post("/cutroom/jobs")
def create(b: JobIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "videoRender"): raise HTTPException(403, "Video editing is switched off right now")
    from .ai_stop import refuse
    refuse(db)
    if b.transition in BEAT_CUTS and not feature(db, u, "beatCuts"): raise HTTPException(403, "These cuts are switched off")
    if ((b.transition != "none" and b.transition not in BEAT_CUTS) or b.shape != "9:16") and not feature(db, u, "cutroomLooks"): raise HTTPException(403, "Transitions and video shapes are switched off")
    total = 0.0
    for c in b.clips:
        mf = db.get(M.MediaFile, c.mediaUrl.split("/")[-1].split(".")[0])
        if not mf or mf.owner_id != u.id or mf.kind != "video": raise HTTPException(400, "Use your own uploaded video clips")
        if mf.view_once: raise HTTPException(400, "Zap media can't be reused")
        dur = mf.duration_sec or 0
        end = min(c.end if c.end is not None else dur or 600, dur or 600)
        if end <= c.start: raise HTTPException(400, "Each clip's end must be after its start")
        total += (end - c.start) / b.speed
    if b.audio:
        af = db.get(M.MediaFile, b.audio.mediaUrl.split("/")[-1].split(".")[0])
        if not af or af.owner_id != u.id or not ((af.mime or "").startswith("audio/") or af.kind == "audio"): raise HTTPException(400, "Use your own uploaded audio for music or voice-over")
    from .user_app import setting
    most = max(10, min(int(setting(db, "limits.cutroomMaxSec", u) or MAX_TOTAL_SEC), 600))   # R96: admin key, default 180
    if total > most: raise HTTPException(400, f"Joined video would be {round(total)} s — keep it under {most} s")
    mix = None
    if b.music or b.voiceOver:
        if not feature(db, u, "cutroomMix"): raise HTTPException(403, "Music and voice-over mixing is switched off")
        if b.audio: raise HTTPException(400, "Use either audio or music/voiceOver, not both")
        if b.voiceOver: _own_audio(db, u, b.voiceOver.mediaUrl)
        mix = {"music": {"url": music_url(db, u, b.music), "volume": b.music.volume, "startSec": b.music.startSec, "fadeSec": b.music.fadeSec, "soundId": b.music.soundId} if b.music else None,
               "voice": {"url": b.voiceOver.mediaUrl, "volume": b.voiceOver.volume} if b.voiceOver else None,
               "keepOriginal": b.keepOriginal, "duck": b.duck, "originalVolume": b.originalVolume}
    jid = M.nid("cut")
    db.add(M.KV(ns=NS, key=jid, value={"owner": u.id, "status": "queued", "clips": [c.model_dump() for c in b.clips], "speed": b.speed, "audio": b.audio.model_dump() if b.audio else None, "mix": mix, "transition": b.transition, "shape": b.shape, "at": M.now_ms()}))
    db.commit()
    threading.Thread(target=_run, args=(jid,), daemon=True).start()
    return {"id": jid, "status": "queued"}


@router.get("/cutroom/jobs/{jid}")
def status(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _job(db, jid)
    if not r or (r.value or {}).get("owner") != u.id: raise HTTPException(404, "Job not found")
    v = r.value
    return {"id": jid, "status": v["status"], **({"mediaUrl": v["mediaUrl"], "view": __import__("app.media_links", fromlist=["view"]).view(db, v["mediaUrl"], v.get("owner")), "durationSec": v.get("durationSec")} if v.get("mediaUrl") else {}),
            **({"error": v["error"]} if v.get("error") else {})}


def _set(jid: str, **kv):
    db = SessionLocal()
    try:
        r = _job(db, jid)
        if r: r.value = {**(r.value or {}), **kv}; db.commit()
    finally: db.close()


# #299: one consistent level for every mixed export. Under 3 seconds of pure silence loudnorm gives numbers that are none, and the sound encoder stops: those become silence, every other value goes through as it is.
LOUDNORM = "loudnorm=I=-14:TP=-1.5:LRA=11,aeval='if(lt(abs(val(ch)),16),val(ch),0)':c=same"


def seconds(path: str) -> float | None:
    """How long a file plays, or None when that can't be read."""
    from .render import FFPROBE
    try: return float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=20).stdout) if FFPROBE else None
    except Exception: return None


def fades(sec: float, heard: float | None) -> str:
    """The music's soft start and end. `heard` = how long it is heard; not known = only the start. Short music: each takes at most half."""
    if sec <= 0: return ""
    f = round(min(sec, heard / 2) if heard else sec, 3)
    return f",afade=t=in:d={f}" + (f",afade=t=out:st={round(heard - f, 3)}:d={f}" if heard else "")


def mix_graph(base: str, k: int, music: tuple[float, float] | None, voice: float | None, keep: bool, duck: bool, fade: str = "", own: float = 1.0) -> tuple[list[str], str]:
    """Filter parts that lay music (input k) and/or voice-over (next input) over `base`, then loudness-normalise.
    music = (volume, startSec); voice = volume. Returns (parts, output label)."""
    parts, tracks, i = [], [], k
    fmt = "aresample=44100,aformat=channel_layouts=stereo"
    mu = vo = None
    if music:
        parts.append(f"[{i}:a]atrim=start={music[1]},asetpts=PTS-STARTPTS,volume={music[0]}{fade},{fmt}[mu]"); mu = "[mu]"; i += 1
    if voice is not None:
        parts.append(f"[{i}:a]volume={voice},{fmt}[vo]"); vo = "[vo]"
    if mu and vo and duck:  # music dips while the voice speaks; padded, because the filter ends with its shorter input and the music would stop with the voice
        parts.append("[vo]asplit=2[vo1][v2];[v2]apad[vosc]"); parts.append("[mu][vosc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[mud]")
        mu, vo = "[mud]", "[vo1]"
    if keep:
        if own != 1.0: parts.append(f"{base}volume={own}[own]"); base = "[own]"
        tracks.append(base)
    else: parts.append(f"{base}anullsink")      # ffmpeg refuses a sound that goes nowhere
    tracks += [t for t in (mu, vo) if t]
    if len(tracks) == 1: parts.append(f"{tracks[0]}{LOUDNORM},apad[mixo]")      # silence to the end: short music or a short voice never cuts the video (-shortest)
    else: parts.append(f"{''.join(tracks)}amix=inputs={len(tracks)}:duration={'first' if keep else 'longest'}:dropout_transition=0,{LOUDNORM},apad[mixo]")
    return parts, "[mixo]"


def build_cmd(inputs: list[tuple[str, float, float | None, bool]], out: str, speed: float, audio: tuple[str, float, bool] | None = None,
              mix: dict | None = None, transition: str = "none", shape: str = "9:16") -> list[str]:
    """inputs: (path, start, end, has_audio). One filter graph: trim each clip, normalise video + audio, concat or cross over, speed.
    A transition needs every end; picture and sound of a clip are made exactly that long, or the next one would start at the wrong moment."""
    w, h = SHAPES[shape]; lens = [e - s if e else None for _, s, e, _ in inputs]
    if transition != "none" and any(not n or n <= 0 for n in lens): raise ValueError("A clip's length isn't known")
    over = min([BEAT_SEC if transition in BEAT_CUTS else XFADE_SEC, *(n / 3 for n in lens)]) if transition != "none" else 0.0      # a very short clip isn't all transition
    from .render import FFMPEG, atempo
    cmd = [FFMPEG or "ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]   # pure: never a None in the list; whoever runs it checks FFMPEG first
    for p, _, _, _ in inputs: cmd += ["-i", p]
    if audio: cmd += ["-i", audio[0]]
    if mix:
        for t in (mix.get("music"), mix.get("voice")):
            if t: cmd += ["-i", t["path"]]
    parts, labels = [], []
    for i, (_, s, e, aud) in enumerate(inputs):
        trim = f"trim=start={s}" + (f":end={e}" if e else "")
        same = f",tpad=stop=-1:stop_mode=clone,trim=duration={lens[i]},format=yuv420p,settb=AVTB" if over else ""
        parts.append(f"[{i}:v]{trim},setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30{same}[v{i}]")
        if aud: parts.append(f"[{i}:a]a{trim},asetpts=PTS-STARTPTS,aresample=44100,aformat=channel_layouts=stereo{f',apad,atrim=duration={lens[i]}' if over else ''}[a{i}]")
        else:
            d = (e - s) if e else 600
            parts.append(f"anullsrc=r=44100:cl=stereo,atrim=duration={d}[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    vout, aout = "[vc]", "[ac]"
    if not over: parts.append(f"{''.join(labels)}concat=n={len(inputs)}:v=1:a=1{vout}{aout}")
    else:
        v, a, at, last = "[v0]", "[a0]", 0.0, len(inputs) - 1
        for i in range(1, len(inputs)):
            at += lens[i - 1] - over; nv, na = (vout, aout) if i == last else (f"[x{i}]", f"[y{i}]")
            parts.append(f"{v}[v{i}]xfade=transition={XFADE[transition]}:duration={over:.3f}:offset={at:.3f}{nv}"); parts.append(f"{a}[a{i}]acrossfade=d={over:.3f}{na}"); v, a = nv, na
    if speed != 1.0:
        parts.append(f"{vout}setpts=PTS/{speed}[vs]"); parts.append(f"{aout}{atempo(speed)}[as]"); vout, aout = "[vs]", "[as]"
    if audio:  # music / voice-over: volume-adjusted, mixed with (or replacing) the clips' sound, cut to the video length
        k = len(inputs); parts.append(f"[{k}:a]volume={audio[1]},aresample=44100,aformat=channel_layouts=stereo[mu]")
        if audio[2]: parts.append(f"{aout}[mu]amix=inputs=2:duration=first:dropout_transition=0[mx]"); aout = "[mx]"
        else: parts += [f"{aout}anullsink", "[mu]apad[mp]"]; aout = "[mp]"
    if mix:
        if not mix.get("keepOriginal") and not mix.get("music") and not mix.get("voice"): raise ValueError("nothing to mix")
        mp, aout = mix_graph(aout, len(inputs), (mix["music"]["volume"], mix["music"]["startSec"]) if mix.get("music") else None,
                             mix["voice"]["volume"] if mix.get("voice") else None, bool(mix.get("keepOriginal", True)), bool(mix.get("duck", True)), mix.get("fade", ""), float(mix.get("originalVolume", 1.0)))
        parts += mp
    cmd += ["-filter_complex", ";".join(parts), "-map", vout, "-map", aout, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", out]
    return cmd


def _clip_inputs(v: dict, paths: list) -> list:
    """Each clip's file, start, end (never past the file's end) and whether it has sound. A file found is added to paths at once,
    so it is released whatever fails next."""
    from . import render
    from .routes_uploads import probe_duration
    ins = []
    for c in v["clips"]:
        p = render.path_of(c["mediaUrl"])
        if not p: raise RuntimeError("A clip's file is missing")
        paths.append(p); s, e, real = float(c.get("start") or 0), c.get("end"), probe_duration(p)
        if real: e = min(float(e), real) if e else real      # past the file's end there is only a gap
        if e and e <= s: raise RuntimeError("A clip starts after its video has ended")
        ins.append((p, s, e, render.has_audio(p)))
    return ins


def _music_input(v: dict, paths: list):
    from . import render
    au = None
    if v.get("audio"):
        ap = render.path_of(v["audio"]["mediaUrl"])
        if not ap: raise RuntimeError("The music file is missing")
        paths.append(ap); au = (ap, float(v["audio"].get("volume") or 0.8), bool(v["audio"].get("keepOriginal", True)))
    return au


def _mix_input(v: dict, paths: list, ins: list):
    from . import render
    mx = None
    if v.get("mix"):
        mx = dict(v["mix"])
        for key in ("music", "voice"):
            if mx.get(key):
                mp = render.path_of(mx[key]["url"])
                if not mp: raise RuntimeError(f"The {key} file is missing")
                paths.append(mp); mx[key] = {**mx[key], "path": mp}
    if mx and mx.get("music") and mx["music"].get("fadeSec"):
        speed = float(v.get("speed") or 1.0); lens = [min((x for x in (e, seconds(p)) if x), default=0) - s for p, s, e, _ in ins]; song = seconds(mx["music"]["path"])
        whole = sum(lens) / speed if all(x > 0 for x in lens) else None
        heard = min(whole, song - mx["music"]["startSec"]) if whole and song else None
        mx["fade"] = fades(mx["music"]["fadeSec"], heard if heard and heard > 0 else None)
    return mx


def _count_sound_use(mx) -> None:
    if mx and mx.get("music") and mx["music"].get("soundId"):
        db = SessionLocal()
        try:
            from .models_sounds import Sound
            snd = db.get(Sound, mx["music"]["soundId"])
            if snd: snd.uses = (snd.uses or 0) + 1; db.commit()
        finally: db.close()


def _run(jid: str):
    """One cut job (complexity backlog split, no change in behaviour): the inputs are found in the same order as before, each
    file added to paths the moment it is found, so whatever fails releases them all."""
    from . import render
    with _slots:
        db = SessionLocal()
        try:
            r = _job(db, jid); v = dict(r.value) if r else {}
        finally: db.close()
        if not v: return
        from .ai_stop import hold, now_stopped
        if now_stopped(): hold(NS, jid); return
        if not render.FFMPEG: _set(jid, status="skipped", error="Video editing isn't installed on this server"); return
        _set(jid, status="running")
        paths, tmp = [], None
        try:
            ins = _clip_inputs(v, paths)
            fd, tmp = tempfile.mkstemp(suffix=".mp4"); os.close(fd)
            au = _music_input(v, paths)
            mx = _mix_input(v, paths, ins)
            render.run(build_cmd(ins, tmp, float(v.get("speed") or 1.0), au, mx, v.get("transition") or "none", v.get("shape") or "9:16"))
            _count_sound_use(mx)
            db = SessionLocal()
            try:
                mf, url = render._new_media(db, v["owner"], tmp, "video", "video/mp4", "mp4", None); tmp = None
                mf.public = False  # yours, private until you post it
                from .avatar_use import pass_on
                pass_on(db, v["owner"], mf.id, *(c["mediaUrl"] for c in v["clips"]), (v.get("audio") or {}).get("mediaUrl"), *(((v.get("mix") or {}).get(k) or {}).get("url") for k in ("music", "voice")))
                db.commit(); _set(jid, status="done", mediaUrl=url, durationSec=mf.duration_sec)
            finally: db.close()
        except Exception as e:  # noqa: BLE001 — any failure is reported on the job, never raised into the server
            _set(jid, status="failed", error=render.say(e))
        finally:
            for p in paths: render.release(p)
            if tmp and os.path.exists(tmp): os.remove(tmp)
