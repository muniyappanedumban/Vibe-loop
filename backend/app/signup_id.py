"""R193 (owner approved 12 Dec, .coord/R193_SIGNUP_ID_vibeloop3.md): a new account opens only after ONE ID proof is accepted.
Switch features.signupId, OFF by default. Settings (admin, Switch Desk): safety.signupIdKinds = which documents count (any of aadhaar, pan, voter_id,
driving_licence, passport). The proof itself lives in the R123 trust vault (trust.py): encrypted, private, Aadhaar masked only, staff access
audited, in erasure and export; staff accept or refuse it in the existing /admin/trust queue. Nothing here stores a document.

Only accounts made while the switch is ON wait (profile.idPending, set at sign-up); nobody who already has an account is locked out.
While waiting, the account can sign in, read its own data, upload the proof, export, delete itself and ask support. Everything else
answers 403 code id_pending until a document of an allowed kind is accepted."""
import time
from .route_path import route_path
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import current_user_any

router = APIRouter()
KINDS = ("aadhaar", "pan", "voter_id", "driving_licence", "passport")
# what a waiting account may still do (prefix match on the path, any method). /me/consents: Terms and Privacy are accepted BEFORE an ID is uploaded
OPEN = ("/auth/", "/app-config", "/config", "/me/signup-id", "/me/consents", "/me/trust/", "/trust/", "/me/export", "/me/delete", "/me/standing",
        "/support/", "/legal", "/health", "/i18n")


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(feature(db, u, "signupId"))


def kinds(db: Session, u: M.User | None = None) -> list[str]:
    from .user_app import setting
    v = setting(db, "safety.signupIdKinds", u)
    got = [k for k in (v if isinstance(v, list) else KINDS) if k in KINDS]
    return got or list(KINDS)      # an empty list would lock every new account out forever: all five instead


def mark_new(db: Session, u: M.User) -> None:
    """Called once when an account is made. While the switch is ON the account waits for its ID proof."""
    if on(db, u):
        p = dict(u.profile or {}); p["idPending"] = True; u.profile = p


def state(db: Session, u: M.User) -> str:
    """open | pending | in_review | refused. A waiting account whose document was accepted opens (and stays open)."""
    p = u.profile or {}
    if not p.get("idPending") or not on(db, u): return "open"
    from .trust_models import TrustDoc
    docs = db.scalars(select(TrustDoc).where(TrustDoc.user_id == u.id, TrustDoc.kind.in_(kinds(db, u)))).all()
    if any(d.status == "accepted" for d in docs):
        from .private_account import fresh; fresh(db, u)   # profile read anew under the lock before it is written (profile_lock)
        p = dict(u.profile or {}); p.pop("idPending", None); u.profile = p; db.commit()
        return "open"
    if any(d.status in ("added", "in_review") for d in docs): return "in_review"
    if docs and all(d.status in ("refused", "reupload") for d in docs): return "refused"
    return "pending"


def _same_name(a: str, b: str) -> bool:
    w = lambda x: {t for t in "".join(ch if ch.isalpha() else " " for ch in (x or "").lower()).split() if len(t) > 1}
    x, y = w(a), w(b)
    return bool(x and y) and (x <= y or y <= x or len(x & y) >= 2)


def checks(db: Session, u: M.User, d) -> list[dict]:
    """R193 (b) automatic checker, on our own server, no paid AI and no new package: what can be checked from what the person typed
    and their profile. It never approves anything: staff decide in /admin/trust. Reading the picture itself (OCR) waits for the owner's OK on a package."""
    import json
    from . import crypto_store as C
    from .routes_trust import age_of
    from . import first_release as FR
    f = json.loads(C.decrypt(d.fields_enc) or "{}") if d.fields_enc else {}
    birth = (u.profile or {}).get("birthDate") or ""
    out = [{"check": "photo", "ok": bool(d.files_enc)}]
    if d.kind == "aadhaar": out.append({"check": "aadhaar_masked", "ok": bool(d.last4) and not d.number_enc})
    if "name" in f: out.append({"check": "name_matches", "ok": _same_name(f["name"], u.name or "")})
    if f.get("dob"): out.append({"check": "dob_matches", "ok": f["dob"] == birth})
    if f.get("yob"): out.append({"check": "dob_matches", "ok": birth[:4] == f["yob"]})
    age = age_of(birth) if birth else None
    out.append({"check": "old_enough", "ok": age is not None and age >= FR.MIN_AGE})
    return out


@router.get("/me/signup-id")
def my_signup_id(u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    st = state(db, u); res = {"on": on(db, u), "state": st, "kinds": kinds(db, u)}
    if st in ("in_review", "refused"):
        from .trust_models import TrustDoc
        d = db.scalar(select(TrustDoc).where(TrustDoc.user_id == u.id, TrustDoc.kind.in_(res["kinds"])).order_by(TrustDoc.at.desc()).limit(1))
        if d: res["checks"] = checks(db, u, d)
        if d and st == "refused" and d.reason: res["reason"] = d.reason      # the person is told what to correct
    return res


@router.get("/admin/trust/signups")
def waiting(after: str | None = Query(None, max_length=80), limit: int = Query(50, ge=1, le=100), a: M.User = Depends(perm("trust_docs")), db: Session = Depends(get_db)):
    """New accounts whose ID proof staff still have to read, oldest first. The check queue doesn't hold them: a sign-up sends a document, not a check."""
    from .paging import oldest
    from .trust_models import TrustDoc
    if not on(db, None): return {"on": False, "items": [], "next": None}
    q = select(TrustDoc).join(M.User, M.User.id == TrustDoc.user_id).where(TrustDoc.status.in_(("added", "in_review")), TrustDoc.kind.in_(kinds(db)), TrustDoc.user_id != a.id,
                                                                           M.User.profile["idPending"].as_boolean() == True)  # noqa: E712
    rows, nxt = oldest(db, q, TrustDoc.at, TrustDoc.id, limit, after)
    who = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_([d.user_id for d in rows] or [""])))}
    return {"on": True, "next": nxt, "items": [{"docId": d.id, "userId": d.user_id, "handle": who[d.user_id].handle, "kind": d.kind, "at": d.at, "checks": checks(db, who[d.user_id], d)} for d in rows if d.user_id in who]}


_cache: dict = {"at": 0.0, "any": False}

def _anyone_waits() -> bool:
    """Cheap pre-check for the middleware: is the switch on for anyone at all (30 s cache)? OFF = no extra query per request."""
    if time.monotonic() - _cache["at"] < 30: return _cache["any"]
    from .db import SessionLocal
    from .feature_registry import asked
    from . import config_resolver as R
    db = SessionLocal()
    try: _cache["any"] = bool(asked(R.resolve(db, None)["features"], "signupId")) or bool(db.scalar(select(M.User.id).where(M.User.profile["idPending"].as_boolean() == True).limit(1)))  # noqa: E712
    except Exception: _cache["any"] = False
    finally: db.close()
    _cache["at"] = time.monotonic(); return _cache["any"]


def _waiting(authorization: str) -> bool:
    from .db import SessionLocal
    from .security import decode_access
    db = SessionLocal()
    try:
        try: u = db.get(M.User, decode_access(authorization[7:].strip()).get("sub"))
        except Exception: return False      # a bad token: the route's own auth answers
        return bool(u and (u.profile or {}).get("idPending")) and state(db, u) != "open"
    finally: db.close()


class SignupIdMiddleware:
    """Pure ASGI. Only a signed-in account that is still waiting for its ID proof is stopped, and only outside OPEN."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            path = route_path(scope)
            auth = dict(scope.get("headers") or []).get(b"authorization", b"").decode("latin-1")
            if auth.lower().startswith("bearer ") and path != "/me" and not path.startswith(OPEN):
                from starlette.concurrency import run_in_threadpool
                if await run_in_threadpool(_anyone_waits) and await run_in_threadpool(_waiting, auth):
                    from fastapi.responses import JSONResponse
                    await JSONResponse({"detail": "Your account opens after your ID proof is approved", "code": "id_pending"}, status_code=403,
                                       headers={"X-Error-Code": "id_pending"})(scope, receive, send)
                    return
        await self.app(scope, receive, send)
