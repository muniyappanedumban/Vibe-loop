"""R176 item 35 (plan step 1): a business's notices for the Ads Manager app and website. Business notices are stored against the
owner (Notice kind "business", as they have been since R169); the whole business reads the same list, through the same role check
as the rest of /business (biz_access RULES: campaigns.read). Behind adsManager (the /business/* switch), so nothing changes while OFF.

  GET  /business/notifications?before=&beforeId=&limit=   {items: [{id, kind, title, body, at, read, route}], nextBefore, nextBeforeId}
       paging is on (at, id): pass both nextBefore and nextBeforeId back as before and beforeId
  POST /business/notifications/{id}/read          {ok, id}
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["business-notices"])


def _json(n: M.Notice) -> dict:
    return {"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "at": n.at, "read": bool(n.read), "route": n.route}


@router.get("/business/notifications")
def list_business_notices(before: int | None = Query(None, ge=0), beforeId: str | None = Query(None, max_length=40),
                          limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Keyset paging on (at, id): notices that share a millisecond are never skipped (bg vibeloop8)."""
    from .routes_advertisers import my_adv
    from sqlalchemy import and_, or_
    adv = my_adv(db, u)
    q = select(M.Notice).where(M.Notice.user_id == adv.owner_id, M.Notice.kind == "business")
    if before is not None:
        q = q.where(or_(M.Notice.at < before, and_(M.Notice.at == before, M.Notice.id < beforeId))) if beforeId else q.where(M.Notice.at < before)
    rows = db.scalars(q.order_by(M.Notice.at.desc(), M.Notice.id.desc()).limit(limit + 1)).all()
    more = len(rows) > limit; last = rows[limit - 1] if more else None
    return {"items": [_json(n) for n in rows[:limit]], "nextBefore": last.at if last else None, "nextBeforeId": last.id if last else None}


@router.post("/business/notifications/{nid}/read")
def mark_read(nid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    adv = my_adv(db, u)
    n = db.get(M.Notice, nid)
    if not n or n.user_id != adv.owner_id or n.kind != "business": raise HTTPException(404, "Not found")
    n.read = True; db.commit()
    return {"ok": True, "id": nid}
