"""VibeMap in 3D and the map video maker (owner yes 16 Dec 2026, about 03:35). Both OFF: features.travelCity3d, features.travelMapVideo.

It extends the map we have (travel.py): the same admin switches, audience, adult rule and personal switches. The 3D city is drawn on the phone from our own cut of
the open India map: nobody's server is asked, no key, no model. The cut is made by scripts/osm_city3d.py and lies in CITY3D_DIR (or .city3d beside the media), one
small file for each square of 0.01 degrees. No file = "no 3D here yet" and the app keeps the flat map. A height the map doesn't give is a guess, and the app says so;
cars and trains are decoration, never live.

The map video maker is part of the Story maker (storyMaker must be on too). The phone draws the pictures of the flight and the words; the server only joins them with
ffmpeg and keeps nothing after it answers. "Computer-made" and the map credit are put on every video here, so a changed app can't leave them out.
  GET  /travel/map/city3d?lat&lng           -> the squares around a place
  GET  /maker/story/flight                  -> the rules and how many are left today
  POST /maker/story/flight/part             {id, at, frames: [jpeg base64]}
  POST /maker/story/flight/finish           {id, count, words: [{png, from, to}], sound?, voice?} -> {mp4, seconds}
  GET/PUT /admin/travel/city3d              cities, cars and trains, videos a day, longest video"""
import base64, binascii, gzip, io, json, math, os, re, shutil, subprocess, time
from functools import lru_cache
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from . import travel as T
from .db import get_db
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["travel"])
CREDIT, MADE = "© OpenStreetMap contributors", "Computer-made"
CELL, FPS, W, H = 100, 12, 720, 1280      # squares of 1/100 degree; pictures a second the phone sends
PART_MAX, WORDS_MAX, FRAME_MAX, OLD_SEC = 24, 12, 400_000, 3600
DEFAULT = {"cities": [], "moving": False, "perDay": 3, "maxSec": 60}      # cities: names from the cut; none chosen = none open
LENGTHS = (10, 20, 30, 45, 60)

def _media() -> str:
    from .render import media_dir
    return media_dir()
def folder() -> str: return os.environ.get("CITY3D_DIR") or os.path.join(_media(), ".city3d")

def cut() -> dict:
    """What the cut holds: {"date", "areas": {name: [south, west, north, east]}}. Missing or broken = nothing."""
    try:
        with open(os.path.join(folder(), "index.json"), encoding="utf-8") as f: v = json.load(f)
        return {"date": str(v.get("date", "")), "areas": {str(k): [float(x) for x in b] for k, b in v["areas"].items() if len(b) == 4}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError): return {"date": "", "areas": {}}

def rules(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "city3d")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    num = lambda k, lo, hi: v[k] if isinstance(v.get(k), int) and not isinstance(v.get(k), bool) and lo <= v[k] <= hi else DEFAULT[k]
    return {"cities": [c for c in v.get("cities", []) if isinstance(c, str)] if isinstance(v.get("cities"), list) else [], "moving": v.get("moving") is True,
            "perDay": num("perDay", 0, 100), "maxSec": num("maxSec", 10, 60)}

def area_at(db: Session, lat: float, lng: float) -> str | None:
    have, on = cut()["areas"], set(rules(db)["cities"])
    return next((n for n, (s, w, n2, e) in have.items() if n in on and s <= lat <= n2 and w <= lng <= e), None)

def map_part(db: Session, u: M.User, side: str) -> dict:
    """For GET /travel/map: may this person see cities in 3D, and which ones are open."""
    if not T.may(db, u, "travelCity3d", side): return {"city3d": None}
    r, have = rules(db), cut()["areas"]
    return {"city3d": {"moving": r["moving"], "video": video_on(db, u, side),
                       "cities": [{"name": n, "box": have[n]} for n in r["cities"] if n in have]}}

@lru_cache(maxsize=64)
def _cell(path: str, stamp: float) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as f: return json.load(f)

def around(lat: float, lng: float) -> dict:
    """The nine squares around a point, each way once (a road that crosses squares is in every one of them)."""
    out: dict = {"b": [], "r": [], "m": [], "g": []}; seen: set = set(); la, lo, d = math.floor(lat * CELL), math.floor(lng * CELL), folder()
    for i in (0, -1, 1):
        for j in (0, -1, 1):
            p = os.path.join(d, f"{la + i}_{lo + j}.json.gz")
            try: c = _cell(p, os.path.getmtime(p))
            except (OSError, ValueError, EOFError): continue
            for k in out:
                for w in c.get(k, []):
                    if (k, w[0]) not in seen: seen.add((k, w[0])); out[k].append(w[1:])
    return out

READ = perm("config"); WRITE = perm("config")      # the same right as Places and travel
@router.get("/travel/map/city3d")
def city3d(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelMap", side); T._need(db, u, "travelCity3d", side)
    a = area_at(db, lat, lng)
    if not a: raise HTTPException(404, "This place isn't in 3D yet. The flat map works here.")
    return {"area": a, "credit": CREDIT, "date": cut()["date"], "moving": rules(db)["moving"], **around(lat, lng)}

# ---------- the map video maker ----------
def video_on(db: Session, u: M.User, side: str = "glow") -> bool:
    from .maker import tool_on
    return T.may(db, u, "travelMap", side) and T.may(db, u, "travelCity3d", side) and T.may(db, u, "travelMapVideo", side) and tool_on(db, u, "story")

def _used(db: Session, u: M.User, lock: bool = False) -> tuple[str, int]:
    from . import maker
    if lock: db.get(M.User, u.id, with_for_update=True)      # two finishes at the same moment count one after the other
    now = M.now_ms(); return maker._key(u.id, "flight", now), maker.used(db, u.id, "flight", now)

def _open(db: Session, u: M.User, lock: bool = False) -> dict:
    if not video_on(db, u): raise HTTPException(404, "Not available")
    r = rules(db); key, n = _used(db, u, lock)
    return {**r, "key": key, "used": n, "left": max(0, r["perDay"] - n)}

@router.get("/maker/story/flight")
def flight_rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .render import FFMPEG
    if not video_on(db, u): return {"on": False}
    r = _open(db, u); return {"on": True, "left": r["left"], "perDay": r["perDay"], "lengths": [x for x in LENGTHS if x <= r["maxSec"]], "fps": FPS, "ready": bool(FFMPEG),
                              "raji": _raji(db, u), "points": WORDS_MAX, "partMax": PART_MAX}

def _raji(db: Session, u: M.User) -> bool:
    """RAJI's first words for the points: its own switch (rajiMapWords, vibeloop10). Missing = no button."""
    from .realtime import feature
    return bool(feature(db, u, "rji") and feature(db, u, "rajiMapWords"))

ID = r"^[a-f0-9]{16,40}$"
def _dir(u: M.User, fid: str) -> str:
    from .storage import inside
    home = inside(os.path.join(_media(), ".flight"), re.sub(r"\W", "", u.id)); d = inside(home, fid) if home else None
    if d is None: raise HTTPException(422, "Please start the video again")
    return d

def sweep(now: float | None = None) -> int:
    """Pictures of a flight nobody finished go after an hour."""
    top = os.path.join(_media(), ".flight"); n = 0; now = now or time.time()
    for person in (os.listdir(top) if os.path.isdir(top) else []):
        p = os.path.join(top, person)
        for f in (os.listdir(p) if os.path.isdir(p) else []):
            d = os.path.join(p, f)
            try: old = now - os.path.getmtime(d) > OLD_SEC
            except OSError: continue
            if old: shutil.rmtree(d, ignore_errors=True); n += 1
    return n

Design3 = Literal["temple", "palace", "beach", "diwali", "shop", "product", "feast", "home", "birthday", "fair", "rocket", "village"]
Shape3 = Literal["story", "post", "square", "wide", "home", "store", "adwide", "card", "poster"]
class SceneIn(BaseModel):
    """Given for a 3D story (story3d.py): the same film path, with its own switch, its own rules and the size of its shape."""
    design: Design3; shape: Shape3

def _film(db: Session, u: M.User, scene: SceneIn | None, lock: bool = False) -> tuple[dict, tuple[int, int], str]:
    """The rules that count here, the size of the video and what one is called."""
    if scene is None: return _open(db, u, lock), (W, H), "map videos"
    from . import story3d
    return story3d.film_open(db, u, scene.design, lock), story3d.SHAPES[scene.shape], "3D videos"

class PartIn(BaseModel): scene: SceneIn | None = None; id: str = Field(pattern=ID); at: int = Field(ge=0, le=60 * FPS); frames: list[str] = Field(min_length=1, max_length=PART_MAX)

def _raw(b64: str, most: int) -> bytes:
    if len(b64) > most * 4 // 3 + 8: raise HTTPException(413, "Too large")
    try: return base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError): raise HTTPException(422, "That picture can't be used")

@router.post("/maker/story/flight/part")
def flight_part(b: PartIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from PIL import Image
    r, size, what = _film(db, u, b.scene)
    if r["left"] < 1: raise HTTPException(429, f"You've made today's {what}. Please come back tomorrow.")
    if b.at + len(b.frames) > r["maxSec"] * FPS: raise HTTPException(422, "That video is too long")
    d = _dir(u, b.id); home = os.path.dirname(d)
    if b.at == 0:
        sweep()
        shutil.rmtree(home, ignore_errors=True)      # one unfinished flight for each person
        os.makedirs(d, exist_ok=True)
    elif not os.path.isdir(d): raise HTTPException(409, "Please start the video again")
    for i, f in enumerate(b.frames):
        try:
            im = Image.open(io.BytesIO(_raw(f, FRAME_MAX)))
            if im.format != "JPEG" or not 200 <= im.width <= 1080 or not 200 <= im.height <= 1920: raise ValueError
            im.convert("RGB").resize(size).save(os.path.join(d, f"f{b.at + i:04d}.jpg"), "JPEG", quality=90)      # only pixels go on
        except HTTPException: raise
        except Exception: raise HTTPException(422, "That picture can't be used")
    return {"have": b.at + len(b.frames)}

class WordIn(BaseModel): png: str; start: float = Field(ge=0, le=60); end: float = Field(gt=0, le=60)
class FinishIn(BaseModel):
    scene: SceneIn | None = None; id: str = Field(pattern=ID); count: int = Field(ge=FPS * 5, le=60 * FPS); words: list[WordIn] = Field(default_factory=list, max_length=WORDS_MAX)
    sound: str | None = Field(default=None, max_length=40); voice: str | None = Field(default=None, max_length=300)

def own_voice(db: Session, u: M.User, url: str) -> str:
    """Only a recording this person put here themselves."""
    from .cutroom import _own_audio
    from .render import path_of
    name = url.split("?")[0].split("/")[-1]      # the row is kept without the file's ending, and a signed link has more behind it
    try: _own_audio(db, u, name)
    except HTTPException: raise HTTPException(404, "That recording can't be used here")
    path = path_of(name)
    if not path: raise HTTPException(404, "That recording can't be used here")
    return path

def _font(size: int):
    from PIL import ImageFont
    return ImageFont.load_default(size)

def marks(d: str, size: tuple[int, int] = (W, H)) -> tuple[str, str]:
    """Our two marks: the label for the whole video and the map credit for the last seconds."""
    from PIL import Image, ImageDraw
    W, H = size
    def card(text: str, size: int, y: int, name: str) -> str:
        im = Image.new("RGBA", (W, H)); g = ImageDraw.Draw(im); f = _font(size); w = g.textlength(text, font=f)
        x = (W - w) / 2 if name == "credit" else 28; g.rounded_rectangle((x - 12, y - 7, x + w + 12, y + size + 9), 12, fill=(10, 14, 30, 150)); g.text((x, y), text, font=f, fill="white")
        p = os.path.join(d, name + ".png"); im.save(p); return p
    return card(MADE, 22, 34, "made"), card(f"Map data {CREDIT}. Cars and trains are not live.", 20, H - 70, "credit")

def join(d: str, count: int, words: list[tuple[str, float, float]], music: str | None, voice: str | None, size: tuple[int, int] | None = None) -> bytes:
    from .render import FFMPEG
    if not FFMPEG: raise HTTPException(503, "Video isn't ready on this server yet.")
    sec = count / FPS; made, credit = marks(d, size or (W, H)); over = [(made, 0.0, sec), *words, *([(credit, max(0.0, sec - 4), sec)] if size is None else [])]; out = os.path.join(d, "out.mp4")
    cmd = [FFMPEG, "-y", "-nostdin", "-framerate", str(FPS), "-i", os.path.join(d, "f%04d.jpg")]
    for p, _, _ in over: cmd += ["-i", p]
    chain, last = ["[0:v]framerate=fps=24[v0]"], "v0"      # twice the pictures, mixed, so the flight runs smoothly
    for i, (_, a, z) in enumerate(over, 1): chain.append(f"[{last}][{i}:v]overlay=0:0:enable='between(t,{a:.2f},{z:.2f})'[v{i}]"); last = f"v{i}"
    chain.append(f"[{last}]format=yuv420p[v]"); n = len(over) + 1; tracks = []
    if music: cmd += ["-stream_loop", "-1", "-protocol_whitelist", "file", "-i", music]; chain.append(f"[{n}:a]volume={0.25 if voice else 0.9},atrim=0:{sec:.2f},afade=t=out:st={max(0, sec - 2):.2f}:d=2[am]"); tracks.append("[am]"); n += 1
    if voice: cmd += ["-protocol_whitelist", "file", "-i", voice]; chain.append(f"[{n}:a]atrim=0:{sec:.2f},apad=whole_dur={sec:.2f}[av]"); tracks.append("[av]")
    if tracks: chain.append("".join(tracks) + f"amix=inputs={len(tracks)}:duration=longest:normalize=0[a]")
    cmd += ["-filter_complex", ";".join(chain), "-map", "[v]", *(["-map", "[a]", "-c:a", "aac", "-b:a", "128k"] if tracks else ["-an"]), "-t", f"{sec:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "25",
            "-movflags", "+faststart", "-metadata", f"title=Made with LoopVib. {MADE}" + (f". Map data {CREDIT}" if size is None else ""), out]
    try: subprocess.run(cmd, check=True, timeout=240, capture_output=True)
    except (subprocess.SubprocessError, OSError): raise HTTPException(503, "The video couldn't be made just now. Please try again.")
    with open(out, "rb") as f: return f.read()

@router.post("/maker/story/flight/finish")
def flight_finish(b: FinishIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from PIL import Image
    from .maker_video import library_sound
    r, size, what = _film(db, u, b.scene, True); d = _dir(u, b.id)
    if r["left"] < 1: raise HTTPException(429, f"You've made today's {what}. Please come back tomorrow.")
    if b.count > r["maxSec"] * FPS: raise HTTPException(422, "That video is too long")
    if any(not os.path.isfile(os.path.join(d, f"f{i:04d}.jpg")) for i in range(b.count)): raise HTTPException(409, "Some pictures are missing. Please start the video again")
    music, credit = library_sound(db, u, b.sound) if b.sound else (None, None); voice = own_voice(db, u, b.voice) if b.voice else None
    try:
        words = []
        for i, w in enumerate(b.words):
            if w.end <= w.start: raise HTTPException(422, "The words need a start and an end")
            try:
                im = Image.open(io.BytesIO(_raw(w.png, 1_500_000)))
                if im.format != "PNG" or max(im.size) > 2000 or min(im.size) < 50: raise ValueError
                p = os.path.join(d, f"w{i:02d}.png"); im.convert("RGBA").resize(size).save(p); words.append((p, w.start, w.end))
            except HTTPException: raise
            except Exception: raise HTTPException(422, "Those words can't be used")
        mp4 = join(d, b.count, words, music, voice, size if b.scene else None)
    finally: shutil.rmtree(d, ignore_errors=True)
    db.merge(M.KV(ns="maker_use", key=r["key"], value={"n": r["used"] + 1})); db.commit()
    return {"mp4": base64.b64encode(mp4).decode(), "seconds": round(b.count / FPS, 1), "left": max(0, r["left"] - 1), "soundCredit": credit}

# ---------- admin ----------
class RulesIn(BaseModel):
    cities: list[str] = Field(max_length=200); moving: bool; perDay: int = Field(ge=0, le=100); maxSec: int = Field(ge=10, le=60)

def _view(db: Session) -> dict:
    c = cut(); return {**rules(db), "have": [{"name": n, "box": b} for n, b in c["areas"].items()], "date": c["date"]}

@router.get("/admin/travel/city3d")
def admin_city3d(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _view(db)

@router.put("/admin/travel/city3d")
def set_city3d(b: RulesIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    have = cut()["areas"]
    if bad := [c for c in b.cities if c not in have]: raise HTTPException(422, f"No 3D map has been cut for {bad[0][:60]}")
    db.merge(M.KV(ns="settings", key="city3d", value=b.model_dump())); audit(db, a.handle, "travel.city3d", f"{len(b.cities)} cities, moving {b.moving}, {b.perDay} a day, {b.maxSec} s"); db.commit(); return _view(db)
