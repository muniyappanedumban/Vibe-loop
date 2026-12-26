"""Files an engine needs that are too big for our code (owner yes 26 Dec 2026): the free vision files (Apache 2.0, by Google) with which a phone knows hand signs, how a body stands, the shape of a face and what a bird, plant, insect or thing is.
Staff press "Fetch" once. Every host of ours then takes them from the pinned addresses below, checks size and SHA-256, and serves them itself: a phone talks only to us, and no picture ever leaves it.
  GET /engine-packs                      which packs are here (the app offers a part only when its files are)
  GET /engine-packs/{pack}/{mark}/{name} one file; {mark} is the start of its fingerprint, so a phone may keep it for good
  Staff: GET /admin/engine-packs · POST /admin/engine-packs/{pack} {on, reason}
KV enginepack {pack} {on, by, at, note, noteAt}. What a host has is what lies whole in its own folder (MEDIA_DIR/.packs)."""
import fcntl, gzip, hashlib, logging, os, threading, time
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import SessionLocal, get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

NS = "enginepack"
log = logging.getLogger("vibeloop.packs")
router = APIRouter(tags=["engine-packs"])
_G, _T = "https://storage.googleapis.com/mediapipe-models/", "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.5.0/"
_I = "https://raw.githubusercontent.com/google-coral/test_data/104342d2d3480b3e66203073dac24f4e2dbb4c41/"
# pack: (name, what needs it, {file: (address, bytes, SHA-256)})
PACKS: dict[str, tuple[str, tuple[str, ...], dict[str, tuple[str, int, str]]]] = {
    "eye": ("The eye itself", ("handSigns", "poseCoach", "knowIt", "myAvatar", "danceTrail"), {
        "vision.mjs": (_T + "vision_bundle.mjs", 168229, "841243fae6e875aabc14ee1578edb8ca3eb718aaa2914685dedb9ad198a5e43e"),
        "vision.js": (_T + "wasm/vision_wasm_internal.js", 345233, "67b4ad679449712b3711f2979a580f893980e05e6ccec74c89149094387ed8b4"),
        "vision.wasm": (_T + "wasm/vision_wasm_internal.wasm", 13793926, "19a52123f13011bc106556d5c40f5deda922e01220ebb9acca9b2c7292bd0122")}),
    "hands": ("Hand signs", ("handSigns",), {"hands.task": (_G + "gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task", 8373440, "97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482")}),
    "poses": ("How a body stands", ("poseCoach", "danceTrail"), {"poses.task": (_G + "pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task", 5777746, "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a")}),
    # finds the shape of a face (478 points) in a photo the person picked: no names, no comparing of people. Apache-2.0, said in the three model cards of Google (face detector short range, face mesh V2, blendshape V2), read 26 Dec 2026
    "face": ("The shape of a face, for my own avatar", ("myAvatar",), {"face.task": (_G + "face_landmarker/face_landmarker/float16/1/face_landmarker.task", 3758596, "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff")}),
    "things": ("Everyday things", ("knowIt",), {"things.tflite": (_G + "image_classifier/efficientnet_lite0/int8/1/efficientnet_lite0.tflite", 5434517, "bc2ffe19c1118de0c0c2a9088992da5589722656e0fba81421385300a4a34b16")}),
    "birds": ("Birds", ("knowIt",), {"birds.tflite": (_I + "mobilenet_v2_1.0_224_inat_bird_quant.tflite", 3579500, "350fcd8cf1df1560060d464595dfed8b174b05792788052896004848d9ad04f9")}),
    "plants": ("Plants and flowers", ("knowIt",), {"plants.tflite": (_I + "mobilenet_v2_1.0_224_inat_plant_quant.tflite", 5080439, "50edbcc050e602c0edad72c15bf6c0bcad4f0c4c287cc52408d090349839eed0")}),
    "insects": ("Insects and butterflies", ("knowIt",), {"insects.tflite": (_I + "mobilenet_v2_1.0_224_inat_insect_quant.tflite", 3655867, "0ebaeb474dccf56b8b818b014f0d6a8e22b35a45b491a659f0b5405c9c838282")}),
}
MIME = {"mjs": "text/javascript", "js": "text/javascript", "wasm": "application/wasm"}
_whole: set[str] = set()                    # files this process has seen whole; nothing in the folder changes afterwards
_busy = threading.Lock()
_transport = None                            # tests put a pretend outside here (httpx.MockTransport); never set in the app


def _dir() -> str:
    from .routes_media import MEDIA_DIR
    d = os.path.join(MEDIA_DIR, ".packs"); os.makedirs(d, exist_ok=True); return d
def _path(pack: str, name: str) -> str: return os.path.join(_dir(), f"{PACKS[pack][2][name][2][:16]}.{name}")
def address(pack: str, name: str) -> str: return f"/engine-packs/{pack}/{PACKS[pack][2][name][2][:12]}/{name}"

def has(pack: str, name: str) -> bool:
    p = _path(pack, name)
    if p not in _whole:
        try: whole = os.path.getsize(p) == PACKS[pack][2][name][1]      # written under another name and moved here only after its fingerprint was right
        except OSError: whole = False
        if not whole: return False
        _whole.add(p)
    return True
def here(pack: str) -> bool: return all(has(pack, n) for n in PACKS[pack][2])
def bytes_of(pack: str) -> int: return sum(f[1] for f in PACKS[pack][2].values())
def wanted(db: Session, pack: str) -> bool: return bool(N.get(db, NS, pack).get("on"))


def _take(pack: str, name: str) -> None:
    """One file from its pinned address; anything that is not exactly the file we checked is thrown away."""
    url, size, mark = PACKS[pack][2][name]; p = _path(pack, name); part, seen, h = f"{p}.part", 0, hashlib.sha256()
    try:
        with httpx.Client(timeout=30, follow_redirects=False, transport=_transport, headers={"user-agent": "engine-files/1"}) as c, c.stream("GET", url) as r, open(part, "wb") as f:
            if r.status_code != 200: raise ValueError(f"the address answered {r.status_code}")
            for piece in r.iter_bytes():
                seen += len(piece)
                if seen > size: raise ValueError("the file is bigger than the one we checked")
                h.update(piece); f.write(piece)
        if seen != size or h.hexdigest() != mark: raise ValueError("this is not the file we checked")
        if name.rsplit(".", 1)[-1] in MIME:
            with open(part, "rb") as a, open(f"{p}.gz.part", "wb") as raw, gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=raw, mtime=0) as b:
                while piece := a.read(1 << 20): b.write(piece)
            os.replace(f"{p}.gz.part", f"{p}.gz")
        os.replace(part, p)
    finally:
        for x in (part, f"{p}.gz.part"):
            try: os.remove(x)
            except OSError: pass

def fetch(pack: str) -> str | None:
    """Everything of one pack that is not on this host yet. Answers why it did not work, or nothing. One process of a host at a time."""
    with open(os.path.join(_dir(), "lock"), "a+") as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: return "busy"
        for n in PACKS[pack][2]:
            if has(pack, n): continue
            try: _take(pack, n)
            except (httpx.HTTPError, ValueError, OSError) as e: log.warning("pack %s: %s: %s", pack, n, type(e).__name__); return f"{n}: {e if isinstance(e, ValueError) else 'could not be reached or kept'}"[:200]
    return None

def _run(packs: list[str]) -> None:
    try:
        for p in packs:
            why = fetch(p)
            if why == "busy": continue
            with SessionLocal() as db:
                r = kv_lock(db, NS, p, {}); v = {k: x for k, x in r.value.items() if k not in ("note", "noteAt")}
                r.value = {**v, "note": why, "noteAt": int(time.time() * 1000)} if why else v; db.commit()
    except Exception as e: log.warning("packs: %s", type(e).__name__)
    finally: _busy.release()

def begin(packs: list[str]) -> None:
    """Fetches in its own thread, one at a time in this process; a request never waits for it."""
    packs = [p for p in packs if not here(p)]
    if packs and _busy.acquire(blocking=False): threading.Thread(target=_run, args=(packs,), daemon=True, name="engine-packs").start()

def sweep(db: Session) -> None:
    """From the clock: a new or emptied host gets the packs that staff asked for."""
    begin([p for p in PACKS if wanted(db, p)])

def page_files(db: Session) -> dict:
    """For the camera page: {file: {url, size, sha}} of every pack that is wanted and whole on this host."""
    return {n: {"url": address(p, n), "size": f[1], "sha": f[2]} for p, (_, _, files) in PACKS.items() if here(p) and wanted(db, p) for n, f in files.items()}


@router.get("/engine-packs")
def look(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {p: {"here": wanted(db, p) and here(p), "bytes": bytes_of(p)} for p in PACKS}

@router.get("/engine-packs/{pack}/{mark}/{name}")
def one(pack: str, mark: str, name: str, request: Request, db: Session = Depends(get_db)):
    """Open to everybody, like the app's own files: nothing in them is about a person. Only while staff want the pack."""
    f = PACKS.get(pack, ("", (), {}))[2].get(name)
    if not f or mark != f[2][:12] or not wanted(db, pack): raise HTTPException(404, "Not available")
    if not has(pack, name): begin([pack]); raise HTTPException(503, "Getting ready. Please try again in a minute.", headers={"Retry-After": "30"})
    p, kind = _path(pack, name), name.rsplit(".", 1)[-1]; h = {"cache-control": "public, max-age=31536000, immutable", "cross-origin-resource-policy": "same-origin", "vary": "accept-encoding"}
    if kind in MIME and "gzip" in (request.headers.get("accept-encoding") or "") and "range" not in request.headers and os.path.exists(f"{p}.gz"): p = f"{p}.gz"; h["content-encoding"] = "gzip"
    return FileResponse(p, media_type=MIME.get(kind, "application/octet-stream"), headers=h)


def _rows(db: Session) -> list[dict]:
    from .public_discover import on
    return [{"key": p, "name": n, "for": list(uses), "on": wanted(db, p), "here": here(p), "bytes": bytes_of(p), "files": [{"name": k, "from": f[0].split("/")[2], "bytes": f[1], "mark": f[2][:12]} for k, f in files.items()],
             "switched": [k for k in uses if on(db, k)], **{k: v for k, v in N.get(db, NS, p).items() if k in ("note", "noteAt", "at")}} for p, (n, uses, files) in PACKS.items()]

@router.get("/admin/engine-packs")
def staff_look(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"packs": _rows(db), "busy": _busy.locked()}

class PackIn(BaseModel): on: bool; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/engine-packs/{pack}")
def staff_set(pack: str, b: PackIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    if pack not in PACKS: raise HTTPException(404, "No such files")
    r = kv_lock(db, NS, pack, {}); r.value = {"on": b.on, "by": a.id, "at": int(time.time() * 1000)}
    if b.on and pack != "eye" and not wanted(db, "eye"): e = kv_lock(db, NS, "eye", {}); e.value = {"on": True, "by": a.id, "at": int(time.time() * 1000)}      # nothing works without it
    audit(db, a.handle, "engines.pack", f"{pack} {'on' if b.on else 'off'}: {b.reason}"); db.commit()
    if b.on: begin(["eye", pack] if pack != "eye" else ["eye"])
    return {"packs": _rows(db), "busy": _busy.locked()}
