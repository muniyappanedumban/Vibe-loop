"""The people who work for the owner's brands (module 44, owner, 17 Dec 2026; features.employees, OFF).

A person says yes in writing first. Until then only who was asked, for which brand and which job is kept. They can take the yes back at any time:
their days, shifts, leave, tasks, notes and emergency contact are deleted at once; pay records and expenses that were agreed stay, because the books need them,
and the page says so before they say yes.

  person:  GET /me/work, POST /me/work/{id}/yes | no | take-back | tap | ask, PUT /me/work/{id}/contact, POST /me/work/records/{id}/cancel | done
  staff:   GET /admin/team, /admin/team/{id}, POST /admin/team/invite, PUT /admin/team/{id}, POST /admin/team/{id}/left | records, POST /admin/team/records/{id}/decide      (staff_people)
           GET /admin/team-pay, POST /admin/team/{id}/pay                                                                                                          (finance)

No salary is paid here and no money moves: a pay record is what staff typed. Nobody decides about themselves. Attendance is a tap by the person, without a place.
No points and no ranking of people. Pay and the emergency contact are sealed in the database."""
import datetime as dt, json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import JSON, BigInteger, CheckConstraint, ForeignKey, Index, String, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M, people_groups as PG
from .config_resolver import BASE
from .crypto_store import decrypt, encrypt
from .db import Base, get_db
from .feature_registry import META
from .own_apps import ROWS
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user
from .v2common import find_by_handle

KEY, VERSION = "employees", "work-1"
BASE["features"].setdefault(KEY, False); META.setdefault(KEY, ("core", "vibeloop9", "normal", []))
router = APIRouter(tags=["team"]); OURS = "loopvib"; IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); DAY_MS = 86_400_000
WORDS = ("I allow the brand I work for to keep my job, place of work, joining date, attendance, shifts, leave, tasks, expenses and pay records in LoopVib, to run my work. "
         "Only the staff who look after the team, and finance for pay, can open them. I can take this back here at any time. Then everything is deleted, "
         "except pay records and expenses that were already agreed, which the accounts must keep.")
KEPT = ("pay", "expense")        # what stays after somebody takes their yes back: only agreed expenses
TYPED = ("shift", "task", "note"); ASKED = ("leave", "expense")


class Employee(Base):
    __tablename__ = "employees"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("emp")); user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    brand: Mapped[str] = mapped_column(String(40)); job: Mapped[str] = mapped_column(String(80)); state: Mapped[str] = mapped_column(String(12), default="invited")
    number: Mapped[str | None] = mapped_column(String(30)); department: Mapped[str] = mapped_column(String(80), default=""); branch: Mapped[str] = mapped_column(String(80), default="")
    place: Mapped[str] = mapped_column(String(120), default=""); manager_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), index=True); joined: Mapped[str] = mapped_column(String(10), default="")
    sealed: Mapped[str | None] = mapped_column("contact_enc", String(2000)); consent: Mapped[str | None] = mapped_column(String(20)); consent_at: Mapped[int | None] = mapped_column(BigInteger); taken_back_at: Mapped[int | None] = mapped_column(BigInteger)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); left_at: Mapped[int | None] = mapped_column(BigInteger)
    __table_args__ = (UniqueConstraint("user_id", "brand", name="uq_employees_once"), UniqueConstraint("brand", "number", name="uq_employees_number"), Index("ix_employees_brand_state", "brand", "state"),
                      CheckConstraint("state IN ('invited','working','paused','left','taken_back')", name="ck_employees_state"),
                      CheckConstraint("state NOT IN ('working','paused') OR consent_at IS NOT NULL", name="ck_employees_yes"))

class WorkRecord(Base):
    """A day, a shift, leave, an expense, a task, a note or a month of pay."""
    __tablename__ = "employee_records"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("ewr")); employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(10)); day: Mapped[str] = mapped_column(String(10)); once: Mapped[str | None] = mapped_column(String(20)); state: Mapped[str] = mapped_column(String(12), default="open")
    data: Mapped[dict] = mapped_column(JSON, default=dict); sealed: Mapped[str | None] = mapped_column("data_enc", String(2000)); by_id: Mapped[str | None] = mapped_column(String(40)); decided_by: Mapped[str | None] = mapped_column(String(40))
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); decided_at: Mapped[int | None] = mapped_column(BigInteger)
    __table_args__ = (UniqueConstraint("employee_id", "kind", "once", name="uq_employee_records_once"), Index("ix_employee_records_who", "employee_id", "kind", "day"))


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return u is not None and feature(db, u, "employees") is True
def need(db: Session, u: M.User) -> None:
    if not on(db, u): raise HTTPException(404, "Not available")
def brands() -> dict[str, str]:
    out = {OURS: "LoopVib"}
    for r in ROWS: out.setdefault(r["app"], r["name"])      # the first row of an app is the app itself
    return out
def today() -> str: return dt.datetime.now(IST).date().isoformat()
def date_ok(s: str) -> str:
    try: return dt.date.fromisoformat(s).isoformat()
    except ValueError: raise HTTPException(400, "Use a date like 2026-12-17")
def _mine(db: Session, u: M.User, eid: str, states=("working",)) -> Employee:
    e = db.get(Employee, eid, with_for_update=True, populate_existing=True)
    if not e or e.user_id != u.id: raise HTTPException(404, "Not found")
    if e.state not in states: raise HTTPException(409, "This isn't open any more")
    return e
def _row(db: Session, eid: str) -> Employee:
    e = db.get(Employee, eid, with_for_update=True, populate_existing=True)
    if not e: raise HTTPException(404, "Not found")
    return e
def _tell(db: Session, uid: str, title: str, body: str) -> None: db.add(M.Notice(user_id=uid, kind="system", title=title, body=body, route="MyWork", params={}))

def record_json(r: WorkRecord) -> dict:
    d = json.loads(decrypt(r.sealed) or "{}") if r.sealed else (r.data or {})
    if "bill" in d: d = {**d, "bill": True}      # never the name of the file
    return {"id": r.id, "kind": r.kind, "day": r.day, "state": r.state, **d, "at": r.at, "decidedAt": r.decided_at}
def person_json(db: Session, e: Employee, u: M.User | None = None) -> dict:
    u = u or db.get(M.User, e.user_id)
    base = {"id": e.id, "userId": e.user_id, "name": u.name if u else "", "handle": u.handle if u else "", "brand": e.brand, "brandName": brands().get(e.brand, e.brand), "job": e.job, "state": e.state, "at": e.at}
    if e.consent_at is None or e.state in ("taken_back",): return base
    return {**base, "number": e.number, "department": e.department, "branch": e.branch, "place": e.place, "managerId": e.manager_id, "joined": e.joined, "allowedAt": e.consent_at, "leftAt": e.left_at}
def records(db: Session, eid: str, kinds=None, limit: int = 200) -> list[dict]:
    q = select(WorkRecord).where(WorkRecord.employee_id == eid).order_by(WorkRecord.day.desc(), WorkRecord.at.desc()).limit(limit)
    return [record_json(r) for r in db.scalars(q.where(WorkRecord.kind.in_(kinds)) if kinds else q)]


def _groups(db: Session, uid: str) -> list[str]:
    """For people_groups: the brands somebody works for now. Only after their own yes; nothing while the switch is off for them."""
    return list(db.scalars(select(Employee.brand).where(Employee.user_id == uid, Employee.state == "working"))) if on(db, db.get(M.User, uid)) else []
PG.register("employee", "People who work for us", _groups, lambda db, q: [{"id": k, "name": n} for k, n in brands().items() if q.lower() in n.lower()])


# ---------------------------------------------------------------- the person
W = write_limit("work")
def mine(db: Session, u: M.User, limit: int = 200) -> list[dict]:
    """Everything kept about one person, readable. Also what the download of their data gets."""
    return [{**person_json(db, e, u), "contact": json.loads(decrypt(e.sealed) or "null") if e.sealed else None, "records": records(db, e.id, limit=limit)}
            for e in db.scalars(select(Employee).where(Employee.user_id == u.id).order_by(Employee.at))]
@router.get("/me/work")
def my_work(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What is kept about me, all of it, also after the switch is off: somebody must always be able to look and to take their yes back."""
    items = mine(db, u)
    if not items: need(db, u)
    return {"on": on(db, u), "words": WORDS, "version": VERSION, "noMoney": "No salary is paid here. Pay records are only what your brand typed.", "items": items}

class YesIn(BaseModel): agree: Literal[True]; version: str = Field(max_length=20)
@router.post("/me/work/{eid}/yes")
def say_yes(eid: str, b: YesIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    from .adult import need_adult
    need(db, u); need_adult(u, "This is for adults (18+)"); e = _mine(db, u, eid, ("invited",))
    if b.version != VERSION: raise HTTPException(409, "The words have changed. Please read them again")
    e.state, e.consent, e.consent_at, e.taken_back_at = "working", VERSION, M.now_ms(), None; audit(db, u.handle, "team.yes", f"{e.id} {VERSION}"); db.commit()
    return person_json(db, e, u)
@router.post("/me/work/{eid}/no")
def say_no(eid: str, u: M.User = Depends(W), db: Session = Depends(get_db)):
    e = _mine(db, u, eid, ("invited",)); db.delete(e); audit(db, u.handle, "team.no", e.brand); db.commit(); return {"ok": True}

def drop_bills(db: Session, rows) -> None:
    from .trust import _rm
    for r in rows:
        if (r.data or {}).get("bill"): _rm(r.data["bill"]["blob"])
def erase(db: Session, uid: str) -> None:
    """Before the account goes: the pictures of the bills. The rows go with the account."""
    drop_bills(db, db.scalars(select(WorkRecord).join(Employee, Employee.id == WorkRecord.employee_id).where(Employee.user_id == uid, WorkRecord.kind == "expense")))
def forget(db: Session, e: Employee) -> None:
    """Everything the person allowed goes, except pay and agreed expenses."""
    drop_bills(db, db.scalars(select(WorkRecord).where(WorkRecord.employee_id == e.id, WorkRecord.kind == "expense", WorkRecord.state != "yes")))
    db.execute(WorkRecord.__table__.delete().where(WorkRecord.employee_id == e.id, ~((WorkRecord.kind == "pay") | ((WorkRecord.kind == "expense") & (WorkRecord.state == "yes")))))
    e.sealed = None; e.department = e.branch = e.place = e.joined = ""; e.number = None; e.manager_id = None
@router.post("/me/work/{eid}/take-back")
def take_back(eid: str, u: M.User = Depends(W), db: Session = Depends(get_db)):
    """Works with the switch off too."""
    e = _mine(db, u, eid, ("working", "paused", "left")); forget(db, e); e.state, e.taken_back_at = "taken_back", M.now_ms(); audit(db, u.handle, "team.take_back", e.id); db.commit()
    return {"ok": True, "kept": records(db, e.id)}

class ContactIn(BaseModel): name: str = Field(min_length=2, max_length=80); phone: str = Field(pattern=r"^\+?[0-9 ]{7,16}$"); how: str = Field("", max_length=40)
@router.put("/me/work/{eid}/contact")
def put_contact(eid: str, b: ContactIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    need(db, u); e = _mine(db, u, eid, ("working", "paused")); e.sealed = encrypt(json.dumps(b.model_dump(), ensure_ascii=False)); db.commit(); return b.model_dump()

@router.post("/me/work/{eid}/tap")
def tap(eid: str, u: M.User = Depends(W), db: Session = Depends(get_db)):
    """The first tap of a day is "came", the next one "went". Somebody who works past midnight goes on with the day they began."""
    need(db, u); e = _mine(db, u, eid); now = M.now_ms()
    r = db.scalar(select(WorkRecord).where(WorkRecord.employee_id == e.id, WorkRecord.kind == "day", WorkRecord.state == "open", WorkRecord.at > now - 18 * 3_600_000).order_by(WorkRecord.at.desc()).limit(1))
    if r: r.state, r.data = "done", {**r.data, "out": now}
    else:
        n = db.scalar(select(func.count()).select_from(WorkRecord).where(WorkRecord.employee_id == e.id, WorkRecord.kind == "day", WorkRecord.day == today()))
        if n >= 6: raise HTTPException(409, "That's enough taps for one day. Ask your manager to correct it")
        r = WorkRecord(employee_id=e.id, kind="day", day=today(), data={"in": now}, by_id=u.id); db.add(r)
    db.commit(); return record_json(r)

class AskIn(BaseModel):
    kind: Literal["leave", "expense"]; day: str = Field(max_length=10); until: str | None = Field(None, max_length=10); what: str = Field(min_length=3, max_length=300)
    amount: int | None = Field(None, ge=1, le=1_00_00_000); halfDay: bool = False; bill: str | None = Field(None, pattern=r"^[a-f0-9]{32}$")      # from POST /me/trust/files: encrypted there, never a public picture
@router.post("/me/work/{eid}/ask")
def ask(eid: str, b: AskIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    """Leave from day to day, or money somebody spent for the brand (in paise)."""
    need(db, u); e = _mine(db, u, eid); day = date_ok(b.day); until = date_ok(b.until) if b.until else day
    if b.kind == "leave":
        if until < day or (dt.date.fromisoformat(until) - dt.date.fromisoformat(day)).days > 180: raise HTTPException(400, "Check the dates")
        if any(r.day <= until and (r.data or {}).get("until", r.day) >= day for r in db.scalars(select(WorkRecord).where(WorkRecord.employee_id == e.id, WorkRecord.kind == "leave", WorkRecord.state.in_(("open", "yes"))))):
            raise HTTPException(409, "You have already asked for one of these days")
        d = {"until": until, "halfDay": b.halfDay and until == day, "what": b.what.strip()}
    else:
        if b.amount is None: raise HTTPException(400, "Type the amount")
        if day > today(): raise HTTPException(400, "Use the day you paid")
        d = {"amount": b.amount, "what": b.what.strip()}
        if b.bill:
            f = db.get(M.KV, ("trust_blob", b.bill))
            if not f or f.value.get("uid") != u.id: raise HTTPException(404, "File not found")
            d["bill"] = {"blob": b.bill, "mime": f.value["mime"]}; db.delete(f)
    if db.scalar(select(func.count()).select_from(WorkRecord).where(WorkRecord.employee_id == e.id, WorkRecord.kind == b.kind, WorkRecord.state == "open")) >= 30: raise HTTPException(409, "Wait for an answer to the earlier ones first")
    r = WorkRecord(employee_id=e.id, kind=b.kind, day=day, data=d, by_id=u.id); db.add(r); db.commit(); return record_json(r)

def _record(db: Session, u: M.User, rid: str, kinds) -> WorkRecord:
    r = db.get(WorkRecord, rid); e = r and db.get(Employee, r.employee_id)
    if not r or e.user_id != u.id or r.kind not in kinds: raise HTTPException(404, "Not found")
    _mine(db, u, e.id); db.refresh(r)
    if r.state != "open": raise HTTPException(409, "This has been answered already")
    return r
@router.post("/me/work/records/{rid}/cancel")
def cancel(rid: str, u: M.User = Depends(W), db: Session = Depends(get_db)):
    r = _record(db, u, rid, ASKED); drop_bills(db, [r]); db.delete(r); db.commit(); return {"ok": True}
class DoneIn(BaseModel): report: str = Field("", max_length=1000)
@router.post("/me/work/records/{rid}/done")
def done(rid: str, b: DoneIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    need(db, u); r = _record(db, u, rid, ("task",)); r.state, r.data, r.decided_at = "done", {**r.data, "report": b.report.strip()}, M.now_ms(); db.commit(); return record_json(r)


# ---------------------------------------------------------------- staff
READ, WRITE, PAY_R, PAY_W = perm("staff_people.read"), perm("staff_people.write"), perm("finance.write"), perm("finance.write")      # not finance.read: analysts and auditors have that, and the pay of a person is not for them
def _other(a: M.User, e: Employee) -> None:
    if e.user_id == a.id: raise HTTPException(403, "Somebody else has to do this for you")
def _works(e: Employee, states=("working", "paused")) -> None:
    if e.state not in states: raise HTTPException(409, "This person hasn't said yes, or doesn't work here any more")

@router.get("/admin/team")
def team(brand: str | None = None, state: str | None = None, q: str = Query("", max_length=60), after: int = Query(0, ge=0), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    s = select(Employee, M.User).join(M.User, M.User.id == Employee.user_id).order_by(Employee.at.desc(), Employee.id).offset(after).limit(51)
    if brand: s = s.where(Employee.brand == brand)
    s = s.where(Employee.state == state) if state else s.where(Employee.state != "taken_back")
    if q.strip(): s = s.where(M.User.name.icontains(q.strip(), autoescape=True) | M.User.handle.icontains(q.strip(), autoescape=True) | (Employee.number == q.strip()) | (Employee.id == q.strip()))
    rows = db.execute(s).all(); counts = {f"{b}.{st}": n for b, st, n in db.execute(select(Employee.brand, Employee.state, func.count()).group_by(Employee.brand, Employee.state))}
    waiting = db.scalar(select(func.count()).select_from(WorkRecord).where(WorkRecord.kind.in_(ASKED), WorkRecord.state == "open"))
    return {"brands": brands(), "words": WORDS, "counts": counts, "waiting": waiting, "items": [person_json(db, e, u) for e, u in rows[:50]], "next": after + 50 if len(rows) > 50 else None}

@router.get("/admin/team-asks")
def asks(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    rows = db.execute(select(WorkRecord, Employee, M.User).join(Employee, Employee.id == WorkRecord.employee_id).join(M.User, M.User.id == Employee.user_id).where(WorkRecord.kind.in_(ASKED), WorkRecord.state == "open").order_by(WorkRecord.at).limit(100)).all()
    return {"items": [{**record_json(r), "person": person_json(db, e, u), "mine": e.user_id == a.id} for r, e, u in rows]}

class InviteIn(BaseModel): handle: str = Field(min_length=2, max_length=60); brand: str = Field(max_length=40); job: str = Field(min_length=2, max_length=80)
@router.post("/admin/team/invite")
def invite(b: InviteIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .adult import is_minor
    need(db, a); u = find_by_handle(db, b.handle)
    if not u or is_minor(u): raise HTTPException(404, "No adult with this name on LoopVib")
    if b.brand not in brands(): raise HTTPException(400, "Choose one of the brands")
    from .kvutil import kv_lock; kv_lock(db, "employees", u.id)      # two invitations at once
    e = db.scalar(select(Employee).where(Employee.user_id == u.id, Employee.brand == b.brand).with_for_update())
    if e and e.state not in ("left", "taken_back"): raise HTTPException(409, "This person is already on the list")
    if e: e.state, e.job, e.consent, e.consent_at, e.left_at = "invited", b.job.strip(), None, None, None
    else: e = Employee(user_id=u.id, brand=b.brand, job=b.job.strip()); db.add(e)
    _tell(db, u.id, f"{brands()[b.brand]} asks you to join its team", f"As {b.job.strip()}. Open My work to read what is kept and say yes or no."); audit(db, a.handle, "team.invite", f"{u.handle} {b.brand}"); db.commit()
    return person_json(db, e, u)

@router.get("/admin/team/{eid}")
def one(eid: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """Without pay: that is finance's. Opening the emergency contact is written down."""
    e = _row(db, eid); out = {**person_json(db, e), "records": records(db, e.id, ("day", *TYPED, *ASKED)), "hasContact": bool(e.sealed)}; db.rollback(); return out
class WhyIn(BaseModel): reason: str = Field(min_length=3, max_length=300)
@router.post("/admin/team/{eid}/contact")
def open_contact(eid: str, b: WhyIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    e = _row(db, eid); _works(e)
    if not e.sealed: raise HTTPException(404, "No emergency contact was given")
    c = json.loads(decrypt(e.sealed) or "null"); audit(db, a.handle, "team.contact_opened", f"{e.id} {b.reason.strip()}"); _tell(db, e.user_id, "Your emergency contact was opened", f"Reason: {b.reason.strip()}"); db.commit(); return c

class EditIn(BaseModel):
    job: str | None = Field(None, min_length=2, max_length=80); number: str | None = Field(None, max_length=30); department: str | None = Field(None, max_length=80); branch: str | None = Field(None, max_length=80)
    place: str | None = Field(None, max_length=120); managerId: str | None = Field(None, max_length=40); joined: str | None = Field(None, max_length=10); state: Literal["working", "paused"] | None = None; reason: str = Field(min_length=3, max_length=300)
@router.put("/admin/team/{eid}")
def edit(eid: str, b: EditIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    need(db, a); e = _row(db, eid); _other(a, e); _works(e); d = b.model_dump(exclude_unset=True, exclude={"reason"})
    if d.get("joined"): d["joined"] = date_ok(d["joined"])
    if d.get("number") and db.scalar(select(Employee.id).where(Employee.brand == e.brand, Employee.number == d["number"].strip(), Employee.id != e.id)): raise HTTPException(409, "Somebody else has this number")
    if d.get("managerId"):
        m, seen = db.get(Employee, d["managerId"]), {e.id}
        if not m or m.brand != e.brand or m.state != "working": raise HTTPException(400, "Choose a manager who works for the same brand")
        while m:      # nobody is, by a detour, their own manager
            if m.id in seen: raise HTTPException(400, "This person can't be the manager here")
            seen.add(m.id); m = db.get(Employee, m.manager_id) if m.manager_id else None
    for k, v in d.items():
        if k == "managerId": e.manager_id = v or None
        elif k == "number": e.number = (v or "").strip() or None
        elif v is not None: setattr(e, k, v.strip())
    audit(db, a.handle, "team.edit", f"{e.id} {','.join(sorted(d))}: {b.reason.strip()}"); db.commit(); return person_json(db, e)

@router.post("/admin/team/{eid}/left")
def left(eid: str, b: WhyIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The last day. Their rights in this admin are a separate thing that only the owner's page of roles takes away, so the answer says when they still have some."""
    e = _row(db, eid); _other(a, e); _works(e); e.state, e.left_at = "left", M.now_ms()
    for m in db.scalars(select(Employee).where(Employee.manager_id == e.id)): m.manager_id = None
    _tell(db, e.user_id, f"You no longer work for {brands().get(e.brand, e.brand)} on LoopVib", "You can still read your own records in My work, and take back your yes."); audit(db, a.handle, "team.left", f"{e.id} {b.reason.strip()}"); db.commit()
    from .perms import is_staff
    u = db.get(M.User, e.user_id); return {**person_json(db, e, u), "stillHasAdminRights": is_staff(u)}

class RecordIn(BaseModel):
    kind: Literal["shift", "task", "note"]; day: str = Field(max_length=10); what: str = Field(min_length=2, max_length=500); start: str | None = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$"); end: str | None = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
@router.post("/admin/team/{eid}/records")
def add_record(eid: str, b: RecordIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A shift, a task or a note. The person reads all three, notes too."""
    need(db, a); e = _row(db, eid); _other(a, e); _works(e, ("working",)); day = date_ok(b.day)
    if b.kind == "shift" and not (b.start and b.end and b.start != b.end): raise HTTPException(400, "Type from when to when")
    r = WorkRecord(employee_id=e.id, kind=b.kind, day=day, state="done" if b.kind == "note" else "open", data={"what": b.what.strip(), **({"start": b.start, "end": b.end} if b.kind == "shift" else {})}, by_id=a.id); db.add(r)
    _tell(db, e.user_id, {"shift": "A new shift", "task": "A new task", "note": "A note about your work"}[b.kind], f"{day}: {b.what.strip()[:200]}"); audit(db, a.handle, f"team.{b.kind}", e.id); db.commit(); return record_json(r)

class DecideIn(BaseModel): yes: bool; reason: str = Field("", max_length=300)
@router.post("/admin/team/records/{rid}/decide")
def decide(rid: str, b: DecideIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Yes or no to leave or an expense. A yes to an expense moves no money: finance pays it as before and writes it in the books."""
    r = db.get(WorkRecord, rid)
    if not r or r.kind not in ASKED: raise HTTPException(404, "Not found")
    e = _row(db, r.employee_id); _other(a, e); db.refresh(r)
    if r.state != "open": raise HTTPException(409, "This has been answered already")
    if not b.yes and len(b.reason.strip()) < 3: raise HTTPException(400, "Say why not")
    r.state, r.decided_by, r.decided_at, r.data = "yes" if b.yes else "no", a.id, M.now_ms(), {**r.data, "answer": b.reason.strip()}
    _tell(db, e.user_id, f"Your {'leave' if r.kind == 'leave' else 'expense'}: {'yes' if b.yes else 'no'}", b.reason.strip()); audit(db, a.handle, f"team.{r.kind}_{r.state}", f"{e.id} {r.id}"); db.commit(); return record_json(r)

@router.get("/admin/team/records/{rid}/bill")
def bill(rid: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from fastapi import Response
    from .crypto_store import fernet
    from .trust import _blob_path
    r = db.get(WorkRecord, rid); f = r and (r.data or {}).get("bill")
    if not f: raise HTTPException(404, "No bill here")
    try:
        with open(_blob_path(f["blob"]), "rb") as h: raw = fernet().decrypt(h.read())
    except FileNotFoundError: raise HTTPException(404, "No bill here")
    audit(db, a.handle, "team.bill_opened", r.id); db.commit()
    return Response(raw, media_type=f["mime"], headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Content-Disposition": "attachment; filename=bill"})

class PayIn(BaseModel):
    month: str = Field(pattern=r"^20\d\d-(0[1-9]|1[0-2])$"); basic: int = Field(ge=0, le=100_00_00_000); extra: int = Field(0, ge=0, le=100_00_00_000); less: int = Field(0, ge=0, le=100_00_00_000); words: str = Field("", max_length=300); reason: str = Field(min_length=3, max_length=300)
@router.post("/admin/team/{eid}/pay")
def put_pay(eid: str, b: PayIn, a: M.User = Depends(PAY_W), db: Session = Depends(get_db)):
    """What was paid outside LoopVib for one month, in paise. Typed again, it replaces the month, and the paper trail keeps that it was changed, never the amounts."""
    need(db, a); e = _row(db, eid); _other(a, e); _works(e, ("working", "paused", "left"))
    if b.less > b.basic + b.extra: raise HTTPException(400, "More is taken off than there is")
    r = db.scalar(select(WorkRecord).where(WorkRecord.employee_id == e.id, WorkRecord.kind == "pay", WorkRecord.once == b.month)); new = r is None
    r = r or WorkRecord(employee_id=e.id, kind="pay", day=b.month, once=b.month, state="done"); db.add(r)
    r.sealed, r.by_id, r.at = encrypt(json.dumps({"basic": b.basic, "extra": b.extra, "less": b.less, "total": b.basic + b.extra - b.less, "what": b.words.strip()}, ensure_ascii=False)), a.id, M.now_ms()
    audit(db, a.handle, "team.pay" if new else "team.pay_changed", f"{e.id} {b.month}: {b.reason.strip()}"); _tell(db, e.user_id, f"Your pay record for {b.month}", "It is in My work. No money was sent by LoopVib."); db.commit(); return record_json(r)

@router.get("/admin/team-pay")
def pay_list(month: str = Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), brand: str | None = None, a: M.User = Depends(PAY_R), db: Session = Depends(get_db)):
    """One month for the accountant: each person's record and agreed expenses, and the sum of each brand."""
    s = select(WorkRecord, Employee, M.User).join(Employee, Employee.id == WorkRecord.employee_id).join(M.User, M.User.id == Employee.user_id).where(
        ((WorkRecord.kind == "pay") & (WorkRecord.day == month)) | ((WorkRecord.kind == "expense") & (WorkRecord.state == "yes") & WorkRecord.day.startswith(month))).order_by(Employee.brand, M.User.name, WorkRecord.day)
    if brand: s = s.where(Employee.brand == brand)
    items, sums = [], {}
    for r, e, u in db.execute(s):
        j = record_json(r); t = sums.setdefault(e.brand, {"pay": 0, "expense": 0, "people": set()}); t[r.kind] += j.get("total", 0) if r.kind == "pay" else j.get("amount", 0); t["people"].add(e.id)
        items.append({**j, "name": u.name, "number": e.number, "brand": e.brand, "employeeId": e.id})
    audit(db, a.handle, "team.pay_read", f"{month} {brand or 'all'}"); db.commit()
    return {"month": month, "noMoney": "Typed by staff. No salary is paid by LoopVib.", "items": items, "sums": {k: {**v, "people": len(v["people"])} for k, v in sums.items()}}
