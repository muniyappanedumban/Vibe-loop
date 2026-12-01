"""The one gate for places (owner, 30 Nov: location by admin only, everything OFF). Whoever reads, writes or serves a person's place asks allowed(), each time.
Open only if ALL of it is true: APP_STAGE is exactly "dev" or "staging" (not set = closed; ENV isn't enough, it is "dev" when nobody sets it) · the list of India's places
is complete (geo_india_ready.ready) · features.location is ON for this person · a known adult, not suspended, not leaving · on the list of test accounts. APP_STAGE must also
agree with the row ("location", "stage") of this very database and its public host: a copied .env alone opens nothing. The row is written by a command on the server
(python -m app.location_gate staging), never by a route. The two-person legal sign-off is recorded here and opens NOTHING yet: that is the owner's word. Never raises."""
import logging, os, socket
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import perms
from .perms import perm, STAFF_ROLES
from .security import audit

router = APIRouter(tags=["location-gate"])
PRIVACY = perm("privacy")   # one per line: the static guard check (test_staff_access) reads `NAME = perm(...)`
CONFIG = perm("config")
TEST, SIGN, STAGE = ("location", "testers"), ("location", "signoff"), ("location", "stage")
SEEDED = {"usr_riya", "usr_riya_chat", "u1", "u2", "u3", "u4", "u5", "u6"}   # app/seed.py; an address proves nothing. Besides them only the staff's own

def _host() -> str:
    from urllib.parse import urlsplit
    return (urlsplit(os.environ.get("PUBLIC_API_URL", "")).hostname or "").lower()

def _machine() -> str:
    """The machine's own name: environment AND database copied together to another server open nothing either. A new machine or container is closed until the command ran there.
    Don't "repair" that with a fixed hostname: in compose: it would be copied along with the rest, and that is the only thing that isn't."""
    return socket.gethostname()

def _stage(db: Session) -> bool:
    s, v = os.environ.get("APP_STAGE"), _value(db, STAGE)
    return s in ("dev", "staging") and v.get("stage") == s and bool(_host()) and v.get("host") == _host() and v.get("machine") == _machine()

def _value(db: Session, key: tuple) -> dict:
    r = db.get(M.KV, key, populate_existing=True); return r.value if r and isinstance(r.value, dict) else {}

def _staff(u: M.User | None) -> bool: return bool(u) and u.role in STAFF_ROLES and not u.suspended and not (u.settings or {}).get("deletedAt")

def _same(a: M.User, b: M.User) -> bool:
    """The same account, or the same e-mail. Two accounts without an e-mail can't be told apart: they count as one."""
    x, y = (a.email or "").strip().lower(), (b.email or "").strip().lower()
    return a.id == b.id or x == y

def _test_account(u: M.User) -> bool: return _staff(u) or (u.id in SEEDED and (u.email or "").lower().endswith(("@vibeloop.app", "@demo.vibeloop.app")))

def signed_off(db: Session) -> bool:
    v = _value(db, SIGN)
    if not all(isinstance(v.get(k), str) and v[k] for k in ("by", "and", "text")) or not isinstance(v.get("approvedAt"), int): return False
    a, b = db.get(M.User, v["by"]), db.get(M.User, v["and"])
    may = lambda x: _staff(x) and "privacy.write" in perms.user_perms(db, x)   # now, not when they signed
    return may(a) and may(b) and not _same(a, b)

def _why_not(db: Session, u: M.User | None) -> str | None:
    if not _stage(db): return "stage"
    from . import geo_india_ready
    if geo_india_ready.ready(db) is not True: return "places"
    from .realtime import feature
    if u is None or not feature(db, u, "location"): return "switch"
    from .ads_auction import known_adult
    s = u.settings or {}
    if u.suspended or s.get("deletedAt") or s.get("deleteAt"): return "account"
    users = _value(db, TEST).get("users")
    if not (isinstance(users, dict) and u.id in users and _test_account(u)): return "account"
    return None if known_adult(u) else "age"

def why_not(db: Session, u: M.User | None) -> str | None:
    """For the staff, one word: stage | places | switch | age | account | error; None = open. Never shown to the person. The question writes none of the caller's unsaved
    rows; a database error in it is "no" (the caller's transaction is over then, as with any error)."""
    try:
        with db.no_autoflush: return _why_not(db, u)
    except Exception:
        logging.getLogger("vibeloop.location").exception("the gate could not be asked")
        return "error"

def allowed(db: Session, u: M.User | None) -> bool: return why_not(db, u) is None


class TesterIn(BaseModel): userId: str = Field(min_length=1, max_length=40); reason: str = Field(min_length=10, max_length=300)
class SignIn(BaseModel): text: str = Field(min_length=20, max_length=2000)
class ReasonIn(BaseModel): reason: str = Field(min_length=10, max_length=300)

def _lock(db: Session, key: tuple) -> dict:
    """The row, held until the end of the request: two members of the staff at once don't overwrite each other."""
    from sqlalchemy.dialects.postgresql import insert as pg
    from sqlalchemy.dialects.sqlite import insert as lite
    ins = pg if db.get_bind().dialect.name == "postgresql" else lite
    db.execute(ins(M.KV).values(ns=key[0], key=key[1], value={}).on_conflict_do_nothing())
    v = db.get(M.KV, key, with_for_update=True, populate_existing=True).value
    return dict(v) if isinstance(v, dict) else {}

def _put(db: Session, key: tuple, v: dict): db.get(M.KV, key).value = v

@router.get("/admin/location/gate")
def get_gate(uid: str | None = None, a: M.User = Depends(CONFIG), db: Session = Depends(get_db)):
    v = _value(db, SIGN); users = _value(db, TEST).get("users"); u = db.get(M.User, uid) if uid else None
    return {"stage": _stage(db), "signedOff": signed_off(db), "signoff": {k: v.get(k) for k in ("text", "by", "and", "at", "approvedAt")} if v else None,
            "testers": sorted(users) if isinstance(users, dict) else [], **({"uid": uid, "closedBy": why_not(db, u)} if uid else {})}

@router.post("/admin/location/testers")
def add_tester(b: TesterIn, a: M.User = Depends(CONFIG), db: Session = Depends(get_db)):
    u = db.get(M.User, b.userId)
    if not u or not _test_account(u): raise HTTPException(400, "Only the staff's own accounts and the seeded test accounts can be test accounts")
    v = _lock(db, TEST); users = v.get("users") if isinstance(v.get("users"), dict) else {}
    if len(users) >= 50 and u.id not in users: raise HTTPException(400, "At most 50 test accounts")
    _put(db, TEST, {"users": {**users, u.id: {"by": a.id, "at": M.now_ms()}}}); audit(db, a.handle, "location.tester.add", f"{u.id} ({b.reason})"); db.commit()
    return {"ok": True}

@router.post("/admin/location/testers/{uid}/remove")
def drop_tester(uid: str, b: ReasonIn, a: M.User = Depends(CONFIG), db: Session = Depends(get_db)):
    v = _lock(db, TEST); users = v.get("users") if isinstance(v.get("users"), dict) else {}
    if uid not in users: raise HTTPException(404, "Not a test account")
    _put(db, TEST, {"users": {k: x for k, x in users.items() if k != uid}}); audit(db, a.handle, "location.tester.remove", f"{uid} ({b.reason})"); db.commit()
    return {"ok": True}

@router.post("/admin/location/signoff")
def ask_signoff(b: SignIn, a: M.User = Depends(PRIVACY), db: Session = Depends(get_db)):
    """First person: the text of the legal advice. A new text ends the old sign-off."""
    _lock(db, SIGN); _put(db, SIGN, {"by": a.id, "at": M.now_ms(), "text": b.text.strip()}); audit(db, a.handle, "location.signoff.ask", b.text.strip()[:250]); db.commit()
    return {"waitsForSecond": True}

@router.post("/admin/location/signoff/approve")
def approve_signoff(b: SignIn, a: M.User = Depends(PRIVACY), db: Session = Depends(get_db)):
    """Second person: sends the text they read; another text, or the same person, is refused."""
    v = _lock(db, SIGN)
    if not v.get("by") or v.get("approvedAt"): raise HTTPException(409, "Nothing waits for a second person")
    first = db.get(M.User, v["by"])
    if not _staff(first) or _same(a, first): raise HTTPException(403, "A different member of the staff must approve this")
    if b.text.strip() != v.get("text"): raise HTTPException(409, "The text has changed. Read it again.")
    _put(db, SIGN, {**v, "and": a.id, "approvedAt": M.now_ms()}); audit(db, a.handle, "location.signoff.approve", f"with {first.handle}"); db.commit()
    return {"signedOff": signed_off(db)}

@router.post("/admin/location/signoff/withdraw")
def withdraw_signoff(b: ReasonIn, a: M.User = Depends(PRIVACY), db: Session = Depends(get_db)):
    """Closing needs one person."""
    _lock(db, SIGN); _put(db, SIGN, {}); audit(db, a.handle, "location.signoff.withdraw", b.reason); db.commit()
    return {"signedOff": False}


def set_stage(db: Session, stage: str, typed: str = "", say=print):
    """On the server only: which database this is, with the server's own public host. Shows where it would write first; a database with ordinary people in it is refused
    unless the operator typed that host back (a production can carry a copied staging .env)."""
    if stage not in ("dev", "staging") or os.environ.get("APP_STAGE") != stage or not _host(): raise SystemExit("APP_STAGE (dev or staging) and PUBLIC_API_URL must be set on this server and agree")
    from sqlalchemy import func, select
    everybody = db.scalar(select(func.count()).select_from(M.User)) or 0
    people = db.scalar(select(func.count()).select_from(M.User).where(M.User.role.not_in(STAFF_ROLES), M.User.id.not_in(SEEDED))) or 0
    say(f"host {_host()} · machine {_machine()} · database {db.get_bind().url.database} · accounts {everybody}, neither staff nor seeded {people}")
    if people and typed != _host(): raise SystemExit(f"There are {people} ordinary accounts in this database. If it really is a test server, type its host as the second word. Nothing was written.")
    db.merge(M.KV(ns=STAGE[0], key=STAGE[1], value={"stage": stage, "host": _host(), "machine": _machine(), "at": M.now_ms()})); audit(db, "server", "location.stage", f"{stage} {_host()}"); db.commit()

if __name__ == "__main__":
    import sys
    from .db import SessionLocal
    with SessionLocal() as s: set_stage(s, *(sys.argv[1:3] or [""]))
