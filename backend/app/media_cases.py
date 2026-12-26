"""Files of a case (evidence, support attachments, company and personal proofs). They never get a signed link: it would open for whoever finds it in a log or a history. Each is streamed
through its case: the same permission as the case's own answer, the file must stand in THAT case and belong to whoever put it there. Never stored by a cache, never a redirect to S3.
  GET /me/case-files/ticket/{id}/{name}       the reporter (also what staff attached; not internal notes)
  GET /me/case-files/org/{id}/{name}          the workspace's owner and admins
  GET /admin/case-files/ticket|org|person/{id}/{name}, course|special/{person}/{id}/{name}     staff with the desk's own permission; each opening is audited
The person who uploaded a file also opens it as its owner (/media/{name} with the sign-in)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import STAFF_ROLES, perm
from .security import audit, current_user

router = APIRouter()
NF = lambda: HTTPException(404, "Not found")   # one answer for every reason


def _name(x) -> str | None:
    from .routes_media import NAME_RE
    return x[7:] if isinstance(x, str) and x.startswith("/media/") and NAME_RE.match(x[7:]) else None


def _in(xs, name: str) -> bool: return isinstance(xs, list) and any(_name(x) == name for x in xs)


def _staffs(db: Session, uid: str) -> bool: u = db.get(M.User, uid); return u is not None and u.role in STAFF_ROLES


def _ticket(db: Session, t: M.Ticket | None, f: M.MediaFile, name: str, internal: bool) -> bool:
    if t is None: return False
    if f.owner_id == t.reporter_id and _in(t.evidence, name): return True
    for h in t.history or []:
        if not isinstance(h, dict) or not _in(h.get("attachments"), name) or (h.get("internal") and not internal): continue
        if f.owner_id == t.reporter_id if h.get("from") == "user" else _staffs(db, f.owner_id): return True
    return False


def _proof(v, name: str) -> bool: return isinstance(v, dict) and _in(v.get("evidence"), name)


def _answer(f: M.MediaFile, name: str):
    import os
    from fastapi.responses import FileResponse, StreamingResponse
    from . import routes_media as RM, storage
    path = storage.inside(RM.MEDIA_DIR, name)
    if path is None: raise NF()
    hdr = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox", "Cross-Origin-Resource-Policy": "same-site"}
    if f.kind not in ("image", "video"): hdr["Content-Disposition"] = 'attachment; filename="file"'
    def bucket():
        got = storage.open_stream(name) if storage.is_s3() else None
        if not got: raise NF()
        return StreamingResponse(got[0], media_type=f.mime, headers={**hdr, "Content-Length": str(got[1])})
    if not os.path.isfile(path): return bucket()
    return RM.DiskOrBucket(path, bucket, media_type=f.mime, headers=hdr) if storage.is_s3() else FileResponse(path, media_type=f.mime, headers=hdr)


def _file(db: Session, name: str) -> M.MediaFile:
    from .routes_media import NAME_RE
    mt = NAME_RE.match(name); f = db.get(M.MediaFile, mt.group(1)) if mt else None
    if f is None or f.view_once: raise NF()
    return f


@router.get("/me/case-files/ticket/{tid}/{name}")
def mine(tid: str, name: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    f = _file(db, name); t = db.get(M.Ticket, tid)
    if t is None or t.reporter_id != u.id or f.scan_status != "clean" or not _ticket(db, t, f, name, internal=False): raise NF()
    return _answer(f, name)


@router.get("/me/case-files/org/{oid}/{name}")
def my_org_proof(oid: str, name: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import routes_org as RO
    f = _file(db, name)
    try: adv, org, role = RO.my_org(db, u)
    except HTTPException: raise NF()
    if adv.id != oid or role not in RO.MANAGE or f.scan_status != "clean" or f.owner_id != adv.owner_id or not _proof(org.get("verification"), name): raise NF()
    return _answer(f, name)


def _staff(kind: str, ok):
    """ok(db, case, file, name). Held and blocked files too: staff decide about them."""
    def read(cid: str, name: str, a: M.User, db: Session):
        f = _file(db, name)
        if not ok(db, cid, f, name): raise NF()
        audit(db, a.handle, "media.case_view", f"{kind}:{cid} {f.id}"); db.commit(); return _answer(f, name)
    return read


def _org_ok(db: Session, oid: str, f: M.MediaFile, name: str) -> bool:
    from . import models_ads as A
    adv, k = db.get(A.Advertiser, oid), db.get(M.KV, ("org", oid)); v = k.value if k and isinstance(k.value, dict) else {}
    if __import__("app.business_page", fromlist=["taken_file"]).taken_file(db, oid, name): return True      # a page staff took down: kept for the appeal
    return adv is not None and f.owner_id == adv.owner_id and _proof(v.get("verification"), name)


def _person_ok(db: Session, uid: str, f: M.MediaFile, name: str) -> bool:
    k = db.get(M.KV, ("pro_verify", uid)); return f.owner_id == uid and _proof(k.value if k else None, name)


_of_ticket = _staff("ticket", lambda db, tid, f, name: _ticket(db, db.get(M.Ticket, tid), f, name, internal=True))
_of_org, _of_person = _staff("org", _org_ok), _staff("person", _person_ok)


@router.get("/admin/case-files/ticket/{cid}/{name}")
def admin_ticket(cid: str, name: str, a: M.User = Depends(perm("support")), db: Session = Depends(get_db)): return _of_ticket(cid, name, a, db)
def _report_ok(db: Session, rid: str, f: M.MediaFile, name: str) -> bool:
    from .report_desk import content
    r = db.get(M.Report, rid)
    if r is None: return False
    if _in(content(db, r.target)["media"], name): return True
    own = db.get(M.KV, ("report_proof", rid))      # the pictures the person added to their report (proofKeeper, safety_more.py)
    return own is not None and f.owner_id == r.reporter_id and f.id in (own.value or {}).get("media", [])

@router.get("/admin/case-files/report/{cid}/{name}")
def admin_report(cid: str, name: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)): return _staff("report", _report_ok)(cid, name, a, db)
@router.get("/admin/case-files/org/{cid}/{name}")
def admin_org(cid: str, name: str, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)): return _of_org(cid, name, a, db)
@router.get("/admin/case-files/person/{cid}/{name}")
def admin_person(cid: str, name: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)): return _of_person(cid, name, a, db)
@router.get("/admin/case-files/course/{uid}/{rid}/{name}")
def admin_course(uid: str, rid: str, name: str, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    """The proof of a finished course (learn_certificate.py)."""
    return _staff("course", lambda db, cid, f, name: f.owner_id == cid.split(":")[0] and _proof(getattr(db.get(M.KV, ("learncert", cid)), "value", None), name))(f"{uid}:{rid}", name, a, db)
@router.get("/admin/case-files/bizpage/{cid}/{name}")
def admin_bizpage(cid: str, name: str, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    """The picture of a business's website page that waits for a check (biz_webpage.py)."""
    from .biz_webpage import file_ok
    return _staff("bizpage", file_ok)(cid, name, a, db)
@router.get("/admin/case-files/special/{uid}/{rid}/{name}")
def admin_special(uid: str, rid: str, name: str, a: M.User = Depends(perm("users")), db: Session = Depends(get_db)):
    """The papers of a special account (special_accounts.py)."""
    return _staff("special", lambda db, cid, f, name: f.owner_id == cid.split(":")[0] and _proof(getattr(db.get(M.KV, ("special", cid)), "value", None), name))(f"{uid}:{rid}", name, a, db)
