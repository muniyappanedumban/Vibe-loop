"""Version pairs (owner 21 Dec "all ok and conform": preview idea 7; features.versionPairs, OFF, admin + per-person).
The author of a video Drop gives it a second title and/or cover moment. For 24 hours every other viewer is shown A or B, always the same one
(a fixed split by who they are), and the author sees the real counts from post_views: viewers, average seconds watched, watched to the end.
Then the author keeps one; B kept means the Drop's own text and cover change. Cover A/B voting inside a Loop is routes_loop_extras: not this.
KV ("vpair", <post id>) {b: {text?, coverAt?}, at, until}."""
import hashlib
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .models_signals import PostView
from .security import audit, current_user

BASE["features"].setdefault("versionPairs", False); META["versionPairs"] = ("glow", "vibeloop2", "low", [])
router = APIRouter(tags=["version-pairs"])
NS, DAY = "vpair", 86_400_000


def _on(db: Session, u: M.User | None) -> None:
    from .realtime import feature
    if feature(db, u, "versionPairs") is not True: raise HTTPException(404, "Not available")


def side(viewer_id: str, pid: str) -> str:
    """A or B for this viewer and this Drop, always the same. Pure."""
    return "b" if hashlib.sha256(f"vpair:{pid}:{viewer_id}".encode()).digest()[0] & 1 else "a"


def shown(db: Session, d: dict, p: M.Post, me: M.User) -> dict:
    """post_json's last step: B's title or cover for viewers on side B while the pair runs. The author always sees their own A."""
    if me is None or me.id == p.author_id or p.media_kind != "video" or side(me.id, p.id) != "b": return d
    from .realtime import feature
    if feature(db, None, "versionPairs") is not True: return d          # OFF: not even a lookup
    r = db.get(M.KV, (NS, p.id)); v = (r.value if r else None) or {}
    if not v or v.get("until", 0) < M.now_ms(): return d
    b = v.get("b") or {}
    if b.get("text"): d = {**d, "text": b["text"]}
    if b.get("coverAt") is not None and isinstance(d.get("edit"), dict): d = {**d, "edit": {**d["edit"], "coverAt": b["coverAt"]}}
    return d


def _mine(db: Session, u: M.User, pid: str) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    if p.media_kind != "video": raise HTTPException(400, "Version pairs are for videos")
    return p


class PairIn(BaseModel): text: str | None = Field(default=None, min_length=1, max_length=300); coverAt: float | None = Field(default=None, ge=0, le=7200)


@router.put("/posts/{pid}/pair")
def start(pid: str, b: PairIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); p = _mine(db, u, pid)
    if b.text is None and b.coverAt is None: raise HTTPException(400, "Give a second title or a cover moment")
    now = M.now_ms(); r = kv_lock(db, NS, p.id, {})
    r.value = {"b": b.model_dump(exclude_none=True), "at": now, "until": now + DAY}; audit(db, u.handle, "post.pair", p.id); db.commit()
    return r.value


@router.get("/posts/{pid}/pair")
def result(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Real counts only, from post_views since the pair began; the author's own views are left out."""
    _on(db, u); p = _mine(db, u, pid); r = db.get(M.KV, (NS, p.id)); v = (r.value if r else None) or {}
    if not v: return {"running": False}
    rows = db.execute(select(PostView.viewer_id, PostView.watch_ms, PostView.completed).where(
        PostView.post_id == p.id, PostView.last_at >= v["at"], PostView.viewer_id != u.id).limit(200_000)).all()
    agg = {k: {"viewers": set(), "ms": 0, "done": 0} for k in ("a", "b")}
    for vid, ms, done in rows:
        a = agg[side(vid, p.id)]; a["viewers"].add(vid); a["ms"] += int(ms or 0); a["done"] += 1 if done else 0
    out = {k: {"viewers": len(x["viewers"]), "avgSec": round(x["ms"] / 1000 / len(x["viewers"]), 1) if x["viewers"] else 0, "toEnd": x["done"]} for k, x in agg.items()}
    return {"running": v["until"] >= M.now_ms(), "until": v["until"], "a": {"text": p.text, **out["a"]}, "b": {**v["b"], **out["b"]}}


class KeepIn(BaseModel): side: str = Field(pattern="^(a|b)$")


@router.post("/posts/{pid}/pair/keep")
def keep(pid: str, b: KeepIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); p = _mine(db, u, pid); r = db.get(M.KV, (NS, p.id))
    if not r: raise HTTPException(404, "No pair on this video")
    if b.side == "b":
        v = r.value.get("b") or {}
        if v.get("text"): p.text = v["text"]
        if v.get("coverAt") is not None: p.edit = {**(p.edit or {}), "coverAt": v["coverAt"]}; flag_modified(p, "edit")
    db.delete(r); audit(db, u.handle, "post.pair.keep", f"{p.id} {b.side}"); db.commit(); return {"ok": True, "kept": b.side}
