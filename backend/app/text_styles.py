"""How words look on a photo, a Blink, a chat photo or an ad (owner, 13 Dec): fonts, styles, two-colour blends, icons, and a person's own font file.
features.magicFonts, features.magicIcons, features.magicOwnFonts (all OFF, under features.magicEdit). One list for the phone, the website and what is
burned in (layer_export). The nine fonts are open-licence (SIL OFL), kept in assets/fonts.

  GET  /text-styles?use=post|blink|chat|ads     what this person may use here, with their own fonts
  POST /text-styles/fonts {name, rights} + file   add a font file (TTF or OTF, up to 2 MB); the person says they may use it
  DELETE /text-styles/fonts/{id}                 the file goes; text that used it is shown in the usual font
  GET  /text-styles/files/{font}.ttf             one of the nine fonts (the phone and the website fetch it the first time it is needed)
  GET  /text-styles/fonts/{id}                   the cleaned file, for whoever can see the picture's words
  GET/PUT /admin/text-styles                     fonts and styles on or off, how many own fonts; GET/DELETE /admin/text-styles/fonts[/{id}]

An uploaded file is never given out as it came: it is read by fontTools and written again with only the outline, spacing and letter tables, with
no hinting programs, so nothing that runs is left in it."""
import io, logging, os, re, secrets, unicodedata
from typing import Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["media"])
log = logging.getLogger("vibeloop.fonts")
for _k, _needs in (("magicFonts", ["magicEdit"]), ("magicIcons", ["magicEdit"]), ("magicOwnFonts", ["magicEdit", "magicFonts"])):
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop3", "normal", _needs)
DIR = os.path.join(os.path.dirname(__file__), "assets")
# key: name shown. The file is assets/fonts/style-<key>.ttf; the phone and the website load the same file (mobile/src/lib/textFonts.ts).
FONTS = {"poster": "Poster", "elegant": "Elegant", "hand": "Handmade", "brush": "Brush", "retro": "Retro", "typed": "Typed",
         "baloo": "हिन्दी", "balootamil": "தமிழ்", "balootelugu": "తెలుగు"}
STYLES = {"shadow": "Shadow", "glow": "Glow", "label": "Label", "stacked": "Stacked", "curve": "Curve"}
ICONS = ("heart", "star", "flame", "bolt", "pin", "music", "camera", "smile", "gift", "flag", "spark", "trophy", "bookmark", "check", "calendar", "chat", "clock", "shop", "users", "globe")
OWN = re.compile(r"^own:([0-9a-f]{24})$")
NS, OWNED = "text_styles", "ownfont"
MAX_BYTES, MAX_GLYPHS, MAX_EM = 2 * 1024 * 1024, 20_000, 4      # MAX_EM: no letter larger than 4 times the type size
KEEP = {"head", "hhea", "maxp", "hmtx", "cmap", "name", "OS/2", "post", "glyf", "loca", "CFF ", "GDEF", "GSUB", "GPOS", "kern"}
Use = Literal["post", "blink", "chat", "ads"]


def settings(db: Session) -> dict:
    r = db.get(M.KV, (NS, "set")); v = (r.value if r else None) or {}
    return {"off": [x for x in v.get("off") or [] if x in FONTS or x in STYLES or x == "blend"], "ownMax": int(v.get("ownMax", 5))}


def mine(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, (OWNED, uid)); return list((r.value if r else None) or [])


def allowed(db: Session, u: M.User, use: str = "post") -> dict | None:
    """What layers.check may accept from this person: None = only the plain text of before."""
    from .magic_edit import open_for
    fonts, icons = open_for(db, u, "fonts", use), open_for(db, u, "icons", use)
    if not fonts and not icons: return None
    off = set(settings(db)["off"])
    return {"fonts": set(FONTS) - off if fonts else set(), "styles": set(STYLES) - off if fonts else set(), "blend": fonts and "blend" not in off, "icons": icons,
            "own": {x["id"] for x in mine(db, u.id)} if fonts and open_for(db, u, "ownFonts", use) else set()}


def clean(raw: bytes) -> tuple[bytes, str]:
    """The font written again from its outlines only. → (bytes, ttf | otf), or 400 in plain words."""
    from fontTools.ttLib import TTFont
    bad = HTTPException(400, "This file can't be used as a font. Choose a TTF or OTF file")
    if len(raw) > MAX_BYTES: raise HTTPException(413, "Fonts up to 2 MB")
    if raw[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"): raise bad
    try:
        f = TTFont(io.BytesIO(raw), lazy=False, recalcTimestamp=False)
        if not {"head", "hhea", "maxp", "hmtx", "cmap"} <= set(f.keys()) or not ("glyf" in f or "CFF " in f): raise ValueError("tables")
        if f["maxp"].numGlyphs > MAX_GLYPHS: raise HTTPException(400, "This font has too many letters")
        if "OS/2" in f and f["OS/2"].fsType & 0x0002: raise HTTPException(400, "This font's maker doesn't allow it to be shared. Choose another")
        em = f["head"].unitsPerEm; wide = max((w for w, _ in f["hmtx"].metrics.values()), default=0)
        if "glyf" in f: wide = max([wide] + [max(g.xMax - g.xMin, g.yMax - g.yMin) for k in f["glyf"].keys() if hasattr(g := f["glyf"][k], "xMax")])
        if wide > MAX_EM * em: raise HTTPException(400, "Some letters of this font are too large. Choose another")
        if not f.getBestCmap() or not 16 <= f["head"].unitsPerEm <= 16384: raise ValueError("letters")
        for t in [t for t in f.keys() if t != "GlyphOrder" and t not in KEEP]: del f[t]
        if "glyf" in f:
            for g in f["glyf"].keys(): f["glyf"][g].removeHinting()
        f["name"].names = [n for n in f["name"].names if n.nameID in (0, 1, 2, 4, 5, 6, 13, 14)] if "name" in f else []
        out = io.BytesIO(); f.save(out); data = out.getvalue()
        from PIL import ImageFont
        ImageFont.truetype(io.BytesIO(data), 40).getbbox("Aa")      # it opens and draws
    except HTTPException: raise
    except Exception as e: log.info("font refused (%s)", type(e).__name__); raise bad
    return data, "ttf" if "glyf" in f else "otf"


def own_bytes(db: Session, fid: str) -> tuple[bytes, str] | None:
    r = db.get(M.KV, ("ownfont_file", fid)) if re.fullmatch(r"[0-9a-f]{24}", fid) else None
    if not r: return None
    import base64
    return base64.b64decode(r.value["data"]), r.value["ext"]


FONT_FILES = {k: os.path.join(DIR, "fonts", f"style-{k}.ttf") for k in FONTS}      # the paths are ours; what a person sends only picks one


# The LoopVib letters (features.loopLetters): Anek, open licence, one file per script with the English letters in it; the app fetches only its own.
FONT_FILES.update({f"anek-{s}-{w}": os.path.join(DIR, "fonts", f"anek-{s}-{w}.ttf") for s in ("latin", "devanagari", "bengali", "tamil", "telugu", "kannada", "malayalam", "gujarati", "gurmukhi", "odia") for w in (500, 700)})


def font_path(key: str) -> str | None:
    return FONT_FILES.get(key)


@router.get("/text-styles")
def styles(use: Use = "post", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = allowed(db, u, use)
    if a is None: raise HTTPException(404, "Not available")
    from .magic_edit import open_for
    from .magic_emoji import known
    return {"fonts": [{"id": k, "name": n} for k, n in FONTS.items() if k in a["fonts"]], "styles": [{"id": k, "name": n} for k, n in STYLES.items() if k in a["styles"]],
            "blend": a["blend"], "icons": list(ICONS) if a["icons"] else [], "emojis": list(known()), "own": [x for x in mine(db, u.id) if x["id"] in a["own"]],
            "ownMax": settings(db)["ownMax"] if open_for(db, u, "ownFonts", use) and a["fonts"] else 0}


@router.get("/text-styles/files/{key}.ttf")
def bundled(key: str):
    """Open-licence files, the same for everybody: no sign-in, kept by the phone for a year."""
    p = font_path(key)
    if not p: raise HTTPException(404, "Not found")
    with open(p, "rb") as f: return Response(f.read(), media_type="font/ttf", headers={"Cache-Control": "public, max-age=31536000, immutable", "Access-Control-Allow-Origin": "*"})


@router.post("/text-styles/fonts")
def add(file: UploadFile = File(...), name: str = Form(max_length=40), rights: bool = Form(False), u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .magic_edit import open_for
    if not any(open_for(db, u, "ownFonts", x) for x in ("post", "blink", "chat", "ads")): raise HTTPException(404, "Not available")
    if not rights: raise HTTPException(400, "Say that you may use this font first")
    shown = "".join(c for c in name if unicodedata.category(c)[0] != "C").strip()
    if not shown: raise HTTPException(400, "Give the font a name")
    data, ext = clean(file.file.read(MAX_BYTES + 1))
    row = kv_lock(db, OWNED, u.id); have = list(row.value or []); most = settings(db)["ownMax"]
    if len(have) >= most: db.rollback(); raise HTTPException(409, f"Up to {most} fonts of your own. Remove one first")
    import base64
    fid = secrets.token_hex(12); item = {"id": fid, "name": shown, "ext": ext, "size": len(data), "at": M.now_ms()}
    db.add(M.KV(ns="ownfont_file", key=fid, value={"owner": u.id, "name": shown, "ext": ext, "data": base64.b64encode(data).decode()})); row.value = [*have, item]
    audit(db, u.handle, "font.add", f"{fid} rights confirmed"); db.commit()
    return item


def _remove(db: Session, uid: str, fid: str):
    row = kv_lock(db, OWNED, uid); row.value = [x for x in row.value or [] if x["id"] != fid]
    if f := db.get(M.KV, ("ownfont_file", fid)): db.delete(f)


@router.delete("/text-styles/fonts/{fid}")
def remove(fid: str, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    if fid not in {x["id"] for x in mine(db, u.id)}: raise HTTPException(404, "Not found")
    _remove(db, u.id, fid); audit(db, u.handle, "font.remove", fid); db.commit(); return {"ok": True}


@router.get("/text-styles/fonts/{fid}")
def file_of(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    b = own_bytes(db, fid) if feature(db, u, "magicOwnFonts") is True else None      # switched off: everybody sees the usual font
    if not b: raise HTTPException(404, "Not found")
    return Response(b[0], media_type=f"font/{b[1]}", headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff", "Content-Disposition": f'attachment; filename="{fid}.{b[1]}"'})


# ---------------- admin ----------------
class SetIn(BaseModel):
    model_config = {"extra": "forbid"}
    off: list[str] | None = Field(default=None, max_length=30); ownMax: int | None = Field(default=None, ge=0, le=50)


def _admin(db: Session) -> dict:
    s = settings(db); off = set(s["off"])
    return {"items": [{"id": k, "name": n, "kind": kind, "on": k not in off} for kind, d in (("font", FONTS), ("style", {**STYLES, "blend": "Two-colour blend"})) for k, n in d.items()], "ownMax": s["ownMax"]}


@router.get("/admin/text-styles")
def admin_get(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return _admin(db)


@router.put("/admin/text-styles")
def admin_put(b: SetIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if bad := [x for x in b.off or [] if x not in FONTS and x not in STYLES and x != "blend"]: raise HTTPException(400, f"Unknown font or style {bad[0][:40]}")
    row = kv_lock(db, NS, "set"); row.value = {**(row.value or {}), **b.model_dump(exclude_none=True)}
    audit(db, a.handle, "font.settings", str(b.model_dump(exclude_none=True))[:300]); db.commit(); return _admin(db)


@router.get("/admin/text-styles/fonts")
def admin_fonts(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    rows = db.execute(select(M.KV.key, M.KV.value["owner"].as_string(), M.KV.value["name"].as_string()).where(M.KV.ns == "ownfont_file").limit(500)).all()
    who = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_({r[1] for r in rows})))} if rows else {}
    return {"items": [{"id": k, "name": n, "by": who.get(o, "")} for k, o, n in rows]}


@router.delete("/admin/text-styles/fonts/{fid}")
def admin_remove(fid: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    f = db.get(M.KV, ("ownfont_file", fid[:40]))
    if not f: raise HTTPException(404, "Not found")
    _remove(db, f.value["owner"], fid); audit(db, a.handle, "font.staff_remove", fid); db.commit(); return {"ok": True}
