"""L1101 "Hook 3": ready 3-second opening hooks for Flicks (features.hookTemplates, OFF). Glow only (Hush never sees them).
Owner 26 Dec (features.openingPlan, OFF): the same list also holds what to SAY first, what the first PICTURE shows and the first SOUND, so one idea gets four openings
that belong together. kind: text (goes on the video as before) | say | picture | sound (a plan for the person; nothing of these is kept with the post).
Sits next to the creator's own hook suggestions (PRD-121 GET /me/best-openings in routes_creator_tools, the Idea Engine in the app):
those come from the creator's own best posts; these are an admin-managed starter list anyone can use.
  GET    /studio/hooks                          active templates {id, title, pattern, style, seconds: 3}
  POST   /studio/hooks/fill {id, topic}          the on-screen text with {topic} filled in (plain text, trimmed, capped)
  GET    /admin/hooks                           staff (perm "config"): every template, active or not
  POST   /admin/hooks {title, pattern, style, active?}      add
  PUT    /admin/hooks/{id} {title?, pattern?, style?, active?}   edit / deactivate (never deleted: posts may name them)
A Flick posted with a hook keeps it in post metadata canvas.hook {id, text, sec: 3} (main.py PostIn.hook); the player shows the text
over the first 3 s. Storage is KV (no migration): hooktpl "list" {"items": [...]}; seeded on first read. Every admin change is audited."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .security import current_user, audit
from .perms import perm

router = APIRouter(tags=["hook-templates"])
STAFF = perm("config")
NS, KEY = "hooktpl", "list"
STYLES = ("bold-caption", "question", "countdown", "reveal")
KINDS = ("text", "say", "picture", "sound")
BASE["features"].setdefault("openingPlan", False); META["openingPlan"] = ("glow", "vibeloop1", "normal", ["hookTemplates"])
SECONDS = 3
TEXT_MAX, TOPIC_MAX, MAX_TEMPLATES = 80, 40, 100
SEED = [
    {"id": "h1", "title": "Stop scrolling", "pattern": "Stop scrolling if you love {topic}", "style": "bold-caption"},
    {"id": "h2", "title": "Did you know", "pattern": "Did you know this about {topic}?", "style": "question"},
    {"id": "h3", "title": "Three tips", "pattern": "3 {topic} tips in 30 seconds", "style": "countdown"},
    {"id": "h4", "title": "Wait for it", "pattern": "Wait till you see this {topic}", "style": "reveal"},
    {"id": "h5", "title": "Mistake", "pattern": "The {topic} mistake almost everyone makes", "style": "bold-caption"},
    {"id": "h6", "title": "Which one", "pattern": "Which {topic} are you, 1, 2 or 3?", "style": "question"},
    {"id": "h7", "title": "Under budget", "pattern": "{topic} on a small budget, here's how", "style": "reveal"},
    {"id": "h8", "title": "Ammi's secret", "pattern": "My family's {topic} secret, finally", "style": "countdown"},
    {"id": "h9", "title": "Do this first", "pattern": "{topic}: do this first", "style": "bold-caption"},
    {"id": "h10", "title": "Not like this", "pattern": "Not like this: {topic}", "style": "reveal"},
    {"id": "s1", "kind": "say", "title": "A problem", "pattern": "If {topic} keeps going wrong for you, watch this once."},
    {"id": "s2", "kind": "say", "title": "What it costs", "pattern": "Leave {topic} like this and you will pay for it later."},
    {"id": "s3", "kind": "say", "title": "Not true", "pattern": "Everybody says this about {topic}. I tried it, and it isn't true."},
    {"id": "s4", "kind": "say", "title": "A number", "pattern": "Three small changes, and {topic} got easier."},
    {"id": "s5", "kind": "say", "title": "My own result", "pattern": "I did this with {topic} for a month. Here is what changed.", "own": True},
    {"id": "s6", "kind": "say", "title": "Then and now", "pattern": "This was my {topic} before. And this is today.", "own": True},
    {"id": "s7", "kind": "say", "title": "A small story", "pattern": "Last week {topic} went completely wrong for me.", "own": True},
    {"id": "p1", "kind": "picture", "title": "The end first", "pattern": "Show the finished {topic} first, then how you got there"},
    {"id": "p2", "kind": "picture", "title": "Very close", "pattern": "{topic} so close that people ask what it is"},
    {"id": "p3", "kind": "picture", "title": "Hands at work", "pattern": "Your hands, already busy with {topic}"},
    {"id": "p4", "kind": "picture", "title": "At its worst", "pattern": "The problem at its worst, before you touch it"},
    {"id": "p5", "kind": "picture", "title": "Two halves", "pattern": "{topic} before and after, side by side", "own": True},
    {"id": "p6", "kind": "picture", "title": "Walk in", "pattern": "Walk into the picture with {topic} in your hand"},
    {"id": "p7", "kind": "picture", "title": "Look at it", "pattern": "Look at {topic}, not at the camera"},
    {"id": "n1", "kind": "sound", "title": "The real sound", "pattern": "The real sound of {topic}, close to the microphone"},
    {"id": "n2", "kind": "sound", "title": "In the middle", "pattern": "Start in the middle of your sentence, no hello"},
    {"id": "n3", "kind": "sound", "title": "A short silence", "pattern": "One second of silence, then your first word"},
    {"id": "n4", "kind": "sound", "title": "Voice on top", "pattern": "Your voice clearly louder than the music"},
    {"id": "n5", "kind": "sound", "title": "One clap", "pattern": "One clap or knock on the first cut"},
]


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "hookTemplates"): raise HTTPException(403, "3-second hooks are turned off")


def _all(db: Session) -> list[dict]:
    r = db.get(M.KV, (NS, KEY)); new = [{"style": STYLES[0], **s, "active": True} for s in SEED]
    if not (r and isinstance(r.value, dict)): return new
    items = list(r.value.get("items") or []); have = {t["id"] for t in items}      # lines are never deleted, so one that is missing here came with a newer version
    return items + [s for s in new if s["id"] not in have]


def _save(db: Session, items: list[dict]) -> None: db.merge(M.KV(ns=NS, key=KEY, value={"items": items}))


def _clean(s: str, cap: int) -> str:
    s = re.sub(r"[<>{}]", "", re.sub(r"[\x00-\x1f\x7f]", " ", s or "")); return re.sub(r"\s+", " ", s).strip()[:cap]


def fill(pattern: str, topic: str) -> str:
    """{topic} only, filled with plain text; other braces are dropped; the result is capped."""
    t = _clean(topic, TOPIC_MAX) or "this"
    return _clean((pattern or "").replace("{topic}", t), TEXT_MAX)


def _json(t: dict) -> dict:
    return {"id": t["id"], "title": t["title"], "pattern": t["pattern"], "style": t["style"], "active": bool(t.get("active", True)), "seconds": SECONDS,
            "kind": t.get("kind") or "text", "own": bool(t.get("own"))}      # own: only true with the person's own result or story; the app says so


def active_by_id(db: Session, tid: str) -> dict | None:
    return next((t for t in _all(db) if t["id"] == tid and t.get("active", True) and (t.get("kind") or "text") == "text"), None)      # only words for the screen go on a video


@router.get("/studio/hooks")
def hooks(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .realtime import feature
    items = [_json(t) for t in _all(db) if t.get("active", True)]
    return {"items": items if feature(db, u, "openingPlan") is True else [x for x in items if x["kind"] == "text"], "seconds": SECONDS}      # off: the on-screen lines only, as before


class FillIn(BaseModel):
    id: str = Field(min_length=1, max_length=20); topic: str = Field(default="", max_length=200)


@router.post("/studio/hooks/fill")
def hook_fill(b: FillIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t = active_by_id(db, b.id)
    if not t: raise HTTPException(404, "Hook not found")
    return {"id": t["id"], "text": fill(t["pattern"], b.topic), "style": t["style"], "seconds": SECONDS}


class TplIn(BaseModel):
    title: str = Field(min_length=1, max_length=40); pattern: str = Field(min_length=1, max_length=120); style: Literal[STYLES] = STYLES[0]  # type: ignore[valid-type]
    active: bool = True; kind: Literal[KINDS] = "text"; own: bool = False  # type: ignore[valid-type]

class TplPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=40); pattern: str | None = Field(default=None, min_length=1, max_length=120)
    style: Literal[STYLES] | None = None; active: bool | None = None; own: bool | None = None  # type: ignore[valid-type]


def _check_pattern(p: str) -> str:
    p = re.sub(r"\s+", " ", "{topic}".join(re.sub(r"[<>{}\x00-\x1f\x7f]", "", x) for x in p.split("{topic}"))).strip()[:120]
    if not p: raise HTTPException(400, "The on-screen text is empty")
    return p


@router.get("/admin/hooks")
def admin_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {"items": [_json(t) for t in _all(db)], "styles": list(STYLES), "kinds": list(KINDS)}


@router.post("/admin/hooks")
def admin_add(b: TplIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    items = _all(db)
    if len(items) >= MAX_TEMPLATES: raise HTTPException(400, "Too many hook templates")
    t = {"id": M.nid("hk")[:20], "title": _clean(b.title, 40), "pattern": _check_pattern(b.pattern), "style": b.style, "active": b.active, "kind": b.kind, "own": b.own}
    _save(db, items + [t]); audit(db, a.handle, "hooks.add", f"{t['id']} {t['title']}"[:300]); db.commit(); return _json(t)


@router.put("/admin/hooks/{hid}")
def admin_edit(hid: str, b: TplPatch, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    items = _all(db); t = next((x for x in items if x["id"] == hid[:20]), None)
    if not t: raise HTTPException(404, "Hook not found")
    if b.title is not None: t["title"] = _clean(b.title, 40)
    if b.pattern is not None: t["pattern"] = _check_pattern(b.pattern)
    if b.style is not None: t["style"] = b.style
    if b.active is not None: t["active"] = b.active
    if b.own is not None: t["own"] = b.own
    _save(db, items); audit(db, a.handle, "hooks.edit", f"{t['id']} {b.model_dump(exclude_none=True)}"[:300]); db.commit(); return _json(t)
