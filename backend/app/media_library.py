"""R179 Media Library, server side (features.mediaLibrary, OFF): one list of the person's own media and the media they received in
chats, from the tables that already exist (media_files, media_grants, convs); no new table. Saved Drops stay /me/library/saved and
downloads are the device's own list (app: lib/downloads.ts).

  GET /me/media-library?section=created|received&kind=image|video|audio|file&cursor=N
      → {items: [{id, url, kind, name, size, at, from?, convId?}], nextCursor}

Every item opens through /media/{name} with all of its own checks (routes_media.serve); this list only says what exists, it never
widens who may open what. Left out on purpose: sealed (end-to-end) chat files, which open only inside their chat; view-once media;
anything held for or failed its safety scan; and, for received, a sender who is blocked either way, leaving, deactivated, suspended or
erased (leaving.away_sql plus the suspended/erased check of leaving.gone_for)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
from .feature_registry import META
from .security import current_user

router = APIRouter(tags=["media-library"])
# R179's three app switches, all OFF (names agreed with bg vibeloop5, who builds the admin side): the in-app player, the Downloads
# screen (keeping files on this device) and the Media Library (this list and its screen)
for _k in ("inAppPlayer", "downloadManager", "mediaLibrary"):
    BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop7", "normal", []))
PAGE = 40


def _url(mf: M.MediaFile) -> str:
    from .routes_ad_creatives import media_url
    return media_url(mf)


def _item(mf: M.MediaFile, **extra) -> dict:
    return {"id": mf.id, "url": _url(mf), "kind": mf.kind, "name": mf.name, "size": mf.size, "at": mf.at, **extra}


@router.get("/me/media-library")
def media_library(section: Literal["created", "received"] = "created", kind: Literal["image", "video", "audio", "file"] | None = None,
                  cursor: int = Query(0, ge=0, le=100_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "mediaLibrary") is not True: raise HTTPException(404, "Not available")
    F = M.MediaFile
    shown = (F.kind != "sealed", F.view_once == False, F.scan_status == "clean")  # noqa: E712
    if section == "created":
        from .wm_copy import own_files      # a copy made for saving is not something the person made
        q = select(F).where(F.owner_id == u.id, own_files(), *shown)
        if kind: q = q.where(F.kind == kind)
        rows = db.scalars(q.order_by(F.at.desc(), F.id).offset(cursor).limit(PAGE + 1)).all()
        items = [_item(m) for m in rows[:PAGE]]
    else:
        from .leaving import away_sql
        G, C, U = M.MediaGrant, M.Conv, M.User
        q = (select(F, G.conv_id, U.handle).join(G, G.media_id == F.id).join(C, C.id == G.conv_id).join(U, U.id == F.owner_id)
             .where(M.has_member(C.members, u.id), F.owner_id != u.id, *shown, away_sql(F.owner_id, u.id),
                    U.suspended == False, U.settings["deletedAt"].as_string().is_(None)))  # noqa: E712
        if kind: q = q.where(F.kind == kind)
        rows = db.execute(q.order_by(G.at.desc(), F.id).offset(cursor).limit(PAGE + 1)).all()
        items = [_item(m, **{"from": h, "convId": cid}) for m, cid, h in rows[:PAGE]]
    return {"items": items, "nextCursor": cursor + PAGE if len(rows) > PAGE else None}
