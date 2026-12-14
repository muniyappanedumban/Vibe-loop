"""The assistant's name, version, line under the name and "what is new", set by the admin (owner 14 Dec, TRAVEL_14DEC item 8).
One source, read by the app, the admin panel, help and the landing site: GET /app-config carries it under "assistant" for whoever asks.

  GET  /admin/raji/label            what is kept: next (being released), live (what everyone else sees), and the defaults
  PUT  /admin/raji/label {name, version, line, whatsNew[]}     writes "next"; nobody sees it until the release reaches them
  POST /admin/raji/label/keep       the release is finished: "next" becomes "live" for everyone, the old "live" is kept as "before"
  POST /admin/raji/label/back       go back one version: "live" becomes "before" again, and "next" is dropped

Release: features.rajiLabel (OFF) decides who sees "next" - staff, a percentage, a state or everyone, by the feature registry's own
rollouts, holds and rollback. Everybody else sees "live". A label is words only: this module reads no model setting and writes no switch.
State: KV rji / label = {next, live, before}. Nothing about any person."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm
from .config_resolver import BASE
from .feature_registry import META
from .kvutil import kv_put

KEY = "rajiLabel"
BASE["features"].setdefault(KEY, False); META[KEY] = ("rji", "vibeloop10", "normal", [])
DEFAULT = {"name": "RAJI", "version": "1.0", "line": "Your personal agent, 24/7", "whatsNew": []}
FIELDS = ("name", "version", "line", "whatsNew")
STAFF = perm("config")
router = APIRouter(tags=["rji"])


def _row(db: Session) -> dict:
    r = db.get(M.KV, ("rji", "label"), populate_existing=True); return dict(r.value or {}) if r else {}
def _clean(v: dict | None) -> dict: return {**DEFAULT, **{k: v[k] for k in FIELDS if v and v.get(k) not in (None, "")}}

def public(db: Session, features: dict) -> dict:
    """What this viewer sees. `features` is the viewer's already-resolved list, so a release follows the registry and nothing is asked twice."""
    row = _row(db); use = row.get("next") if features.get(KEY) is True and row.get("next") else row.get("live")
    out = _clean(use); return {**out, "label": f"{out['name']} {out['version']}".strip()}


def label_for(db: Session, u: M.User | None) -> str:
    """"RAJI 1.0" as this person sees it, for answers the server labels itself."""
    from .config_resolver import resolve
    return public(db, resolve(db, u)["features"] if u is not None else {})["label"]


class LabelIn(BaseModel):
    name: str = Field(min_length=1, max_length=20); version: str = Field(min_length=1, max_length=12, pattern=r"^[0-9A-Za-z][0-9A-Za-z. -]*$")
    line: str = Field(default="", max_length=80); whatsNew: list[str] = Field(default_factory=list, max_length=8)
    @field_validator("name", "line")
    @classmethod
    def _plain(cls, v: str) -> str:
        v = " ".join(v.split())
        if any(c in v for c in "<>{}"): raise ValueError("plain words only")
        return v
    @field_validator("whatsNew")
    @classmethod
    def _lines(cls, v: list[str]) -> list[str]:
        out = [" ".join(x.split()) for x in v if x and x.strip()]
        if any(len(x) > 140 or any(c in x for c in "<>{}") for x in out): raise ValueError("each line is plain words, 140 letters at most")
        return out

def _view(db: Session) -> dict:
    row = _row(db)
    return {"next": row.get("next"), "live": _clean(row.get("live")), "before": row.get("before"), "defaults": DEFAULT, "switchKey": KEY, "fields": list(FIELDS),
            "note": "People in the release see \"next\"; everyone else sees \"live\". Changing these words changes no switch and no model."}

@router.get("/admin/raji/label")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return _view(db)

@router.put("/admin/raji/label")
def admin_put(b: LabelIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .system_voice import impersonates
    if (x := impersonates(b.line, b.name, "")) and x.lower() != b.name.lower(): raise HTTPException(400, f"The assistant can't be named as {x}")
    row = _row(db); new = b.model_dump()
    row["next"] = None if new == _clean(row.get("live")) else new      # the same words as live are not a release: nothing is "being released"
    kv_put(db, "rji", "label", row)
    audit(db, a.handle, "raji.label.next", f"{b.name} {b.version}"); db.commit(); return _view(db)

@router.post("/admin/raji/label/keep")
def admin_keep(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    row = _row(db)
    if not row.get("next"): raise HTTPException(409, "There is no new label to keep")
    row = {"live": row["next"], "before": row.get("live") or dict(DEFAULT), "next": None}; kv_put(db, "rji", "label", row)
    audit(db, a.handle, "raji.label.keep", f"{row['live']['name']} {row['live']['version']}"); db.commit(); return _view(db)

@router.post("/admin/raji/label/back")
def admin_back(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    row = _row(db)
    if row.get("next"): row = {**row, "next": None}; what = "dropped the new label"      # a release in progress: stop it first, "live" was never touched
    elif row.get("before"): row = {"live": row["before"], "before": None, "next": None}; what = "went back one version"
    else: raise HTTPException(409, "There is no earlier label to go back to")
    kv_put(db, "rji", "label", row); audit(db, a.handle, "raji.label.back", what); db.commit(); return {**_view(db), "did": what}
