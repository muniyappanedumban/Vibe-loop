"""One small store for the staff settings of the ads parts of 26 Dec (ads_free, ads_who, ads_taglines, ads_links, ads_order).
KV adsets/<name> = {v: version, value, log: [{v, by, at, reason, was}]}. A save names the version its editor opened: somebody else saved meanwhile = refused, nothing lost.
Every save needs a reason, is audited, and the last KEEP values stay readable, so an earlier one can be put back by hand."""
from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .security import audit

NS, KEEP = "adsets", 30


class Saved(BaseModel):
    reason: str = Field(min_length=5, max_length=300)
    version: int = Field(ge=0)      # the one the page showed


def _row(db: Session, name: str) -> dict:
    r = db.get(M.KV, (NS, name)); return r.value if r and isinstance(r.value, dict) else {}

def load(db: Session, name: str, default: dict) -> dict:
    """The settings in force: what staff saved over the defaults, so a new setting has its default until somebody changes it."""
    v = _row(db, name).get("value"); return {**default, **(v if isinstance(v, dict) else {})}

def page(db: Session, name: str, default: dict) -> dict:
    r = _row(db, name); return {"settings": load(db, name, default), "version": r.get("v", 0), "history": [{k: x.get(k) for k in ("v", "by", "at", "reason", "was")} for x in reversed(r.get("log") or [])]}

def save(db: Session, a: M.User, name: str, default: dict, value: dict, b: Saved) -> dict:
    from .kvutil import kv_lock
    r = kv_lock(db, NS, name); cur = dict(r.value or {})
    if cur.get("v", 0) != b.version:
        by = (cur.get("log") or [{}])[-1].get("by") or "Somebody"; db.rollback()
        raise HTTPException(409, f"{by} changed this meanwhile. Open the page again; nothing of yours was saved")
    n = b.version + 1; was = {**default, **(cur.get("value") or {})}
    r.value = {"v": n, "value": value, "log": [*(cur.get("log") or []), {"v": n, "by": a.handle, "at": M.now_ms(), "reason": b.reason.strip(), "was": was}][-KEEP:]}
    changed = ", ".join(f"{k}: {was.get(k)} -> {value.get(k)}" for k in value if was.get(k) != value.get(k))
    audit(db, a.handle, f"ads.{name}", f"{b.reason.strip()} · {changed}"[:900]); db.commit(); return page(db, name, default)
