"""Safety ideas (owner 21 Dec "all ok", preview DKUGhKpF), each behind its own switch, all OFF:
  proofKeeper  POST /reports/{rid}/shots {media:[ids]}   up to 5 of MY OWN uploaded pictures added to MY report; staff see them on the report.
               GET /admin/reports/{rid}/shots (staff, perm moderation)
  safeWord     POST /me/sos {note}   the app sends this when the person types their own safe word (the word stays on the phone, the server
               never reads chats for it). Their trusted contacts (trusted_contacts.py) get an urgent notice. At most one per 10 minutes.
  fakeSignals  GET /admin/accounts/{uid}/signals (staff)   plain facts that often go with fake accounts: age of the account, picture or not,
               follows in the first day, open reports, posts. A guide for staff; nothing is decided or blocked by it."""
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .perms import perm
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META

router = APIRouter(tags=["safety-more"])
for _k, _risk in (("proofKeeper", "safety"), ("safeWord", "safety"), ("fakeSignals", "safety")):
    _BASE["features"].setdefault(_k, False); _META[_k] = ("both", "vibeloop3", _risk, [])
MOD = perm("moderation")


def _on(db, u, k):
    from .realtime import feature
    if feature(db, u, k) is not True: raise HTTPException(404, "Not available")


class ProofIn(BaseModel):
    media: list[str] = Field(min_length=1, max_length=5)


@router.post("/reports/{rid}/shots")
def add_proof(rid: str, b: ProofIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "proofKeeper"); r = db.get(M.Report, rid)
    b.media = [m.split("?")[0].rsplit("/", 1)[-1].split(".")[0] for m in b.media]   # an id or the app's /media/<id>.<ext> url
    if not r or r.reporter_id != u.id: raise HTTPException(404, "Report not found")
    files = db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(b.media))).all()
    if len(files) != len(set(b.media)) or any(f.owner_id != u.id or f.kind != "image" for f in files): raise HTTPException(400, "Only your own pictures can be added")
    row = db.get(M.KV, ("report_proof", rid)); have = list(row.value.get("media", [])) if row else []
    media = list(dict.fromkeys(have + b.media))[:5]
    if row: row.value = {"media": media}
    else: db.add(M.KV(ns="report_proof", key=rid, value={"media": media}))
    db.commit(); return {"media": media}


ENDING = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}      # the four kinds of picture an upload can be

@router.get("/admin/reports/{rid}/shots")
def see_proof(rid: str, db: Session = Depends(get_db), a=Depends(MOD)):
    """files: what to open with GET /admin/case-files/report/{rid}/{file} (media_cases.py). Staff with zones see only the reports of their zones, as on the report itself."""
    from .staff_security import report_in_zones, staff_zones
    if (z := staff_zones(db, a)) and not db.scalar(select(M.Report.id).where(M.Report.id == rid, report_in_zones(z))): raise HTTPException(404, "Report not found")
    row = db.get(M.KV, ("report_proof", rid)); ids = row.value.get("media", []) if row else []
    kind = {f.id: f.mime for f in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(ids or [""])))}
    return {"media": ids, "files": [f"{i}.{ENDING.get(kind[i], 'jpg')}" for i in ids if i in kind]}


class SosIn(BaseModel):
    note: str = Field(default="", max_length=140)


@router.post("/me/sos")
def sos(b: SosIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "safeWord")
    last = db.get(M.KV, ("sos", u.id)); now = int(time.time() * 1000)
    if last and now - last.value.get("at", 0) < 600_000: return {"sent": 0, "again": True}
    t = db.get(M.KV, ("trusted", u.id)); ids = (t.value.get("ids") if t else []) or []
    if not ids: raise HTTPException(409, "Add trusted contacts first")
    for c in ids:
        db.add(M.Notice(user_id=c, kind="account", title=f"@{u.handle} may need help", body=(b.note.strip() or "They used their safe word. Try to reach them now."), route="Profile", params={"id": u.id}))
    if last: last.value = {"at": now}
    else: db.add(M.KV(ns="sos", key=u.id, value={"at": now}))
    db.commit(); return {"sent": len(ids)}


@router.get("/admin/accounts/{uid}/signals")
def signals(uid: str, db: Session = Depends(get_db), a=Depends(MOD)):
    from .realtime import feature
    if feature(db, None, "fakeSignals") is not True: raise HTTPException(404, "Not available")
    x = db.get(M.User, uid)
    if not x: raise HTTPException(404, "No such account")
    born = int(x.created_at or 0); day = born + 86_400_000
    follows1 = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.user_id == uid, M.Edge.kind == "follow", M.Edge.at <= day)) or 0
    reports = db.scalar(select(func.count()).select_from(M.Report).where(M.Report.target == uid, M.Report.status == "open")) or 0
    posts = db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == uid)) or 0
    days = max(0, (int(time.time() * 1000) - born) // 86_400_000); pic = bool(x.avatar_social or x.avatar_chat)
    facts = [("New account (under 7 days)", days < 7), ("No profile picture", not pic), ("Followed 100+ people on day one", follows1 >= 100), ("Open reports", reports > 0), ("No posts", posts == 0)]
    return {"days": days, "followsDayOne": follows1, "openReports": reports, "posts": posts, "picture": pic,
            "facts": [{"fact": f, "yes": y} for f, y in facts], "note": "Facts for staff to weigh; nothing is decided by them."}
