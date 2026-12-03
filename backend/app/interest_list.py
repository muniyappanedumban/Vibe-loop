"""The interests people choose from, edited by staff without an app update (R114 port of interests.py, 7a0fdc288, without its tables; features.interestList, OFF: the list in the code).
GET/PUT /admin/interests {interests: [name]}. An interest that is taken off isn't offered any more; who has it keeps it and can save their list. Left out: a list per Hush and Glow, levels, categories."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .perms import perm
from .security import audit

router = APIRouter(tags=["interests"])
BASE["features"].setdefault("interestList", False); META["interestList"] = ("glow", "vibeloop2", "normal", [])
NS, KEY = "interests", "list"

def on(db: Session) -> bool: return resolve(db, None)["features"].get("interestList") is True

def names(db: Session) -> list[str]:
    from .routes_onboarding import INTERESTS
    r = db.get(M.KV, (NS, KEY)) if on(db) else None; v = r.value if r else None
    return list(v) if isinstance(v, list) and v and all(isinstance(x, str) for x in v) else INTERESTS

def for_ads(u: M.User) -> set[str]:
    """What ads may match, in small letters: only interests of the list in the code. One that staff added (it could be an illness, a religion, a caste, a party) never aims an ad at anybody."""
    from .routes_onboarding import INTERESTS
    return {str(x).lower() for x in ((u.social or {}).get("interests") or [])} & {x.lower() for x in INTERESTS}

class ListIn(BaseModel): interests: list[str] = Field(min_length=5, max_length=60)

@router.get("/admin/interests")
def get_list(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return {"on": on(db), "interests": names(db)}

@router.put("/admin/interests")
def put_list(b: ListIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    new = [" ".join(x.split()) for x in b.interests]
    if any(not 2 <= len(x) <= 30 or any(c in x for c in "<>@#") for x in new) or len({x.lower() for x in new}) != len(new): raise HTTPException(400, "Each interest once, 2 to 30 characters, without < > @ #")
    kv_put(db, NS, KEY, new); audit(db, a.handle, "interests.list", ", ".join(new)[:300]); db.commit(); return {"on": True, "interests": new}
