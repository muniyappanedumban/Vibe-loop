"""CAT10K admin: entire / module / section / single on-off per app (global, Hush, Glow) with audit + emergency kill."""
import json
from fastapi import APIRouter, Depends, Body, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as C
from .security import audit
from .perms import perm

router = APIRouter()
STAFF = perm("config")

def _bump(db):
    from .routes_config import bump; bump(db)

@router.get("/catalog10k/public")
def public(db: Session = Depends(get_db)): return C.public(db)

@router.get("/admin/catalog10k")
def summary(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .edit_tag import tag
    return {**C.summary(db), "tag": tag(C.state(db))}      # UX 56: a change made from an older view is refused

@router.get("/admin/catalog10k/section/{skey}")
def section(skey: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return {"items": C.section_items(db, skey)}

@router.get("/admin/catalog10k/item/{iid}")
def one(iid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    st = C.state(db); return {**C.item(iid), "chain": C.chain(iid), "on": {app: C.enabled(st, iid, app) for app in ("hush", "glow")}}

@router.put("/admin/catalog10k/switch")
def put_switches(body: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """body: {"changes": [{"key": "M001"|"M001.A02"|"00023"|"*", "app": "global"|"hush"|"glow", "on": true|false|null}], "reason": "..."}.
    Turning the whole catalogue ("*") off needs confirm="EMERGENCY"."""
    ch = body.get("changes")
    if not isinstance(ch, list) or not 1 <= len(ch) <= 1000: raise HTTPException(400, "changes: 1-1000 items")
    if any(c.get("key") == "*" and c.get("on") is False for c in ch) and body.get("confirm") != "EMERGENCY":
        raise HTTPException(400, "Turning the entire catalogue off needs confirm=EMERGENCY")
    st = C.state(db)
    if body.get("was"):
        from .edit_tag import check; check(str(body["was"])[:20], st, "catalogue")
    for c in ch:
        on = c.get("on")
        if on not in (True, False, None): raise HTTPException(400, "on must be true, false or null")
        C.set_switch(st, str(c.get("key", "")), str(c.get("app", "")), on)
    C.save(db, st); _bump(db)
    audit(db, a.id, "catalog10k.switch", json.dumps({"changes": ch, "reason": (body.get("reason") or "")[:300]})[:4000])
    db.commit(); return C.public(db)

@router.delete("/admin/catalog10k/switch")
def reset_all(confirm: str = "", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if confirm != "RESET": raise HTTPException(400, "confirm=RESET")
    C.save(db, {}); _bump(db); audit(db, a.id, "catalog10k.reset", ""); db.commit(); return C.public(db)
