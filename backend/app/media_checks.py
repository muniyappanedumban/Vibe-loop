"""One list of checks before posting (page 99, line E137): every check answers [{key, ok, says}], as studio_render.look_over does. It calls the checks that exist and builds none twice.
  POST /me/checks {url, text?}  -> {groups: [{key, checks}], note}
    picture  features.pictureCheck   size, light, sharpness, shape, whose picture it is (magic_edit), what its file says (edited_signs)
    brand    features.brandCheck     the colours, logo and words of the person's own brand kit (studio_more: brandKit)
    sound    features.soundCheck     too quiet, too loud, noise behind it; also POST /sound/check for a recording that isn't uploaded (clear_sound)
    words    features.contentKeywords (content_keywords.checks)      film  what the Studio found in a film it made (studio_render.look_over)
All OFF. Own files only, nothing is kept, nothing is stopped: ok false means "look at this", never "no"."""
import unicodedata
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE as _BASE
from .db import get_db
from .feature_registry import META as _META
from .ratelimit import write_limit

router = APIRouter(tags=["checks"])
KEYS = ("pictureCheck", "brandCheck", "soundCheck")
for _k, _n in (("pictureCheck", []), ("brandCheck", ["brandKit"]), ("soundCheck", [])): _BASE["features"].setdefault(_k, False); _META[_k] = ("glow", "LoopVib15", "normal", _n)
RATE, SECS = 16000, 600
NOTE = "These are hints. You decide what you post."
SHAPES = {"1:1": 1.0, "4:5": 0.8, "3:4": 0.75, "9:16": 0.5625, "4:3": 4 / 3, "3:2": 1.5, "2:3": 2 / 3, "16:9": 16 / 9}


def row(key: str, ok: bool, yes: str, no: str = "") -> dict: return {"key": key, "ok": bool(ok), "says": yes if ok else no}

def _on(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True


# ---- pictures ----
def picture_rows(img, size: tuple[int, int] | None = None) -> list[dict]:
    """What can be measured in the picture itself (OpenCV's BGR). size: the file's own width and height, when img is a smaller copy."""
    import cv2, numpy as np
    h, w = img.shape[:2]; W, H = size or (w, h); g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); k = min(1.0, 768 / max(h, w)); s = cv2.resize(g, (max(8, round(w * k)), max(8, round(h * k))), interpolation=cv2.INTER_AREA); light = float(s.mean())
    parts = [p for a in np.array_split(cv2.Laplacian(s, cv2.CV_32F), 4) for p in np.array_split(a, 4, axis=1)]; sharp = max(float(p.var()) for p in parts); ratio = w / h      # the sharpest part counts: a soft background is no fault
    near = min(SHAPES, key=lambda n: abs(SHAPES[n] - ratio))
    return [row("size", min(W, H) >= 720, f"{W} × {H}", f"{W} × {H} is small. It looks soft on a big screen"),
            row("light", 55 <= light <= 215, "The light is good", "It is very dark" if light < 55 else "It is very bright"),
            row("sharp", sharp >= 60, "It is sharp", "It looks blurred"),
            row("shape", 0.5 <= ratio <= 2, f"{near} fits" if abs(SHAPES[near] - ratio) < 0.03 * ratio else "The shape is fine", "It is very wide. The sides may be cut off" if ratio > 2 else "It is very tall. Top and bottom may be cut off")]

def rights_rows(db: Session, u: M.User, mf: M.MediaFile, path: str, img=None) -> list[dict]:
    from . import edited_signs as ES, magic_edit as ME, near_base as N
    theirs_is = ME._theirs(db, u, path, img); out = [row("rights", not theirs_is, "Not found among the newest public posts", f"This picture is also {theirs_is}'s post. Ask first, or say whose it is")]
    if ES.on(db, u) and N.get(db, ES.NS, mf.id).get("signs"): out.append(row("label", False, "", "Its file says that a tool made or changed it. People see a small note"))      # no sign is no news: older files and moving pictures were never read
    return out


# ---- brand ----
def colour_share(img, colours: list[str]) -> float:
    """How much of the picture is close to one of the colours, 0 to 1."""
    import cv2, numpy as np
    lab = lambda x: cv2.cvtColor(x.astype(np.float32) / 255, cv2.COLOR_BGR2LAB).reshape(-1, 3)      # noqa: E731
    p = lab(cv2.resize(img, (96, 96), interpolation=cv2.INTER_AREA)); c = lab(np.array([[[int(x[i:i + 2], 16) for i in (5, 3, 1)]] for x in colours], np.uint8))
    return float((np.linalg.norm(p[:, None] - c[None], axis=2).min(1) < 18).mean())

def logo_seen(img, logo) -> bool | None:
    """Is the logo on the picture, upright and at least a twelfth of its width? None: a logo of one plain colour can't be looked for."""
    import cv2
    try: return _logo_seen(img, logo)
    except cv2.error: return None

def _logo_seen(img, logo) -> bool | None:
    import cv2, numpy as np
    if logo.dtype != np.uint8: logo = (logo / 257).astype(np.uint8) if logo.dtype == np.uint16 else np.clip(logo, 0, 255).astype(np.uint8)
    if logo.ndim == 3 and logo.shape[2] == 4:
        ys, xs = np.where(logo[..., 3] > 30)
        if not len(xs): return None
        c = logo[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; a = c[..., 3:].astype(np.float32) / 255; looks = [(c[..., :3] * a + v * (1 - a)).astype(np.uint8) for v in (255, 0)]
    else: looks = [logo[..., :3] if logo.ndim == 3 else cv2.cvtColor(logo, cv2.COLOR_GRAY2BGR)]
    k = 480 / max(img.shape[:2]); g = cv2.cvtColor(cv2.resize(img, (max(1, round(img.shape[1] * k)), max(1, round(img.shape[0] * k))), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY); tried = False
    for lk in looks:
        t = cv2.cvtColor(lk, cv2.COLOR_BGR2GRAY)
        if t.std() < 6: continue
        for i in range(24):
            w = round(g.shape[1] * 0.08 * 1.11 ** i); h = round(w * t.shape[0] / t.shape[1])
            if w > g.shape[1] or h > g.shape[0]: break
            if min(w, h) < 12: continue
            tried = True
            if cv2.matchTemplate(g, cv2.resize(t, (w, h), interpolation=cv2.INTER_AREA), cv2.TM_CCOEFF_NORMED).max() >= 0.72: return True
    return False if tried else None

def norm(text: str) -> str:
    """Letters, their vowel signs and numbers, with one space between words."""
    return " ".join("".join(c if c.isalnum() or unicodedata.category(c)[0] == "M" else " " for c in unicodedata.normalize("NFC", text).lower()).split())

def brand_rows(img, kit: dict, logo, text: str | None) -> list[dict]:
    """text: the words that go with the picture and those read on it; None when there are none to look in."""
    out = []
    if c := kit.get("colours"): share = colour_share(img, c); out.append(row("colours", share >= 0.03, f"Your colours fill about {max(1, round(share * 100))}% of it", "Your colours are hardly in it"))
    if logo is not None and (seen := logo_seen(img, logo)) is not None: out.append(row("logo", seen, "Your logo is on it", "Your logo was not found. It may be missing, very small, turned or covered"))
    if (ws := kit.get("words")) and text is not None: t = f" {norm(text)} "; gone = [w for w in ws if f" {norm(w)} " not in t]; out.append(row("words", not gone, "Your words are there", "Not there: " + ", ".join(gone[:4])))
    return out or [row("kit", False, "", "Add your colours, logo or words to the brand kit first")]

def _kit(db: Session, u: M.User) -> dict: r = db.get(M.KV, ("brand_kit", u.id)); return dict(r.value) if r else {}

def _brand(db: Session, u: M.User, img, kit: dict, on_it: str | None, text: str) -> list[dict]:
    """on_it: the words read on the picture; None when they can't be read here."""
    from . import magic_edit as ME, render
    logo = None; url = kit.get("logo") or ""
    if url and (mf := db.get(M.MediaFile, url.split("/")[-1].split(".")[0])) and mf.owner_id == u.id and (p := render.path_of(url)):
        try: logo = ME.load(p, 600, alpha=True)
        except HTTPException: pass      # a logo that can't be opened is not looked for
        finally: render.release(p)
    return brand_rows(img, kit, logo, f"{text}\n{on_it or ''}" if text.strip() or on_it is not None else None)


# ---- sound ----
def sound_rows(x) -> list[dict]:
    """x: the sound as numbers from -1 to 1, RATE a second. Measured against itself: how loud its loud parts are, how loud its quiet ones."""
    import numpy as np
    n = RATE // 10; m = len(x) // n
    if m < 3: return [row("length", False, "", "It is too short to check")]
    db10 = np.sort(20 * np.log10(np.maximum(np.sqrt((x[:m * n].reshape(m, n).astype(np.float64) ** 2).mean(1)), 1e-5))); low, high = float(db10[m // 10]), float(db10[min(m - 1, m * 9 // 10)])
    if high < -55: return [row("sound", False, "", "It has no sound")]
    cut = float((np.abs(x) >= 0.985).mean()) > 0.0005; quiet = high < -32; even = high - low < 8
    return [row("loud", not cut, "Nothing is too loud", "It is too loud in places and crackles"), row("quiet", not quiet, "It is loud enough", "It is very quiet"),
            row("noise", even or high - low >= 18 or low < -50, "The sound is even all through, so noise can't be told from music" if even else "Little noise behind it", "There is noise behind it")]

def sound_of(path: str) -> list[dict]:
    """The first ten minutes, through our own FFmpeg."""
    import numpy as np, subprocess
    from . import render as R
    if not R.FFMPEG: raise HTTPException(503, "This isn't available right now")
    try: p = subprocess.run(R.safe_cmd([R.FFMPEG, "-nostdin", "-v", "error", "-threads", "2", "-protocol_whitelist", "file,pipe", "-t", str(SECS), "-i", path, "-map", "0:a:0?", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "pipe:1"]), capture_output=True, timeout=25)
    except subprocess.TimeoutExpired: raise HTTPException(503, "This took too long. Please try again")
    if p.returncode != 0 and not p.stdout: return [row("sound", False, "", "It has no sound")] if b"does not contain any stream" in p.stderr else [row("sound", False, "", "The sound can't be read")]
    return sound_rows(np.frombuffer(p.stdout[:len(p.stdout) // 4 * 4], np.float32)) if p.stdout else [row("sound", False, "", "It has no sound")]


# ---- the one list ----
def _film(db: Session, u: M.User, url: str) -> list[dict]:
    from .studio_jobs import _where, kv_ms
    return next((r.value["checks"] for r in db.scalars(select(M.KV).where(*_where("owner", u.id)).order_by(kv_ms("at").desc()).limit(500)) if r.value.get("out") == url and r.value.get("checks")), [])

class CheckIn(BaseModel): url: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$"); text: str = Field("", max_length=3000)

@router.post("/me/checks")
def look(b: CheckIn, u: M.User = Depends(write_limit("sound_try")), db: Session = Depends(get_db)):
    from . import content_keywords as CK, magic_edit as ME, read_text, render, social_more as SM
    on = {k: _on(db, u, k) for k in KEYS}
    if not any(on.values()): raise HTTPException(404, "Not available")
    mf = db.get(M.MediaFile, b.url.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id or mf.view_once or mf.kind not in ("image", "video", "audio"): raise HTTPException(404, "Choose a photo, video or sound of yours")
    if mf.scan_status != "clean": raise HTTPException(409, "This file is still being checked")
    kind = mf.kind; groups = []; add = lambda k, c: groups.append({"key": k, "checks": c}) if c else None      # noqa: E731
    if b.text.strip() and CK._on(db, u, "contentKeywords"): add("words", [row(x["id"], False, "", x["say"]) for x in CK.checks(b.text, {}, CK._cfg(db)["blocked"])] or [row("words", True, "Nothing to change in the words")])
    if kind == "video": add("film", _film(db, u, b.url))
    path = render.path_of(b.url)
    if not path: raise HTTPException(404, "File not found")
    try:
        if kind == "image" and (on["pictureCheck"] or on["brandCheck"]):
            kit = _kit(db, u) if on["brandCheck"] else {}; db.commit(); on_it = read_text.words(path) if kit.get("words") else None      # before a place is taken: reading can be slow
            with SM.a_place():
                img = ME.load(path, 1536)
                if on["pictureCheck"]: add("picture", [*picture_rows(img, ME.size_of(path)), *rights_rows(db, u, mf, path, img)])
                if on["brandCheck"]: add("brand", _brand(db, u, img, kit, on_it, b.text))
        if kind != "image" and on["soundCheck"]: db.commit(); add("sound", sound_of(path))
    finally: render.release(path)
    return {"groups": groups, "note": NOTE}
