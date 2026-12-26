"""Creator Studio 1.0: ready-made films (owner yes 16 Dec 2026). features.studioTemplates, OFF; needs studioProjects.

  GET  /studio/templates               the ones staff approved, with what each asks for
  POST /studio/templates/{tid}/film    {files, words} -> an ordinary project (body v 2, studio_project.read); the app saves it as a draft and the editor opens it
  GET  /admin/studio/templates, PUT {ids, on}     staff approve or hide; nothing is shown before staff approved it

A template is data only (data/studio_templates.json): the shape, how long each clip stays, its slow move, how clips join, and where the person's words go.
A row with `people` has a drawn person in it (features.avatarUse, avatar_use.py): the film lasts as long as the voice, the captions are its lines, and clothes, backgrounds and falling shapes are only there when the person chose them.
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
    return {**{k: t[k] for k in ("id", "name", "use", "shape", "least", "most", "asks", "texts")}, "sec": t["clips"][0]["sec"], **({"people": len(t["people"]), "say": t["say"]} if t.get("people") else {})}


def with_people(db: Session, u: M.User) -> bool:
    """The rows with a person are there only while people may be used in films, and the person has not hidden that part of Studio."""
    from . import avatar_use as U
    try: U.need(db, u, "films")
    except HTTPException: return False
    return P.parts(db, u)["person"] and bool(U.whom(db, u))


@router.get("/studio/templates")
def templates(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); on = approved(db); people = with_people(db, u); return {"items": [card(t) for t in ALL if t["id"] in on and (people or not t.get("people"))]}


class FileIn(BaseModel):
    url: str = Field(pattern=P.URL); name: str = Field(default="", max_length=60); kind: Literal["video", "image"]; dur: float = Field(default=0, ge=0, le=7200)
class LineIn(BaseModel): at: float = Field(ge=0, le=7200); until: float = Field(gt=0, le=7200); text: str = Field(min_length=1, max_length=300); turn: int = Field(default=0, ge=0, le=15)
class VoiceIn(BaseModel): url: str = Field(pattern=P.URL); sec: float = Field(gt=0, le=7200); lines: list[LineIn] = Field(min_length=1, max_length=P.MAX_CAPS)
class WordsIn(BaseModel):
    """The words are a festival's ready ones: which day, who greets, in which language. Kept in the project, so another language asks for approved words again and never for a translation by a machine."""
    fest: str = Field(max_length=40); who: Literal["person", "creator", "business", "organisation"]; lang: str = Field(max_length=3)
class FilmIn(BaseModel):
    files: list[FileIn] = Field(min_length=1, max_length=40); words: dict[str, str] = Field(default_factory=dict, max_length=10)
    who: list[str] = Field(default_factory=list, max_length=2); wear: list[str] = Field(default_factory=list, max_length=2); names: list[str] = Field(default_factory=list, max_length=2); fest: str | None = Field(default=None, max_length=40)
    say: str = Field(default="", max_length=5000); speakers: list[Literal[0, 1]] = Field(default_factory=list, max_length=16); voice: VoiceIn | None = None; fall: P.FallLayer | None = None; ready: WordsIn | None = None


BEFORE, AFTER = 0.4, 1.2      # a little quiet before the first word and after the last


def longer(t: dict, clips: list[dict], shape: dict, want: float) -> None:
    """The pictures last until the voice is done: photos all a little longer, and where there are only videos the last picture is held."""
    for _ in range(3):
        if (more := want - P.seconds(P.read({**shape, "clips": clips}))) <= 0.01: return
        photos = [c for c in clips if c["kind"] in ("photo", "still")]
        if not photos:
            last = clips[-1]; at = round(max(0, last["end"] - 0.2), 3); photos = [{**last, "id": f"c{len(clips)}", "kind": "still", "start": at, "end": round(at + 0.2, 3), "join": "none", "zoomTo": None}]; clips.append(photos[0])
        for c in photos: c["end"] = round(c["end"] + more / len(photos) + 0.01, 3)


def fill(t: dict, files: list[dict], words: dict[str, str], more: FilmIn | None = None) -> dict:
    """The project: the clips in the order given, each as long as the template says or as long as the video is; a word left empty is left out."""
    clips = []
    for i, f in enumerate(files):
        c = t["clips"][i % len(t["clips"])]; photo = f["kind"] == "image"; end = c["sec"] if photo or not f["dur"] else max(0.2, min(c["sec"], f["dur"]))
        clips.append({"id": f"c{i}", "url": f["url"], "name": f["name"], "kind": "photo" if photo else "video", "dur": 0 if photo else f["dur"], "start": 0, "end": round(end, 3), "zoom": c["zoom"], "zoomTo": c["zoomTo"],
                      "look": c["look"], "join": c["join"] if i + 1 < len(files) else "none"})
    title = next((w for a in t["asks"] if (w := " ".join(words.get(a["key"], "").split()))), t["name"])
    body = {"v": 2, "title": title[:60], "shape": t["shape"], "fit": t["fit"], "files": files, "clips": clips, "tracks": [], "captions": t["captions"], "even": True}
    people = t.get("people") if more else None; lines = []
    if people:
        from .studio_voice import quiet
        lines = [x.model_dump() for x in more.voice.lines] if more.voice else quiet(more.say); longer(t, clips, body, max([BEFORE + (more.voice.sec if more.voice else 0) + AFTER if lines else 0, *(BEFORE + x["until"] + AFTER for x in lines)]))
    starts, total = P.starts_of(P.read(body)); ends = [*starts[1:], total]; items = []
    for k, x in enumerate(t["texts"]):
        w = " ".join(words.get(x["key"], "").split())[:40]
        if not w: continue
        at, until = {"start": (0, min(x["sec"], total)), "end": (max(0, total - x["sec"]), total), "all": (0, total), "first": (0, ends[0]), "last": (starts[-1], total)}[x["when"]]
        items.append({"id": f"t{k}", "at": round(at, 3), "until": round(until, 3), "layer": {"kind": "text", "value": w, "x": x["x"], "y": x["y"], "scale": x["scale"], "color": x["color"], "outline": True}})
    if people:
        on = [{"id": f"p{k}", "at": 0, "until": total, "layer": {"kind": "person", "who": more.who[k], "wear": more.wear[k] if k < len(more.wear) else "", "value": (more.names[k] if k < len(more.names) else "")[:40], "act": "talk", **x}} for k, x in enumerate(people)]
        items = [*([{"id": "f0", "at": 0, "until": total, "layer": {"kind": "fall", **more.fall.model_dump()}}] if more.fall else []), *on, *items]
    if items: body["tracks"] = [{"id": "overlay", "kind": "overlay", "items": items}]
    if lines:
        body["tracks"].append({"id": "captions", "kind": "captions", "items": [{"id": f"s{i}", "at": round(BEFORE + x["at"], 2), "until": round(max(x["until"], x["at"] + 0.1) + BEFORE, 2), "text": x["text"][:300]} for i, x in enumerate(lines)]})
        if more.voice:      # one piece of the voice for each turn, so the right mouth moves
            turns: list[list[dict]] = []
            for x in lines: turns[-1].append(x) if turns and turns[-1][0]["turn"] == x["turn"] else turns.append([x])
            speaks = lambda n: (more.speakers[n] if n < len(more.speakers) else n % 2) if len(people) > 1 else 0
            body["tracks"].append({"id": "voice", "kind": "voice", "items": [{"id": f"v{i}", "at": round(BEFORE + g[0]["at"], 2), "until": round(BEFORE + max(g[-1]["until"], g[0]["at"] + 0.1), 2), "src": more.voice.url, "from": g[0]["at"], "name": "Made voice", "by": f"p{speaks(g[0]['turn'])}"} for i, g in enumerate(turns)]})
    if people and more.ready: body["ready"] = more.ready.model_dump()
    return body


@router.post("/studio/templates/{tid}/film")
def film(tid: str, b: FilmIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    need(db, u); t = BY.get(tid)
    if not t or tid not in approved(db): raise HTTPException(404, "This template isn't here any more")
    if not t["least"] <= len(b.files) <= t["most"]: raise HTTPException(400, f"This one takes {t['least']} videos or photos" if t["least"] == t["most"] else f"This one takes {t['least']} to {t['most']} videos or photos")
    if t.get("people"):
        from . import avatar_use as U
        if not with_people(db, u): raise HTTPException(404, "This template isn't here any more")
        if len(b.who) != len(t["people"]): raise HTTPException(400, "Choose the person" if len(t["people"]) == 1 else "Choose both people")
        if len(b.say) > t["say"]["most"]: raise HTTPException(400, f"Up to {t['say']['most']} letters")
        for x in {b.fest, b.ready and b.ready.fest} - {None}:
            from .festival_looks import book, pack, row
            if x not in book()["by"]: raise HTTPException(422, "Unknown festival")
            if row(pack(db), x).get("calm"): b.fall = b.ready = None      # nothing falls and nobody greets on a quiet day
        body = fill(t, [f.model_dump() for f in b.files], b.words, b); p = P.read(body); P.check_files(db, u.id, p); U.check(db, u, p); return body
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
