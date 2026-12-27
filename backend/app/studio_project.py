"""Creator Studio 1.0, part 1: one project with many clips, edited before anything is posted. Everything OFF (features.studioProjects).

It builds on what is there: a project is the Studio draft (routes_drafts.py, kind "studio", body {v: 2, ...}), its tracks are the timeline's
(video_edit.Track), it is made by the Studio queue (studio_jobs.py, type "project", worker studio_render.py).
  POST /studio/projects/{did}/render {version, quality, format, side, test}   makes the saved version; the same one twice is one job
  POST /studio/jobs/{jid}/cancel                                             stops it, waiting or running
  GET  /studio/projects/{did}/history · POST /studio/projects/{did}/restore {version}
The saved document is only numbers, words and the person's own file addresses. It is checked here before it can be made, and nothing in it is
ever a command. The original files are never changed."""
import json, re, secrets
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError, model_validator
from sqlalchemy import String, literal_column, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .config_resolver import BASE
from .kvutil import kv_ms
from .ratelimit import write_limit
from .security import audit, current_user
from .video_edit import Track

router = APIRouter(tags=["studio"])
BASE["features"].setdefault("studioProjects", False)
MINE = "studiomine"
HIST, DOC, KEEP, MAX_HIST, GAP_MS = "studiohist", "studiodoc", 20, 2_000_000, 5 * 60_000
URL = r"^/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}$"
FPS, MAX_CLIPS, MAX_EXTRA, MAX_SOUND, MAX_LAYER, MAX_CAPS = 30, 200, 40, 20, 40, 600
# What staff can turn off one by one, for everyone, one app, one plan or one kind of account (studioTools.project.parts). Cutting and joining is the editor itself.
PARTS = {"templates": "Ready-made films", "words": "Words from speech", "second": "Second language", "clean": "Less noise", "smart": "Make it better: pauses, repeats and a plan", "shorts": "Long to short", "away": "Background away", "steady": "Steady picture", "extra": "Extra clips and pictures", "subs": "Subtitle files",
         "bars": "Name bars, arrows and a progress bar", "person": "A person in the film", "fall": "Falling shapes", "moves": "Moving captions", "follow": "Follow a face or thing", "finish": "Cover, pictures a second, sound and file kind",
         "styles": "My styles", "brand": "My brand", "raji": "RAJI helps", "help": "Help",
         "cutSounds": "Sound on every cut", "endCard": "Closing card", "allShapes": "All shapes at once", "allLangs": "Other languages at once"}      # studio_finish: each also has its own switch
WITH = ("person", "fall")      # these two are only there while features.avatarUse is on for the person (avatar_use.py)
SHAPES = {"9:16": (9, 16), "16:9": (16, 9), "1:1": (1, 1), "4:5": (4, 5)}
JOINS = ("none", "fade", "black", "slide", "wipe")
JOIN_SEC = 0.5
REVERSE_MOST = 30
FOLLOW_MOST = 300
FPS_OF, SOUND_OF = (24, 25, 30), (128, 192, 320)      # the film is worked on at 30 pictures a second; more would only be copies


class Look(BaseModel):
    light: int = Field(default=0, ge=-100, le=100); contrast: int = Field(default=0, ge=-100, le=100); colour: int = Field(default=0, ge=-100, le=100)
    temp: int = Field(default=0, ge=-100, le=100); tint: int = Field(default=0, ge=-100, le=100)


class Follow(BaseModel):
    """One tap on the face or thing: the moment in the file, and where on the screen (the stage was `ar` wide for each 1 of height; all: the whole picture was shown)."""
    at: float = Field(ge=0, le=7200); x: float = Field(ge=0, le=1); y: float = Field(ge=0, le=1); ar: float = Field(default=0.5625, ge=0.1, le=10); all: bool = False


class Clip(BaseModel):
    model_config = {"extra": "ignore"}
    url: str = Field(pattern=URL); start: float = Field(default=0, ge=0, le=7200); end: float = Field(gt=0, le=7200)
    kind: Literal["video", "photo", "still"] = "video"      # a photo, or one moment of a video held still, stays `end - start` seconds
    speed: float = Field(default=1, ge=0.25, le=4); reverse: bool = False
    turn: Literal[0, 90, 180, 270] = 0; flip: bool = False; steady: bool = False      # steady: a shaking hand is evened out
    zoom: float = Field(default=1, ge=1, le=4); zoomTo: float | None = Field(default=None, ge=1, le=4); x: float = Field(default=0.5, ge=0, le=1); y: float = Field(default=0.5, ge=0, le=1)
    sound: float = Field(default=1, ge=0, le=2); fadeIn: float = Field(default=0, ge=0, le=5); fadeOut: float = Field(default=0, ge=0, le=5); clean: bool = False
    look: Look = Field(default_factory=Look); join: Literal[JOINS] = "none"; follow: Follow | None = None      # type: ignore[valid-type]  # how it meets the clip after it
    @model_validator(mode="after")
    def _ok(self):
        if self.end - self.start < 0.1: raise ValueError("a clip is at least a tenth of a second")
        if self.reverse and self.end - self.start > REVERSE_MOST: raise ValueError(f"only a clip of up to {REVERSE_MOST} seconds can play backwards")
        if self.follow and (self.kind != "video" or self.turn in (90, 270)): raise ValueError("only a video that stands as it was filmed can follow a face or thing")
        if self.follow and max(self.end, self.follow.at) - min(self.start, self.follow.at) > FOLLOW_MOST: raise ValueError(f"only a clip of up to {FOLLOW_MOST // 60} minutes can follow a face or thing")
        return self
    @property
    def length(self) -> float:
        """Its time in the film, in whole pictures, so sound and picture can never drift apart."""
        s = self.end - self.start
        return max(1, round((s if self.kind != "video" else s / self.speed) * FPS)) / FPS


class CaptionLook(BaseModel):
    place: Literal["top", "middle", "bottom"] = "bottom"; size: Literal["small", "medium", "big"] = "medium"
    colour: str = Field(default="#FFFFFF", pattern=r"^#[0-9A-Fa-f]{6}$"); mark: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")      # mark: the word being said
    box: bool = False; move: Literal["none", "pop", "rise", "type", "word"] = "none"      # how they come: at once, jumping in, rising, word after word, or one word at a time


class Progress(BaseModel):
    colour: str = Field(default="#FFD500", pattern=r"^#[0-9A-Fa-f]{6}$"); place: Literal["top", "bottom"] = "bottom"


class Cover(BaseModel):
    at: float | None = Field(default=None, ge=0, le=7200); url: str | None = Field(default=None, pattern=URL)      # a moment of the finished film, or a photo of one's own
    @model_validator(mode="after")
    def _one(self):
        if (self.at is None) == (self.url is None): raise ValueError("the cover is one moment or one photo")
        return self


class PersonLayer(BaseModel):
    """A drawn person over the film: `mine`, the person's own avatar, or one of our people. x and y: the middle and the lower edge. act: the mouth follows a voice, or not. rest: the face while silent."""
    who: str = Field(pattern=r"^(mine|[A-Za-z0-9_]{1,24})$"); wear: str = Field(default="", pattern=r"^[A-Za-z]{0,24}$"); x: float = Field(default=0.5, ge=-0.5, le=1.5); y: float = Field(default=1, ge=0, le=1.5); scale: float = Field(default=1, ge=0.3, le=2)
    flip: bool = False; frame: Literal["none", "circle"] = "none"; back: str = Field(default="#22345F", pattern=r"^#[0-9A-Fa-f]{6}$"); act: Literal["talk", "still"] = "talk"; rest: Literal["plain", "laugh"] = "plain"


class FallLayer(BaseModel):
    what: Literal["petals", "stars", "rain", "confetti", "diyas"]; colours: list[Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]] = Field(min_length=1, max_length=3); many: int = Field(default=12, ge=1, le=60)


class Project(BaseModel):
    model_config = {"extra": "ignore"}
    v: Literal[2]; title: str = Field(default="", max_length=120); shape: Literal["9:16", "16:9", "1:1", "4:5"] = "9:16"; fit: Literal["fill", "fit", "soft"] = "fill"
    clips: list[Clip] = Field(min_length=1, max_length=MAX_CLIPS); tracks: list[Track] = Field(default_factory=list, max_length=12)
    captions: CaptionLook = Field(default_factory=CaptionLook); even: bool = True      # even: one steady loudness
    progress: Progress | None = None; cover: Cover | None = None
    @model_validator(mode="after")
    def _ok(self):
        n = {k: len(items(self, k)) for k in ("broll", "overlay", "captions")}; s = len(items(self, "music", "sfx", "voice"))
        for k, most, what in (("broll", MAX_EXTRA, "extra clips"), ("overlay", MAX_LAYER, "texts and stickers"), ("captions", MAX_CAPS, "captions")):
            if n[k] > most: raise ValueError(f"at most {most} {what}")
        if s > MAX_SOUND: raise ValueError(f"at most {MAX_SOUND} sounds")
        for i in items(self, "broll", "music", "sfx", "voice"):
            if not re.fullmatch(URL, str((i.model_extra or {}).get("src") or "")): raise ValueError("every extra clip and sound is a file of yours")
        with_ = {"person": (PersonLayer, 4, "people"), "fall": (FallLayer, 1, "falling shapes")}; seen = dict.fromkeys(with_, 0)
        for i in items(self, "overlay"):
            la = (i.model_extra or {}).get("layer")
            if not isinstance(la, dict) or la.get("kind") not in with_: continue
            kind, most, what = with_[la["kind"]]; seen[la["kind"]] += 1
            try: kind.model_validate(la)
            except ValidationError as e: raise ValueError(f"{what}: {e.errors()[0]['loc'][0]} is not right") from None
            if seen[la["kind"]] > most: raise ValueError(f"at most {most} {what}")
        return self


def items(p: Project, *kinds: str) -> list:
    """What shows or sounds on these tracks: hidden ones stay saved but are not made."""
    return [i for t in p.tracks if t.kind in kinds and not t.hidden for i in t.items if not (i.model_extra or {}).get("hidden")]


def meets(p: Project) -> list[float]:
    """How long each clip overlaps the next one; a very short clip is never all transition."""
    return [0.0 if a.join == "none" else max(1, round(min(JOIN_SEC, a.length / 3, b.length / 3) * FPS)) / FPS for a, b in zip(p.clips, p.clips[1:])]


def seconds(p: Project) -> float:
    return round(sum(c.length for c in p.clips) - sum(meets(p)), 3)


def starts_of(p: Project) -> tuple[list[float], float]:
    at, out = 0.0, []
    for c, o in zip(p.clips, [*meets(p), 0.0]): out.append(round(at, 3)); at += c.length - o
    return out, seconds(p)


def files(p: Project) -> set[str]:
    out = {c.url for c in p.clips} | {i.model_extra["src"] for i in items(p, "broll", "music", "sfx", "voice")} | ({p.cover.url} if p.cover and p.cover.url else set())
    return out | {x for i in items(p, "overlay") if isinstance(la := (i.model_extra or {}).get("layer"), dict) and isinstance(x := la.get("src"), str) and x.startswith("/media/")}


def read(body: dict) -> Project:
    """The saved project, checked. What is wrong is said in plain words, never guessed around."""
    try: return Project.model_validate(body)
    except ValidationError as e:
        x = e.errors()[0]; where = ".".join(str(q) for q in x["loc"][:3]); raise HTTPException(400, f"This project can't be made yet: {str(x['msg']).removeprefix('Value error, ')}" + (f" ({where})" if where else ""))


def sounds(db: Session, u: M.User, body: dict) -> tuple[dict, set[str]]:
    """Music from the sound library is saved by its number; its file is looked up, and its rights asked, only now."""
    from .cutroom import MusicIn, music_url
    lib: set[str] = set()
    def one(i):
        if not isinstance(i, dict) or not i.get("soundId"): return i
        src = music_url(db, u, MusicIn(soundId=str(i["soundId"])[:60])); lib.add(src); return {**i, "src": src}
    return {**body, "tracks": [{**t, "items": [one(i) for i in t.get("items") or []]} if isinstance(t, dict) and t.get("kind") == "music" else t for t in body.get("tracks") or []]}, lib


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not (feature(db, u, "studioJobs") and feature(db, u, "studioProjects") is True): raise HTTPException(404, "Not available")


def parts(db: Session, u: M.User, side: str = "glow") -> dict[str, bool]:
    from .studio_jobs import _tool
    p = _tool(db, u, "project", side).get("parts") or {}; mine = own_off(db, u.id); people = _people(db, u); return {k: p.get(k) is not False and k not in mine and (k not in WITH or people) for k in PARTS}


def _people(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "avatarUse") is True


def own_off(db: Session, uid: str) -> set[str]:
    """What the person hid for themselves. It only ever takes away; what staff switched off stays off."""
    r = db.get(M.KV, (MINE, uid)); return set((r.value.get("off") if r else None) or []) & set(PARTS)


class MineIn(BaseModel): off: list[Literal[tuple(PARTS)]] = Field(max_length=40)      # type: ignore[valid-type]


@router.get("/studio/mine")
def mine_(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .studio_jobs import _tool
    _on(db, u); p = _tool(db, u, "project", "glow").get("parts") or {}; off = own_off(db, u.id); from .realtime import feature
    gone = {k for k, on in (("templates", feature(db, u, "studioTemplates") is True), *((k, _people(db, u)) for k in WITH)) if not on}; return {"items": [{"key": k, "label": v, "on": k not in off} for k, v in PARTS.items() if p.get(k) is not False and k not in gone]}


@router.put("/studio/mine")
def put_mine(b: MineIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); db.merge(M.KV(ns=MINE, key=u.id, value={"off": sorted(set(b.off))})); db.commit(); return mine_(u, db)


def need(db: Session, u: M.User, part: str, side: str = "glow") -> None:
    if not parts(db, u, side)[part]: raise HTTPException(403, f"{PARTS[part]}: switched off just now")


def used_parts(p: Project) -> set[str]:
    out = {"clean"} if any(c.clean for c in p.clips) else set()
    if any(c.steady for c in p.clips): out.add("steady")
    if any((i.model_extra or {}).get("alt") for i in items(p, "captions")): out.add("second")
    if p.progress or any(isinstance(la := (i.model_extra or {}).get("layer"), dict) and la.get("kind") in ("name", "point") for i in items(p, "overlay")): out.add("bars")
    out |= {la["kind"] for i in items(p, "overlay") if isinstance(la := (i.model_extra or {}).get("layer"), dict) and la.get("kind") in WITH}
    if p.captions.move != "none" and items(p, "captions"): out.add("moves")
    if any(c.follow for c in p.clips): out.add("follow")
    if p.cover: out.add("finish")
    if ex := items(p, "broll"): out.add("extra"); out |= {"away"} if any((i.model_extra or {}).get("key") for i in ex) else set()
    return out


def _mine(db: Session, u: M.User, did: str, lock: bool = False):
    from .routes_drafts import Draft
    _on(db, u); d = db.get(Draft, did[:40], with_for_update=lock)
    if not d or d.user_id != u.id or d.kind != "studio": raise HTTPException(404, "Project not found")
    return d


def check_files(db: Session, uid: str, p: Project, lib: set[str] = frozenset()) -> None:
    """Only the person's own clean files, each of the right kind, and never longer than the file is."""
    rows = {m.id: m for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_({x[7:].split(".")[0] for x in files(p)})))}
    def own(url: str, *kinds: str) -> M.MediaFile:
        m = rows.get(url[7:].split(".")[0])
        if not m or m.owner_id != uid or m.view_once: raise HTTPException(404, "Only your own files can be used")
        if m.scan_status != "clean": raise HTTPException(409, "A file is still being checked")
        if m.kind not in kinds: raise HTTPException(400, "One of the files is of the wrong kind")
        return m
    for c in p.clips:
        m = own(c.url, "image" if c.kind == "photo" else "video")
        if c.kind == "video" and m.duration_sec and c.end > m.duration_sec + 0.5: raise HTTPException(400, "A clip ends after its video does")
    if p.cover and p.cover.url: own(p.cover.url, "image")
    for i in items(p, "broll"): own(i.model_extra["src"], "video", "image")
    for i in [x for x in items(p, "music", "sfx", "voice") if x.model_extra["src"] not in lib]: own(i.model_extra["src"], "audio", "video")
    for x in files(p) - set(lib): own(x, "video", "image", "audio")


from .local_ai import CODES
from .studio_finish import LANGS_MOST as SFN_LANGS_MOST, EndCardIn


class RenderIn(BaseModel):
    version: int = Field(ge=1); quality: Literal["480p", "720p", "1080p", "2k", "4k"] = "1080p"; format: Literal["mp4", "mov", "webm"] = "mp4"; fps: Literal[FPS_OF] = 30; sound: Literal[SOUND_OF] = 192      # type: ignore[valid-type]
    side: Literal["glow", "hush"] = "glow"; watermark: Literal["brand", "none"] | None = None
    test: bool = False      # a quick small look before the real one
    shape: Literal["9:16", "16:9", "1:1", "4:5"] | None = None      # this copy in another shape; the project keeps its own
    forAds: bool = False      # also in the person's own library in the Ads Manager (adworks.studioCreatives)
    # Finishing parts (studio_finish, each its own switch): a sound on every cut, a closing card, the other shapes too. Ignored without the switch.
    cutSound: Literal["pop", "whoosh", "ding"] | None = None; endCard: EndCardIn | None = None; shapes: list[Literal["9:16", "16:9", "1:1", "4:5"]] = Field(default_factory=list, max_length=3)
    langs: list[Literal[CODES]] = Field(default_factory=list, max_length=SFN_LANGS_MOST)      # type: ignore[valid-type]  # studioAllLangs: the same film in these languages too


def formats() -> list[str]:
    """The file kinds this server's engine can write. WebM only where it has both its free codecs."""
    from . import studio_ffmpeg as SF
    b = SF.binary(); have = SF.encoders(b) if b else frozenset(); return ["mp4", "mov"] + (["webm"] if {"libvpx-vp9", "libopus"} <= have else [])


@router.get("/studio/limits")
def limits(side: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What this person can make today, so the app never offers what would be refused."""
    from . import studio_jobs as SJ
    from .entitlements import export_allowed, watermark_for
    from .realtime import feature
    _on(db, u); c = SJ._tool(db, u, "project", side); day = M.now_ms() - 86_400_000
    used = sum(1 for r in db.scalars(select(M.KV).where(*SJ._where("owner", u.id), kv_ms("at") > day).limit(1001)) if r.value.get("type") == "project" and r.value.get("status") != "cancelled")
    try: watermark_for(db, u, "none"); free = True
    except PermissionError: free = False
    return {"ready": SJ.ENGINE["name"] != "stub", "qualities": [{"id": q, "why": export_allowed(db, u, q)} for q in SJ.QUALITIES[:SJ.QUALITIES.index(c["maxQuality"]) + 1]], "maxMin": c["maxMin"], "left": max(0, c["perDay"] - used), "withoutWatermark": free, "parts": parts(db, u, side), "formats": formats(), "fps": FPS_OF, "sounds": SOUND_OF, "ads": feature(db, u, "adworks.studioCreatives") is True}


@router.post("/studio/projects/{did}/render")
def render(did: str, b: RenderIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from . import studio_jobs as SJ
    from .entitlements import export_allowed, watermark_for
    from .realtime import feature
    d = _mine(db, u, did, lock=True)      # held until the job is written: two taps at once are one job
    if d.version != b.version: raise HTTPException(409, "This project was changed on another device")
    c = SJ._tool(db, u, "project", b.side); body, lib = sounds(db, u, d.body); p = read({**body, **({"shape": b.shape} if b.shape else {})}); check_files(db, u.id, p, lib)
    if off := [PARTS[k] for k in sorted(used_parts(p)) if not parts(db, u, b.side)[k]]: raise HTTPException(403, f"Switched off just now: {', '.join(off)}. Take it out of the film first")
    from .avatar_use import check, in_use, labels, people_in
    check(db, u, p); label, ai = labels(db, u.id, p)
    if any(la.get("who") == "mine" for la in people_in(p)): in_use(db, u.id)
    if (b.fps != 30 or b.sound != 192 or b.format == "webm") and not parts(db, u, b.side)["finish"]: raise HTTPException(403, f"{PARTS['finish']}: switched off just now")
    if b.format not in formats() and b.format == "webm": raise HTTPException(400, "WebM can't be made here. Choose MP4 or MOV")
    if (sec := seconds(p)) > c["maxMin"] * 60: raise HTTPException(400, f"A video can be up to {c['maxMin']} minutes")
    q = "480p" if b.test else b.quality
    if SJ.QUALITIES.index(q) > SJ.QUALITIES.index(c["maxQuality"]): raise HTTPException(400, f"Quality up to {c['maxQuality']}")
    if not b.test and (why := export_allowed(db, u, q)): raise HTTPException(402, why)
    try: mark = watermark_for(db, u, b.watermark)
    except PermissionError as e: raise HTTPException(402, str(e))
    if mark["mark"] == "custom": raise HTTPException(400, "Your own watermark can't be made yet")
    day = M.now_ms() - 86_400_000
    mine = [r.value for r in db.scalars(select(M.KV).where(*SJ._where("owner", u.id), kv_ms("at") > day).limit(1001))]
    want = {"project": d.id, "version": d.version, "quality": q, "format": b.format, "test": b.test, "wm": mark["mark"], "shape": p.shape, "fps": b.fps, "sound": b.sound}
    for j in mine:
        if j.get("type") == "project" and j.get("status") in ("queued", "running") and all((j.get("params") or {}).get(k) == v for k, v in want.items()): return SJ._out(j)
    from . import studio_finish as SFN
    wish = SFN.wanted(db, u, b); more = [s for s in wish.get("shapes", []) if s != p.shape]; langs = wish.get("langs", [])      # the other shapes and languages, one job each (studioAllShapes, studioAllLangs)
    if sum(1 for j in mine if j.get("type") == "project" and j.get("status") != "cancelled") + len(more) + len(langs) >= c["perDay"]: raise HTTPException(429, f"Up to {c['perDay']} a day for this tool")
    if sum(1 for j in mine if j.get("type") == "project" and j.get("status") in ("queued", "running")) >= c["atOnce"]: raise HTTPException(429, "Another video of yours is still being made")
    jid = "sj_" + secrets.token_hex(8)
    job = {"id": jid, "owner": u.id, "type": "project", "src": None, "side": b.side, "status": "queued", "at": M.now_ms(), "tries": 0, "forAds": b.forAds and not b.test and feature(db, u, "adworks.studioCreatives") is True, "ai": ai, "watermark": mark,
           "params": {**want, "title": d.title or None, "sec": sec, **({"label": label} if label else {}), **{k: v for k, v in wish.items() if k not in ("shapes", "langs")}}}
    from .access_uses import for_film
    if g := for_film(db, u, None if b.test else q, mark.get("why") == "your plan includes no watermark"): job["uses"] = g
    kids = [("sj_" + secrets.token_hex(8), {"shape": s_}) for s_ in more] + [("sj_" + secrets.token_hex(8), {"lang": l}) for l in langs]
    if kids: job["more"] = [k for k, _ in kids]
    db.add(M.KV(ns=SJ.NS, key=jid, value=job)); db.add(M.KV(ns=DOC, key=jid, value={"owner": u.id, "doc": p.model_dump(mode="json"), "lib": sorted(lib)}))      # apart: the list of jobs stays small
    for kid, x in kids:      # the same film in another shape or language: its own job and its own copy of the project, so one can be stopped alone
        db.add(M.KV(ns=SJ.NS, key=kid, value={**job, "id": kid, "more": None, "params": {**job["params"], **x}})); db.add(M.KV(ns=DOC, key=kid, value={"owner": u.id, "doc": read({**body, **({"shape": x["shape"]} if "shape" in x else {})}).model_dump(mode="json"), "lib": sorted(lib)}))
    keep(db, d, always=True); audit(db, u.handle, "studio.job", f"{jid} project"); db.commit()
    return SJ._out(job)


class CoverIn(BaseModel): post: str = Field(min_length=1, max_length=40)


@router.post("/studio/jobs/{jid}/cover")
def put_cover(jid: str, b: CoverIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The cover made with the film goes on the person's own post of that same film."""
    from . import studio_jobs as SJ
    from .media_publish import goes_live
    _on(db, u); r = db.get(M.KV, (SJ.NS, jid[:40])); v = r.value if r else {}
    if v.get("owner") != u.id or not v.get("cover"): raise HTTPException(404, "Not found")
    p = db.get(M.Post, b.post, with_for_update=True)
    if not p or p.author_id != u.id or p.media_url != v.get("out"): raise HTTPException(404, "Post not found")
    goes_live(db, v["cover"], u.id, "The cover"); media = list(p.media or [{"url": p.media_url, "kind": "video"}]); media[0] = {**media[0], "poster": v["cover"]}; p.media = media
    p.edit = {**(p.edit or {}), "poster": v["cover"]}; audit(db, u.handle, "post.cover", f"{p.id} {v['cover']}"); db.commit()
    from .media_scope import views; link = views(db, [v["cover"]], u.id)
    return {"poster": v["cover"], **({"view": link} if link else {})}


@router.post("/studio/jobs/{jid}/cancel")
def cancel(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import studio_jobs as SJ
    r = db.get(M.KV, (SJ.NS, jid[:40]), with_for_update=True)
    if not r or r.value.get("owner") != u.id: raise HTTPException(404, "Not found")
    if r.value.get("type") != "project": raise HTTPException(400, "This one can't be stopped")
    if r.value.get("status") in ("queued", "running"): r.value = {**r.value, "status": "cancelled", "doneAt": M.now_ms(), "progress": None}      # the worker looks every few seconds and stops
    from .access_uses import settle; settle(db, r)
    db.commit(); return SJ._out(r.value)


def keep(db: Session, d, always: bool = False) -> None:
    """Keeps the version that is there now, at most one every few minutes, so "go back" has real steps and not one per letter typed."""
    if d.kind != "studio" or (d.body or {}).get("v") != 2: return
    r = db.get(M.KV, (HIST, d.id), with_for_update=True); rows = list((r.value.get("rows") if r else None) or [])
    if rows and (rows[0]["version"] == d.version or (not always and M.now_ms() - rows[0]["at"] < GAP_MS)): return
    rows = [{"version": d.version, "at": M.now_ms(), "body": d.body}, *rows][:KEEP]
    while len(rows) > 1 and len(json.dumps(rows)) > MAX_HIST: rows.pop()
    if r: r.value = {"owner": d.user_id, "rows": rows}
    else: db.add(M.KV(ns=HIST, key=d.id, value={"owner": d.user_id, "rows": rows}))


def forget(db: Session, did: str) -> None:
    if r := db.get(M.KV, (HIST, did)): db.delete(r)


@router.get("/studio/projects/{did}/history")
def history(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    d = _mine(db, u, did); r = db.get(M.KV, (HIST, d.id)); out = []
    for x in (r.value.get("rows") if r else None) or []:
        try: sec = seconds(Project.model_validate(x["body"]))
        except ValidationError: sec = None
        out.append({"version": x["version"], "at": x["at"], "clips": len(x["body"].get("clips") or []), "seconds": sec})
    return {"version": d.version, "items": out}


class RestoreIn(BaseModel): version: int = Field(ge=1)


@router.post("/studio/projects/{did}/restore")
def restore(did: str, b: RestoreIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The old one comes back as a new version, and the one it replaces is kept: nothing is lost."""
    from .routes_drafts import dj
    d = _mine(db, u, did, lock=True); r = db.get(M.KV, (HIST, d.id))
    old = next((x for x in (r.value.get("rows") if r else None) or [] if x["version"] == b.version), None)
    if not old: raise HTTPException(404, "That version is gone")
    keep(db, d, always=True); d.body = old["body"]; d.version += 1; d.updated_at = M.now_ms(); db.commit()
    return dj(d, db)


def erase(db: Session, uid: str) -> None:
    if r := db.get(M.KV, (MINE, uid)): db.delete(r)
    for r in db.scalars(select(M.KV).where(M.KV.ns.in_((HIST, DOC)), literal_column("(kv.value ->> 'owner')", String) == uid)): db.delete(r)
