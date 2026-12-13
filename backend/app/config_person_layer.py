"""R67 per-person settings: read one person's layer so the admin can edit it without wiping what is already there (vibeloop5, 13 Dec).
Writing stays where it was: PUT /admin/config/user:<id> or a draft + publish (routes_config). A person's layer can only turn things OFF."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M, config_resolver as R, settings_guard as SG
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["config"])


@router.get("/admin/config-person/{uid}")
def person_layer(uid: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    t = db.get(M.User, uid[:40])
    if not t: raise HTTPException(404, "No such person")
    r = db.get(M.KV, (R.USER_NS, t.id)); layer = r.value if r and isinstance(r.value, dict) else None
    audit(db, a.handle, "config.user_layer_view", t.id); db.commit()
    return {"userId": t.id, "handle": t.handle, "layer": layer or {}, "exists": layer is not None, "tag": SG.tag(layer)}
