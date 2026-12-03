"""Change or reset a password (owner decision, 29 Nov 2026; .coord/OWNER_DECISIONS). R114 port; features.passwordChange, OFF.

  POST /me/password {current, new, totp?}                      signed in; needs the current password, and the authenticator code when 2FA is on
  POST /admin/users/{uid}/password-reset {password, totp?, reason}   owner only, re-confirming the owner's own password (and 2FA):
                                                               returns a one-time code ONCE. Never for an owner account.
  GET  /auth/password-reset                                    a plain page where the person enters that code. The code is never in a URL.
  POST /auth/password-reset (form: code, new, again, totp)     uses the code

Codes: 30 minutes, one live per account, stored hashed, 5 wrong tries end it, and any password change ends it. Every change signs the
account out everywhere. Nothing here logs, audits or returns a password. Payouts pause 72 h after a reset (as after account recovery)."""
import hashlib, hmac, html, secrets
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .ratelimit import client_ip, enforce
from .routes_roles import owner_only
from .security import audit, current_user, hash_password, password_ok, retired, verify_password

class _NoEcho(APIRoute):
    """The default 422 answer repeats what was sent. Here that could be a password, so it says only that the request wasn't right."""
    def get_route_handler(self):
        inner = super().get_route_handler()
        async def handler(req: Request):
            try: return await inner(req)
            except RequestValidationError: return JSONResponse({"detail": "Check the fields and try again. Nothing was changed."}, 422, headers={"Cache-Control": "no-store"})
        return handler

router = APIRouter(route_class=_NoEcho)
NS, TTL_MS, MAX_TRIES = "pwreset", 30 * 60_000, 5
BAD = "That code is wrong, used or expired. Ask for a new one."


def _on(db: Session):
    from .realtime import feature
    if not feature(db, None, "passwordChange"): raise HTTPException(404, "Not found")

def _hash(code: str) -> str: return hashlib.sha256(code.encode()).hexdigest()

def _factor_ok(db: Session, u: M.User, code: str | None) -> bool:
    """Same check as sign-in: an authenticator code (each works once) or an unused recovery code. Nothing is used up unless the caller commits."""
    if not u.totp_secret: return True
    from .routes_security import check_second_factor
    db.flush(); return bool(code) and check_second_factor(db, u, code) is not None

def _limit(uid: str, req: Request):
    """Own counters: neither this account's nor this network's sign-in tries are used up here, or the other way round."""
    ip = client_ip(req); enforce("mfa_verify", "password:" + uid[:60], ip=("password-ip:" + ip) if ip else "")

def _lock(db: Session, uid: str) -> M.User | None: return db.get(M.User, uid, with_for_update=True, populate_existing=True)

def _drop_code(db: Session, uid: str):
    if (r := db.get(M.KV, (NS, uid), with_for_update=True, populate_existing=True)): db.delete(r); db.flush()

def _apply(db: Session, u: M.User, pw: str, kind: str, ip: str):
    from .routes_security import event
    u.password_hash = hash_password(pw); u.token_version = (u.token_version or 0) + 1
    from .session_end import end; db.flush(); end(db, u.id)   # every sign-in, and the push messages of every phone
    _drop_code(db, u.id); event(db, u, kind, "signed out everywhere", ip); audit(db, u.handle, f"account.{kind}", "signed out everywhere")
    db.add(M.Notice(user_id=u.id, kind="system", title="Your password was changed", body="Every device was signed out. If this wasn't you, contact support now.", route="SecurityCenter"))

def _new_ok(u: M.User, pw: str):
    if p := password_ok(pw): raise HTTPException(400, p)
    if verify_password(pw, u.password_hash): raise HTTPException(400, "Choose a password different from the current one")


class ChangeIn(BaseModel):
    current: str = Field(max_length=200); new: str = Field(max_length=200); totp: str | None = Field(default=None, max_length=24)

@router.post("/me/password")
def change(b: ChangeIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db)
    if p := password_ok(b.new): raise HTTPException(400, p)   # says nothing about the account, so it uses up no try
    _limit(u.id, req)
    u = _lock(db, u.id)
    if not u.password_hash or u.password_hash.startswith("!"): raise HTTPException(409, "This account signs in with a code and has no password")
    if not (verify_password(b.current, u.password_hash) and _factor_ok(db, u, b.totp)):   # one answer, so it doesn't say which part was right
        audit(db, u.handle, "account.password_change_failed"); db.commit(); raise HTTPException(403, "That didn't match. Nothing was changed.")
    _new_ok(u, b.new); _apply(db, u, b.new, "password_changed", client_ip(req)); db.commit()
    return {"ok": True, "signedOut": True}


class ResetIn(BaseModel):
    password: str = Field(max_length=200); totp: str | None = Field(default=None, max_length=24); reason: str = Field(min_length=5, max_length=200)

@router.post("/admin/users/{uid}/password-reset")
def make_code(uid: str, b: ResetIn, req: Request, a: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    _on(db); _limit(a.id, req)
    if not (not retired(b.password) and verify_password(b.password, a.password_hash) and _factor_ok(db, a, b.totp)):
        audit(db, a.handle, "account.password_reset_refused", uid); db.commit(); raise HTTPException(403, "Your own password or code didn't match. Nothing was changed.")
    u = _lock(db, uid)
    if not u or (u.settings or {}).get("deletedAt"): raise HTTPException(404, "No such user")
    if u.role == "owner": raise HTTPException(409, "An owner's password is never reset here.")
    code, exp = secrets.token_urlsafe(24), M.now_ms() + TTL_MS
    _drop_code(db, u.id); db.add(M.KV(ns=NS, key=u.id, value={"h": _hash(code), "exp": exp, "tries": 0}))
    from .routes_security import event
    event(db, u, "password_reset_issued", a.handle); audit(db, a.handle, "account.password_reset_issued", f"{u.handle}: {b.reason.strip()}"); db.commit()
    return JSONResponse({"code": f"{u.id}.{code}", "expiresAt": exp, "page": "/auth/password-reset",
                         "message": "Shown once. Give it to the person yourself, over a channel you trust. It works once, for 30 minutes."}, headers={"Cache-Control": "no-store"})


PAGE = """<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Set a new password</title>
<style>body{{font-family:system-ui,sans-serif;background:#F3F4F8;color:#111;margin:0;padding:24px}}main{{max-width:420px;margin:auto;background:#fff;border-radius:22px;padding:24px}}
label{{display:block;margin-top:14px;font-weight:600}}input{{width:100%;box-sizing:border-box;padding:12px;border:1px solid #9aa;border-radius:12px;font-size:16px}}
button{{width:100%;border:0;border-radius:14px;padding:15px;margin-top:20px;font-size:16px;font-weight:700;background:#1B2A7A;color:#fff}}</style></head>
<body><main><h1>Set a new password</h1>{body}</main></body></html>"""
FORM = """<form method=post action="/auth/password-reset" autocomplete=off><label for=c>One-time code</label><input id=c name=code required maxlength=120>
<label for=n>New password (8 characters or more, upper and lower case and a number)</label><input id=n name=new type=password required maxlength=200 autocomplete=new-password>
<label for=a>New password again</label><input id=a name=again type=password required maxlength=200 autocomplete=new-password>
<label for=t>Authenticator or recovery code, if you use one</label><input id=t name=totp maxlength=24><button>Set password</button></form>"""

def _page(body: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(PAGE.format(body=body), status, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
                        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"})

@router.get("/auth/password-reset", response_class=HTMLResponse)
def reset_page(db: Session = Depends(get_db)): _on(db); return _page(FORM)

@router.post("/auth/password-reset", response_class=HTMLResponse)
def use_code(req: Request, code: str = Form("", max_length=120), new: str = Form("", max_length=200), again: str = Form("", max_length=200),
             totp: str = Form("", max_length=24), db: Session = Depends(get_db)):
    _on(db); uid, _, secret = code.strip().partition(".")
    _limit("reset:" + uid, req)
    def no(msg: str, status: int = 400): db.commit(); return _page(f"<p role=alert><b>{html.escape(msg)}</b></p>" + FORM, status)
    u = _lock(db, uid) if uid else None      # user row first, then the code row: the same order everywhere in this file
    r = db.get(M.KV, (NS, uid), with_for_update=True, populate_existing=True) if u else None
    if not r or u.role == "owner" or (u.settings or {}).get("deletedAt") or r.value["exp"] < M.now_ms() or r.value["tries"] >= MAX_TRIES: return no(BAD)
    if not hmac.compare_digest(r.value["h"], _hash(secret)) or not _factor_ok(db, u, totp):
        r.value = {**r.value, "tries": r.value["tries"] + 1}; return no(BAD)
    if new != again: db.rollback(); return no("The two passwords don't match.")   # rollback: an authenticator or recovery code is not used up
    try: _new_ok(u, new)
    except HTTPException as e: db.rollback(); return no(str(e.detail))
    from .routes_recovery import start_cooldown
    _apply(db, u, new, "password_reset", client_ip(req)); start_cooldown(db, u.id, "password reset"); db.commit()
    return _page("<p>Password set. Every device was signed out. You can sign in now.</p>")
