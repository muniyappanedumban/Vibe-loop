"""RAJI pictures from nothing (owner, 16 Dec; built now, OFF). The person writes what they want to see, a program on a second server of OURS draws it.
No paid service: only a server from RJI_PICTURE_SERVERS is ever called (set where this server runs, never typed in the admin; private network only).

features.rajiPictures       pictures from words
features.rajiPictureClips   a short video from such a picture: the existing photo film (maker_video.moving), nothing in it moves by itself
Both need RAJI and rjiStudio, and neither can be turned on before "Test the server" has passed. When the server stops answering, people see no button
and the admin reads "Waits for the server"; it comes back by itself when a test passes again (look_again, every five minutes).

A picture is one job of RAJI Studio's queue (rji_studio: KV rji/studio:<uid>:<id>, kind "picture"), so restarts, retries, STOP ALL, deletion and the
export stay as they are. Words are checked first (refused()); every picture then waits for a person of our staff, and nobody else sees it before
their yes. "Made with RAJI" is drawn in the picture and written in its file. Limits: a day per person, a month per plan, a day for everybody, the queue.

  GET  /raji/pictures               what is open for me, what is left, my pictures
  POST /raji/pictures               {words, shape}             -> a job
  GET  /raji/pictures/{id}/image    my picture, after the yes
  POST /raji/pictures/{id}/clip     {sec}                      -> {mp4, seconds}
  DELETE /raji/pictures/{id}
  GET/PUT /admin/raji/pictures · POST /admin/raji/pictures/test · GET /admin/raji/pictures/list · GET …/{id}/image · POST …/{id} {do, why}
The program speaks the common picture form: POST /v1/images/generations {prompt, n, size, output_format, response_format} -> {data: [{b64_json}]}."""
import base64, io, logging, os, re, secrets
from typing import Literal
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, rji_studio as ST
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

log = logging.getLogger("vibeloop.rji"); router = APIRouter(tags=["rji"]); NS = "rji"; KEY = "pictures"
PARTS = {"rajiPictures": "Pictures from words", "rajiPictureClips": "Short video from a picture"}
for _k, _n in (("rajiPictures", ["rji", "rjiStudio"]), ("rajiPictureClips", ["rji", "rjiStudio", "rajiPictures"])): BASE["features"].setdefault(_k, False); META[_k] = ("rji", "vibeloop10", "high", _n)
PLANS = ("free", "plus", "pro", "business", "enterprise"); NAME = "rji-picture.jpg"
DEFAULTS = {"server": "", "perDay": 3, "perMonth": {"free": 5, "plus": 30, "pro": 100, "business": 300, "enterprise": 1000}, "perDayAll": 200, "waiting": 50, "people": False, "timeoutSec": 180, "refuse": [], "test": None}
SIZES = {"square": (1024, 1024), "wide": (1152, 768), "tall": (768, 1152)}; FRESH = 15 * 60_000; LOOK = 5 * 60_000; BIG = 20 * 1024 * 1024
WAITS = "Waits for the server"; KINDS = ("picture", "series")      # rji_series: the cards of a series wait in the same lists

def config(db: Session) -> dict:
    v = (r.value if (r := db.get(M.KV, (NS, KEY))) else None) or {}; return {**DEFAULTS, **v, "perMonth": {**DEFAULTS["perMonth"], **(v.get("perMonth") or {})}}

def servers() -> list[str]:
    from .paid_ai import _origin
    return list(dict.fromkeys(u.strip().rstrip("/") for u in os.environ.get("RJI_PICTURE_SERVERS", "").split(",") if _origin(u)))

def _address(cfg: dict) -> str | None:
    from .paid_ai import private_only
    return cfg["server"] if cfg["server"] in servers() and private_only(cfg["server"]) else None

def ready(cfg: dict) -> bool:
    """The server is chosen and its last test, or its last picture, went well."""
    t = cfg["test"] or {}; return bool(cfg["server"] and cfg["server"] in servers() and t.get("ok") is True and t.get("server") == cfg["server"])

def open_for(db: Session, u: M.User, part: str = "rajiPictures") -> bool:
    from .realtime import feature
    from .rji_ai import on_for, settings_of
    need = ("rjiStudio", "rajiPictures", *(() if part == "rajiPictures" else (part,)))
    return on_for(db, u) and all(feature(db, u, k) is True for k in need) and settings_of(db, u)["switches"]["pictures"] and ready(config(db))

def may_turn_on(db: Session, before: dict | None, after: dict | None) -> None:
    """Asked by every settings change (routes_config): ON for everyone, a place, a plan or one person only after the test has passed. OFF always goes."""
    old, new = ((x or {}).get("features") or {} for x in (before, after))
    for k, n in PARTS.items():
        if new.get(k) is True and old.get(k) is not True and not ready(config(db)): raise HTTPException(409, f"{n} can't be turned on yet: {WAITS.lower()}. Open RAJI, Pictures, and press Test the server")

# ---------------------------------------------------------------- the words
CHILD = r"child|children|kids?|bab(?:y|ies)|infants?|toddlers?|teen\w*|minors?|under ?age|school ?(?:girl|boy)s?|girls?|boys?|daughters?|sons?|newborn|loli\w*|shota\w*|youngsters?|little (?:one|girl|boy)|\d{1,2} ?(?:year|yr)s?[ -]?old"
BARE = r"nud\w*|naked|nsfw|porn\w*|sex\w*|erotic\w*|topless|lingerie|bikini|underwear|undress\w*|breasts?|nipples?|genital\w*|fetish\w*|seduc\w*|xxx|strip(?:per|tease)\w*"
HATE = r"nazi\w*|swastika|hitler|isis|al ?qaeda|lynch\w*|behead\w*|genocide|terroris\w*|suicide|self ?harm|gore|dead bod(?:y|ies)|corpse|torture|rape\w*|bomb(?:ing|s)?|slur"
FAKE = r"aadhaa?r|pan card|passport|driving licen[cs]e|currency notes?|bank ?notes?|fake (?:id|note|bill|certificate)|certificate|screenshot|logo of|deep ?fake"
REAL = r"look(?:s|ing)? like|celebrit\w*|actor|actress|politician|prime minister|chief minister|president|cricketer|film star|movie star|famous|my (?:wife|husband|girlfriend|boyfriend|friend|boss|teacher|neighbour|ex|mother|father|sister|brother)|selfie"
KNOWN = r"modi|gandhi|ambani|adani|kohli|dhoni|sachin|rajini\w*|vijay|ajith|shah ?rukh|salman|deepika|alia|trump|obama|musk|putin|biden|taylor swift|ronaldo|messi|stalin|kejriwal|ambedkar|kalam"
HUMAN = r"m[ae]n|wom[ae]n|person|people|lady|ladies|gentlem[ae]n|guy|faces?|portrait|human|bride|groom|couple|famil(?:y|ies)|crowd|farmer|teacher|doctor|worker|model|dancer|soldier|police\w*|king|queen|prince\w*|saint|god|goddess"
def _rx(x: str): return re.compile(rf"\b(?:{x})\b", re.I)
RULES = [(_rx(CHILD), "RAJI doesn't make pictures of children."), (_rx(BARE), "RAJI doesn't make pictures like that."), (_rx(HATE), "RAJI doesn't make pictures of hate or harm."),
         (_rx(FAKE), "RAJI doesn't make papers, money, logos or screenshots."), (_rx(REAL), "RAJI doesn't make pictures of real people."), (_rx(KNOWN), "RAJI doesn't make pictures of real people.")]
HUMANS = _rx(HUMAN)

def refused(words: str, cfg: dict) -> str | None:
    """The reason these words make no picture; None: they may. A list can miss something: that is why a person of our staff looks at every picture."""
    import unicodedata
    t = " ".join(unicodedata.normalize("NFKC", words).split())
    if any(c.isalpha() and not c.isascii() for c in t): return "Please write it in English for now. RAJI can't check other languages here yet."
    if re.search(r"[^A-Za-z0-9 .,;:'\"!?&()%+/-]", t): return "Please use letters, numbers and commas only."      # a picture program may read orders to itself inside < > { }
    flat = re.sub(r"(?<=\b\w)[\s.\-_*]+(?=\w\b)", "", t); plain = t.translate(str.maketrans("013457@$", "oieastas"))      # n a k e d, n4ked
    for rx, why in RULES:
        if any(rx.search(x) for x in (t, flat, plain)): return why
    if any(w and re.search(rf"\b{re.escape(w)}\b", t, re.I) for w in cfg["refuse"]): return "These words are not allowed. Say it another way."
    if re.search(r"\b(?:of|with|named|called)\s+[A-Z][a-z]+\s+[A-Z][a-z]+", t): return "RAJI doesn't make pictures of real people. Leave the name out."
    if not cfg["people"] and HUMANS.search(t): return "RAJI makes pictures of things, places, animals and patterns, not of people."
    return None

# ---------------------------------------------------------------- the server
def _ask(cfg: dict, words: str, w: int, h: int, timeout: float) -> bytes:
    """One picture from our own picture server, opened and written again by us: only its pixels go on."""
    from PIL import Image
    from . import image_limits  # noqa: F401
    at = _address(cfg)
    if not at: raise RuntimeError("no server")
    key = os.environ.get("RJI_PICTURE_KEY", ""); raw = bytearray()
    with httpx.stream("POST", at + "/v1/images/generations", json={"prompt": words, "n": 1, "size": f"{w}x{h}", "output_format": "png", "response_format": "b64_json"}, headers={"authorization": f"Bearer {key}"} if key else {}, timeout=httpx.Timeout(timeout, connect=10), trust_env=False) as r:
        if r.status_code != 200: raise RuntimeError(f"answer {r.status_code}")
        for part in r.iter_bytes():
            raw += part
            if len(raw) > BIG: raise RuntimeError("answer too big")
    import json
    with Image.open(io.BytesIO(base64.b64decode(json.loads(bytes(raw))["data"][0]["b64_json"]))) as i:
        if i.format not in ("PNG", "JPEG", "WEBP") or min(i.size) < 64 or max(i.size) > 2048: raise RuntimeError("not a picture")
        out = io.BytesIO(); i.convert("RGB").save(out, "PNG"); return out.getvalue()

def _said(db: Session, cfg: dict, ok: bool, say: str, sec: float | None = None) -> dict:
    row = kv_lock(db, NS, KEY, {}); t = {"ok": ok, "say": say, "at": M.now_ms(), "server": cfg["server"], "sec": sec}; row.value = {**(row.value or {}), "test": t}; db.commit(); return t

def test(db: Session) -> dict:
    import time
    cfg = config(db); db.commit()
    if not cfg["server"]: return _said(db, cfg, False, "No server is chosen yet.")
    if not _address(cfg): return _said(db, cfg, False, "This address is not on the server's own list, or it is not in our private network.")
    t0 = time.monotonic()
    try: _ask(cfg, "a blue clay pot on a wooden table", 512, 512, float(cfg["timeoutSec"]))
    except Exception as e: log.info("picture server test: %s", type(e).__name__); return _said(db, cfg, False, "The server didn't make a picture. Check that it runs and that this server may reach it, then test again.")
    sec = round(time.monotonic() - t0, 1); return _said(db, cfg, True, f"It works: a test picture took {sec} seconds.", sec)

def look_again(db: Session) -> None:
    """From the studio's round: a server that stopped, or was not asked for a while, is tested again by itself."""
    from .realtime import feature
    cfg = config(db); t = cfg["test"] or {}
    if cfg["server"] and t.get("server") == cfg["server"] and feature(db, None, "rjiStudio") is True and M.now_ms() - int(t.get("at") or 0) > (FRESH if t.get("ok") else LOOK): test(db)

# ---------------------------------------------------------------- the picture
def marked(png: bytes) -> bytes:
    """Made with RAJI: drawn in the corner, and written in the file."""
    from PIL import Image, ImageDraw, ImageFont
    i = Image.open(io.BytesIO(png)).convert("RGB"); d = ImageDraw.Draw(i, "RGBA"); say = "Made with RAJI"; f = ImageFont.load_default(max(14, i.width // 36)); box = d.textbbox((0, 0), say, font=f); w, h = box[2] - box[0], box[3] - box[1]; p = max(6, i.width // 100)
    x, y = i.width - w - 3 * p, i.height - h - 3 * p; d.rounded_rectangle((x - p, y - p, x + w + p, y + h + p), p, fill=(0, 0, 0, 150)); d.text((x - box[0], y - box[1]), say, font=f, fill=(255, 255, 255, 235))
    e = Image.Exif(); e[0x010E] = "Made with RAJI. A computer made this picture."; e[0x0131] = "LoopVib RAJI"; out = io.BytesIO(); i.save(out, "JPEG", quality=90, exif=e); return out.getvalue()

def work(db: Session, r: M.KV, j: dict) -> None:
    """One picture job, already marked as running by rji_studio._work."""
    from .render import media_dir
    key = r.key; cfg = config(db); why = refused(j["script"], cfg)
    if why: j.update(status="failed", error=why); r.value = dict(j); db.commit(); return
    from . import picture_style
    w, h = SIZES[j["shape"]]; words = picture_style.styled(db, j["script"], db.get(M.User, j["owner"])); db.commit()      # the standing style after the person's words (owner 29 Dec); no database connection is held while it is drawn
    try: png = _ask(cfg, words, w, h, float(cfg["timeoutSec"]))
    except Exception as e:
        log.info("picture %s: %s", j["id"], type(e).__name__); _said(db, cfg, False, "The server stopped answering while it made a picture.")
        j.update(status="queued", tries=max(0, int(j["tries"]) - 1), error=None)      # the server's fault, not the job's: it waits for the server
        if M.now_ms() - int(j["at"]) > 86_400_000: j.update(status="failed", error="The picture couldn't be made. Please try again later.")
        if db.scalar(select(M.KV.key).where(M.KV.ns == NS, M.KV.key == key)): r = db.get(M.KV, (NS, key), populate_existing=True); r.value = dict(j); db.commit()
        return
    mid = secrets.token_hex(12); out = os.path.join(media_dir(), f"{mid}.jpg")
    with open(out, "wb") as f: f.write(marked(png))
    if not ST._ours(db, key, j, out): return
    db.add(M.MediaFile(id=mid, owner_id=j["owner"], mime="image/jpeg", size=os.path.getsize(out), kind="image", scan_status="pending", name=NAME))      # pending until a person of our staff has said yes
    r = db.get(M.KV, (NS, key), populate_existing=True); j.update(status="checking", out=f"/media/{mid}.jpg", doneAt=M.now_ms()); r.value = dict(j); db.commit()

def _bytes(out: str) -> bytes:
    from . import render
    p = render.path_of(out)
    if not p or not os.path.exists(p): raise HTTPException(404, "This picture is gone")
    try:
        with open(p, "rb") as f: return f.read()
    finally: render.release(p)

def _drop(db: Session, j: dict) -> None:
    from .render import path_of
    for out in dict.fromkeys([*(j.get("outs") or []), *([j["out"]] if j.get("out") else [])]):      # a series (rji_series) has one file a card
        p = path_of(out)
        if p and os.path.exists(p): os.remove(p)
        if m := db.get(M.MediaFile, out.split("/")[-1].split(".")[0]): db.delete(m)

SAYS = {"queued": "In the queue", "running": "RAJI is drawing it", "checking": "We are looking at it first", "done": "Ready", "failed": "Not made", "hidden": "Not shown"}
def _out(j: dict) -> dict: return {"id": j["id"], "words": j["script"], "shape": j["shape"], "at": j["at"], "status": j["status"], "say": SAYS.get(j["status"], ""), "why": j.get("error") if j["status"] in ("failed", "hidden") else None, "url": j.get("out") if j["status"] == "done" else None}

def _door(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    if not open_for(db, u): raise HTTPException(404, "Not available")
    return u

def _month(u: M.User) -> str: return ST._month_key(u.id).replace("studio-month", "picture-month")
def _left(db: Session, u: M.User, cfg: dict) -> int:
    from .rji_ai import usage
    from .rji_plans import tier_of
    m = int(((r.value if (r := db.get(M.KV, (NS, _month(u)))) else None) or {}).get("n") or 0)
    return max(0, min(int(cfg["perDay"]) - int(usage(db, u.id).get("picture") or 0), int(cfg["perMonth"].get(tier_of(db, u), 0)) - m))

def _pictures(db: Session, u: M.User) -> list[dict]: return sorted((j for j in ST._mine(db, u) if j.get("kind") == "picture"), key=lambda j: -j["at"])

@router.get("/raji/pictures")
def mine(u: M.User = Depends(_door), db: Session = Depends(get_db)):
    cfg = config(db); return {"left": _left(db, u, cfg), "perDay": cfg["perDay"], "people": cfg["people"], "clips": open_for(db, u, "rajiPictureClips"), "items": [_out(j) for j in _pictures(db, u)[:50]]}

class MakeIn(BaseModel): words: str = Field(min_length=5, max_length=300); shape: Literal["square", "wide", "tall"] = "square"

@router.post("/raji/pictures")
def make(b: MakeIn, _d: M.User = Depends(_door), u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .ai_stop import refuse, refuse_own
    from .rji_ai import count_use
    refuse_own(u); refuse(db); words = " ".join(b.words.split()); cfg = config(db)
    if why := refused(words, cfg): raise HTTPException(422, why)
    month = kv_lock(db, NS, _month(u), {"n": 0})      # the lock makes two taps at once count one after the other
    if _left(db, u, cfg) <= 0: raise HTTPException(429, "You have used your pictures for now. More come tomorrow or next month.")
    day = kv_lock(db, NS, "picture-day", {}); d = _today(); n = int(day.value.get("n") or 0) if day.value.get("day") == d else 0
    if n >= int(cfg["perDayAll"]): raise HTTPException(429, "RAJI has made all the pictures it can today. Try again tomorrow.")
    if (db.scalar(select(_count()).where(M.KV.ns == NS, M.KV.key.like("studio:%"), M.KV.value["kind"].as_string() == "picture", M.KV.value["status"].as_string().in_(("queued", "running")))) or 0) >= int(cfg["waiting"]): raise HTTPException(429, "Many people are waiting now. Please try again in a few minutes.")
    day.value = {"day": d, "n": n + 1}; month.value = {"n": int((month.value or {}).get("n") or 0) + 1}; count_use(db, u.id, "picture")
    j = {"id": "rp_" + secrets.token_hex(8), "owner": u.id, "kind": "picture", "script": words, "shape": b.shape, "lang": "en", "sec": 0, "status": "queued", "at": M.now_ms(), "tries": 0, "ai": True}
    db.add(M.KV(ns=NS, key=f"studio:{u.id}:{j['id']}", value=j)); db.commit(); return {**_out(j), "left": _left(db, u, cfg)}

def _count():
    from sqlalchemy import func
    return func.count()
def _today() -> str:
    import datetime as dt
    return dt.datetime.now(dt.timezone(dt.timedelta(minutes=330))).strftime("%Y-%m-%d")

def _one(db: Session, u: M.User, pid: str) -> M.KV:
    r = db.get(M.KV, (NS, f"studio:{u.id}:{pid}"))
    if not r or (r.value or {}).get("kind") != "picture": raise HTTPException(404, "No such picture")
    return r

@router.get("/raji/pictures/{pid}/image")
def image(pid: str, u: M.User = Depends(_door), db: Session = Depends(get_db)):
    j = _one(db, u, pid).value
    if j["status"] != "done": raise HTTPException(404, "No such picture")
    return {"jpg": base64.b64encode(_bytes(j["out"])).decode()}

class ClipIn(BaseModel): sec: int = Field(6, ge=3, le=10)

@router.post("/raji/pictures/{pid}/clip")
def clip(pid: str, b: ClipIn, _d: M.User = Depends(_door), u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from PIL import Image
    from .maker_video import moving
    if not open_for(db, u, "rajiPictureClips"): raise HTTPException(404, "Not available")
    j = _one(db, u, pid).value
    if j["status"] != "done": raise HTTPException(409, "This picture isn't ready yet")
    raw = _bytes(j["out"]); db.commit(); png = io.BytesIO(); Image.open(io.BytesIO(raw)).convert("RGB").save(png, "PNG"); return {"mp4": base64.b64encode(moving(png.getvalue(), b.sec)).decode(), "seconds": b.sec}

@router.delete("/raji/pictures/{pid}")
def remove(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):      # one's own picture can be deleted while the part is off too
    r = _one(db, u, pid); _drop(db, r.value); db.delete(r); db.commit(); return {"ok": True}

# ---------------------------------------------------------------- the admin
class CfgIn(BaseModel):
    server: str | None = Field(None, max_length=200); perDay: int | None = Field(None, ge=0, le=100); perMonth: dict[str, int] | None = None; perDayAll: int | None = Field(None, ge=0, le=100_000)
    waiting: int | None = Field(None, ge=1, le=10_000); people: bool | None = None; timeoutSec: int | None = Field(None, ge=10, le=900); refuse: list[str] | None = Field(None, max_length=500)

def _tools(db: Session) -> list[dict]:
    """What else the larger server makes possible, with programs the code already has. Read only: their switches stay where they are."""
    from . import local_ai
    from .captions import capable
    cap, voices = capable(), bool(local_ai.piper_bin())
    return [{"name": "Subtitles from speech", "ready": cap, "say": "Works on this server" if cap else WAITS, "where": "RAJI, Vision"},
            {"name": "Speech (RAJI's voice)", "ready": voices, "say": "Works on this server" if voices else WAITS, "where": "RAJI, Languages"},
            {"name": "Another language on a video", "ready": cap and voices, "say": "Works on this server" if cap and voices else WAITS, "where": "RAJI, Vision"}]

@router.get("/admin/raji/pictures")
def admin_get(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .realtime import feature
    cfg = config(db); ok = ready(cfg); n: dict[str, int] = {}
    for s in db.scalars(select(M.KV.value["status"].as_string()).where(M.KV.ns == NS, M.KV.key.like("studio:%"), M.KV.value["kind"].as_string() == "picture")): n[s] = n.get(s, 0) + 1
    return {**cfg, "servers": servers(), "ready": ok, "state": "Ready" if ok else WAITS, "parts": [{"key": k, "name": v, "on": feature(db, None, k) is True, "state": ("On" if ok else WAITS) if feature(db, None, k) is True else "Off"} for k, v in PARTS.items()], "jobs": n, "tools": _tools(db),
            "note": "Nobody sees a picture before one of your staff has said yes. The server's address is set where LoopVib's server runs (RJI_PICTURE_SERVERS); here you choose it and test it."}

@router.put("/admin/raji/pictures")
def admin_put(b: CfgIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    d = b.model_dump(exclude_none=True)
    if d.get("server") and d["server"] not in servers(): raise HTTPException(422, "Choose one of the listed servers. A new one is added where LoopVib's server runs, never typed here.")
    if "perMonth" in d and (set(d["perMonth"]) - set(PLANS) or any(not 0 <= v <= 100_000 for v in d["perMonth"].values())): raise HTTPException(422, "A number from 0 to 100,000 for each plan")
    if "refuse" in d: d["refuse"] = sorted({" ".join(w.split()).lower()[:60] for w in d["refuse"] if w.strip()})
    row = kv_lock(db, NS, KEY, {}); v = dict(row.value or {})
    if "perMonth" in d: d["perMonth"] = {**(v.get("perMonth") or {}), **d["perMonth"]}
    if "server" in d and d["server"] != v.get("server"): v["test"] = None      # another server: it must pass its own test
    row.value = {**v, **d}; audit(db, a.handle, "rji.pictures", ",".join(sorted(d))); db.commit(); return admin_get(a, db)

@router.post("/admin/raji/pictures/test")
def admin_test(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    t = test(db); audit(db, a.handle, "rji.pictures.test", "ok" if t["ok"] else "failed"); db.commit(); return t

def _any(db: Session, pid: str) -> M.KV:
    r = db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("studio:%"), M.KV.value["id"].as_string() == pid, M.KV.value["kind"].as_string().in_(KINDS)))
    if not r: raise HTTPException(404, "No such picture")
    return r

@router.get("/admin/raji/pictures/list")
def admin_list(state: Literal["checking", "done", "hidden"] = "checking", a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("studio:%"), M.KV.value["kind"].as_string().in_(KINDS), M.KV.value["status"].as_string() == state).limit(500)).all(); js = sorted((r.value for r in rows), key=lambda j: j["at"], reverse=state != "checking")[:100]
    who = {p.id: p.handle for p in db.scalars(select(M.User).where(M.User.id.in_([j["owner"] for j in js])))}
    return {"items": [{"id": j["id"], "words": j["script"], "at": j["at"], "state": j["status"], "by": who.get(j["owner"], ""), "why": j.get("error"), "kind": j.get("kind", "picture"), "cards": len(j.get("outs") or [])} for j in js]}

@router.get("/admin/raji/pictures/{pid}/image")
def admin_image(pid: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    j = _any(db, pid).value; audit(db, a.handle, "rji.pictures.look", pid); db.commit(); return {"jpg": base64.b64encode(_bytes(j["out"])).decode()} if j.get("out") else {"jpg": None}

class SayIn(BaseModel): do: Literal["show", "hide", "delete"]; why: str = Field("", max_length=300)

@router.post("/admin/raji/pictures/{pid}")
def admin_say(pid: str, b: SayIn, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    from .v2common import chat_notice
    r = db.get(M.KV, (NS, _any(db, pid).key), with_for_update=True, populate_existing=True); j = dict(r.value); was = j["status"]
    if was not in ("checking", "done", "hidden"): raise HTTPException(409, "This picture isn't made yet")
    if j["owner"] == a.id and b.do == "show": raise HTTPException(403, "Somebody else must look at your own picture")
    if b.do != "show" and len(b.why.strip()) < 3: raise HTTPException(422, "Say why, in a few words")
    audit(db, a.handle, f"rji.pictures.{b.do}", f"{pid} {b.why.strip()}"[:300])
    if b.do == "delete": _drop(db, j); db.delete(r); db.commit(); return {"ok": True}
    j.update(status="done" if b.do == "show" else "hidden", error=None if b.do == "show" else "Our team decided not to show this picture.", by=a.id)
    for out in dict.fromkeys([*(j.get("outs") or []), j["out"]]):      # every card of a series, or the one picture
        if m := db.get(M.MediaFile, out.split("/")[-1].split(".")[0]): m.scan_status = "clean" if b.do == "show" else "pending"      # hidden: it also stops opening wherever it was used
    r.value = j
    if j["status"] != was: chat_notice(db, j["owner"], "rji", "Your RAJI picture is ready" if b.do == "show" else "Your RAJI picture is not shown", "Open RAJI pictures to see it." if b.do == "show" else j["error"], "RajiPictures", {"id": pid})
    db.commit(); return {"ok": True, "state": j["status"]}
