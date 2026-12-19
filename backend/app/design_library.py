"""Design library (owner 14 Dec 2026): ready-made designs the Design maker can start from. features.designLibrary, OFF; needs designMaker.

A template is data only (data/design_templates.json, made by scripts/make_design_templates.py): more can be added by adding rows, with
no app update. The app draws it with the person's own words. The admin hides or shows each one; hidden ones are kept as a list of ids
in settings / designLibrary, so a new template is shown unless somebody hides it."""
import json
import pathlib
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import maker as K
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["maker"])
WRITE = perm("config")      # named here so the static guard check sees it (test_staff_access)
DATA = json.loads((pathlib.Path(__file__).parent / "data" / "design_templates.json").read_text(encoding="utf-8"))
SETS: dict = DATA["sets"]; ALL: list[dict] = DATA["templates"]; IDS = {t["id"] for t in ALL}
K.PAGES_MM.update({k: tuple(s["mm"]) for k, s in SETS.items() if k not in K.PAGES_MM})      # the PDF page of each kind; "photo" is the same square as before
PAGE = 12
IDEAS = ("wedding", "birthday", "diwali", "pongal", "onam", "eid", "christmas", "temple", "food", "shopping", "travel", "school", "sport", "music", "flower")


def hidden(db: Session) -> set[str]:
    r = db.get(M.KV, ("settings", "designLibrary")); v = r.value.get("hidden") if r is not None and isinstance(r.value, dict) else None
    return {x for x in v if x in IDS} if isinstance(v, list) else set()

LANGS = ("en", "hi", "ta"); LOOKS = sorted({t["look"] for t in ALL})
COUNT = {"designs": len(ALL), "kinds": len(SETS), "drawings": len({t["name"].split(",")[0] for t in ALL if t["set"] != "photo"}), "colours": len(LOOKS), "languages": len(LANGS)}
def find(rows: list[dict], kind: str, q: str, lang: str = "", look: str = "") -> list[dict]:
    """Every word must be somewhere in the template's name or tags; language and colour, when given, must match."""
    words = q.lower().split()[:6]
    return [t for t in rows if (not kind or t["set"] == kind) and (not lang or t.get("lang", "en") == lang) and (not look or t["look"] == look)
            and all(w in f"{t['name'].lower()} {t['tags']}" for w in words)]
def item(t: dict) -> dict: return {**{k: t[k] for k in ("id", "set", "name", "look", "ops")}, "lang": t.get("lang", "en"), **({"say": t["say"]} if "say" in t else {})}

def mixed(rows: list[dict]) -> list[dict]:
    """With no kind chosen: the first of each kind, then the second of each, so the first page is not twelve invitations."""
    seen: dict[str, int] = {}; out = []
    for t in rows: n = seen[t["set"]] = seen.get(t["set"], 0) + 1; out.append((n, t))
    return [t for _, t in sorted(out, key=lambda x: x[0])]

@router.get("/maker/templates")
def templates(kind: str = Query("", max_length=24), q: str = Query("", max_length=60), start: int = Query(0, ge=0, le=100_000), lang: str = Query("", max_length=4), look: str = Query("", max_length=12), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not (K.tool_on(db, u, "design") and feature(db, u, "designLibrary")): raise HTTPException(403, "This isn't available right now")
    off = hidden(db); shown = [t for t in ALL if t["id"] not in off]; rows = find(shown, kind, q, lang, look); rows = rows if kind else mixed(rows)
    page = rows[start:start + PAGE]; have = {t["set"] for t in shown}
    return {"items": [item(t) for t in page], "total": len(rows), "next": start + PAGE if start + PAGE < len(rows) else None, "count": COUNT, "langs": list(LANGS), "looks": LOOKS,
            "sets": {k: s for k, s in SETS.items() if k in have}, "ideas": [w for w in IDEAS if find(shown, "", w)]}


# ---------------------------------------------------------------- the admin
@router.get("/admin/maker/templates")
def admin_list(kind: str = Query("", max_length=24), q: str = Query("", max_length=60), start: int = Query(0, ge=0, le=100_000), a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    off = hidden(db); rows = find(ALL, kind, q)
    return {"items": [{**item(t), "on": t["id"] not in off} for t in rows[start:start + PAGE]], "total": len(rows), "all": len(ALL), "hidden": len(off),
            "next": start + PAGE if start + PAGE < len(rows) else None, "page": PAGE, "sets": SETS}

class ShowIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=500); on: bool

@router.put("/admin/maker/templates")
def admin_show(b: ShowIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    if bad := [x for x in b.ids if x not in IDS]: raise HTTPException(422, f"No such design: {bad[0][:40]}")
    row = kv_lock(db, "settings", "designLibrary", {"hidden": []}); now = hidden(db); now = now - set(b.ids) if b.on else now | set(b.ids)
    row.value = {"hidden": sorted(now)}
    audit(db, a.handle, "maker.templates", f"{'shown' if b.on else 'hidden'}: {', '.join(b.ids[:10])}{f' and {len(b.ids) - 10} more' if len(b.ids) > 10 else ''}"); db.commit()
    return {"hidden": len(now), "all": len(ALL)}
