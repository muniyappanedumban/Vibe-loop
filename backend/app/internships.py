"""R78 §5 internship programme (vibeloop2). features.internships (r78_rewards.KEYS, OFF; master AND per mode): every member route 404 while OFF.

Top winners may be OFFERED a chance to apply. Winning never guarantees an internship or a job: selection is by people, after interviews.
A programme exists only when staff create it with a real partner (company or mentor) named: the owner arranges partners (open decision 2).

  GET    /internships                         open programmes, if I may apply (a verified winner record, 18+), with my application status
  POST   /internships/{pid}/apply  {consent}   apply with my saved winner details (PUT /me/r78/details): name, location, skills, profession.
                                               Contact stays where it is (encrypted, staff read audited: POST /admin/r78/details/{uid}).
  GET    /me/internships                      my applications, their status and history
  DELETE /me/internships/{pid}                withdraw (while not decided)
  Staff (users.write; list: users): PUT /admin/internships/{pid} (create/edit a programme, partner required),
         GET /admin/internships, GET /admin/internships/{pid}/applications,
         POST /admin/internships/{pid}/applications/{uid} {status, note}: applied → screening → interview → selected | declined;
         selected → completed (a certificate number is issued). Every step is audited and kept in the application's history.
KV (no new table): ns "intprog" key <pid>; ns "intapp" key "<uid>:<pid>" (erased with the person: erase_extra BY_PERSON)."""
import re, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

PROG, APP, CERT = "intprog", "intapp", "intcert"
ID = re.compile(r"^[a-z0-9-]{3,40}$")
CONSENT = "int-1"
NOTE = "Applying never guarantees an internship or a job: people choose, after interviews. A copy of the details you applied with stays with your application until you withdraw or delete your account."
NEXT = {"applied": {"screening", "declined"}, "screening": {"interview", "declined"}, "interview": {"selected", "declined"},
        "selected": {"completed", "declined"}, "declined": set(), "withdrawn": set(), "completed": set()}


def _on(db: Session, u: M.User):
    from .r78_rewards import on
    if not on(db, u, "internships"): raise HTTPException(404, "Not available")


def _gate(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _on(db, u)      # OFF: 404 before the body is read


router = APIRouter(tags=["internships"], dependencies=[Depends(_gate)])
staff = APIRouter(tags=["internships-admin"])


def _kv(db: Session, ns: str, key: str, lock: bool = False):
    r = db.get(M.KV, (ns, key), with_for_update=lock); return r if r and isinstance(r.value, dict) else None


def _eligible(db: Session, u: M.User) -> bool:
    """A verified winner record (r78_rewards, staff-made) and a confirmed adult."""
    from .r78_rewards import may_share
    return may_share(db, u)


def _prog_json(pid: str, v: dict) -> dict:
    return {"id": pid, "title": v["title"], "partner": v["partner"], "about": v.get("about", ""), "seats": v.get("seats"), "closesAt": v.get("closesAt"), "open": bool(v.get("open")), "note": NOTE}


def _open(v: dict, now: int) -> bool: return bool(v.get("open")) and (v.get("closesAt") or 0) > now


def _app_json(pid: str, v: dict, staff: bool = False) -> dict:
    """The member sees each step's status and time only; who took it and the staff note stay with staff (vibeloop5 MED-1)."""
    hist = v.get("history", []) if staff else [{"status": h.get("status"), "at": h.get("at")} for h in v.get("history", [])]
    return {"programme": pid, "status": v["status"], "at": v["at"], "history": hist, "certificate": v.get("certificate"), "note": NOTE}


@router.get("/internships")
def programmes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    now = M.now_ms(); ok = _eligible(db, u)
    mine = {r.key.split(":", 1)[1]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == APP, M.KV.key.startswith(f"{u.id}:", autoescape=True)))}
    items = [{**_prog_json(r.key, r.value), "applied": (mine.get(r.key) or {}).get("status")}
             for r in db.scalars(select(M.KV).where(M.KV.ns == PROG).limit(200)) if isinstance(r.value, dict) and _open(r.value, now)]
    return {"eligible": ok, "items": items if ok else [], "note": NOTE}


class ApplyIn(BaseModel): consent: bool


@router.post("/internships/{pid}/apply")
def apply(pid: str, b: ApplyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not b.consent: raise HTTPException(400, "Please agree to share your details with LoopVib staff for this programme")
    if not _eligible(db, u): raise HTTPException(403, "Internship applications are offered to verified winners (18+)")
    p = _kv(db, PROG, pid)
    if not p or not _open(p.value, M.now_ms()): raise HTTPException(404, "Programme not found")
    prof = _kv(db, "r78prof", u.id)
    if not prof: raise HTTPException(409, "Save your details first (name, location, skills, contact)")
    key = f"{u.id}:{pid}"; old = _kv(db, APP, key, lock=True)
    if old and old.value.get("status") not in ("withdrawn",): raise HTTPException(409, "You've already applied")
    now = M.now_ms(); pv = prof.value
    v = {"status": "applied", "at": now, "consentAt": now, "consentVersion": CONSENT,
         "profile": {k: pv.get(k) for k in ("name", "location", "skills", "profession")}, "history": [{"status": "applied", "at": now}]}
    db.merge(M.KV(ns=APP, key=key, value=v)); audit(db, u.handle, "internship.apply", pid); db.commit()
    return _app_json(pid, v)


@router.get("/me/internships")
def my_applications(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == APP, M.KV.key.startswith(f"{u.id}:", autoescape=True)).limit(100))
    return {"items": [_app_json(r.key.split(":", 1)[1], r.value) for r in rows if isinstance(r.value, dict)], "note": NOTE}


@router.delete("/me/internships/{pid}")
def withdraw(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _kv(db, APP, f"{u.id}:{pid}", lock=True)
    if not r: raise HTTPException(404, "No application")
    if r.value["status"] in ("selected", "completed", "declined", "withdrawn"): raise HTTPException(409, "This application is already decided")
    now = M.now_ms(); v = {**r.value, "status": "withdrawn", "history": [*r.value.get("history", []), {"status": "withdrawn", "at": now}]}
    r.value = v; audit(db, u.handle, "internship.withdraw", pid); db.commit(); return _app_json(pid, v)


def _certificate(db: Session, uid: str, pid: str, kind: str = "INT", name: str = "") -> str:
    """A unique, checkable number: 64 random bits, kept in ns "intcert" (erased with the person) so GET /certificates/{no} can verify it."""
    from sqlalchemy.dialects.postgresql import insert
    for _ in range(5):
        no = f"VL-{kind}-{secrets.token_hex(8).upper()}"
        if db.execute(insert(M.KV).values(ns=CERT, key=no, value={"uid": uid, "pid": pid, "at": M.now_ms(), **({"name": name} if name else {})}).on_conflict_do_nothing(index_elements=["ns", "key"]).returning(M.KV.key)).first():
            return no
    raise HTTPException(503, "Try again")


public = APIRouter(tags=["internships-public"])


from .ratelimit import ip_limit


@public.get("/certificates/{no}", dependencies=[Depends(ip_limit("cert_verify"))])
def verify(no: str, db: Session = Depends(get_db)):
    """Anyone may check a certificate number: programme, partner and date only (never the person's name or contact)."""
    if not re.fullmatch(r"VL-(INT|LRN|GDE)-[0-9A-F]{16}", no or ""): raise HTTPException(404, "Not a LoopVib certificate")
    c = _kv(db, CERT, no)
    if not c: raise HTTPException(404, "Not a LoopVib certificate")
    if no.startswith("VL-GDE-"):      # every guide of a section finished (learn_done.py)
        from .learn_done import SAYS as _G
        return {"certificate": no, "valid": True, "programme": c.value.get("name"), "partner": "LoopVib", "completedAt": c.value["at"], "about": _G}
    if no.startswith("VL-LRN-"):      # a finished Learn Route course (learn_certificate.py)
        from .learn_certificate import SAYS
        return {"certificate": no, "valid": True, "programme": c.value.get("name"), "partner": None, "completedAt": c.value["at"], "about": SAYS}
    p = _kv(db, PROG, c.value["pid"])
    return {"certificate": no, "valid": True, "programme": (p.value["title"] if p else None), "partner": (p.value["partner"] if p else None), "completedAt": c.value["at"]}


# ---------- staff ----------
class ProgIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); partner: str = Field(min_length=2, max_length=120)
    about: str = Field(default="", max_length=4000); seats: int | None = Field(default=None, ge=1, le=1000)
    closesAt: int = Field(gt=0); open: bool = False


@staff.put("/admin/internships/{pid}")
def put_programme(pid: str, b: ProgIn, a: M.User = Depends(perm("users.write")), db: Session = Depends(get_db)):
    if not ID.match(pid): raise HTTPException(400, "Programme id: 3–40 of a-z, 0-9, -")
    old = _kv(db, PROG, pid, lock=True)
    v = {"title": b.title.strip(), "partner": b.partner.strip(), "about": b.about, "seats": b.seats, "closesAt": b.closesAt, "open": b.open, "by": a.handle, "at": M.now_ms(),
         "taken": int((old.value.get("taken") if old else 0) or 0)}   # an edit keeps the count of seats given
    db.merge(M.KV(ns=PROG, key=pid, value=v)); audit(db, a.handle, "internship.programme", f"{pid} partner={v['partner']} open={b.open}"); db.commit()
    return _prog_json(pid, v)


@staff.get("/admin/internships")
def all_programmes(a: M.User = Depends(perm("users")), db: Session = Depends(get_db)):
    return {"items": [_prog_json(r.key, r.value) for r in db.scalars(select(M.KV).where(M.KV.ns == PROG).limit(500)) if isinstance(r.value, dict)]}


@staff.get("/admin/internships/{pid}/applications")
def applications(pid: str, a: M.User = Depends(perm("users")), db: Session = Depends(get_db)):
    if not _kv(db, PROG, pid): raise HTTPException(404, "Programme not found")
    from .staff_security import outside_zones, staff_zones
    out = []; z = staff_zones(db, a)
    for r in db.scalars(select(M.KV).where(M.KV.ns == APP, M.KV.key.endswith(f":{pid}", autoescape=True)).limit(2000)):
        if z and outside_zones(db, z, r.key.split(":", 1)[0]): continue
        if isinstance(r.value, dict): out.append({"userId": r.key.split(":", 1)[0], "profile": r.value.get("profile"), **_app_json(pid, r.value, staff=True)})
    return {"items": out}


class StepIn(BaseModel): status: Literal["screening", "interview", "selected", "declined", "completed"]; note: str = Field(min_length=3, max_length=500)


@staff.post("/admin/internships/{pid}/applications/{uid}")
def step(pid: str, uid: str, b: StepIn, a: M.User = Depends(perm("users.write")), db: Session = Depends(get_db)):
    r = _kv(db, APP, f"{uid}:{pid}", lock=True)
    if not r: raise HTTPException(404, "No such application")
    cur = r.value["status"]
    if b.status not in NEXT.get(cur, set()): raise HTTPException(409, f"From {cur} the next step can't be {b.status}")
    p = _kv(db, PROG, pid, lock=True)                       # the programme row: selections are counted one at a time
    taken = int((p.value.get("taken") if p else 0) or 0)        # a counter on the locked programme row (scale: never a scan of every application)
    if b.status == "selected" and p and p.value.get("seats") and taken >= p.value["seats"]: raise HTTPException(409, "All seats of this programme are filled")
    if p and b.status == "selected": p.value = {**p.value, "taken": taken + 1}
    if p and b.status == "declined" and cur == "selected": p.value = {**p.value, "taken": max(0, taken - 1)}
    now = M.now_ms(); v = {**r.value, "status": b.status, "history": [*r.value.get("history", []), {"status": b.status, "at": now, "by": a.handle, "note": b.note.strip()}]}
    if b.status == "completed": v["certificate"] = _certificate(db, uid, pid)
    r.value = v; audit(db, a.handle, "internship.step", f"{uid} {pid} {cur}->{b.status}: {b.note.strip()[:200]}")
    from .v2common import chat_notice
    chat_notice(db, uid, "internship", "Your internship application", f"Status: {b.status}", "Internships", {"id": pid}); db.commit()
    return _app_json(pid, v)
