"""Glow gaps L1617 and L1613 (tab vibeloop7's rows, built by vibeloop4 with their OK, 5 Dec). Both are the creator's own and private.

L1617 Loop vs previous Loop (features.loopCompare, OFF)
  GET /loops/{lid}/vs-previous: this Loop next to the owner's Loop opened just before it, the same numbers for both: Loop Score and
  release mark, reactions counted, each kind (share / for me / needs work / skip) and members. The score and the counted reactions
  come from score.py, the same rules as the release gate, so nothing new is counted. Never who reacted: counts only.

L1613 Learning Archive (features.learningArchive, OFF; needs creatorMemory)
  When the owner archives a Loop whose score didn't reach its release mark, it goes by itself into their private creator memory
  (routes_creator_tools, /me/creator-memory) as a "failed" entry, with the plain reasons of loop_why. Once per Loop. Nothing is
  deleted or hidden from anybody: it is a note in the owner's own list, which they can remove like any other entry."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("loopCompare", False); META["loopCompare"] = ("glow", "vibeloop4", "normal", [])
BASE["features"].setdefault("learningArchive", False); META["learningArchive"] = ("glow", "vibeloop4", "normal", ["creatorMemory"])
router = APIRouter()
KINDS = ("share", "forme", "work", "skip")


def numbers(db: Session, l: M.Loop) -> dict:
    from .score import counted, loop_score
    rs = db.scalars(select(M.Reaction).where(M.Reaction.loop_id == l.id)).all(); c = counted(l, rs)
    return {"id": l.id, "title": l.title, "openedAt": l.opened_at, "status": l.status, "score": loop_score(l, rs), "minScore": l.min_score,
            "counted": len(c), "kinds": {k: sum(r.kind == k for r in c) for k in KINDS}, "members": len(l.members or [])}


@router.get("/loops/{lid}/vs-previous")
def vs_previous(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "loopCompare") is not True: raise HTTPException(404, "Not available")
    l = db.get(M.Loop, lid[:40])
    if not l or l.owner_id != u.id: raise HTTPException(404, "Loop not found")          # the creator's own Loop only
    prev = db.scalar(select(M.Loop).where(M.Loop.owner_id == u.id, M.Loop.id != l.id, M.Loop.demo == False, M.Loop.opened_at < l.opened_at)  # noqa: E712
                     .order_by(M.Loop.opened_at.desc()).limit(1))
    now = numbers(db, l)
    if not prev: return {"loop": now, "previous": None, "note": "This is your first Loop: there is nothing to compare it with yet."}
    before = numbers(db, prev)
    change = None if now["score"] is None or before["score"] is None else now["score"] - before["score"]
    return {"loop": now, "previous": before, "scoreChange": change}


def on_archive(db: Session, u: M.User, l: M.Loop) -> bool:
    """main.py patch_loop, after a Loop is archived. True when an entry was added. Never raises: archiving always works
    (a savepoint: a failure here leaves the archive's own transaction as it was)."""
    sp = db.begin_nested()
    try:
        added = _add(db, u, l)
        sp.commit(); return added
    except Exception:
        sp.rollback()
        import logging; logging.getLogger(__name__).warning("learning archive skipped for %s", l.id, exc_info=True); return False


def _add(db: Session, u: M.User, l: M.Loop) -> bool:
    from .realtime import feature
    if feature(db, u, "learningArchive") is not True or feature(db, u, "creatorMemory") is not True: return False
    from .loop_why import reasons
    rs = db.scalars(select(M.Reaction).where(M.Reaction.loop_id == l.id)).all(); why = reasons(l, rs)
    if l.min_score is None or (why["score"] is not None and why["score"] >= l.min_score): return False   # no mark, or it passed: not a failure
    from .routes_creator_tools import _items
    row, items = _items(db, f"memory:{u.id}")
    if any(x.get("loopId") == l.id for x in items) or len(items) >= 1000: return False   # once per Loop; a full memory is left as it is
    text = " ".join((l.title or "A Loop").split())[:500]
    reason = (" ".join(why["reasons"]) or (l.fail_reason or "It didn't reach its release mark."))[:500]
    row.value = {"items": [*items, {"id": M.nid("cm"), "kind": "failed", "text": text, "reason": " ".join(reason.split()), "neverRepeat": False,
                                    "postId": None, "loopId": l.id, "auto": True, "at": M.now_ms()}]}
    return True
