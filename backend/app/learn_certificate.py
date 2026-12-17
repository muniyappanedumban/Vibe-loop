"""A certificate for a finished course of Learn Route (RAJI text, row M11; release 23; switch learnRouteCertificate, OFF).

The course belongs to whoever gives it, so a person sends their proof (a photo or PDF), staff look at it, and only then a number is given. The words say exactly that
and no more: LoopVib saw the proof. Skill journeys and the trails in Glow have no certificate, as before. The number is checked where the internship numbers are:
GET /certificates/{no} (internships.py), which never shows the person's name or the proof.

  GET    /learn-route/certificates                 my own
  POST   /learn-route/listings/{id}/certificate    ask: 1 to 3 private files of mine; again only after a no
  DELETE /learn-route/listings/{id}/certificate    take back a request that waits
  GET    /learn-route/certificates/{id}/pdf        the paper, once staff said yes
  GET    /admin/learn-route/certificates           the desk · POST .../{uid}/{id} {decision, reason}: yes, no, or take back one that was given
KV ("learncert", "<uid>:<listing>"), erased and exported with the person. The proof opens for staff through its case only (media_cases.py)."""
import base64, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import internships as I, models as M, routes_learn_route as LR
from .perms import perm
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .routes_learn_route_more import _one, _part
from .security import audit, current_user

KEY, NS = "learnRouteCertificate", "learncert"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop2", "normal", ["learnRoute"])
router = APIRouter(tags=["learn-route"])
STAFF = perm("content")
SAYS = "LoopVib looked at a proof that this course was finished. The course is given by its provider, not by LoopVib."


def _mine(r: M.KV) -> dict:
    v = r.value; return {"id": r.key.split(":", 1)[1], "course": v["course"], "status": v["status"], "note": v.get("note") or "", "at": v["at"], **({"certificate": v["no"], "givenAt": v["givenAt"]} if v["status"] == "yes" else {})}


@router.get("/learn-route/certificates")
def mine(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _part(req, db, u, KEY)
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{u.id}:%")).limit(300)); return {"items": sorted((_mine(r) for r in rows), key=lambda x: -x["at"])}


class AskIn(BaseModel): evidence: list[str] = Field(min_length=1, max_length=3)

@router.post("/learn-route/listings/{lid}/certificate")
def ask(lid: str, b: AskIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import client_ip, enforce
    from .routes_uploads import media_for
    _part(req, db, u, KEY); l = _one(db, u, lid)
    for url in b.evidence:
        f = media_for(db, url)
        if not url.startswith("/media/") or not f or f.owner_id != u.id: raise HTTPException(400, "The proof must be your own photo or PDF")
        if f.public: raise HTTPException(400, "The proof must be a private file, not one used in a post")
    r = kv_lock(db, NS, f"{u.id}:{l['id']}", {}); s = (r.value or {}).get("status")
    if s == "waiting": raise HTTPException(409, "Your proof is already being looked at")
    if s == "yes": raise HTTPException(409, "You already have this certificate")
    enforce("appeal", "learncert:" + u.id, ip=client_ip(req))      # only what really reaches the desk counts
    r.value = {"status": "waiting", "course": l["name"], "evidence": b.evidence, "at": M.now_ms()}
    audit(db, u.handle, "learnRoute.certificate_ask", l["id"]); db.commit(); return _mine(r)


@router.delete("/learn-route/listings/{lid}/certificate")
def take_back(lid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    LR._open(req, db, u); r = db.get(M.KV, (NS, f"{u.id}:{lid[:40]}"), with_for_update=True)      # also while the certificates are off: it is their own file
    if not r or r.value["status"] != "waiting": raise HTTPException(404, "Nothing is waiting")
    db.delete(r); db.commit(); return {"ok": True}


@router.get("/learn-route/certificates/{lid}/pdf")
def paper(lid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .call_summary import draw_pdf
    _part(req, db, u, KEY); r = db.get(M.KV, (NS, f"{u.id}:{lid[:40]}")); v = (r.value if r else None) or {}
    if v.get("status") != "yes": raise HTTPException(404, "Not found")
    day = time.strftime("%d %B %Y", time.gmtime(v["givenAt"] / 1000 + 19800))
    raw = draw_pdf("Course certificate", [("title", "Course certificate"), ("head", v["name"]), ("text", f"finished the course {v['course']}."), ("text", f"Checked on {day}"), ("text", f"Number {v['no']}"), ("small", SAYS), ("small", "Anybody can check the number on LoopVib.")])
    return {"pdf": base64.b64encode(raw).decode()}


# ---------------- staff ----------------
@router.get("/admin/learn-route/certificates")
def desk(status: Literal["waiting", "yes", "no", "back"] = "waiting", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == status).limit(500)):
        uid, lid = r.key.split(":", 1); p = db.get(M.User, uid)
        if p: out.append({**_mine(r), "userId": uid, "handle": p.handle, "name": p.name, "evidence": r.value.get("evidence") or [], "by": r.value.get("by")})
    return {"items": sorted(out, key=lambda x: x["at"])}


class DecideIn(BaseModel): decision: Literal["yes", "no", "back"]; reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/learn-route/certificates/{uid}/{lid}")
def decide(uid: str, lid: str, b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if uid == a.id: raise HTTPException(403, "You can't decide about your own proof")
    r = db.get(M.KV, (NS, f"{uid}:{lid[:40]}"), with_for_update=True, populate_existing=True); p = db.get(M.User, uid); v = dict((r.value if r else None) or {})
    if not p or v.get("status") != ("yes" if b.decision == "back" else "waiting"): raise HTTPException(409, "This one is already decided")
    now, why = M.now_ms(), b.reason.strip(); v.update(status=b.decision, by=a.handle, note="" if b.decision == "yes" else why)
    if b.decision == "yes": v.update(no=I._certificate(db, uid, lid[:40], "LRN", v["course"]), name=p.name or p.handle, givenAt=now); title, text = "Your course certificate is ready", v["course"]
    elif b.decision == "no": title, text = "We couldn't accept your proof", f"{v['course']}: {why}"
    else:
        if c := db.get(M.KV, (I.CERT, v.pop("no"))): db.delete(c)
        title, text = "A course certificate was taken back", f"{v['course']}: {why}"
    r.value = v; db.add(M.Notice(user_id=uid, kind="system", title=title, body=text)); audit(db, a.handle, f"learnRoute.certificate_{b.decision}", f"{p.handle} {lid[:40]}: {why}"[:500]); db.commit()
    return _mine(r)
