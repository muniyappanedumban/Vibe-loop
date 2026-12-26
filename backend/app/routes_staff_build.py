"""26 Dec (owner OK six gaps): staff see the app version and server kind at the bottom of Settings, so a phone report
names the exact build. Everyone else gets 404, and so does everybody while the staffBuild switch is OFF."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .perms import STAFF_ROLES

router = APIRouter()


@router.get("/me/build")
def my_build(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .config import IS_PROD
    if (u.role or "") not in STAFF_ROLES or feature(db, u, "staffBuild") is not True: raise HTTPException(404, "Not found")
    from .main import app
    return {"server": app.version, "environment": "live" if IS_PROD else "test", "role": u.role}
