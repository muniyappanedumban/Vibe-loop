"""Colleges and training places as institutions (module 45, owner, 17 Dec 2026; features.institutions, OFF, needs campusBuzz). The list of colleges, the proof by
college e-mail and the community stay in campus_buzz.py: an institution that staff said yes to is a row of that list.

  people:  GET /me/institutions, POST /institutions (ask for an account), POST /institutions/{id}/join {role, department} | leave | answer {yes} (asked to run it)
  its own administrators: GET /institutions/{id}/members, POST /institutions/{id}/members/{uid} {state, department}, PUT /institutions/{id} {departments},
                          POST /institutions/{id}/admins {handle}, GET /institutions/{id}/report
  staff:   GET /admin/institutions, POST /admin/institutions/{id}/decide {yes, reason}

Students under 18: only with features.institutionMinors (OFF: the owner and a lawyer decide first) AND a parent's yes for studies, the same code to the parent's
e-mail as for the account (routes_trust.py, /me/guardian-consent with purpose "studies"). The parent's yes can be taken back at any time; then they are out everywhere.
The report has counts only, rounded to tens, and nothing about a group under 20: nobody can be found in it.

Storage is KV (no migration): institution <id>, inst_member <id>:<uid> {by, role, department, state, at}."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import campus_buzz as C, models as M, people_groups as PG
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user
from .v2common import find_by_handle

KEY, MINORS, NS, MEMBER = "institutions", "institutionMinors", "institution", "inst_member"
for k, risk, needs in ((KEY, "normal", ["campusBuzz"]), (MINORS, "high", [KEY])): BASE["features"].setdefault(k, False); META.setdefault(k, ("core", "vibeloop9", risk, needs))
KINDS = {"college": "College", "university": "University", "training": "Training institute", "coaching": "Coaching centre", "professional": "Professional institute"}
ROLES = ("student", "teacher", "staff"); SMALL, PAGE = 20, 50
router = APIRouter(tags=["institutions"]); W = write_limit("post")

def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return u is not None and feature(db, u, "campusBuzz") is True and feature(db, u, "institutions") is True
def need(db: Session, u: M.User) -> None:
    if not on(db, u): raise HTTPException(404, "Not available")
def minor_ok(db: Session, u: M.User) -> bool:
    """Somebody known to be under 18 who may be a student: the switch, and a parent's yes for studies that still holds."""
    from .realtime import feature
    from .routes_trust import is_teen, studies_ok
    return is_teen(u) and feature(db, u, "institutionMinors") is True and studies_ok(db, u)
def need_age(db: Session, u: M.User, role: str) -> None:
    from .adult import need_adult
    from .realtime import feature
    from .routes_trust import is_teen
    if is_teen(u) and role == "student" and feature(db, u, "institutionMinors") is True:
        if not minor_ok(db, u): raise HTTPException(403, {"code": "parent", "message": "A parent or guardian has to say yes first"})
        return
    need_adult(u, "This is for people 18 and over")

def _get(db: Session, iid: str, states=("yes",), lock: bool = False) -> dict:
    r = db.get(M.KV, (NS, iid), with_for_update=lock or None, populate_existing=lock)
    if not r or r.value.get("state") not in states: raise HTTPException(404, "Not found")
    return dict(r.value)
def _member(db: Session, iid: str, uid: str) -> dict | None: r = db.get(M.KV, (MEMBER, f"{iid}:{uid}")); return dict(r.value) if r else None
def _run(db: Session, u: M.User, iid: str, lock: bool = False) -> dict:
    need(db, u); v = _get(db, iid, lock=lock)
    if u.id not in v["admins"]: raise HTTPException(404, "Not found")
    return v
def _like(iid: str): return M.KV.key.startswith(f"{iid}:", autoescape=True)
def belongs(db: Session, uid: str) -> list[dict]:
    """For plans, offers, codes and badges: where this person is a member that the institution said yes to. [{id, kind, role, department}]"""
    out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == MEMBER, M.KV.value["by"].as_string() == uid, M.KV.value["state"].as_string() == "in")):
        i = db.get(M.KV, (NS, r.key.split(":", 1)[0]))
        if i and i.value.get("state") == "yes": out.append({"id": i.key, "kind": i.value["kind"], "role": r.value["role"], "department": r.value.get("department", "")})
    return out
def _places(db: Session, q: str) -> list[dict]:
    return [{"id": r.key, "name": f"{r.value['name']}, {r.value['city']}"} for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == "yes").order_by(M.KV.key)) if q.lower() in r.value["name"].lower()][:PAGE]
def _in(role: str | None):
    return lambda db, uid: [b["id"] for b in belongs(db, uid) if role in (None, b["role"])] if on(db, db.get(M.User, uid)) else []
PG.register("college", "Members of a college or training place", _in(None), _places); PG.register("student", "Students of a college", _in("student"), _places); PG.register("teacher", "Teachers of a college", _in("teacher"), _places)
def pub(v: dict, u: M.User | None = None) -> dict:
    out = {k: v.get(k) for k in ("id", "name", "kind", "city", "state_name", "state", "departments")}
    return {**out, "kindName": KINDS[v["kind"]], "run": u is not None and u.id in v["admins"], "askedToRun": u is not None and u.id in v.get("asked", [])}

# ---------------------------------------------------------------- people
@router.get("/me/institutions")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); rows = {r.key.split(":", 1)[0]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == MEMBER, M.KV.value["by"].as_string() == u.id))}
    q = u.id; own = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if q in r.value["admins"] or q in r.value.get("asked", []) or r.value.get("asker") == q or r.key in rows]
    from .routes_trust import is_teen, studies_ok
    return {"kinds": KINDS, "roles": ROLES, "underAge": is_teen(u), "parent": studies_ok(db, u) if is_teen(u) else None,
            "items": [{**pub(v, u), "why": v.get("why") if v.get("asker") == q else None, "me": {k: rows[v["id"]].get(k) for k in ("role", "department", "state", "at")} if v["id"] in rows else None} for v in own]}
@router.get("/institutions")
def find(q: str = Query("", max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); q = q.strip().lower()
    return {"items": [pub(r.value, u) for r in db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(M.KV.key)) if r.value["state"] == "yes" and q in f"{r.value['name']} {r.value['city']}".lower()][:PAGE]}

class NewIn(BaseModel):
    name: str = Field(min_length=3, max_length=80); kind: Literal["college", "university", "training", "coaching", "professional"]; city: str = Field(min_length=2, max_length=60); state: str = Field(min_length=2, max_length=60)
    domain: str = Field("", max_length=100); proof: str = Field(min_length=10, max_length=500)      # how staff can check it: a website, a register number, an office phone
@router.post("/institutions")
def ask(b: NewIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    from .adult import need_adult
    need(db, u); need_adult(u, "This is for people 18 and over"); d = b.domain.strip().lower().lstrip("@"); kv_lock(db, "inst_ask", "one")
    if d and not C.DOMAIN.match(d): raise HTTPException(400, "Type a domain like college.ac.in, or leave it empty")
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS))]
    if sum(v.get("asker") == u.id and v["state"] == "asked" for v in rows) >= 3: raise HTTPException(409, "Wait for an answer to the earlier ones first")
    if any(v["state"] in ("asked", "yes") and v["name"].lower() == b.name.strip().lower() and v["city"].lower() == b.city.strip().lower() for v in rows): raise HTTPException(409, "This place is on the list already. Ask its administrator")
    iid = "ins_" + secrets.token_hex(5)
    v = {"id": iid, "name": b.name.strip(), "kind": b.kind, "city": b.city.strip(), "state_name": b.state.strip(), "domain": d, "proof": b.proof.strip(), "asker": u.id, "admins": [], "asked": [], "departments": [], "state": "asked", "at": M.now_ms()}
    kv_put(db, NS, iid, v); audit(db, u.handle, "institution.ask", f"{iid} {v['name']}"); db.commit(); return pub(v, u)

class JoinIn(BaseModel): role: Literal["student", "teacher", "staff"]; department: str = Field("", max_length=60)
@router.post("/institutions/{iid}/join")
def join(iid: str, b: JoinIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    """Asks. A student whose college e-mail was proved here before is in at once; a teacher is always looked at by the institution."""
    need(db, u); need_age(db, u, b.role); v = _get(db, iid, lock=True); m = _member(db, iid, u.id)
    if m and m["state"] == "out": raise HTTPException(403, "The institution has ended this. Ask them")
    if m and m["role"] == b.role: return m
    if b.department and b.department not in v["departments"]: raise HTTPException(400, "Choose one of the departments")
    proved = b.role == "student" and db.get(M.KV, (C.PROOF, f"{u.id}:{v.get('college')}")) is not None
    m = {"by": u.id, "role": b.role, "department": b.department, "state": "in" if proved else "asked", "at": M.now_ms()}; kv_put(db, MEMBER, f"{iid}:{u.id}", m); db.commit(); return m
@router.post("/institutions/{iid}/leave")
def leave(iid: str, u: M.User = Depends(W), db: Session = Depends(get_db)):
    """Works with the switch off too. Who was put out by the institution stays out."""
    _get(db, iid, lock=True); m = _member(db, iid, u.id)
    if m and m["state"] != "out": db.execute(delete(M.KV).where(M.KV.ns == MEMBER, M.KV.key == f"{iid}:{u.id}"))
    db.commit(); return {"ok": True}
class YesIn(BaseModel): yes: bool
@router.post("/institutions/{iid}/answer")
def answer(iid: str, b: YesIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    need(db, u); v = _get(db, iid, lock=True)
    if u.id not in v["asked"]: raise HTTPException(404, "Not found")
    v["asked"] = [x for x in v["asked"] if x != u.id]; v["admins"] = [*v["admins"], u.id] if b.yes else v["admins"]; kv_put(db, NS, iid, v); audit(db, u.handle, "institution.admin_" + ("yes" if b.yes else "no"), iid); db.commit(); return pub(v, u)

# ---------------------------------------------------------------- its administrators
@router.get("/institutions/{iid}/members")
def members(iid: str, state: Literal["asked", "in", "out"] = "asked", after: str = Query("", max_length=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Name, role and department. Somebody under 18 is never shown as that."""
    _run(db, u, iid)
    rows = list(db.scalars(select(M.KV).where(M.KV.ns == MEMBER, _like(iid), M.KV.value["state"].as_string() == state, M.KV.key > after).order_by(M.KV.key).limit(PAGE + 1)))
    from .leaving import gone_for
    who = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([r.value["by"] for r in rows]))) if not gone_for(u, x)}
    return {"items": [{"userId": r.value["by"], "name": who[r.value["by"]].name, "handle": who[r.value["by"]].handle, **{k: r.value.get(k) for k in ("role", "department", "state", "at")}} for r in rows[:PAGE] if r.value["by"] in who], "next": rows[PAGE - 1].key if len(rows) > PAGE else None}
class SetIn(BaseModel): state: Literal["in", "out"]; department: str | None = Field(None, max_length=60)
@router.post("/institutions/{iid}/members/{uid}")
def set_member(iid: str, uid: str, b: SetIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    v = _run(db, u, iid, True); m = _member(db, iid, uid)
    if not m: raise HTTPException(404, "Not found")
    if uid == u.id: raise HTTPException(403, "Another administrator has to do this for you")
    if b.department and b.department not in v["departments"]: raise HTTPException(400, "Choose one of the departments")
    if b.state == "in": need_age(db, db.get(M.User, uid), m["role"])      # the parent's yes may have gone since they asked
    m = {**m, "state": b.state, **({"department": b.department} if b.department is not None else {})}; kv_put(db, MEMBER, f"{iid}:{uid}", m)
    db.add(M.Notice(user_id=uid, kind="system", route="Institutions", params={}, title=v["name"], body="You are in." if b.state == "in" else "The institution has ended your place on its list.")); audit(db, u.handle, f"institution.member_{b.state}", f"{iid} {uid}"); db.commit(); return m
class DeptIn(BaseModel): departments: list[str] = Field(max_length=100)
@router.put("/institutions/{iid}")
def put_departments(iid: str, b: DeptIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    v = _run(db, u, iid, True); v["departments"] = list(dict.fromkeys(d.strip()[:60] for d in b.departments if d.strip())); kv_put(db, NS, iid, v); db.commit(); return pub(v, u)
class AdminIn(BaseModel): handle: str = Field(min_length=2, max_length=60)
@router.post("/institutions/{iid}/admins")
def add_admin(iid: str, b: AdminIn, u: M.User = Depends(W), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    v = _run(db, u, iid, True); w = find_by_handle(db, b.handle)
    if not w or not is_known_adult(w): raise HTTPException(404, "No adult with this name on LoopVib")
    if w.id in v["admins"] or w.id in v["asked"]: raise HTTPException(409, "This person is asked already")
    if len(v["admins"]) + len(v["asked"]) >= 20: raise HTTPException(409, "Twenty at most")
    v["asked"] = [*v["asked"], w.id]; kv_put(db, NS, iid, v); db.add(M.Notice(user_id=w.id, kind="system", route="Institutions", params={}, title=f"{v['name']} asks you to run its page", body="Open Institutions to say yes or no.")); audit(db, u.handle, "institution.admin_ask", f"{iid} {w.id}"); db.commit(); return pub(v, u)

def tens(n: int) -> int | None: return None if n < SMALL else n // 10 * 10
@router.get("/institutions/{iid}/report")
def report(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Counts of people and of what was posted in its community in 30 days. null = fewer than 20. Nothing about one person."""
    _run(db, u, iid); base = (M.KV.ns == MEMBER, _like(iid), M.KV.value["state"].as_string() == "in")
    def by(f):
        c = M.KV.value[f].as_string().label("part"); return {k or "": tens(n) for k, n in db.execute(select(c, func.count()).where(*base).group_by(c))}
    total = db.scalar(select(func.count()).select_from(M.KV).where(*base)); roles, depts = by("role"), by("department"); since = M.now_ms() - 30 * 86_400_000
    new = db.scalar(select(func.count()).select_from(M.KV).where(*base, M.KV.value["at"].as_float() >= since))
    return {"people": tens(total), "roles": roles, "departments": depts, "new30": tens(new), "smallest": SMALL, "words": "Rounded down to tens. A group of fewer than 20 people shows no number."}

# ---------------------------------------------------------------- staff
@router.get("/admin/institutions")
def admin_list(state: Literal["asked", "yes", "no", "stopped"] = "asked", a: M.User = Depends(perm("content.read")), db: Session = Depends(get_db)):
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == state).order_by(M.KV.value["at"].as_float()).limit(200))]
    who = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_([v["asker"] for v in rows if v.get("asker")])))}
    return {"kinds": KINDS, "items": [{**pub(v), "domain": v["domain"], "proof": v["proof"], "asker": who.get(v.get("asker")), "why": v.get("why"), "admins": len(v["admins"]), "at": v["at"]} for v in rows]}
class DecideIn(BaseModel): yes: bool; reason: str = Field(min_length=3, max_length=300)      # how it was checked, or why not
@router.post("/admin/institutions/{iid}/decide")
def decide(iid: str, b: DecideIn, a: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    """Yes puts it on the list of colleges, and who asked becomes its first administrator. No to one that had a yes stops it: nobody belongs to it any more until a new yes."""
    v = _get(db, iid, ("asked", "yes", "stopped"), True)
    if v.get("asker") == a.id: raise HTTPException(403, "Somebody else has to decide about yours")
    if b.yes == (v["state"] == "yes"): raise HTTPException(409, "This has been decided already")
    if b.yes:
        r = kv_lock(db, C.LIST, "list", {"items": []}); items = C.colleges(db); c = next((x for x in items if x["id"] == v.get("college") or v["domain"] and v["domain"] in x.get("domains", [])), None)
        if c is None: c = {"id": "col_" + secrets.token_hex(5), "name": v["name"], "city": v["city"], "state": v["state_name"], "domains": [v["domain"]] if v["domain"] else []}; r.value = {"items": [*items, c]}
        v["college"] = c["id"]; v["admins"] = v["admins"] or ([v["asker"]] if v.get("asker") else [])
    v["state"] = "yes" if b.yes else "no" if v["state"] == "asked" else "stopped"; v["why"] = b.reason.strip() if not b.yes else None; v["decided"] = M.now_ms(); kv_put(db, NS, iid, v)
    for uid in {v.get("asker"), *v["admins"]} - {None}: db.add(M.Notice(user_id=uid, kind="system", route="Institutions", params={}, title=f"{v['name']}: {'yes' if b.yes else 'no'}", body="Your institution is open." if b.yes else b.reason.strip()))
    audit(db, a.handle, f"institution.{v['state']}", f"{iid} {b.reason.strip()}"); db.commit(); return pub(v)

# ---------------------------------------------------------------- called from elsewhere
def out_everywhere(db: Session, uid: str) -> None:
    """The parent took their yes back: not a member anywhere any more."""
    db.execute(delete(M.KV).where(M.KV.ns == MEMBER, M.KV.value["by"].as_string() == uid))
def erase(db: Session, uid: str) -> None:
    """The account goes: the institution stays for its other people, without this one's name. (inst_member rows go by erase_extra.BY_OWNER.)"""
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS).with_for_update()):
        v = r.value
        if uid == v.get("asker") or uid in v["admins"] or uid in v.get("asked", []): r.value = {**v, "asker": None if v.get("asker") == uid else v.get("asker"), "admins": [x for x in v["admins"] if x != uid], "asked": [x for x in v.get("asked", []) if x != uid]}
