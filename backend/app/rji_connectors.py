"""RAJI outside connectors (owner via vibeloop4, 21 Dec; features.rajiConnectors OFF). A person links THEIR OWN Google (mail, calendar),
Notion or GitHub through that service's own sign-in page (OAuth). LoopVib never sees or asks for their password. Read-only scopes.
The tokens are encrypted on the server (crypto_store), never sent back to the phone, and removed when the person unlinks.
Each service's app id and secret are entered by staff in admin (the secret is write-only); with none entered the service stays closed.
GET  /rji/connectors · GET /rji/connect/{svc}/start · GET /rji/connect/{svc}/back?code&state · DELETE /rji/connectors/{svc}
GET/PUT /admin/rji/connectors"""
import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("rajiConnectors", False); META["rajiConnectors"] = ("core", "vibeloop10", "high", ["rji"])
router = APIRouter(tags=["rji"])
NS, CFG, STATE = "rjiConn", "rjiConnCfg", "rjiConnState"
SERVICES = {
    "google": {"name": "Google mail and calendar", "auth": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token",
               "scope": "https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/calendar.readonly", "extra": {"access_type": "offline", "prompt": "consent"}},
    "notion": {"name": "Notion", "auth": "https://api.notion.com/v1/oauth/authorize", "token": "https://api.notion.com/v1/oauth/token", "scope": "", "extra": {"owner": "user"}},
    "github": {"name": "GitHub", "auth": "https://github.com/login/oauth/authorize", "token": "https://github.com/login/oauth/access_token", "scope": "read:user repo:status", "extra": {}},
}


def _cfg(db: Session) -> dict:
    r = db.get(M.KV, (CFG, "all")); return dict((r.value if r else None) or {})


def _svc(db: Session, svc: str) -> tuple[dict, dict]:
    if svc not in SERVICES: raise HTTPException(404, "Unknown service")
    c = _cfg(db).get(svc) or {}
    if not c.get("clientId") or not c.get("secret"): raise HTTPException(404, f"{SERVICES[svc]['name']} can't be linked yet")
    return SERVICES[svc], c


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rajiConnectors") is not True: raise HTTPException(404, "Not available")


def _back_url(svc: str) -> str:
    from .config import PUBLIC_API_URL
    return f"{PUBLIC_API_URL}/rji/connect/{svc}/back"


@router.get("/rji/connectors")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, (NS, u.id)); have = (r.value if r else None) or {}; cfg = _cfg(db)
    return {"services": [{"id": k, "name": s["name"], "linked": k in have, "since": (have.get(k) or {}).get("at"), "open": bool((cfg.get(k) or {}).get("clientId"))} for k, s in SERVICES.items()]}


@router.get("/rji/connect/{svc}/start")
def start(svc: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); s, c = _svc(db, svc); st = secrets.token_urlsafe(24)
    kv_put(db, STATE, st, {"uid": u.id, "svc": svc, "at": M.now_ms()}); db.commit()
    q = {"client_id": c["clientId"], "redirect_uri": _back_url(svc), "response_type": "code", "state": st, **({"scope": s["scope"]} if s["scope"] else {}), **s["extra"]}
    return {"url": s["auth"] + "?" + urlencode(q), "say": f"Sign in on {s['name']}'s own page. LoopVib never sees your password."}


def _any_on(db: Session = Depends(get_db)) -> None:
    from .config_resolver import resolve
    f = resolve(db)["features"]
    if f.get("rji") is not True or f.get("rajiConnectors") is not True: raise HTTPException(404, "Not available")   # off: no sign-in link is read


@router.get("/rji/connect/{svc}/back", dependencies=[Depends(_any_on)])
def back(svc: str, code: str = Query(min_length=4, max_length=2000), state: str = Query(min_length=10, max_length=80), db: Session = Depends(get_db)):
    st = db.get(M.KV, (STATE, state)); v = (st.value if st else None) or {}
    if not st or v.get("svc") != svc or M.now_ms() - int(v.get("at") or 0) > 600_000: raise HTTPException(400, "This sign-in link has run out. Start again in LoopVib.")
    db.delete(st); u = db.get(M.User, v["uid"]); _on(db, u); s, c = _svc(db, svc)
    import httpx
    from .crypto_store import decrypt, encrypt
    db.commit()     # no database connection is held while the service answers
    r = httpx.post(s["token"], data={"grant_type": "authorization_code", "code": code, "redirect_uri": _back_url(svc), "client_id": c["clientId"], "client_secret": decrypt(c["secret"])},
                   headers={"Accept": "application/json"}, timeout=15)
    if r.status_code >= 400 or "access_token" not in (j := r.json()): raise HTTPException(502, f"{s['name']} did not link. Please try again.")
    row = kv_lock(db, NS, u.id, {}); have = dict(row.value or {}); have[svc] = {"token": encrypt(__import__("json").dumps(j)), "at": M.now_ms()}; row.value = have
    audit(db, u.handle, "rji.connect", svc); db.commit()
    return {"ok": True, "say": f"{s['name']} is linked. You can unlink it any time in RAJI."}


@router.delete("/rji/connectors/{svc}")
def unlink(svc: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if svc not in SERVICES: raise HTTPException(404, "Unknown service")
    row = kv_lock(db, NS, u.id, {}); have = dict(row.value or {}); had = have.pop(svc, None) is not None; row.value = have
    if had: audit(db, u.handle, "rji.unlink", svc)
    db.commit(); return {"ok": True}


class CfgIn(BaseModel): service: str = Field(pattern="^(google|notion|github)$"); clientId: str = Field("", max_length=200); secret: str | None = Field(None, max_length=400)


@router.get("/admin/rji/connectors")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config.read"))):
    c = _cfg(db); return {"services": [{"id": k, "name": s["name"], "clientId": (c.get(k) or {}).get("clientId", ""), "secretSet": bool((c.get(k) or {}).get("secret")),
                                        "backUrl": _back_url(k)} for k, s in SERVICES.items()], "note": "Not in use yet: the app has no page for this and RAJI doesn't read linked accounts. An app id and secret kept here are encrypted and never shown again."}


@router.put("/admin/rji/connectors")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff: M.User = Depends(perm("config"))):
    from .crypto_store import encrypt
    row = kv_lock(db, CFG, "all", {}); c = dict(row.value or {}); x = dict(c.get(b.service) or {}); x["clientId"] = b.clientId.strip()
    if b.secret is not None: x["secret"] = encrypt(b.secret) if b.secret else None
    c[b.service] = x; row.value = c; audit(db, staff.handle, "rji.connectors.cfg", b.service); db.commit(); return admin_get(db)
