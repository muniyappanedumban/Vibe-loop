"""Creator Studio 1.0: ready-made films (owner yes 16 Dec 2026). features.studioTemplates, OFF; needs studioProjects.

  GET  /studio/templates               the ones staff approved, with what each asks for
  POST /studio/templates/{tid}/film    {files, words} -> an ordinary project (body v 2, studio_project.read); the app saves it as a draft and the editor opens it
  GET  /admin/studio/templates, PUT {ids, on}     staff approve or hide; nothing is shown before staff approved it

A template is data only (data/studio_templates.json): the shape, how long each clip stays, its slow move, how clips join, and where the person's words go.
More are added by adding rows, with no app update. Nothing is made or posted here, and every part can be changed in the editor afterwards."""
import json, pathlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, studio_project as P
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["studio"])
BASE["features"].setdefault("studioTemplates", False); META.setdefault("studioTemplates", ("glow", "vibeloop10", "normal", ["studioProjects"]))
ALL: list[dict] = json.loads((pathlib.Path(__file__).parent / "data" / "studio_templates.json").read_text(encoding="utf-8"))["templates"]
BY = {t["id"]: t for t in ALL}
KEY = ("settings", "studioTemplates")


def approved(db: Session) -> set[str]:
    r = db.get(M.KV, KEY); v = r.value.get("on") if r is not None and isinstance(r.value, dict) else None
    return {x for x in v if x in BY} if isinstance(v, list) else set()


def need(db: Session, u: M.User) -> None:
    from .realtime import feature
    P._on(db, u)
    if feature(db, u, "studioTemplates") is not True: raise HTTPException(404, "Not available")
    if "templates" in P.PARTS: P.need(db, u, "templates")      # staff's and the person's own choice of studio parts


def card(t: dict) -> dict:
    return {**{k: t[k] for k in ("id", "name", "use", "shape", "least", "most", "asks", "texts")}, "sec": t["clips"][0]["sec"]}


@router.get("/studio/templates")
def templates(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); on = approved(db); return {"items": [card(t) for t in ALL if t["id"] in on]}


class FileIn(BaseModel):
    url: str = Field(pattern=P.URL); name: str = Field(default="", max_length=60); kind: Literal["video", "image"]; dur: float = Field(default=0, ge=0, le=7200)
class FilmIn(BaseModel):
    files: list[FileIn] = Field(min_length=1, max_length=40); words: dict[str, str] = Field(default_factory=dict, max_length=10)


def fill(t: dict, files: list[dict], words: dict[str, str]) -> dict:
    """The project: the clips in the order given, each as long as the template says or as long as the video is; a word left empty is left out."""
    clips = []
    for i, f in enumerate(files):
        c = t["clips"][i % len(t["clips"])]; photo = f["kind"] == "image"; end = c["sec"] if photo or not f["dur"] else max(0.2, min(c["sec"], f["dur"]))
        clips.append({"id": f"c{i}", "url": f["url"], "name": f["name"], "kind": "photo" if photo else "video", "dur": 0 if photo else f["dur"], "start": 0, "end": round(end, 3), "zoom": c["zoom"], "zoomTo": c["zoomTo"],
                      "look": c["look"], "join": c["join"] if i + 1 < len(files) else "none"})
    title = next((w for a in t["asks"] if (w := " ".join(words.get(a["key"], "").split()))), t["name"])
    body = {"v": 2, "title": title[:60], "shape": t["shape"], "fit": t["fit"], "files": files, "clips": clips, "tracks": [], "captions": t["captions"], "even": True}
    starts, total = P.starts_of(P.read(body)); ends = [*starts[1:], total]; items = []
    for k, x in enumerate(t["texts"]):
        w = " ".join(words.get(x["key"], "").split())[:40]
        if not w: continue
        at, until = {"start": (0, min(x["sec"], total)), "end": (max(0, total - x["sec"]), total), "all": (0, total), "first": (0, ends[0]), "last": (starts[-1], total)}[x["when"]]
        items.append({"id": f"t{k}", "at": round(at, 3), "until": round(until, 3), "layer": {"kind": "text", "value": w, "x": x["x"], "y": x["y"], "scale": x["scale"], "color": x["color"], "outline": True}})
    if items: body["tracks"] = [{"id": "overlay", "kind": "overlay", "items": items}]
    return body


@router.post("/studio/templates/{tid}/film")
def film(tid: str, b: FilmIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    need(db, u); t = BY.get(tid)
    if not t or tid not in approved(db): raise HTTPException(404, "This template isn't here any more")
    if not t["least"] <= len(b.files) <= t["most"]: raise HTTPException(400, f"This one takes {t['least']} videos or photos" if t["least"] == t["most"] else f"This one takes {t['least']} to {t['most']} videos or photos")
    body = fill(t, [f.model_dump() for f in b.files], b.words); P.check_files(db, u.id, P.read(body)); return body


# ---------------------------------------------------------------- staff
def _list(db: Session) -> dict:
    on = approved(db); return {"items": [{**card(t), "on": t["id"] in on} for t in ALL], "on": len(on)}

@router.get("/admin/studio/templates")
def admin_list(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return _list(db)

class ShowIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=200); on: bool

@router.put("/admin/studio/templates")
def admin_show(b: ShowIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    if bad := [x for x in b.ids if x not in BY]: raise HTTPException(422, f"No such template: {bad[0][:40]}")
    row = kv_lock(db, *KEY, {"on": []}); now = approved(db); now = now | set(b.ids) if b.on else now - set(b.ids); row.value = {"on": sorted(now)}
    audit(db, a.handle, "studio.templates", f"{'approved' if b.on else 'hidden'}: {', '.join(b.ids[:12])}"); db.commit(); return _list(db)
