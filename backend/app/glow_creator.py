"""Glow gaps batch 3 (tab vibeloop7): creators and viewers. Each switch OFF.

  features.mediaKit       L1548 GET /me/media-kit: a creator's own numbers to share with brands (followers, Drops and views of 30 days, best
                          formats, top Drops, public link). Adults only (a brand must not be pointed at a minor). Computed, nothing stored.
  features.loopRules      L1618 different rules per Loop: GET/PUT /loops/{id}/rules {note, anonymous, textRequired}. KV "loop_rules" key <loop id>
                          value {owner, ...}: erased with the owner (erase_extra BY_OWNER), in their download (export_kv GIVEN "=owner").
                          main.py react() asks check_reaction().
  features.viewerSurvey   L1542 "Was this worth your time?" POST /posts/{pid}/worth {yes}. KV "worth_ask" key "<pid>:<uid>" {yes, at}: erased with the
                          person and with the Drop (BY_PERSON, BY_POST), in the person's download. Ranking reads it only through the weight
                          ranking.weights.satisfaction, 0 until staff set one (counted per Drop, never per person).
  features.contactNotes   L1699 a private nickname, note and colour for a person: GET/PUT/DELETE /me/contacts/{uid}/note. KV "contact_note" key
                          "<uid>:<target>": only the writer ever reads it; erased with either person (BY_PERSON), in the writer's download.
  features.spokenSearch   L1592 GET /glow/spoken?q=: public video Drops whose saved captions say the words."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, Integer
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter(tags=["glow-creator"])
SWITCHES = ("mediaKit", "loopRules", "viewerSurvey", "contactNotes", "spokenSearch")
for _k in SWITCHES:
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop7", "normal", [])
RULES, WORTH, NOTE = "loop_rules", "worth_ask", "contact_note"
DAY = 86_400_000

def _feature(db: Session, u: M.User | None, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def _on(db: Session, u: M.User, k: str):
    if not _feature(db, u, k): raise HTTPException(404, "Not found")

# ---------- Media kit ----------
@router.get("/me/media-kit")
def media_kit(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "mediaKit")
    from .adult import is_known_adult
    if not is_known_adult(u): raise HTTPException(403, "A media kit is for adults")
    since = M.now_ms() - 30 * DAY
    followers = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id)) or 0
    ps = list(db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", M.Post.at >= since)))  # noqa: E712
    ids = [p.id for p in ps]
    rc = dict(db.execute(select(M.PostReaction.post_id, func.count()).where(M.PostReaction.post_id.in_(ids)).group_by(M.PostReaction.post_id)).all()) if ids else {}
    views = sum(p.views or 0 for p in ps); by: dict = {}
    for p in ps:
        k = p.media_kind or p.kind; s = by.setdefault(k, [0, 0]); s[0] += 1; s[1] += p.views or 0
    top = sorted(ps, key=lambda p: (-(p.views or 0), -rc.get(p.id, 0), p.id))[:3]
    from .public_site import _visible_user
    site = __import__("os").environ.get("PUBLIC_SITE_URL", "").rstrip("/")
    return {"name": u.name, "handle": u.handle, "followers": followers, "drops30": len(ps), "views30": views, "avgViews": round(views / len(ps)) if ps else 0,
            "reactions30": sum(rc.values()), "formats": sorted(({"format": k, "drops": n, "avgViews": round(v / n)} for k, (n, v) in by.items()), key=lambda x: -x["avgViews"]),
            "top": [{"id": p.id, "kind": p.kind, "text": (p.text or "")[:80], "views": p.views or 0, "reactions": rc.get(p.id, 0)} for p in top],
            "link": f"{site}/@{u.handle.lstrip('@')}" if site and _visible_user(u) else None, "note": "Your own public Drops of the last 30 days. Nothing about your followers is in it."}

# ---------- Loop rules ----------
class RulesIn(BaseModel):
    note: str = Field(default="", max_length=500); anonymous: bool = True; textRequired: bool = False

def rules_of(db: Session, loop_id: str) -> dict | None:
    r = db.get(M.KV, (RULES, loop_id)); return r.value if r and isinstance(r.value, dict) else None

@router.get("/loops/{loop_id}/rules")
def get_rules(loop_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "loopRules"); l = db.get(M.Loop, loop_id[:40])
    from .routes_loop_extras import inside
    if not l or (l.owner_id != u.id and not inside(db, l, u.id)): raise HTTPException(404, "Loop not found")
    v = rules_of(db, l.id) or {}
    return {"note": v.get("note", ""), "anonymous": v.get("anonymous", True) is not False, "textRequired": v.get("textRequired") is True}

@router.put("/loops/{loop_id}/rules")
def put_rules(loop_id: str, b: RulesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "loopRules"); l = db.get(M.Loop, loop_id[:40])
    if not l or l.owner_id != u.id: raise HTTPException(404, "Loop not found")
    if b.note.strip():
        from .safety_rules import check; check(db, u, "glow", b.note, [], "post")
    db.merge(M.KV(ns=RULES, key=l.id, value={"owner": u.id, "note": b.note.strip(), "anonymous": b.anonymous, "textRequired": b.textRequired, "at": M.now_ms()})); db.commit()
    return get_rules(l.id, u, db)

def check_reaction(db: Session, u: M.User, l: M.Loop, anonymous: bool, text: str) -> None:
    """main.py react(): the Loop's own rules, only while loopRules is on."""
    if not _feature(db, u, "loopRules"): return
    v = rules_of(db, l.id)
    if not v: return
    if anonymous and v.get("anonymous") is False: raise HTTPException(400, "This Loop asks for reactions with your name")
    if v.get("textRequired") is True and not (text or "").strip(): raise HTTPException(400, "This Loop asks for a few words with each reaction")

# ---------- Viewer survey ----------
class WorthIn(BaseModel): yes: bool

@router.post("/posts/{pid}/worth")
def worth(pid: str, b: WorthIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "viewerSurvey")
    from .routes_feed import viewable_post
    p = viewable_post(db, pid[:40], u)
    if p.author_id == u.id: raise HTTPException(400, "Not for your own Drops")
    db.merge(M.KV(ns=WORTH, key=f"{p.id}:{u.id}", value={"yes": b.yes, "at": M.now_ms()})); db.commit(); return {"ok": True}

def satisfaction(db: Session, ids: list[str]) -> dict[str, float]:
    """Per Drop: the share of people who said yes, once at least 3 answered (else nothing). One grouped query."""
    if not ids: return {}
    part = func.split_part(M.KV.key, ":", 1); yes = func.sum(func.cast(M.KV.value["yes"].as_boolean(), Integer))
    rows = db.execute(select(part, func.count(), yes).where(M.KV.ns == WORTH, part.in_(ids)).group_by(part)).all()
    return {i: (y or 0) / n for i, n, y in rows if n >= 3}

# ---------- Contact notes ----------
class NoteIn(BaseModel):
    nick: str = Field(default="", max_length=40); note: str = Field(default="", max_length=500); color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")

def _target(db: Session, u: M.User, uid: str) -> M.User:
    t = db.get(M.User, uid[:40])
    if not t or t.id == u.id: raise HTTPException(404, "User not found")
    return t

@router.get("/me/contacts/{uid}/note")
def get_note(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "contactNotes"); t = _target(db, u, uid); r = db.get(M.KV, (NOTE, f"{u.id}:{t.id}")); v = r.value if r else {}
    return {"nick": v.get("nick", ""), "note": v.get("note", ""), "color": v.get("color")}

@router.put("/me/contacts/{uid}/note")
def put_note(uid: str, b: NoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "contactNotes"); t = _target(db, u, uid)
    if not (b.nick.strip() or b.note.strip() or b.color): raise HTTPException(400, "Write a nickname, a note or pick a colour")
    db.merge(M.KV(ns=NOTE, key=f"{u.id}:{t.id}", value={"nick": b.nick.strip(), "note": b.note.strip(), "color": b.color, "at": M.now_ms()})); db.commit()
    return get_note(t.id, u, db)

@router.delete("/me/contacts/{uid}/note")
def del_note(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "contactNotes")
    if r := db.get(M.KV, (NOTE, f"{u.id}:{uid[:40]}")): db.delete(r); db.commit()
    return {"ok": True}

# ---------- Spoken-word search ----------
@router.get("/glow/spoken")
def spoken(q: str = Query(..., min_length=3, max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "spokenSearch")
    from .routes_search2 import open_to
    from .leaving import away_sql
    from .glow_lists import _show
    words = q.strip().lower()
    rows = db.scalars(select(M.Post).where(M.Post.edit.is_not(None), M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public",  # noqa: E712
                                           M.Post.author_id.in_(open_to(u)), away_sql(M.Post.author_id, u.id)).order_by(M.Post.at.desc()).limit(500))
    hit = [p.id for p in rows if any(words in str((c or {}).get("text", "")).lower() for c in ((p.edit or {}).get("captions") or []) if isinstance(c, dict))]
    return {"q": q, "searched": "newest 500 captioned Drops", "items": _show(db, u, hit)}
