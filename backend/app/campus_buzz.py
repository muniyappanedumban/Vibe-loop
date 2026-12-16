"""L997 Campus Buzz (features.campusBuzz, OFF): college communities as a Town kind "campus". Adults only (adult.need_adult). The campus Town uses
the existing Town pages: channels, Town board (town_board) and polls (town_polls), bans, blocks and leaving (town_common, routes_chat).
Staff (content.read / content.write, audited):
  GET  /admin/campus/colleges                    the list
  PUT  /admin/campus/colleges {items:[{id?, name, city, state, domains[]}]}   the whole list; an item keeps its Town
People:
  GET  /campus/colleges?q=                       the list, with the college's Town and whether I'm in it
  POST /campus/verify/start {college, email}     the address must be on one of the college's domains: a 6-digit code by e-mail
                                                 (auth_otp.deliver, as own_email; DEMO_OTP shows it on staging), 5 minutes, 5 tries, rate-limited (otp_request)
  POST /admin/campus/colleges/{id}/town          staff open the college's Town (owned by the acting staff member; no platform account exists)
  POST /campus/verify/confirm {code}             right code: I join the college's Town (409 until staff opened it)
Without an address on a domain: POST /towns/{tid}/join on a campus Town always becomes a join request, decided by the Town's owner, admins and
moderators (routes_social2 /towns/{tid}/requests); a person under 18 can neither ask nor be let in.
OFF: every endpoint 403; a campus Town's joining stays request-only (it is never opened to everyone by the switch).
Storage is KV (no migration): campus_colleges "list" {items}, campus_town <tid> {college}, campus_code <uid> {college, domain, h, exp, tries}
(a code: erased with the person, never exported), campus_proof <uid>:<college> {by, college, domain, at} (erased: BY_OWNER by; exported), campus_email <HMAC of the normalised address> {by, college, at}:
one address proves one account (409 for a second), erased with the person (BY_OWNER by), not exported. The full address is never kept."""
import hashlib, hmac, re, secrets
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .ratelimit import client_ip, enforce

router = APIRouter(tags=["towns"])
LIST, TOWN, CODE, PROOF, EMAIL = "campus_colleges", "campus_town", "campus_code", "campus_proof", "campus_email"
USED = "This college email is already used by another account"
TTL_MS, TRIES, MOST = 5 * 60_000, 5, 500
DOMAIN = re.compile(r"^(?=.{4,100}$)([a-z0-9-]+\.)+[a-z]{2,}$")
AGE = "Campus Buzz is for people 18 and over"
CLOSED = "Your college's community isn't open yet"


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "campusBuzz"): raise HTTPException(403, "Campus Buzz is turned off")


def colleges(db: Session) -> list[dict]:
    r = db.get(M.KV, (LIST, "list")); v = r.value if r and isinstance(r.value, dict) else {}
    return [c for c in v.get("items") or [] if isinstance(c, dict)]

def _college(db: Session, cid: str) -> dict:
    c = next((c for c in colleges(db) if c.get("id") == cid), None)
    if not c: raise HTTPException(404, "College not found")
    return c

def college_of(db: Session, tid: str) -> str | None:
    r = db.get(M.KV, (TOWN, tid)); return (r.value or {}).get("college") if r and isinstance(r.value, dict) else None

def is_campus(db: Session, tid: str) -> bool: return college_of(db, tid) is not None

def may_enter(db: Session, t: M.Town, who: M.User | None) -> bool:
    """Asked by the Town join-request decision: nobody under 18 enters a campus Town."""
    if not is_campus(db, t.id): return True
    from .adult import is_known_adult
    return is_known_adult(who)


def join_check(db: Session, t: M.Town, u: M.User) -> bool:
    """Asked by POST /towns/{tid}/join: True = this is a campus Town, so joining is a request (adults only)."""
    if not is_campus(db, t.id): return False
    from .adult import need_adult
    need_adult(u, AGE); return True


# ---- staff
class CollegeIn(BaseModel):
    id: str | None = Field(default=None, max_length=24); name: str = Field(min_length=2, max_length=80)
    city: str = Field(default="", max_length=60); state: str = Field(default="", max_length=60); domains: list[str] = Field(max_length=10)
class CollegesIn(BaseModel): items: list[CollegeIn] = Field(max_length=MOST)

@router.get("/admin/campus/colleges")
def admin_list(_: M.User = Depends(perm("content.read")), db: Session = Depends(get_db)): return {"items": colleges(db)}

@router.put("/admin/campus/colleges")
def admin_save(b: CollegesIn, staff: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    old = {c.get("id"): c for c in colleges(db)}; out = []
    for c in b.items:
        doms = sorted({d.strip().lower().lstrip("@") for d in c.domains if d.strip()})
        if not doms and c.id not in old or any(not DOMAIN.match(d) for d in doms): raise HTTPException(400, f"{c.name}: give e-mail domains like college.ac.in")
        cid = c.id if c.id in old else "col_" + secrets.token_hex(5)
        out.append({"id": cid, "name": c.name.strip(), "city": c.city.strip(), "state": c.state.strip(), "domains": doms, **({"town": old[cid]["town"]} if old.get(cid, {}).get("town") else {})})
    db.merge(M.KV(ns=LIST, key="list", value={"items": out})); audit(db, staff.handle, "campus.colleges", f"{len(out)} colleges"); db.commit()
    return {"items": out}


@router.post("/admin/campus/colleges/{cid}/town")
def admin_open_town(cid: str, staff: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    """Staff open the college's official Town. There is no platform account that owns official Towns, so the acting staff member owns it;
    moderators are named afterwards through the ordinary Town roles. A college has one Town: asking again gives the same one."""
    db.get(M.KV, (LIST, "list"), with_for_update=True)
    items = colleges(db); c = next((x for x in items if x.get("id") == cid), None)
    if not c: raise HTTPException(404, "College not found")
    if c.get("town") and db.get(M.Town, c["town"]): return {"town": c["town"], "college": cid}
    t = M.Town(name=c["name"][:80], open=True, approval=True, about=f"Campus Buzz: {c['name']}, {c.get('city', '')}".strip(", ")[:500], hue=secrets.randbelow(360), owner_id=staff.id)
    db.add(t); db.flush(); db.add_all([M.TownMember(town_id=t.id, user_id=staff.id, role="owner"), M.TownChannel(town_id=t.id, name="general")])
    db.add(M.KV(ns=TOWN, key=t.id, value={"college": cid})); c["town"] = t.id
    db.merge(M.KV(ns=LIST, key="list", value={"items": items})); audit(db, staff.handle, "campus.town_open", f"{cid} {t.id}"); db.commit()
    return {"town": t.id, "college": cid}


# ---- people
@router.get("/campus/colleges")
def list_colleges(q: str = Query("", max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); q = q.strip().lower(); out = []
    for c in colleges(db):
        if q and q not in f"{c.get('name')} {c.get('city')} {c.get('state')}".lower(): continue
        t = db.get(M.Town, c["town"]) if c.get("town") else None; t = t if t and not t.suspended else None
        out.append({"id": c["id"], "name": c["name"], "city": c.get("city", ""), "state": c.get("state", ""), "domains": c.get("domains", []),
                    "town": t.id if t else None, "member": bool(t and db.get(M.TownMember, (t.id, u.id)))})
    return {"items": out[:100]}


def _h(uid: str, cid: str, code: str) -> str:
    from .config import OTP_SECRET
    return hmac.new(OTP_SECRET, f"campus:{uid}:{cid}:{code}".encode(), hashlib.sha256).hexdigest()


def email_key(email: str) -> str:
    """HMAC of the normalised full address: one college address proves one account, and the address itself is never kept."""
    from .config import OTP_SECRET
    return hmac.new(OTP_SECRET, f"campus-email:{email.strip().lower()}".encode(), hashlib.sha256).hexdigest()

def _taken(db: Session, eh: str, uid: str) -> bool:
    r = db.get(M.KV, (EMAIL, eh)); return bool(r and isinstance(r.value, dict) and r.value.get("by") not in (None, uid))


class StartIn(BaseModel): college: str = Field(min_length=3, max_length=24); email: str = Field(min_length=5, max_length=120)

@router.post("/campus/verify/start")
def start(b: StartIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .adult import need_adult
    need_adult(u, AGE)
    c = _college(db, b.college); email = b.email.strip().lower()
    t = db.get(M.Town, c["town"]) if c.get("town") else None
    if not t or t.suspended: raise HTTPException(409, CLOSED)
    if not re.match(r"^[^@\s]+@[^@\s]+$", email): raise HTTPException(400, "Give a college e-mail address")
    domain = email.split("@")[1]
    if domain not in c.get("domains", []): raise HTTPException(400, f"Use an address ending in @{' or @'.join(c.get('domains', []))}")
    eh = email_key(email)
    if _taken(db, eh, u.id): raise HTTPException(409, USED)
    enforce("otp_request", u.id, ip=client_ip(req))
    code = f"{secrets.randbelow(10**6):06d}"
    db.merge(M.KV(ns=CODE, key=u.id, value={"college": c["id"], "domain": domain, "h": _h(u.id, c["id"], code), "eh": eh, "exp": M.now_ms() + TTL_MS, "tries": 0}))
    audit(db, u.handle, "campus.verify_start", f"{c['id']} {domain}"); name = u.name; db.commit()
    from .auth_otp import deliver
    deliver(db, "email", email, name, code, kind="campus")
    out = {"sent": True, "expiresIn": TTL_MS // 1000}
    from .config import DEMO_OTP
    if DEMO_OTP:
        from .demo_codes import shown; out["demoCode"] = shown(db, u, code)
    return out


class ConfirmIn(BaseModel): code: str = Field(pattern=r"^[0-9]{6}$")

@router.post("/campus/verify/confirm")
def confirm(b: ConfirmIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); enforce("otp_verify", u.id, ip=client_ip(req))
    from .adult import need_adult
    need_adult(u, AGE)
    row = db.get(M.KV, (CODE, u.id), with_for_update=True); st = dict(row.value) if row and isinstance(row.value, dict) else {}
    if not st.get("h") or M.now_ms() > st.get("exp", 0) or st.get("tries", 0) >= TRIES:
        if row: db.delete(row); db.commit()
        raise HTTPException(400, "This code expired. Ask for a new one")
    if not hmac.compare_digest(st["h"], _h(u.id, st["college"], b.code)):
        row.value = {**st, "tries": st.get("tries", 0) + 1}; db.commit(); raise HTTPException(400, "Wrong code")
    if st.get("eh"):
        from .kvutil import kv_lock
        e = kv_lock(db, EMAIL, st["eh"], {"by": u.id, "at": M.now_ms()})        # inserted then locked: two accounts at once can't both take it
        if isinstance(e.value, dict) and e.value.get("by") != u.id: db.rollback(); raise HTTPException(409, USED)
        e.value = {"by": u.id, "college": st["college"], "at": M.now_ms()}
    db.delete(row)
    c = next((x for x in colleges(db) if x.get("id") == st["college"]), None)
    if not c: raise HTTPException(404, "College not found")
    db.merge(M.KV(ns=PROOF, key=f"{u.id}:{c['id']}", value={"by": u.id, "college": c["id"], "domain": st["domain"], "at": M.now_ms()}))
    t = db.get(M.Town, c["town"]) if c.get("town") else None
    if not t or t.suspended: db.commit(); raise HTTPException(409, CLOSED)
    if db.get(M.TownBan, (t.id, u.id)): db.commit(); raise HTTPException(403, "You've been removed from this Hood by its moderators")
    if not db.get(M.TownMember, (t.id, u.id)):
        db.add(M.TownMember(town_id=t.id, user_id=u.id, role="member"))
        if (r := db.get(M.TownJoinRequest, (t.id, u.id))): db.delete(r)
    audit(db, u.handle, "campus.verified", f"{c['id']} {st['domain']}"); db.commit()
    return {"verified": True, "town": t.id, "college": c["id"]}
