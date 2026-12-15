"""paidAi: ONE server lock over every paid AI service (owner's decision, 13 Dec: all AI at zero cost to the owner, no paid AI anywhere, not even
as a fallback). Owner's rule, 16 Dec: never a paid AI model anywhere, so the lock is CLOSED for everyone, the owner too (OPEN_ALLOWED = False):
a saved "on" counts for nothing and PUT on answers 403. Only a change of this file could open it. OFF by default. While it is off no paid AI host is called, whatever other switch, plan or saved key says: claude_ai.config answers
None (so the help assistant and RAJI's outside model answer without it), the admin's AI key test is refused, and "Advanced cloud model" is off in
every plan. The connectors are kept, not deleted.

It is not a feature switch on purpose: it lives in its own row (money / paidAi), so no layer, preset, rollout or bulk change can turn it on.
  GET /admin/paid-ai            config permission
  PUT /admin/paid-ai {on, reason}   ON: refused while OPEN_ALLOWED is False; OFF: anyone with config permission
Free, self-hosted models (Ollama at the admin's serverUrl) cost nothing per use, so they stay open, but only at an address on the server's
own list (RJI_MODEL_SERVERS, commas between; always there: OLLAMA_URL and this machine's port 11434) that is also this machine or a private address.
Checked when it is saved and again at every call (a name can start resolving elsewhere). A new model server is added to the list, no rebuild. Redirects are
never followed."""
import os
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["paid-ai"])
STAFF = perm("config")
from .routes_integrations import PAID_AI_HOSTS as HOSTS      # every paid AI host the server has a connector for; the names live with the connectors

OPEN_ALLOWED = False      # owner, 16 Dec: never a paid AI model. The connectors stay in the code; nothing in the admin or the database opens them.


def on(db: Session) -> bool:
    if not OPEN_ALLOWED: return False
    r = db.get(M.KV, ("money", "paidAi")); return bool(r and isinstance(r.value, dict) and r.value.get("on") is True)

def refuse(db: Session) -> None:
    if not on(db): raise HTTPException(403, "Paid AI services are locked off")

def private_only(url: str) -> bool:
    """True when the address is this machine or a private network on EVERY address its name resolves to. A public address could be a paid model
    host under another name, so a model server there needs the lock open. A name that does not resolve is not private."""
    import ipaddress, socket
    from urllib.parse import urlparse
    host = (urlparse(url).hostname or "").lower()
    if not host: return False
    try: addrs = {i[4][0].split("%")[0] for i in socket.getaddrinfo(host, None)}
    except OSError: return False
    def ok(a):
        ip = ipaddress.ip_address(a); return (ip.is_loopback or ip.is_private) and not ip.is_link_local
    return bool(addrs) and all(ok(a) for a in addrs)

def _origin(url: str) -> tuple | None:
    """(scheme, host, port) of a plain server address; None for anything more (a name and password, a path, a query)."""
    from urllib.parse import urlsplit
    try: p = urlsplit((url or "").strip()); port = p.port
    except ValueError: return None
    if p.scheme not in ("http", "https") or not p.hostname or "@" in p.netloc or p.path not in ("", "/") or p.query or p.fragment: return None
    return p.scheme, p.hostname.lower(), port or (443 if p.scheme == "https" else 80)

def servers() -> list[str]:
    """The model servers this server may call. Set where the server runs, never typed in the admin."""
    own = ["http://127.0.0.1:11434", "http://localhost:11434", os.environ.get("OLLAMA_URL", "")]
    return list(dict.fromkeys(u.strip().rstrip("/") for u in (*own, *os.environ.get("RJI_MODEL_SERVERS", "").split(",")) if _origin(u)))

def url_allowed(url: str) -> bool:
    o = _origin(url)
    return o is not None and o in {_origin(u) for u in servers()} and private_only(url)

def _json(db: Session) -> dict:
    r = db.get(M.KV, ("money", "paidAi")); v = (r.value if r else None) or {}
    return {"on": v.get("on") is True, "reason": v.get("reason"), "by": v.get("by"), "at": v.get("at"), "hosts": list(HOSTS), "closed": not OPEN_ALLOWED}

@router.get("/admin/paid-ai")
def get_lock(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return _json(db)

class LockIn(BaseModel):
    on: bool; reason: str = Field(min_length=10, max_length=300)

@router.put("/admin/paid-ai")
def put_lock(b: LockIn, authorization: str = Header(default=""), x_step_up: str = Header(default=""), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if b.on:
        if not OPEN_ALLOWED: raise HTTPException(403, "Paid and outside AI is closed for good (owner's rule). Only free models on our own servers are used.")
        if a.role != "owner": raise HTTPException(403, "Only the owner can allow paid AI services")
        from .stepup import require_step_up
        require_step_up("admin_change", always=True)(authorization, x_step_up, a, db)
    db.merge(M.KV(ns="money", key="paidAi", value={"on": b.on, "reason": b.reason, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "paid_ai.lock", f"{'on' if b.on else 'off'}: {b.reason}"[:300]); db.commit(); return _json(db)
