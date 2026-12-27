"""Website extras the owner said yes to on 22 Dec ("admin control based"). Each has its own switch, OFF:

  landingCounter    the people count on the home page. It is rounded down to whole thousands and hidden below 1,000.
                    It is never live per person and never a rating. Suspended and erased accounts are not counted.
  landingLanguages  a language picker on the website. It lists only languages staff marked reviewed
                    (texts "languages.reviewed", e.g. "ta,hi"). The words come from texts "<code>:<key>" a native speaker wrote;
                    any key without one stays English. No machine translation.
  landingStories    the /stories page with real creator stories staff typed in (texts "stories": one per line,
                    "Name | story"). Nothing is invented and nothing is shown while the list is empty.
The picker and the stories run in the landing pages, which read look.live and look.texts. This module only answers the count.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db

router = APIRouter()


@router.get("/public/member-count")
def member_count(db: Session = Depends(get_db)):
    from .public_discover import on
    if not on(db, "landingCounter"): raise HTTPException(404, "Not found")
    from .leaving import gone_ids
    n = db.scalar(select(func.count()).select_from(M.User).where(M.User.id.not_in(gone_ids()))) or 0      # accounts that are suspended or erased are not people on LoopVib
    return {"members": (n // 1000) * 1000 if n >= 1000 else None}
