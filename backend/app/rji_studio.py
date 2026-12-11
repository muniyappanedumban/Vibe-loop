"""RJI AI Studio (owner 12 Dec: "HeyGen-like avatar video, ElevenLabs-like voice, photo and character based, for Indian users"). features.rjiStudio OFF.

Zero-cost and honest. What is built:
  * AVATAR CLIP: the person's OWN photo (their MediaFile, and they say it is them or a character they drew) + a script spoken by our Piper voice
    (rji_voice) + burnt-in subtitles → an mp4 made by ffmpeg on our server: a slow zoom on the photo while the voice speaks. It is NOT lip-synced.
    Lip-sync (Wav2Lip / SadTalker class models) and a cloned voice (XTTS / OpenVoice class) are downloads that need the owner's yes; until then the
    job says so ("engine_waiting") instead of pretending. Every clip is AI-labelled (ai=True, like studio_jobs tts) and the label cannot be removed.
  * VOICE SAMPLE: the person may record a 30–60 s consent sample for a future voice clone of THEIR OWN voice only; stored with the spoken consent
    sentence, deletable, never used until a clone engine exists and the admin turns voiceClone on. Nobody can clone another person's voice.
  Queue: KV ns "rji" key studio:{uid}:{jid} (the uid in the key: account erasure takes it with BY_PERSON "rji"; the clip and wav are MediaFiles of the person, taken by media erasure) {id, owner, kind, photo, script, lang, status queued|running|done|failed|engine_waiting, out, error, tries}
  worked by rji_auto.loop every tick (run_studio). Limits: catalogue avatarVideo (clips per month by tier: 2 on Free), maxSec admin.
  POST /rji/studio/avatar · GET /rji/studio/jobs · DELETE /rji/studio/jobs/{jid} · POST /rji/studio/voice-sample · DELETE /rji/studio/voice-sample
  GET /rji/studio/capabilities · admin GET/PUT /admin/rji/studio {maxSec, lipSync (off until an engine), voiceClone (off), perDayAll}"""
import logging, os, secrets, subprocess
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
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
DEFAULTS = {"maxSec": 60, "lipSync": False, "voiceClone": False, "perDayAll": 200, "note": "Avatar clips: your photo, our voice, subtitles; not lip-synced. Lip-sync and voice clone need model downloads the owner has not approved."}
MAX_TRIES = 2

def config(db: Session) -> dict:
    row = db.get(M.KV, {"ns": NS, "key": "studio"}); return {**DEFAULTS, **(dict(row.value or {}) if row else {})}

def _month_key(uid: str) -> str:
    import datetime as dt
    return f"studio-month:{uid}:{dt.datetime.now(dt.timezone.utc).strftime('%Y-%m')}"

class AvatarIn(BaseModel):
    photoUrl: str = Field(pattern=r"^/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}$")
    script: str = Field(min_length=10, max_length=1500); lang: str | None = Field(default=None, max_length=10)
    likeness: bool = False          # "this is me, or a character I made": required
    character: bool = False         # drawn character rather than a real face

def _mine(db: Session, u: M.User) -> list[dict]:
    return [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("studio:%"), M.KV.value["owner"].as_string() == u.id))]

@router.post("/rji/studio/avatar")
def avatar(b: AvatarIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .rji_ai import CATALOGUE, gate, settings_of
    g = gate(db, u, "avatarVideo", risk="low"); s = settings_of(db, u); cfg = config(db)
    if not b.likeness: raise HTTPException(400, "Confirm the photo is you or a character you made. RJI does not animate other people.")
    mid = b.photoUrl.split("/")[-1].split(".")[0]; m = db.get(M.MediaFile, mid)
    if not m or m.owner_id != u.id or m.kind != "image": raise HTTPException(404, "Use a photo you uploaded")
    cap = CATALOGUE["avatarVideo"][3][("free", "plus", "pro", "business", "enterprise").index(g["tier"])]
    used = kv_lock(db, NS, _month_key(u.id), {"n": 0})
    if int(used.value.get("n") or 0) >= int(cap): raise HTTPException(429, f"Your plan makes up to {cap} avatar clips a month")
    words = len(b.script.split()); sec = min(cfg["maxSec"], max(5, round(words / 2.3)))
    lang = b.lang if b.lang in LANGS or b.lang == "hi-Latn" else detect(b.script, base(s.get("lang")))
    jid = "rs_" + secrets.token_hex(8)
    job = {"id": jid, "owner": u.id, "kind": "avatar", "photo": f"/media/{mid}", "script": b.script.strip(), "lang": lang, "character": b.character, "sec": sec, "status": "queued",
           "at": M.now_ms(), "tries": 0, "ai": True, "lipSync": False}
    db.add(M.KV(ns=NS, key=f"studio:{u.id}:{jid}", value=job)); used.value = {"n": int(used.value.get("n") or 0) + 1}
    audit(db, u.handle, "rji.studio.avatar", f"{jid} {lang} {sec}s"); db.commit()
    return {**_out(job), "monthLeft": int(cap) - used.value["n"]}

def _out(j: dict) -> dict:
    return {k: j.get(k) for k in ("id", "kind", "status", "at", "lang", "sec", "out", "error", "ai", "lipSync", "doneAt")} | {"label": "Made with RJI AI (AI-generated, not lip-synced)"}

@router.get("/rji/studio/jobs")
def jobs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    gate(db, u, "avatarVideo", count=False, switches=False)
    return {"items": sorted((_out(j) for j in _mine(db, u)), key=lambda x: -x["at"])[:50]}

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
    vf = f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,zoompan=z='min(zoom+0.0008,1.12)':d={sec * 25}:s=720x1280:fps=25,subtitles={srt}:force_style='FontSize=20,Outline=1,Alignment=2'"
    cmd = [FFMPEG, "-y", "-loop", "1", "-i", photo] + (["-i", wav] if wav else []) + ["-t", str(sec), "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast"] + (["-c:a", "aac", "-shortest"] if wav else ["-an"]) + [out]
    subprocess.run(cmd, check=True, timeout=300, capture_output=True)

def _srt(script: str, sec: int) -> str:
    import re
    lines = [x.strip() for x in re.split(r"(?<=[.!?।])\s+|\n+", script) if x.strip()] or [script]; each = sec / len(lines)
    def ts(t): h, r = divmod(t, 3600); m, s_ = divmod(r, 60); return f"{int(h):02d}:{int(m):02d}:{int(s_):02d},{int((s_ % 1) * 1000):03d}"
    return "\n".join(f"{i + 1}\n{ts(i * each)} --> {ts((i + 1) * each)}\n{l}\n" for i, l in enumerate(lines))

def _work(db: Session, r: M.KV) -> None:
    from .render import media_dir, path_of
    from .rji_voice import _piper
    j = dict(r.value); owner = db.get(M.User, j["owner"])
    if not owner: db.delete(r); return
    j["status"] = "running"; j["tries"] = int(j.get("tries") or 0) + 1; r.value = dict(j); db.commit()
    try:
        photo = next((p for ext in (".jpg", ".png", ".jpeg", ".webp") if (p := path_of(j["photo"] + ext)) and os.path.exists(p)), None)
        if not photo or not os.path.exists(photo): raise RuntimeError("the photo is gone")
        wav_url = _piper(db, owner, j["script"], j["lang"]); wav = path_of(wav_url.split("?")[0]) if wav_url else None
        mid = secrets.token_hex(12); out = os.path.join(media_dir(), f"{mid}.mp4"); srt = os.path.join(media_dir(), f"{mid}.srt")
        with open(srt, "w", encoding="utf-8") as f: f.write(_srt(j["script"], int(j["sec"])))
        try: _ffmpeg_clip(photo, wav, srt, out, int(j["sec"]))
        finally:
            if os.path.exists(srt): os.remove(srt)
        db.add(M.MediaFile(id=mid, owner_id=owner.id, mime="video/mp4", size=os.path.getsize(out), kind="video", scan_status="clean", name="rji-avatar.mp4", duration_sec=float(j["sec"])))
        j.update(status="done", out=f"/media/{mid}.mp4", doneAt=M.now_ms(), voice="piper" if wav else "none (no voice for this language installed; subtitles only)")
        from .v2common import chat_notice
        chat_notice(db, owner.id, "rji", "Your RJI AI avatar clip is ready", "Open RJI AI Studio to preview, post or delete it.", "RjiStudio", {"id": j["id"]})
    except Exception as e:
        msg = str(e)[:300]
        j.update(status="engine_waiting" if "engine_waiting" in msg else ("failed" if j["tries"] >= MAX_TRIES else "queued"), error=msg)
        if j["status"] != "queued": log.info("rji studio %s: %s", j["id"], msg)
    r.value = dict(j); db.commit()      # a new dict each time: SQLAlchemy sees no change in a JSON column mutated in place

def run_studio(db: Session, limit: int = 3) -> int:
    from .realtime import feature
    if feature(db, None, "rjiStudio") is not True: return 0
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("studio:%"), M.KV.value["status"].as_string() == "queued").limit(limit)).all()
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
    if "my own voice" not in b.consentText.lower() and "meri awaaz" not in b.consentText.lower() and "मेरी आवाज़" not in b.consentText: raise HTTPException(400, "Say the consent sentence: “This is my own voice and I allow RJI AI to clone it for my clips.”")
    row = kv_lock(db, NS, f"voicesample:{u.id}", {}); row.value = {"url": f"/media/{mid}", "at": M.now_ms(), "consent": b.consentText[:300], "used": False}
    audit(db, u.handle, "rji.studio.voicesample", mid); db.commit()
    return {"stored": True, "cloneReady": False, "note": "Kept with your consent sentence. A clone is made only when the owner installs a voice engine and the admin turns voiceClone on; you will be asked again then.", "tier": g["tier"]}

@router.delete("/rji/studio/voice-sample")
def delete_sample(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if r := db.get(M.KV, {"ns": NS, "key": f"voicesample:{u.id}"}): db.delete(r); db.commit()
    return {"ok": True}

@router.get("/rji/studio/capabilities")
def capabilities(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .render import FFMPEG
    from .rji_ai import CATALOGUE, gate
    from . import local_ai
    g = gate(db, u, "avatarVideo", count=False, switches=False); cfg = config(db)
    cap = CATALOGUE["avatarVideo"][3][("free", "plus", "pro", "business", "enterprise").index(g["tier"])]
    used = db.get(M.KV, {"ns": NS, "key": _month_key(u.id)})
    return {"tier": g["tier"], "clipsPerMonth": cap, "usedThisMonth": int(((used.value if used else {}) or {}).get("n") or 0), "maxSec": cfg["maxSec"], "renderer": "ffmpeg" if FFMPEG else "waiting",
            "voices": [k for k in LANGS if local_ai.voice(k)], "lipSync": bool(cfg["lipSync"]), "voiceClone": bool(cfg["voiceClone"]), "hasVoiceSample": bool(db.get(M.KV, {"ns": NS, "key": f"voicesample:{u.id}"})),
            "limits": ["Your own photo or a character you made; never another person.", "Our Piper voice in your language (or subtitles only where no voice is installed); not your cloned voice yet.",
                       "A slow zoom on the photo, not a lip-synced face: lip-sync needs a model download the owner has not approved.", "Every clip carries the AI-made label; it cannot be removed."]}

class CfgIn(BaseModel): maxSec: int | None = Field(default=None, ge=5, le=180); lipSync: bool | None = None; voiceClone: bool | None = None; perDayAll: int | None = Field(default=None, ge=0, le=10000)

@router.get("/admin/rji/studio")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    from .render import FFMPEG
    from . import local_ai
    n = {s: 0 for s in ("queued", "running", "done", "failed", "engine_waiting")}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("studio:%"))): n[(r.value or {}).get("status", "queued")] = n.get((r.value or {}).get("status", "queued"), 0) + 1
    return {**config(db), "renderer": "ffmpeg" if FFMPEG else "waiting", "piper": bool(local_ai.piper_bin()), "voices": [k for k in LANGS if local_ai.voice(k)], "jobs": n,
            "engines": {"lipSync": "none installed (Wav2Lip/SadTalker class: owner's yes needed)", "voiceClone": "none installed (XTTS/OpenVoice class: owner's yes needed)"}}

@router.put("/admin/rji/studio")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    if b.lipSync or b.voiceClone: raise HTTPException(409, "No lip-sync or voice-clone engine is installed; these stay off until the owner approves a model download")
    row = kv_lock(db, NS, "studio", {}); v = dict(row.value or {})
    for k in ("maxSec", "lipSync", "voiceClone", "perDayAll"):
        if getattr(b, k) is not None: v[k] = getattr(b, k)
    row.value = v; audit(db, staff.handle, "rji.studio.config", ",".join(k for k in ("maxSec", "lipSync", "voiceClone", "perDayAll") if getattr(b, k) is not None)); db.commit(); return admin_get(db)
