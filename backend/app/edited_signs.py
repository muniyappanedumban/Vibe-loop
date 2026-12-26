"""May be edited (features.editedSigns, OFF; owner yes 26 Dec 2026): a calm label under a photo whose own file says that a photo app or a machine made it, and a hidden mark in one's own photos so that a copy shows itself.
What a file says is read at upload, before its hidden notes go for good (media_privacy). A label is a hint and never a verdict: the owner of the photo can ask staff to look, and staff decide.
Extends ai_label.py (the person's own say) and near_copies.py (files staff removed). No model and no service: Pillow reads the notes, picture_mark.py the mark.
  GET|PUT /me/picture-signs {mark} · POST /media/{mid}/signs/ask {why} · staff: GET /admin/edited-signs?state= · POST /admin/edited-signs/{mid} {show, note}
KV picsigns {media id} {signs: tool|made|mark, of, by, state: on|ask|off, why, note, at} · pichand {code} {uid} · signset {uid} {mark}"""
import logging, os, re, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_ms, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

KEY, NS, HAND, MINE = "editedSigns", "picsigns", "pichand", "signset"; SIGNS = ("tool", "made", "mark"); MOST = 40_000_000
log, router = logging.getLogger("vibeloop.signs"), APIRouter(tags=["edited-signs"])
_APPS = re.compile(r"(?i)photoshop|lightroom|adobe|snapseed|picsart|canva|gimp|pixelmator|facetune|remini|faceapp|meitu|beautyplus|b612|vsco|afterlight|photoroom|affinity|corel|luminar|topaz|paint\.net|polarr|fotor|pixlr|prisma|lensa|youcam|airbrush|inshot|capcut|krita|darktable|rawtherapee")
_MADE = re.compile(rb"(?i)digitalsourcetype[^<]{0,120}?(?:trainedalgorithmicmedia|compositewithtrainedalgorithmicmedia)|\x00(?:parameters|prompt|workflow)\x00")
_TOOL = re.compile(rb'(?:CreatorTool|softwareAgent|photoshop:History)(?:="|>)([^<"]{1,120})')


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return u is not None and feature(db, u, KEY) is True

def _choice(db: Session, name: str, usual):
    from .user_app import setting
    v = setting(db, f"defaults.engines.{name}"); return usual if v is None else v

def says(b: bytes) -> list[str]:
    """What the file itself says. A phone that writes its own version there says nothing: only names of photo apps count."""
    import io
    from PIL import Image
    from . import image_limits  # noqa: F401  a picture that is too big is refused
    head = b[:400_000]; tools = [m.group(1).decode("utf-8", "replace") for m in _TOOL.finditer(head)]
    try:
        with Image.open(io.BytesIO(b)) as im: tools += [str(x) for x in (im.getexif().get(305), im.info.get("Software"), im.info.get("software")) if x]
    except Exception: pass
    return [*(["tool"] if any(_APPS.search(t) for t in tools) else []), *(["made"] if _MADE.search(head) else [])]

def at_upload(db: Session, u: M.User, path: str, mime: str) -> dict | None:
    """Before the notes go. Never in the way of an upload."""
    try:
        if not mime.startswith("image/") or mime == "image/gif" or not on(db, u) or os.path.getsize(path) > MOST: return None
        with open(path, "rb") as f: b = f.read()
        out, want = {"signs": says(b)}, _choice(db, "signsKinds", list(SIGNS)); out["signs"] = [s for s in out["signs"] if s in want]
        if "mark" in want and _choice(db, "signsMark", True):
            try:
                from .picture_mark import read
                c = read(b)
            except Exception as e: log.warning("mark not read (%s)", type(e).__name__); c = None      # what the file itself says still counts
            of = N.get(db, HAND, f"{c:08x}").get("uid") if c is not None else None
            if of and of != u.id: out["signs"].append("mark"); out["of"] = of
            out["had"] = c is not None
        return out if out["signs"] or out.get("had") else None
    except Exception as e: log.warning("signs not read (%s)", type(e).__name__); return None

def _code(db: Session, uid: str) -> int:
    v = N.get(db, MINE, uid)
    if c := v.get("code"): return int(c, 16)
    while db.get(M.KV, (HAND, c := secrets.token_hex(4))): pass
    kv_put(db, HAND, c, {"uid": uid}); kv_put(db, MINE, uid, {**v, "code": c}); db.commit(); return int(c, 16)

def put_mark(db: Session, u: M.User, path: str, mime: str, got: dict | None) -> None:
    """After the notes have gone: the hidden mark of a person who asked for it. A photo that has one already keeps it."""
    try:
        if mime != "image/jpeg" or (got or {}).get("had") or not on(db, u) or not N.get(db, MINE, u.id).get("mark") or not _choice(db, "signsMark", True) or os.path.getsize(path) > MOST: return
        from .picture_mark import put
        code = _code(db, u.id)
        with open(path, "rb") as f: b = put(f.read(), code)
        if b:
            tmp = f"{path}.{secrets.token_hex(4)}"
            with open(tmp, "wb") as f: f.write(b)
            os.replace(tmp, path)
    except Exception as e: log.warning("no mark put (%s)", type(e).__name__); db.rollback()

def keep(db: Session, mf: M.MediaFile, got: dict | None) -> None:
    if got and got["signs"]: kv_put(db, NS, mf.id, {"signs": got["signs"], **({"of": got["of"]} if got.get("of") else {}), "by": mf.owner_id, "state": "on", "at": M.now_ms()})

def of(db: Session, mids: list[str], me: M.User | None) -> dict[str, dict]:
    """For the posts of a page: {media id: {edited: [...], mine?}}. Nothing while the switch or the place is off."""
    if not mids or not on(db, me) or "posts" not in _choice(db, "signsPlaces", ["posts"]): return {}
    want = _choice(db, "signsKinds", list(SIGNS)); return {r.key: {"edited": l, **({"asked": r.value["state"] == "ask"} if r.value["by"] == me.id else {})} for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(mids))) if r.value.get("state") != "off" and (l := [s for s in r.value["signs"] if s in want])}


class MineIn(BaseModel): mark: bool

@router.get("/me/picture-signs")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, KEY); return {"mark": bool(N.get(db, MINE, u.id).get("mark")), "can": bool(_choice(db, "signsMark", True)), "found": [{"id": r.key, "at": r.value["at"]} for r in N.rows(db, NS, "of", u.id, 30)] if _choice(db, "signsMark", True) else []}

@router.put("/me/picture-signs")
def set_mine(b: MineIn, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    N.need(db, u, KEY)
    if b.mark and not _choice(db, "signsMark", True): raise HTTPException(404, "Not available")
    kv_put(db, MINE, u.id, {**N.get(db, MINE, u.id), "mark": b.mark}); db.commit(); return mine(u, db)

class AskIn(BaseModel): why: str = Field(min_length=5, max_length=300)

@router.post("/media/{mid}/signs/ask")
def ask(mid: str, b: AskIn, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    """The owner of the photo says that the label is wrong. Staff look; until then it stays."""
    N.need(db, u, KEY); r = db.get(M.KV, (NS, mid[:40]), with_for_update=True)
    if not r or r.value["by"] != u.id or r.value["state"] == "off": raise HTTPException(404, "Not found")
    if r.value.get("note"): raise HTTPException(409, "Staff have looked at this already: " + r.value["note"])
    r.value = {**r.value, "state": "ask", "why": " ".join(b.why.split())}; db.commit(); return {"ok": True}


@router.get("/admin/edited-signs")
def desk(state: Literal["ask", "on", "off"] = "ask", a=Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    from .town_common import signed
    out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == state).order_by(kv_ms("at").desc()).limit(80)):
        m = db.get(M.MediaFile, r.key); ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}.get(m.mime, "jpg") if m else ""
        out.append({"id": r.key, "url": (signed(f"/media/{r.key}.{ext}") or {}).get("url") if m else None, "signs": r.value["signs"], "by": N.person(db, r.value["by"]), "of": N.person(db, r.value["of"]) if r.value.get("of") else None, "why": r.value.get("why"), "note": r.value.get("note"), "at": r.value["at"],
                    "used": sorted(set(db.scalars(select(M.MediaUse.place).where(M.MediaUse.media_id == r.key))))})
    return {"items": out}

class SayIn(BaseModel): show: bool; note: str = Field(min_length=5, max_length=200)

@router.post("/admin/edited-signs/{mid}")
def decide(mid: str, b: SayIn, a=Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, mid[:40]), with_for_update=True)
    if not r: raise HTTPException(404, "Not found")
    asked = r.value["state"] == "ask"; r.value = {**r.value, "state": "on" if b.show else "off", "note": b.note.strip()}; audit(db, a.handle, "signs.show" if b.show else "signs.hide", f"{mid}: {b.note.strip()}"[:300]); db.commit()
    if asked: N.tell(r.value["by"], "The label stays" if b.show else "The label is gone", b.note.strip(), "EditedSigns", {})
    return {"ok": True}
