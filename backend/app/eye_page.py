"""The eye (owner yes 26 Dec 2026): our own camera page, which the app shows in a locked web view (phones) or a frame (web app). Hand signs, the pose coach and "Know it" all look through it.
The page opens the camera of the phone it runs on, looks with free vision files (engine_packs.py) and tells the app in numbers and names what it sees. It keeps and sends no picture: nothing in our script does that. (The free vision file tries to report its use to its maker; the rules stop that.) Its rules below
let it talk only to this server, load no script that is not ours, and only our own web app may put it in a frame. There is nothing about a person on it, so it needs no sign-in.
The same page without a camera is where my own avatar is made (features.myAvatar, OFF): do=face looks at photos the person picked in the app and draws a head; that page may only ask for addresses under /engine-packs/, where there is nothing that takes data in; it opens also without the vision files, for people who choose by hand.
  GET /eye?do=hand|pose|name|face&cam=back&kind=birds · GET /eye/{mark}/{name}   (the page's own script and our list of Indian things; {mark} is the start of the fingerprint)"""
import hashlib, json, os, re
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session
from . import engine_packs as EP
from .config import CORS_ORIGINS, PUBLIC_API_URL
from .db import get_db

router = APIRouter(tags=["eye"])
_A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "eye")
def _read(name: str) -> bytes:
    with open(os.path.join(_A, name), "rb") as f: return f.read()

PAGE, FACE = _read("eye.html").decode(), _read("face.html").decode()
_JOINED = {"eye.mjs": ("common.mjs", "eye.mjs"), "face.mjs": ("common.mjs", "face_fit.mjs", "head_fit.mjs", "face.mjs")}      # one script each, put together here
OWN = {n: (b"\n".join(_read(p) for p in parts), "text/javascript") for n, parts in _JOINED.items()} | ({"india.bin": (_read("india.bin"), "application/octet-stream")} if os.path.exists(os.path.join(_A, "india.bin")) else {})
HEAD = json.loads(_read("head.json"))      # the neutral head: nobody's face (where it is from: face_fit.mjs)
MARK = {n: hashlib.sha256(b).hexdigest()[:12] for n, (b, _) in OWN.items()}
INDIA = json.loads(_read("india.json")) if "india.bin" in OWN else None
RULES = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; connect-src 'self' blob:; img-src data: blob:; media-src blob:; base-uri 'none'; form-action 'none'; frame-ancestors "
         + ("*" if "*" in CORS_ORIGINS else " ".join(CORS_ORIGINS) or "'none'"))
def _own(name: str) -> str: return f"/eye/{MARK[name]}/{name}"
def _files_only(req: Request) -> str:
    """The rules of the face page: a path can only be named together with a host, so the address it was asked at (and our public one) is written out."""
    hosts = {h for h in (req.headers.get("host") or "", re.sub(r"^https?://|/.*$", "", PUBLIC_API_URL)) if re.fullmatch(r"[A-Za-z0-9.-]{1,253}(:\d{1,5})?", h)}
    return RULES.replace("connect-src 'self' blob:", " ".join(["connect-src blob:", *(f"{h}/engine-packs/" for h in sorted(hosts))]))
def _html(page: str, said: dict, script: str, camera: str, rules: str = RULES) -> HTMLResponse:
    return HTMLResponse(page.replace("__SET__", json.dumps(said, separators=(",", ":")).replace("<", "\\u003c")).replace("__EYE__", _own(script)),
                        headers={"content-security-policy": rules, "permissions-policy": f"camera=({camera}), microphone=(), geolocation=(), payment=()", "x-robots-tag": "noindex"})


@router.get("/eye", response_class=HTMLResponse)
def page(request: Request, do: str = "hand", db: Session = Depends(get_db)):
    files = EP.page_files(db)
    if do == "face": return _html(FACE, {"files": {n: files[n] for n in ("vision.mjs", "vision.js", "vision.wasm", "face.task") if n in files}, "keep": sorted(f["url"] for f in files.values()), "head": HEAD}, "face.mjs", "", _files_only(request))      # no camera here: the app hands the picked photos over
    if "vision.wasm" not in files: raise HTTPException(404, "Not available")
    return _html(PAGE, {"files": files, **({"india": {"url": _own("india.bin"), **INDIA}} if INDIA and "look.tflite" in files else {})}, "eye.mjs", "self")

@router.get("/eye/{mark}/{name}")
def own_file(mark: str, name: str):
    if MARK.get(name) != mark: raise HTTPException(404, "Not available")
    return Response(OWN[name][0], media_type=OWN[name][1], headers={"cache-control": "public, max-age=31536000, immutable"})
