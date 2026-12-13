"""RAJI Editor catalogue (owner 12 Dec: "AI video editor … 20+ categories … script to edit … add audio … manual or AI-assisted … admin
control free or paid"). features.rjiEditor OFF. NOTHING here renders: every category points at a tool LoopVib already has (no duplicates),
and says how much of it is manual, AI-assisted or AI-made. What does not exist on this server is listed as "waiting" with the reason.

  GET  /rji/studio/edits                     the catalogue for this person: on/off (admin), tier, ready / waiting, how, where in the app
  POST /rji/studio/plan-edit {script|idea, lang?, durationSec, postId?, musicUrl?, apply}
       RAJI turns a script into a TIMELINE DOCUMENT (video_edit tracks): a captions track with one item per sentence, timed to the video
       (or durationSec), a translation track (Hinglish/English second line when a model is on), a music track from the person's own
       upload with ducking, and a shot list. apply=true saves it on the person's own video post through video_edit._save (same versions,
       locks, history); the render is the existing POST /posts/{pid}/timeline/render, started by the person.
  admin GET/PUT /admin/rji/editor {cats: {id: {on, tier}}}   per-category ON/OFF and the lowest tier (free … enterprise)
Honest limits: realistic face lip-sync, text-to-video, voice clone and "other faces" are not here: engines need the owner's yes and a GPU,
and another person's face is refused outright. Languages: the 13 current Indian languages incl. Hinglish (rji_lang)."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .rji_lang import WRITE, detect, wbase
from .security import audit, current_user

BASE["features"].setdefault("rjiEditor", False); META["rjiEditor"] = ("core", "vibeloop-rji", "normal", ["rji"])
router = APIRouter(tags=["rji"])
NS = "rji"
TIERS = ("free", "plus", "pro", "business", "enterprise")
# id: (name, how, tool, switch that must be on, where in the app, default tier)
CATS = {
    "trim":        ("Trim and cut",                      "manual",      "post edit trimStart/trimEnd (render.build_cmd)",      "render",         "Compose › Edit",                 "free"),
    "speed":       ("Speed up / slow down",              "manual",      "post edit speed; slowMagic (video_fx)",                "render",         "Compose › Edit",                 "free"),
    "loop":        ("Loop / boomerang",                  "manual",      "loopMagic (video_fx)",                                "render",         "Compose › Effects",              "free"),
    "greenscreen": ("Green screen background",           "manual",      "greenScreen (video_fx)",                              "render",         "Compose › Effects",              "free"),
    "color":       ("Colour: bright, contrast, saturation", "manual",   "videoTools sliders (render)",                         "videoTools",     "Compose › Edit",                 "free"),
    "rotate":      ("Rotate",                            "manual",      "post edit rotate",                                    "render",         "Compose › Edit",                 "free"),
    "captions":    ("Captions you type",                 "manual",      "captions on the post",                                "render",         "Compose › Captions",             "free"),
    "autocaptions":("Auto captions (speech → text)",     "ai-assisted", "captions.py whisper",                                 "autoCaptions",   "Post › Captions › Auto",         "free"),
    "subtitles2":  ("Second subtitle line (Tanglish, Hinglish, English)", "ai-assisted", "timeline translation track",      "videoTimeline",  "Post › Timeline",                "free"),
    "dub":         ("Dub into another Indian language",  "ai-made",     "dubbing.py whisper → translate → Piper",              "autoDub",        "Post › Dub",                     "plus"),
    "music":       ("Add music or external audio (your upload), ducked under voice", "manual", "timeline music track",      "videoTimeline",  "Post › Timeline › Music",        "free"),
    "sfx":         ("Sound effects",                     "manual",      "timeline sfx track",                                  "videoTimeline",  "Post › Timeline › SFX",          "free"),
    "voiceover":   ("Voice-over from text (our voice, your language)", "ai-made", "studio_jobs tts (Piper)",                "studioJobs",     "Studio › Text to audio",         "free"),
    "voicefx":     ("Voice changer (deep, high, robot, echo)", "manual", "post edit voice (voiceEffects)",                    "voiceEffects",   "Compose › Edit",                 "free"),
    "denoise":     ("Clean noise / even loudness",       "ai-assisted", "mediaHelpers denoise / loudness",                     "mediaHelpers",   "Compose › Edit",                 "free"),
    "clearsound":  ("Strong noise clean-up, equaliser, clearer picture", "ai-assisted", "clear_sound noise / eq / picture",       "clearEdit",      "Compose › Edit",                 "free"),
    "broll":       ("B-roll and overlays",               "manual",      "timeline broll / overlay / gfx tracks",               "videoTimeline",  "Post › Timeline",                "free"),
    "duet":        ("Duet (side by side)",               "manual",      "render.build_duet_cmd",                               "render",         "Drop › Duet",                    "free"),
    "stitch":      ("Stitch (their clip, then yours)",   "manual",      "render.build_stitch_cmd",                             "render",         "Drop › Stitch",                  "free"),
    "cover":       ("Cover frame / thumbnail",           "manual",      "post edit coverAt; studio photos",                    "render",         "Compose › Cover",                "free"),
    "photos":      ("Stills from a video",               "manual",      "studio_jobs photos",                                  "studioJobs",     "Studio › Photos",                "free"),
    "export":      ("Export / download (format, quality, watermark rules)", "manual", "studio_jobs export",                 "studioJobs",     "Studio › Export",                "free"),
    "convert":     ("Video → audio, audio formats",      "manual",      "studio_jobs convert_audio",                           "studioJobs",     "Studio › Convert",               "free"),
    "script":      ("Script → timed captions, shots and music plan", "ai-made", "rji_editor plan-edit (this module)",       "rjiEditor",      "RAJI Studio › Plan an edit",   "free"),
    "avatar":      ("Avatar clip from your photo (zoom + our voice + subtitles)", "ai-made", "rji_studio avatar",           "rjiStudio",      "RAJI Studio",                  "free"),
    "slideshow":   ("Photos → video with voice-over",    "ai-assisted", "rji_studio avatar (one photo) · timeline broll for more", "rjiStudio", "RAJI Studio",               "free"),
    "lipsync":     ("Realistic talking face (lip-sync)", "ai-made",     "no engine (Wav2Lip/SadTalker class; GPU; owner's yes)", "rjiStudio",   "RAJI Studio",                  "pro"),
    "text2video":  ("Text → video scenes",               "ai-made",     "no engine (video diffusion; GPU; owner's yes)",       "rjiStudio",      "RAJI Studio",                  "pro"),
    "voiceclone":  ("Your own cloned voice",             "ai-made",     "no engine (XTTS/OpenVoice class; owner's yes)",       "rjiStudio",      "RAJI Studio › My voice",       "plus"),
}
WAITING = {"lipsync", "text2video", "voiceclone"}

def config(db: Session) -> dict:
    row = db.get(M.KV, {"ns": NS, "key": "editor"}); v = (dict(row.value or {}) if row else {}).get("cats") or {}
    return {k: {"on": bool(v.get(k, {}).get("on", True)), "tier": v.get(k, {}).get("tier") or c[5]} for k, c in CATS.items()}

def _ready(db: Session, cid: str, u: M.User) -> tuple[bool, str]:
    from .realtime import feature
    from .render import FFMPEG
    if cid in WAITING: return False, "no engine installed; the owner has not approved a model download"
    sw = CATS[cid][3]
    if sw == "render": return (bool(FFMPEG), "ffmpeg is not installed on this server") if not FFMPEG else (True, "")
    if sw == "rjiEditor": return True, ""
    on = feature(db, u, sw)
    return (True, "") if on is True else (False, f"switch {sw} is off")

@router.get("/rji/studio/edits")
def edits(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "video", count=False, switches=False); cfg = config(db); mine = TIERS.index(g["tier"])
    out = []
    for cid, (name, how, tool, sw, where, _t) in CATS.items():
        c = cfg[cid]; ready, why = _ready(db, cid, u)
        out.append({"id": cid, "name": name, "how": how, "tool": tool, "where": where, "on": c["on"], "tier": c["tier"], "allowed": c["on"] and TIERS.index(c["tier"]) <= mine,
                    "ready": ready and c["on"], "why": why if not ready else ("" if c["on"] else "turned off by the admin")})
    return {"tier": g["tier"], "items": out, "count": len(out), "languages": sorted(WRITE),
            "note": "Manual = you do it with the app's tools; AI-assisted = RAJI proposes, you decide; AI-made = made by our own models on our server and labelled. Nothing here is a paid service. Another person's face is never used."}

class PlanIn(BaseModel):
    script: str = Field(min_length=10, max_length=4000); lang: str | None = Field(default=None, max_length=10); altLang: str | None = Field(default=None, max_length=10)
    durationSec: float = Field(default=30, ge=3, le=600); postId: str | None = Field(default=None, max_length=40)
    musicUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$"); musicGainDb: int = Field(default=-12, ge=-40, le=6)
    style: Literal["talk", "reel", "explainer", "promo", "story"] = "reel"; apply: bool = False

SHOTS = {"talk": ["you, to camera", "you, closer", "you, to camera"], "reel": ["hook: face or product, close", "b-roll: the thing in use", "text on screen", "you, to camera", "end card"],
         "explainer": ["title card", "screen or hands", "you, to camera", "screen or hands", "summary card"], "promo": ["product hero shot", "price or offer card", "people using it", "logo + call to action"],
         "story": ["where it starts", "the turn", "the moment", "what it meant"]}

def _lines(script: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?।|])\s+|\n+", script) if x.strip()][:200] or [script.strip()]

def plan(db: Session, u: M.User, b: PlanIn, tier: str) -> dict:
    lang = b.lang if (b.lang in WRITE or b.lang == "hi-Latn") else detect(b.script, "en"); lines = _lines(b.script)
    words = sum(len(l.split()) for l in lines); sec = b.durationSec
    at = 0.0; caps = []
    for i, l in enumerate(lines):
        d = max(1.2, sec * (len(l.split()) / max(words, 1))); d = min(d, sec - at) if i == len(lines) - 1 else d
        caps.append({"id": f"c{i + 1}", "at": round(at, 2), "until": round(min(at + d, sec), 2), "text": l}); at = round(at + d, 2)
        if at >= sec: break
    alt = []
    want_alt = b.altLang or ("hi-Latn" if lang == "hi" else "en" if lang not in ("en",) else None)
    if want_alt and want_alt != lang:
        from . import rji_models
        try:
            r = rji_models.generate(db, u, tier, [{"from": "system", "text": f"Translate each numbered line into {'Hinglish (Hindi in Latin letters)' if want_alt == 'hi-Latn' else WRITE[wbase(want_alt)][0]}; keep the numbers; one line each; nothing else."},
                                              {"from": "user", "text": "\n".join(f"{i + 1}. {c['text']}" for i, c in enumerate(caps))}])
            if r:
                got = {int(m.group(1)): m.group(2).strip() for m in re.finditer(r"^\s*(\d+)[.)]\s*(.+)$", r["text"], re.M)}
                alt = [{"id": f"t{i + 1}", "at": c["at"], "until": c["until"], "text": got[i + 1]} for i, c in enumerate(caps) if got.get(i + 1)]
        except Exception: alt = []
    tracks = [{"id": "captions", "kind": "captions", "hidden": False, "locked": False, "items": caps}]
    if alt: tracks.append({"id": "translation", "kind": "translation", "hidden": False, "locked": False, "items": alt})
    if b.musicUrl:
        mid = b.musicUrl.split("/")[-1].split(".")[0]; mf = db.get(M.MediaFile, mid)
        if not mf or mf.owner_id != u.id or mf.kind != "audio": raise HTTPException(404, "Use an audio file you uploaded")
        tracks.append({"id": "music", "kind": "music", "hidden": False, "locked": False, "items": [{"id": "m1", "at": 0, "until": sec, "src": b.musicUrl, "gain": b.musicGainDb, "duck": True}]})
    shots = SHOTS[b.style]; each = sec / len(shots)
    return {"lang": lang, "altLang": want_alt if alt else None, "durationSec": sec, "tracks": tracks,
            "shots": [{"n": i + 1, "at": round(i * each, 1), "sec": round(each, 1), "show": s} for i, s in enumerate(shots)],
            "voiceOver": {"how": "Studio › Text to audio (our Piper voice) or record yourself", "text": " ".join(c["text"] for c in caps)},
            "label": "Plan by RAJI: captions timed by word count; check them on the timeline. Translation line only when a model is on."}

@router.post("/rji/studio/plan-edit")
def plan_edit(b: PlanIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .realtime import feature
    from .rji_ai import gate
    if feature(db, u, "rjiEditor") is not True: raise HTTPException(404, "The RAJI editor is off")
    cfg = config(db)
    if not cfg["script"]["on"]: raise HTTPException(403, "Script planning is turned off by the admin")
    g = gate(db, u, "video", risk="low")
    if TIERS.index(cfg["script"]["tier"]) > TIERS.index(g["tier"]): raise HTTPException(402, f"Script planning needs the {cfg['script']['tier']} plan")
    out = plan(db, u, b, g["tier"])
    if b.apply:
        if not b.postId: raise HTTPException(400, "apply needs postId")
        from .video_edit import _doc, _mine, _need, _save
        _need(db, u, "videoTimeline"); p = _mine(db, b.postId, u)
        if any(t.get("locked") for t in _doc(db, p.id)["tracks"]): raise HTTPException(409, "This video has a locked track; unlock it on the timeline first")
        saved = _save(db, p, u, out["tracks"], "rji-plan"); audit(db, u.handle, "rji.editor.apply", f"{p.id} {out['lang']} {len(out['tracks'])} tracks"); db.commit()
        out["saved"] = {"postId": p.id, "version": saved.get("version") if isinstance(saved, dict) else None, "next": "Open the timeline, check the lines, then Render."}
    return out

class CfgIn(BaseModel): cats: dict[str, dict] = Field(max_length=60)

@router.get("/admin/rji/editor")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    cfg = config(db)
    return {"cats": {k: {**cfg[k], "name": c[0], "how": c[1], "tool": c[2], "switch": c[3], "where": c[4], "waiting": k in WAITING} for k, c in CATS.items()}, "tiers": TIERS, "count": len(CATS),
            "note": "Each row is an existing LoopVib tool; on/off here only hides it from RAJI's catalogue and refuses RAJI planning for it. The tool's own switch (column) still rules. Waiting rows need an engine the owner approves."}

@router.put("/admin/rji/editor")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    bad = [k for k in b.cats if k not in CATS]
    if bad: raise HTTPException(422, f"unknown category {bad[0]}")
    row = kv_lock(db, NS, "editor", {}); v = dict(row.value or {}); cats = dict(v.get("cats") or {})
    for k, x in b.cats.items():
        cur = dict(cats.get(k) or {})
        if "on" in x:
            if not isinstance(x["on"], bool): raise HTTPException(422, f"{k}.on must be true or false")
            cur["on"] = x["on"]
        if "tier" in x:
            if x["tier"] not in TIERS: raise HTTPException(422, f"tier must be one of {', '.join(TIERS)}")
            cur["tier"] = x["tier"]
        cats[k] = cur
    v["cats"] = cats; row.value = v; audit(db, staff.handle, "rji.editor.config", ",".join(sorted(b.cats))); db.commit(); return admin_get(db)
