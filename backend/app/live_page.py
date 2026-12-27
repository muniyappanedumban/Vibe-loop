"""The live engines' own page (owner, 26 Dec 2026: "LoopVib 2027 engines"). The app shows it in a locked web view (phones) or a frame (web app), the way the camera page of the eye works.
Everything is drawn on the person's phone. Their photo is handed to the page by the app and stays there: the rules below let the page load only its own files and send nothing anywhere.
There is nothing about a person on it, so it needs no sign-in: like a font file it is open, and whether somebody gets it is decided by the switch, which the app asks before it opens the page.
One page may ask for the microphone, the voice flyer: it reads only how loud it is, on the phone (g_crowd.js, EAR), and the rules below still leave it nowhere to send anything.
  GET /live-engine?k=rackFocus · GET /live-engine/{mark}/{name}   (its own scripts, fonts and pictures; {mark} is the start of the fingerprint, so they may be kept for a year)"""
import hashlib, html, json, os, re
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session
from .config import CORS_ORIGINS
from .db import get_db
from .engines27 import BY_KEY, FILE, PARTS

router = APIRouter(tags=["live-engines"])
_A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "live")
KIND = {"js": "text/javascript", "css": "text/css", "webp": "image/webp"}
def _read(name: str) -> bytes:
    with open(os.path.join(_A, *name.split("/")), "rb") as f: return f.read()

SCRIPTS = ("core.js", "shaders.js", "mine.js", "photo.js", "album.js", "real.js", "host.js")
FILES = {n: _read(n) for n in (*SCRIPTS, *(f"g_{p}.js" for p in PARTS), "fonts.css")} | {f"a/{n}": _read(f"a/{n}") for n in sorted(os.listdir(os.path.join(_A, "a"))) if n.endswith(".webp")}
PICS = {n[:-5]: _read(f"fest/{n}") for n in sorted(os.listdir(os.path.join(_A, "fest"))) if n.endswith(".webp")}      # the festival scenes as still pictures (scripts/festival_pictures.py): behind the home, in lists, on a sticker
BODIES = {n[:-4]: _read(f"p/{n}") for n in sorted(os.listdir(os.path.join(_A, "p"))) if n.endswith(".bin")}      # whole 3D people for g_move.js, already packed with gzip (tools/people3d)
def _one(name: str, also: str, *files: str) -> bytes:
    """Files with only numbers in them (assets/eye, tested by the phone's tests) as one name of their own on the page."""
    s = "\n".join(open(os.path.join(_A, "..", "eye", f), encoding="utf-8").read() for f in files)
    return (f"'use strict';const {name}=(()=>{{" + re.sub(r"^export (?=const|function|class)", "", s, flags=re.M) + "\n" + also + "return{" + ",".join(re.findall(r"^export (?:const|function) (\w+)", s, flags=re.M)) + (",HEAD" if also else "") + "};})();").encode()
FILES["fit.js"] = _one("P3", "", "body_fit.mjs")
FILES["head.js"] = _one("H3", "const HEAD=" + open(os.path.join(_A, "..", "eye", "head.json"), encoding="utf-8").read().strip() + ";", "face_fit.mjs", "head_fit.mjs")      # my own avatar's head, only for the page of moving people
FILES |= {f"fest/{i}.webp": b for i, b in PICS.items()}
MARK = hashlib.sha256(b"".join(n.encode() + hashlib.sha256(b).digest() for n, b in sorted((FILES | BODIES).items()))).hexdigest()[:12]
PAGE = _read("page.html").decode()
import logging as _logging
if not [o for o in CORS_ORIGINS if o != "*"]:      # 27 Dec: a copy with CORS_ORIGINS unset or "*" draws every engine black, because the frame takes the app's messages from no origin
    _logging.getLogger("vibeloop.live").warning("CORS_ORIGINS names no origin: every live engine stays black on the web until it does (the phone app is not affected)")
def _url(name: str) -> str: return f"live-engine/{MARK}/{name}"      # beside the page itself, so it also works where the API stands under /api
RULES = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src data:; connect-src 'self' data: blob:; media-src blob:; base-uri 'none'; form-action 'none'; frame-ancestors "
         + ("*" if "*" in CORS_ORIGINS else " ".join(CORS_ORIGINS) or "'none'"))


@router.get("/live-engine", response_class=HTMLResponse)
def page(k: str):
    e = BY_KEY.get(k)
    if not e: raise HTTPException(404, "Not available")
    said = json.dumps({"k": e["id"], "name": e["name"], "from": [o for o in CORS_ORIGINS if o != "*"]}, separators=(",", ":")).replace("<", "\\u003c")
    base = f'<script src="{_url("base.js")}"></script>'
    out = PAGE.replace("__fonts.css__", _url("fonts.css")).replace("__SCRIPTS__", base + "".join(f'<script src="{_url(n)}"></script>' for n in (*SCRIPTS[:-1], *((["fit.js", "head.js"] if FILE.get(k) == "g_move.js" else []) + ([FILE[k]] if k in FILE else [])), SCRIPTS[-1]))).replace("__NAME__", html.escape(e["name"])).replace("__SET__", said)
    return HTMLResponse(out, headers={"content-security-policy": RULES, "permissions-policy": f"camera=(), microphone=({'self' if k == 'voiceFlyer' else ''}), geolocation=(), payment=()", "x-robots-tag": "noindex", "cache-control": "no-cache"})


@router.get("/live-engine/{mark}/p/{pid}.bin")
def body(mark: str, pid: str, db: Session = Depends(get_db)):
    """The body of one of our 3D people (g_move.js): a name in a list, never a path, and only of a person a reviewer approved."""
    from .avatar_maker import approved
    if mark != MARK or pid not in BODIES or pid not in approved(db): raise HTTPException(404, "Not available")
    return Response(BODIES[pid], media_type="application/octet-stream", headers={"cache-control": "public, max-age=86400", "x-content-type-options": "nosniff", "content-encoding": "gzip"})


@router.get("/live-engine/{mark}/{name:path}")
def own_file(mark: str, name: str):
    body = f"const ABASE='{_url('a/')}',PBASE='{_url('p/')}';".encode() if name == "base.js" else FILES.get(name)
    if mark != MARK or body is None: raise HTTPException(404, "Not available")
    return Response(body, media_type=KIND[name.rsplit(".", 1)[-1]], headers={"cache-control": "public, max-age=31536000, immutable", "x-content-type-options": "nosniff"})
