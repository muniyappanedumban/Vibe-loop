"""The eye (owner yes 26 Dec 2026): our own camera page, which the app shows in a locked web view (phones) or a frame (web app). Hand signs, the pose coach and "Know it" all look through it.
The page opens the camera of the phone it runs on, looks with free vision files (engine_packs.py) and tells the app in numbers and names what it sees. It can only read files from this server: its rules below
let it send nothing anywhere, load no script that is not ours, and only our own web app may put it in a frame. There is nothing about a person on it, so it needs no sign-in.
  GET /eye?do=hand|pose|name&cam=back&kind=birds · GET /eye/{mark}/{name}   (the page's own script and our list of Indian things; {mark} is the start of the fingerprint)"""
import hashlib, json, os
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session
from . import engine_packs as EP
from .config import CORS_ORIGINS
from .db import get_db

router = APIRouter(tags=["eye"])
_A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "eye")
def _read(name: str) -> bytes:
    with open(os.path.join(_A, name), "rb") as f: return f.read()

PAGE = _read("eye.html").decode()
OWN = {n: (_read(n), kind) for n, kind in (("eye.mjs", "text/javascript"), ("india.bin", "application/octet-stream")) if os.path.exists(os.path.join(_A, n))}
MARK = {n: hashlib.sha256(b).hexdigest()[:12] for n, (b, _) in OWN.items()}
INDIA = json.loads(_read("india.json")) if "india.bin" in OWN else None
RULES = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; connect-src 'self' blob:; img-src data: blob:; media-src blob:; base-uri 'none'; form-action 'none'; frame-ancestors "
         + ("*" if "*" in CORS_ORIGINS else " ".join(CORS_ORIGINS) or "'none'"))
def _own(name: str) -> str: return f"/eye/{MARK[name]}/{name}"


@router.get("/eye", response_class=HTMLResponse)
def page(db: Session = Depends(get_db)):
    files = EP.page_files(db)
    if "vision.wasm" not in files: raise HTTPException(404, "Not available")
    said = {"files": files, **({"india": {"url": _own("india.bin"), **INDIA}} if INDIA and "look.tflite" in files else {})}
    return HTMLResponse(PAGE.replace("__SET__", json.dumps(said, separators=(",", ":")).replace("<", "\\u003c")).replace("__EYE__", _own("eye.mjs")),
                        headers={"content-security-policy": RULES, "permissions-policy": "camera=(self), microphone=(), geolocation=(), payment=()", "x-robots-tag": "noindex"})

@router.get("/eye/{mark}/{name}")
def own_file(mark: str, name: str):
    if MARK.get(name) != mark: raise HTTPException(404, "Not available")
    return Response(OWN[name][0], media_type=OWN[name][1], headers={"cache-control": "public, max-age=31536000, immutable"})
