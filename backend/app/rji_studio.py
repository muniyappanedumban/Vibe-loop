"""RAJI Studio (owner 12 Dec: "avatar video, natural voice, photo and character based, for Indian users"). features.rjiStudio OFF.

Zero-cost and honest. What is built:
  * AVATAR CLIP: the person's OWN photo (their MediaFile, and they say it is them or a character they drew) + a script spoken by our Piper voice
    (rji_voice) + burnt-in subtitles → an mp4 made by ffmpeg on our server: a slow zoom on the photo while the voice speaks. It is NOT lip-synced.
    Lip-sync (Wav2Lip / SadTalker class) and a cloned voice (OpenVoice / XTTS class) run through rji_avatar.py when the OWNER installs the model and
    the admin registers its path AND turns the switch on; until then the clip stays the honest zoom + Piper one (never "engine_waiting" faked, never a
    clone without the person's fresh yes via /rji/studio/voice-sample/allow-clone). Every clip is AI-labelled (ai=True) and the label cannot be removed.
  * VOICE SAMPLE: the person may record a 30–60 s consent sample for a future voice clone of THEIR OWN voice only; stored with the spoken consent
    sentence, deletable, never used until a clone engine exists and the admin turns voiceClone on. Nobody can clone another person's voice.
  Queue: KV ns "rji" key studio:{uid}:{jid} (the uid in the key: account erasure takes it with BY_PERSON "rji"; the clip and wav are MediaFiles of the person, taken by media erasure) {id, owner, kind, photo, script, lang, status queued|running|done|failed|engine_waiting, out, error, tries}
  worked by rji_auto.loop every tick (run_studio). Limits: catalogue avatarVideo (clips per month by tier: 2 on Free), maxSec admin.
  POST /rji/studio/avatar · GET /rji/studio/jobs · DELETE /rji/studio/jobs/{jid} · POST /rji/studio/voice-sample · DELETE /rji/studio/voice-sample
  GET /rji/studio/capabilities · admin GET/PUT /admin/rji/studio {maxSec, lipSync (off until an engine), voiceClone (off), perDayAll}"""
import logging, os, secrets, subprocess, time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .rji_lang import LANGS, base, detect
from .security import audit, current_user

log = logging.getLogger("vibeloop.rji")
router = APIRouter(tags=["rji"])
NS = "rji"
DEFAULTS = {"maxSec": 60, "lipSync": False, "voiceClone": False, "textToVideo": False, "textToImage": False, "device": "cpu", "textVideoMaxSec": 6, "perDayAll": 200, "engines": {}, "note": "Avatar clips: your photo, our voice, subtitles; not lip-synced. Lip-sync and voice clone are not available yet."}
MAX_TRIES = 2
STUCK = 30 * 60_000      # a clip still "running" after this was cut off by a restart
CLIP_NAMES = ("rji-avatar.mp4", "rji-text-video.mp4", "rji-picture.jpg")      # ai_label.py: a post with one of these always says AI-made

def config(db: Session) -> dict:
    row = db.get(M.KV, {"ns": NS, "key": "studio"}); return {**DEFAULTS, **(dict(row.value or {}) if row else {})}

def _one_more_today(db: Session, cfg: dict) -> None:
    """The admin's limit on clips a day for everybody together. The row is locked until the caller commits."""
    import datetime as dt
    r = kv_lock(db, NS, "studio-day", {}); d = dt.datetime.now(dt.timezone(dt.timedelta(minutes=330))).strftime("%Y-%m-%d"); n = int(r.value.get("n") or 0) if r.value.get("day") == d else 0
    if n >= int(cfg["perDayAll"]): raise HTTPException(429, "RAJI Studio has made all the clips it can today. Try again tomorrow")
    r.value = {"day": d, "n": n + 1}

def _month_key(uid: str) -> str:
    import datetime as dt
    return f"studio-month:{uid}:{dt.datetime.now(dt.timezone.utc).strftime('%Y-%m')}"

def _cap(db: Session, u: M.User, tier: str) -> int:
    """Clips a month: the number staff set for the plan under RAJI, Limits, while those limits are on; else the plan's own. The number under Entitlements is the limit of a day (rji_ai.gate) and never counts here."""
    from . import rji_limits as L
    from .rji_ai import CATALOGUE
    own = L.limits(db, tier)["month"].get("avatarVideo") if L.on(db, u) else 0
    return int(own or CATALOGUE["avatarVideo"][3][("free", "plus", "pro", "business", "enterprise").index(tier)])

class AvatarIn(BaseModel):
    photoUrl: str = Field(pattern=r"^/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}$")
    script: str = Field(min_length=10, max_length=1500); lang: str | None = Field(default=None, max_length=10)
    likeness: bool = False          # "this is me, or a character I made": required
    character: bool = False         # drawn character rather than a real face

def _mine(db: Session, u: M.User) -> list[dict]:
    return [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("studio:%"), M.KV.value["owner"].as_string() == u.id))]

@router.post("/rji/studio/avatar")
def avatar(b: AvatarIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .rji_ai import gate, settings_of
    g = gate(db, u, "avatarVideo", risk="low"); s = settings_of(db, u); cfg = config(db)
    if not b.likeness: raise HTTPException(400, "Confirm the photo is you or a character you made. RAJI does not animate other people.")
    mid = b.photoUrl.split("/")[-1].split(".")[0]; m = db.get(M.MediaFile, mid)
    if not m or m.owner_id != u.id or m.kind != "image": raise HTTPException(404, "Use a photo you uploaded")
    if m.scan_status != "clean": raise HTTPException(409, "This photo is still being checked. Try again in a moment.")   # audit 12 Dec: the clip is saved as checked, so its source must be
    cap = _cap(db, u, g["tier"])
    used = kv_lock(db, NS, _month_key(u.id), {"n": 0})
    if int(used.value.get("n") or 0) >= int(cap): raise HTTPException(429, f"Your plan makes up to {cap} avatar clips a month")
    _one_more_today(db, cfg)
    words = len(b.script.split()); sec = min(cfg["maxSec"], max(5, round(words / 2.3)))
    lang = b.lang if b.lang in LANGS or b.lang == "hi-Latn" else detect(b.script, base(s.get("lang")))
    jid = "rs_" + secrets.token_hex(8)
    job = {"id": jid, "owner": u.id, "kind": "avatar", "photo": f"/media/{mid}", "script": b.script.strip(), "lang": lang, "character": b.character, "sec": sec, "status": "queued",
           "at": M.now_ms(), "tries": 0, "ai": True, "lipSync": False}
    db.add(M.KV(ns=NS, key=f"studio:{u.id}:{jid}", value=job)); used.value = {"n": int(used.value.get("n") or 0) + 1}
    audit(db, u.handle, "rji.studio.avatar", f"{jid} {lang} {sec}s"); db.commit()
    return {**_out(job), "monthLeft": int(cap) - used.value["n"]}

class TextVideoIn(BaseModel):
    prompt: str = Field(min_length=10, max_length=500); sec: int = Field(default=4, ge=2, le=30)
    noRealPerson: bool = False      # "no real person is shown or named": required

@router.post("/rji/studio/text-video")
def text_video(b: TextVideoIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """Text to a short clip. Off until the admin turns it on, and that is possible only with an engine the owner installed. Counts in the same monthly clip limit."""
    from . import rji_avatar
    from .rji_ai import gate
    g = gate(db, u, "avatarVideo", risk="low"); cfg = config(db)
    if not (cfg.get("textToVideo") and rji_avatar.present(cfg, "textToVideo")): raise HTTPException(409, "Text to video is not available yet.")
    if not b.noRealPerson: raise HTTPException(400, "Confirm that no real person is shown or named. RAJI does not make clips of real people from text.")
    cap = _cap(db, u, g["tier"])
    used = kv_lock(db, NS, _month_key(u.id), {"n": 0})
    if int(used.value.get("n") or 0) >= int(cap): raise HTTPException(429, f"Your plan makes up to {cap} clips a month")
    _one_more_today(db, cfg)
    jid = "rs_" + secrets.token_hex(8); sec = min(int(cfg.get("textVideoMaxSec") or 6), b.sec)
    job = {"id": jid, "owner": u.id, "kind": "textVideo", "script": b.prompt.strip(), "lang": "en", "sec": sec, "status": "queued", "at": M.now_ms(), "tries": 0, "ai": True, "lipSync": False}
    db.add(M.KV(ns=NS, key=f"studio:{u.id}:{jid}", value=job)); used.value = {"n": int(used.value.get("n") or 0) + 1}
    audit(db, u.handle, "rji.studio.textvideo", f"{jid} {sec}s"); db.commit()
    return {**_out(job), "monthLeft": int(cap) - used.value["n"]}

def _mark(path: str) -> bool:
    """Burn a small 'AI-made · RAJI' mark into the picture of a generated or cloned clip. True only when it was really written."""
    from .render import FFMPEG
    if not FFMPEG: return False
    tmp = path + ".mark.mp4"
    try:
        subprocess.run([FFMPEG, "-y", "-i", path, "-vf", "drawtext=text='AI-made · RAJI':x=w-tw-16:y=h-th-16:fontsize=22:fontcolor=white@0.85:box=1:boxcolor=black@0.45:boxborderw=6",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-c:a", "copy", tmp], check=True, timeout=300, capture_output=True)
        if os.path.getsize(tmp) > 0: os.replace(tmp, path); return True
    except Exception as e: log.info("rji studio mark not written: %s", type(e).__name__)
    if os.path.exists(tmp): os.remove(tmp)
    return False

def _out(j: dict) -> dict:
    lip = bool(j.get("lipSync")); cloned = j.get("voice") == "cloned"
    label = "Made with RAJI (AI-generated from text)" if j.get("kind") == "textVideo" else "Made with RAJI (AI-generated" + (", lip-synced" if lip else ", not lip-synced") + (", your cloned voice" if cloned else "") + ")"
    return {k: j.get(k) for k in ("id", "kind", "status", "at", "lang", "sec", "out", "error", "ai", "lipSync", "voice", "doneAt", "marked")} | {"label": label}

@router.get("/rji/studio/jobs")
def jobs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    gate(db, u, "avatarVideo", count=False, switches=False)
    return {"items": sorted((_out(j) for j in _mine(db, u) if j.get("kind") != "picture"), key=lambda x: -x["at"])[:50]}

@router.delete("/rji/studio/jobs/{jid}")
def delete_job(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, {"ns": NS, "key": f"studio:{u.id}:{jid}"})
    if not r: raise HTTPException(404, "No such clip")
    if out := (r.value or {}).get("out"):
        from .render import path_of
        p = path_of(out)
        if p and os.path.exists(p): os.remove(p)
        if mf := db.get(M.MediaFile, out.split("/")[-1].split(".")[0]): db.delete(mf)
    db.delete(r); db.commit(); return {"ok": True}

def _ffmpeg_clip(photo: str, wav: str | None, srt: str, out: str, sec: int) -> None:
    from .render import FFMPEG
    if not FFMPEG: raise RuntimeError("engine_waiting: ffmpeg is not installed on this server")
    from .image_limits import too_big
    if too_big(photo): raise RuntimeError("This photo is too large to animate")
    vf = f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,zoompan=z='min(zoom+0.0008,1.12)':d={sec * 25}:s=720x1280:fps=25,subtitles={srt}:force_style='FontSize=20,Outline=1,Alignment=2'"
    cmd = [FFMPEG, "-y", "-loop", "1", "-i", photo] + (["-i", wav] if wav else []) + ["-t", str(sec), "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast"] + (["-c:a", "aac", "-shortest"] if wav else ["-an"]) + [out]
    subprocess.run(cmd, check=True, timeout=300, capture_output=True)

def _srt(script: str, sec: int) -> str:
    import re
    lines = [x.strip() for x in re.split(r"(?<=[.!?।])\s+|\n+", script) if x.strip()] or [script]; each = sec / len(lines)
    def ts(t): h, r = divmod(t, 3600); m, s_ = divmod(r, 60); return f"{int(h):02d}:{int(m):02d}:{int(s_):02d},{int((s_ % 1) * 1000):03d}"
    return "\n".join(f"{i + 1}\n{ts(i * each)} --> {ts((i + 1) * each)}\n{l}\n" for i, l in enumerate(lines))

def _clone_wav(db: Session, owner: M.User, j: dict, cfg: dict, out_wav: str) -> str | None:
    """The person's cloned voice, only when: admin voiceClone on, engine really installed, and the person left a consent sample they marked OK to clone."""
    from . import rji_avatar
    from .render import path_of
    if not (cfg.get("voiceClone") and rji_avatar.present(cfg, "voiceClone")): return None
    smp = db.get(M.KV, {"ns": NS, "key": f"voicesample:{owner.id}"}); v = (smp.value if smp else None) or {}
    if not v.get("cloneOk") or not v.get("url"): return None
    ref = next((p for ext in (".wav", ".m4a", ".mp3", ".ogg") if (p := path_of(v["url"] + ext)) and os.path.exists(p)), path_of(v["url"]))
    if not ref or not os.path.exists(ref): return None
    return rji_avatar.clone_voice(cfg, ref, j["script"], j["lang"], out_wav)     # raises engine_waiting if it can't

def _gone(db: Session, key: str, out: str) -> bool:
    """Deleted by its owner (or with the account) while it was being made: the finished file goes too."""
    if db.scalar(select(M.KV.key).where(M.KV.ns == NS, M.KV.key == key)): return False
    if os.path.exists(out): os.remove(out)
    return True

def _work(db: Session, r: M.KV) -> None:
    """One try, and how long it really took, however it ended (studio_desk.took)."""
    key, tries, began = r.key, int(r.value.get("tries") or 0), time.monotonic()
    try: _try(db, r)
    finally:
        db.rollback(); x = db.get(M.KV, (NS, key), with_for_update=True, populate_existing=True)
        if x and int(x.value.get("tries") or 0) > tries: x.value = {**x.value, "workSec": round(float(x.value.get("workSec") or 0) + time.monotonic() - began, 1)}
        db.commit()

def _try(db: Session, r: M.KV) -> None:
    from . import rji_avatar
    from .render import media_dir, path_of
    from .rji_voice import _piper
    key = r.key; r = db.get(M.KV, (NS, key), with_for_update=True, populate_existing=True)
    if not r or not _due(r.value): db.rollback(); return      # deleted, or another server took it
    j = dict(r.value); owner = db.get(M.User, j["owner"]); cfg = config(db)
    if not owner: db.delete(r); db.commit(); return
    if int(j.get("tries") or 0) >= MAX_TRIES: j.update(status="failed", error="It could not be finished"); r.value = j; db.commit(); return
    j["status"] = "running"; j["startedAt"] = M.now_ms(); j["tries"] = int(j.get("tries") or 0) + 1; r.value = dict(j); db.commit()
    if j.get("kind") == "picture":
        from .rji_pictures import work; return work(db, r, j)
    try:
        if j.get("kind") == "textVideo":
            mid = secrets.token_hex(12); out = os.path.join(media_dir(), f"{mid}.mp4")
            if not cfg.get("textToVideo"): raise RuntimeError("engine_waiting: text to video is switched off")
            rji_avatar.text_video(cfg, j["script"], int(j["sec"]), out)          # raises engine_waiting if it can't
            if _gone(db, key, out): return
            marked = _mark(out)
            db.add(M.MediaFile(id=mid, owner_id=owner.id, mime="video/mp4", size=os.path.getsize(out), kind="video", scan_status="pending", name="rji-text-video.mp4", duration_sec=float(j["sec"])))   # generated picture: goes through the normal media check
            j.update(status="done", out=f"/media/{mid}.mp4", doneAt=M.now_ms(), voice="none", marked=marked)
            from .v2common import chat_notice
            chat_notice(db, owner.id, "rji", "Your RAJI clip is ready", "Open RAJI Studio to preview, post or delete it.", "RjiStudio", {"id": j["id"]})
            r.value = dict(j); db.commit(); return
        photo = next((p for ext in (".jpg", ".png", ".jpeg", ".webp") if (p := path_of(j["photo"] + ext)) and os.path.exists(p)), None)
        if not photo or not os.path.exists(photo): raise RuntimeError("the photo is gone")
        mid = secrets.token_hex(12); out = os.path.join(media_dir(), f"{mid}.mp4"); srt = os.path.join(media_dir(), f"{mid}.srt")
        # voice: the person's cloned voice when it is really available, else our Piper voice (honest fallback), else subtitles only
        cloned = None
        try: cloned = _clone_wav(db, owner, j, cfg, os.path.join(media_dir(), f"{mid}.clone.wav"))
        except Exception as ce: log.info("rji studio %s clone fell back to piper: %s", j["id"], str(ce)[:120])
        wav = cloned or (path_of((_piper(db, owner, j["script"], j["lang"]) or "").split("?")[0]) or None)
        voice = "cloned" if cloned else ("piper" if wav else "none")
        # video: lip-sync the face when the engine is really installed and switched on, else the honest slow-zoom clip
        lipped = False
        if cfg.get("lipSync") and rji_avatar.present(cfg, "lipSync"):
            if not wav: raise RuntimeError("engine_waiting: lip-sync needs a voice track; no voice for this language is installed")
            rji_avatar.lipsync(cfg, photo, wav, out); lipped = True           # raises engine_waiting if it can't
        else:
            with open(srt, "w", encoding="utf-8") as f: f.write(_srt(j["script"], int(j["sec"])))
            try: _ffmpeg_clip(photo, wav, srt, out, int(j["sec"]))
            finally:
                if os.path.exists(srt): os.remove(srt)
        if _gone(db, key, out): return
        db.add(M.MediaFile(id=mid, owner_id=owner.id, mime="video/mp4", size=os.path.getsize(out), kind="video", scan_status="clean", name="rji-avatar.mp4", duration_sec=float(j["sec"])))
        marked = _mark(out) if (lipped or cloned) else False       # a lip-synced face or a cloned voice always carries the mark in the picture when ffmpeg can write it
        j.update(status="done", out=f"/media/{mid}.mp4", doneAt=M.now_ms(), lipSync=lipped, marked=marked, voice=voice if wav else "none (no voice for this language installed; subtitles only)")
        from .v2common import chat_notice
        chat_notice(db, owner.id, "rji", "Your RAJI avatar clip is ready", "Open RAJI Studio to preview, post or delete it.", "RjiStudio", {"id": j["id"]})
    except Exception as e:
        msg = str(e)[:300]
        j.update(status="engine_waiting" if "engine_waiting" in msg else ("failed" if j["tries"] >= MAX_TRIES else "queued"), error=msg)
        if j["status"] != "queued": log.info("rji studio %s: %s", j["id"], msg)
    r.value = dict(j); db.commit()      # a new dict each time: SQLAlchemy sees no change in a JSON column mutated in place

def _due(v: dict | None) -> bool:
    v = v or {}; return v.get("status") == "queued" or v.get("status") == "running" and int(v.get("startedAt") or v.get("at") or 0) < M.now_ms() - STUCK

def run_studio(db: Session, limit: int = 3) -> int:
    from .ai_stop import stopped
    from .realtime import feature
    if feature(db, None, "rjiStudio") is not True or stopped(db): return 0   # emergency STOP ALL halts the render batch
    from . import rji_pictures as P
    P.look_again(db); drawn = P.ready(P.config(db))
    here = () if drawn else (func.coalesce(M.KV.value["kind"].as_string(), "") != "picture",)      # pictures wait while their server is away, and hold up nobody else
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("studio:%"), *here, M.KV.value["status"].as_string().in_(("queued", "running"))).limit(limit * 20)).all()
    rows = [r for r in rows if _due(r.value)][:limit]
    for r in rows: _work(db, r)
    return len(rows)

class SampleIn(BaseModel): url: str = Field(max_length=300); consentText: str = Field(min_length=20, max_length=300)

@router.post("/rji/studio/voice-sample")
def voice_sample(b: SampleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A consent sample of the person's OWN voice for a future clone. Stored, deletable, unused until an engine exists and voiceClone is on."""
    from .rji_ai import gate
    g = gate(db, u, "voiceClone", risk="low", count=False)
    mid = b.url.split("/")[-1].split(".")[0]; m = db.get(M.MediaFile, mid)
    if not m or m.owner_id != u.id or m.kind != "audio": raise HTTPException(404, "Record the sample in the app first")
    if m.duration_sec and not 20 <= m.duration_sec <= 90: raise HTTPException(400, "The sample must be 20 to 90 seconds")
    if "my own voice" not in b.consentText.lower() and "meri awaaz" not in b.consentText.lower() and "मेरी आवाज़" not in b.consentText: raise HTTPException(400, "Say the consent sentence: “This is my own voice and I allow RAJI to clone it for my clips.”")
    row = kv_lock(db, NS, f"voicesample:{u.id}", {}); old = (row.value or {}).get("url"); row.value = {"url": f"/media/{mid}", "at": M.now_ms(), "consent": b.consentText[:300], "used": False}
    audit(db, u.handle, "rji.studio.voicesample", mid); db.commit()
    if old and old != f"/media/{mid}": _drop_sample(db, u, old)
    return {"stored": True, "cloneReady": False, "note": "Kept with your consent sentence. Nothing is made from it today. If copying your voice becomes possible, you will be asked again first.", "tier": g["tier"]}

def _drop_sample(db: Session, u: M.User, url: str) -> None:
    """The recording itself, unless the person also uses it somewhere else (a chat, a post)."""
    from .speech import _drop
    m = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if not m or m.owner_id != u.id or m.public or any(db.scalar(select(t.media_id).where(t.media_id == m.id).limit(1)) for t in (M.MediaGrant, M.MediaUse)): return
    _drop(db, m, None)

@router.delete("/rji/studio/voice-sample")
def delete_sample(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if r := db.get(M.KV, {"ns": NS, "key": f"voicesample:{u.id}"}):
        url = (r.value or {}).get("url"); db.delete(r); db.commit()
        if url: _drop_sample(db, u, url)
    return {"ok": True}

class AllowIn(BaseModel): allow: bool = True; consentText: str = Field(default="", max_length=300)

@router.post("/rji/studio/voice-sample/allow-clone")
def allow_clone(b: AllowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The person's fresh yes, given only after they are told a clone engine now exists. Until this, the stored sample is never used."""
    from . import rji_avatar
    from .rji_ai import gate
    if not b.allow:                                             # taking the yes back never waits for a plan, a switch or the words
        if r := db.get(M.KV, (NS, f"voicesample:{u.id}"), with_for_update=True): r.value = {**(r.value or {}), "cloneOk": False, "cloneAt": M.now_ms()}; audit(db, u.handle, "rji.studio.cloneok", "False"); db.commit()
        return {"cloneReady": False, "note": "Turned off; your clips use our RAJI voice."}
    gate(db, u, "voiceClone", risk="low", count=False)          # their plan must allow a cloned voice
    cfg = config(db)
    if not (cfg.get("voiceClone") and rji_avatar.present(cfg, "voiceClone")): raise HTTPException(409, "Copying your voice isn't available yet, so there is nothing to allow.")
    r = db.get(M.KV, {"ns": NS, "key": f"voicesample:{u.id}"})
    if not r: raise HTTPException(404, "Record a consent voice sample first")
    if "my own voice" not in b.consentText.lower() and "meri awaaz" not in b.consentText.lower() and "मेरी आवाज़" not in b.consentText: raise HTTPException(400, "Say the consent sentence confirming it is your own voice.")
    v = dict(r.value or {}); v["cloneOk"] = bool(b.allow); v["cloneConsent"] = b.consentText[:300]; v["cloneAt"] = M.now_ms(); r.value = v
    audit(db, u.handle, "rji.studio.cloneok", str(bool(b.allow))); db.commit()
    return {"cloneReady": bool(b.allow), "note": "Your clips can use your cloned voice now." if b.allow else "Turned off; your clips use our RAJI voice."}

@router.get("/rji/studio/capabilities")
def capabilities(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .render import FFMPEG
    from .rji_ai import gate
    from . import local_ai
    from . import rji_avatar
    g = gate(db, u, "avatarVideo", count=False, switches=False); cfg = config(db)
    cap = _cap(db, u, g["tier"])
    used = db.get(M.KV, {"ns": NS, "key": _month_key(u.id)})
    smp = db.get(M.KV, {"ns": NS, "key": f"voicesample:{u.id}"})
    lip_live = bool(cfg["lipSync"]) and rji_avatar.present(cfg, "lipSync"); clone_live = bool(cfg["voiceClone"]) and rji_avatar.present(cfg, "voiceClone")
    return {"tier": g["tier"], "clipsPerMonth": cap, "usedThisMonth": int(((used.value if used else {}) or {}).get("n") or 0), "maxSec": cfg["maxSec"], "renderer": "ffmpeg" if FFMPEG else "waiting",
            "voices": [k for k in LANGS if local_ai.voice(k)], "lipSync": lip_live, "voiceClone": clone_live, "textToVideo": bool(cfg.get("textToVideo")) and rji_avatar.present(cfg, "textToVideo"), "textVideoMaxSec": cfg.get("textVideoMaxSec"), "hasVoiceSample": bool(smp), "cloneAllowed": bool((smp.value if smp else {} or {}).get("cloneOk")),
            "limits": ["Your own photo or a character you made; never another person.",
                       ("Your cloned voice (you allowed it) in your language." if clone_live and (smp.value if smp else {} or {}).get("cloneOk") else "Our RAJI voice in your language (or subtitles only where no voice is installed); a copy of your own voice is not available yet, and never used without your yes."),
                       ("A lip-synced face from your photo." if lip_live else "A slow zoom on the photo. The lips don't move with the words yet."),
                       "Every clip carries the AI-made label; it cannot be removed."]}

class EngineIn(BaseModel): bin: str = Field(min_length=1, max_length=400); model: str = Field(min_length=1, max_length=400)
class CfgIn(BaseModel):
    maxSec: int | None = Field(default=None, ge=5, le=180); lipSync: bool | None = None; voiceClone: bool | None = None; textToVideo: bool | None = None; textToImage: bool | None = None; device: str | None = Field(default=None, pattern="^(cpu|gpu)$"); textVideoMaxSec: int | None = Field(default=None, ge=2, le=30); perDayAll: int | None = Field(default=None, ge=0, le=10000)
    lipSyncEngine: EngineIn | None = None; voiceCloneEngine: EngineIn | None = None; textToVideoEngine: EngineIn | None = None; textToImageEngine: EngineIn | None = None; people3dEngine: EngineIn | None = None      # owner-installed paths; registering does not turn it on

def _engine_status(cfg: dict) -> dict:
    from . import rji_avatar
    out = {}
    for name, cls in (("lipSync", "Wav2Lip/SadTalker class"), ("voiceClone", "XTTS/OpenVoice class"), ("textToVideo", "open text-to-video class"), ("textToImage", "open text-to-picture class"), ("people3d", "Blender 4.5, for the staff's 3D workshop")):
        e = (cfg.get("engines") or {}).get(name) or {}
        out[name] = (f"installed: {e.get('bin')}" if rji_avatar.present(cfg, name) else (f"registered but files missing ({e.get('bin')})" if e.get("bin") else f"none installed ({cls}: owner's yes needed)"))
    return out

@router.get("/admin/rji/studio")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    from .render import FFMPEG
    from . import local_ai
    cfg = config(db)
    n = {s: 0 for s in ("queued", "running", "done", "failed", "engine_waiting")}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("studio:%"))): n[(r.value or {}).get("status", "queued")] = n.get((r.value or {}).get("status", "queued"), 0) + 1
    return {**{k: v for k, v in cfg.items() if k != "engines"}, "renderer": "ffmpeg" if FFMPEG else "waiting", "piper": bool(local_ai.piper_bin()), "voices": [k for k in LANGS if local_ai.voice(k)], "jobs": n,
            "engines": _engine_status(cfg), "enginePaths": {k: {"bin": (e or {}).get("bin"), "model": (e or {}).get("model")} for k, e in (cfg.get("engines") or {}).items()}}

@router.put("/admin/rji/studio")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    from . import rji_avatar
    row = kv_lock(db, NS, "studio", {}); v = dict(row.value or {}); v.setdefault("engines", {}); v["engines"] = dict(v["engines"])
    for name, eng in (("lipSync", b.lipSyncEngine), ("voiceClone", b.voiceCloneEngine), ("textToVideo", b.textToVideoEngine), ("textToImage", b.textToImageEngine), ("people3d", b.people3dEngine)):
        if eng is not None:
            if not (rji_avatar.allowed_path(eng.bin) and rji_avatar.allowed_path(eng.model)): raise HTTPException(422, "An engine must be inside the server's engines folder (RJI_ENGINES_DIR)")
            v["engines"][name] = {"bin": eng.bin, "model": eng.model}       # register the owner's installed paths
    for name, want in (("lipSync", b.lipSync), ("voiceClone", b.voiceClone), ("textToVideo", b.textToVideo), ("textToImage", b.textToImage)):
        if want and not rji_avatar.present(v, name):
            raise HTTPException(409, f"{dict(lipSync='Lip-sync', voiceClone='Voice clone', textToVideo='Text to video', textToImage='Pictures from words')[name]} can’t be turned on yet: no engine is installed on the server. Put the program and its model there first, then fill in both paths here.")
    for k in ("maxSec", "lipSync", "voiceClone", "textToVideo", "textToImage", "device", "textVideoMaxSec", "perDayAll"):
        if getattr(b, k) is not None: v[k] = getattr(b, k)
    row.value = v; audit(db, staff.handle, "rji.studio.config", ",".join(k for k in ("maxSec", "lipSync", "voiceClone", "textToVideo", "textToImage", "device", "textVideoMaxSec", "perDayAll", "lipSyncEngine", "voiceCloneEngine", "textToVideoEngine", "textToImageEngine", "people3dEngine") if getattr(b, k) is not None)); db.commit(); return admin_get(db)
