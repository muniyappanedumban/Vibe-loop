"""My 3D person (owner 27 Dec 2026, the folder "LoopVib 3D people" and the 36 bodies of "overall done engine/avatar-studio"; switch features.me3d, OFF).
One page, assets/me3d/index.html with app.js, shown by the app in the same locked web view as the live engines (mobile/src/components/engines/Me3d.tsx):
a person chooses one of our invented 3D people, a move, a mood, types words the mouth follows, changes the colours of the clothes or dresses them for a
festival. Nothing leaves the phone: the page asks this server only for its own files. The bodies are ours (CREDITS.md beside them); no photo of anybody.
Files are read from disk when asked, never all at once (37 MB), and only by a name in the list made at start-up: no path from outside reaches the disk."""
import importlib
import hashlib
import os
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session
from .config import CORS_ORIGINS
from .db import get_db
from .me3d_keys import KEY, META_ROWS, NEW_KEYS, PEOPLE as ALL      # noqa: F401
import re

router = APIRouter(tags=["me3d"])
_A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "me3d")
KIND = {"js": "text/javascript", "webp": "image/webp", "glb": "model/gltf-binary"}


def _list() -> dict[str, int]:
    """Name on the page -> size on disk, for app.js, every portrait and every body. Only these names are ever served."""
    out = {}
    for sub, end in (("", ".js"), ("a", ".webp"), ("people", ".glb")):
        d = os.path.join(_A, sub) if sub else _A
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else ():
            if n.endswith(end): out[f"{sub}/{n}" if sub else n] = os.path.getsize(os.path.join(d, n))
    return out


FILES = _list()
PEOPLE = sorted(n[7:-10] for n in FILES if n.startswith("people/") and n.endswith("-light.glb"))      # people/<id>-light.glb
PAGE = open(os.path.join(_A, "index.html"), encoding="utf-8").read()
MARK = hashlib.sha256((PAGE + "".join(f"{n}:{s};" for n, s in sorted(FILES.items()))).encode()).hexdigest()[:12]
# the page draws with WebGL, decodes bodies in a worker it makes itself (a blob) and runs a small wasm decoder; its own scripts are inside the page
RULES = ("default-src 'none'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' blob:; worker-src blob:; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
         "font-src data:; connect-src 'self' data: blob:; media-src blob:; base-uri 'self'; form-action 'none'; frame-ancestors "
         + ("*" if "*" in CORS_ORIGINS else " ".join(CORS_ORIGINS) or "'none'"))


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "me3d") is True


def photoreal(db: Session) -> bool:
    """Owner 29 Dec: the photoreal cinematic look for every 3D picture (features.photorealStyle, vibeloop10's switch, OFF). Soft shadows, filmic
    exposure and a finer shadow map in the viewer; the people already carry PBR materials with roughness and normal maps."""
    from .realtime import feature
    return feature(db, None, "photorealStyle") is True


def style_text(db: Session) -> str | None:
    """The standing style text (admin-editable, default = the owner's words) from picture_style, the one place for all lanes; None while off or not there."""
    if not photoreal(db): return None
    try: picture_style = importlib.import_module(f"{__package__}.picture_style")      # by name, so the module that is live now answers (tests swap it)
    except ImportError: return None
    t = picture_style.text(db); return str(t).strip()[:600] or None if t else None


PHOTO_FROM = "qi.toneMapping=Mr,qi.shadowMap.enabled=!0"; PHOTO_TO = PHOTO_FROM + ",qi.shadowMap.type=2,qi.toneMappingExposure=1.12"      # PCFSoftShadowMap, a filmic exposure


def offered(db: Session) -> tuple[list[str], str]:
    """(the people the admin offers, in the page's order with the first one first), from defaults.social.me3dPeople and me3dFirst. None ticked = all."""
    from .user_app import setting
    want = [p for p in (setting(db, "defaults.social.me3dPeople") or []) if p in PEOPLE] or list(PEOPLE)
    first = setting(db, "defaults.social.me3dFirst"); first = first if first in want else want[0]
    return [first, *[p for p in want if p != first]], first


def people_js(db: Session) -> str:
    """app.js with its list of people cut to the offered ones and the first one first. The ids, names and ages stay those of the file."""
    with open(os.path.join(_A, "app.js"), encoding="utf-8") as f: js = f.read()
    i = js.find("Yb=[["); j = js.find("]]", i) + 2; rows = {m.group(1): m.group(0) for m in re.finditer(r'\["([a-z]+)","[^"]*",\d+\]', js[i:j])}
    order, first = offered(db)
    out = js[:i] + "Yb=[" + ",".join(rows[p] for p in order if p in rows) + "]" + js[j:].replace('Br="meera"', f'Br="{first}"', 1)
    return out.replace(PHOTO_FROM, PHOTO_TO, 1).replace("r.shadow.mapSize.set(1024,1024)", "r.shadow.mapSize.set(2048,2048)", 1) if photoreal(db) else out


def _url(name: str = "") -> str: return f"me3d/{MARK}/{name}"      # beside the page itself, so it also works where the API stands under /api


@router.get("/me3d", response_class=HTMLResponse)
def page(db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not available")
    out = PAGE.replace("<head>", f'<head><base href="{_url()}">', 1)
    return HTMLResponse(out, headers={"content-security-policy": RULES, "permissions-policy": "camera=(), microphone=(), geolocation=(), payment=()", "x-robots-tag": "noindex",
                                      "cache-control": "no-store", "x-content-type-options": "nosniff", "referrer-policy": "no-referrer"})


@router.get("/me3d/{mark}/{name:path}")
def own_file(mark: str, name: str, db: Session = Depends(get_db)):
    if mark != MARK or name not in FILES or not on(db): raise HTTPException(404, "Not available")
    if name == "app.js": return Response(people_js(db), media_type=KIND["js"], headers={"cache-control": "private, max-age=300", "x-content-type-options": "nosniff"})      # the admin's list of people
    with open(os.path.join(_A, *name.split("/")), "rb") as f: body = f.read()
    return Response(body, media_type=KIND[name.rsplit(".", 1)[-1]], headers={"cache-control": "public, max-age=31536000, immutable", "x-content-type-options": "nosniff"})
