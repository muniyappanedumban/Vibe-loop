"""Company sign-in (SSO) with OpenID Connect (features.entSso, OFF; needs enterprise). The company's own sign-in page proves its people on the Ads website.

  GET/PUT/DELETE /ent/sso          the company's setup (owner or admin); the secret is kept encrypted and never sent back
  POST/DELETE /ent/sso/link        a person of the company connects, or disconnects, their own account
  POST /auth/company/start         {email} -> the company's sign-in page; POST /auth/company/finish {code, state} -> the same answer as /auth/login
  GET /admin/ent/sso, PUT /admin/ent/sso/site, POST /admin/ent/sso/{cid}/{approve|refuse|stop}

Rules, all on the server:
- A setup works only after LoopVib staff approved it (they check that the company owns the email domain), and every change waits for approval again.
- A LoopVib account belongs to a person. So the company can't sign in as somebody by naming their email: each person connects their own account once, while signed in
  the usual way, and can disconnect it. No account is made here, staff accounts are never connected, and a person's own 2-step code is still asked.
- Such a sign-in opens the company's pages of the Ads website only (OPEN below), never the person's chats, posts, settings or another business: the company runs its own
  sign-in page, so whatever it opens, the company could open. It ends with the connection, "sign out everywhere", a new password, and when the person leaves.
- Only a present member of that company signs in; who leaves, or a frozen company, can't.
- Code flow with PKCE, a state used once within ten minutes, and the ID token checked: signature, issuer, client, nonce, time, and an email at the company's domain.
- The company's servers are asked through the checked connection (link_preview.CheckedBackend): https, public addresses only, no redirects."""
import base64, hashlib, json, re, secrets
from typing import Literal
from urllib.parse import urlencode, urlsplit
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import biz_access as BA, models as M, models_ads as A
from .crypto_store import decrypt, encrypt
from .db import get_db
from .enterprise import Ctx, company, note_act, on
from .enterprise_admin import staff
from .enterprise_models import EntCompany
from .kvutil import kv_lock, kv_ms
from .perms import is_staff, perm
from .security import audit, current_user
from .stepup import require_step_up

router = APIRouter(); MKT = perm("marketing")      # named here so the static guard check sees it (test_staff_access)
# Every address is named: a page added later stays closed until somebody decides. Left out on purpose, because they are the person's own or act in their name: lead forms, chats with
# leads, invitations, Glow settings, studio drafts, opening another business, changing this sign-in, "sign out everywhere".
OPEN = {tuple(x.split(" ")) for x in """
GET /me|GET /app-config|GET /holidays|GET /geo/states|GET /geo/pin/*|GET /places/search|GET /legal/company|GET /ads/library|GET /support/help|GET /support/help/*|GET /text-styles|GET /text-styles/fonts/*
POST /auth/logout|POST /me/step-up|POST /me/step-up/code|DELETE /ent/sso/link|GET /ent/sso
GET /ent/me|GET /ent/dashboard|GET /ent/brands|GET /ent/branches|GET /ent/branches.csv|POST /ent/branches|PUT /ent/branches/*|POST /ent/branches/check|POST /ent/branches/import|GET /ent/batches|POST /ent/batches/*/undo
GET /ent/people|PUT /ent/people/*/scope|PUT /ent/settings|GET /ent/activity|GET /ent/approvals|POST /ent/approvals/*|POST /ent/approvals/*/withdraw|GET /ent/budgets|PUT /ent/budgets|POST /ent/budgets/move
GET /ent/campaigns|POST /ent/campaigns|POST /ent/campaigns/check|GET /ent/campaigns/*|PUT /ent/campaigns/*|POST /ent/campaigns/*/*|GET /ent/campaigns/*/report|GET /ent/help|GET /ent/rji|POST /ent/rji/ask
GET /ent/prices|GET /ent/payments|POST /ent/payments|POST /ent/payments/*/pay|GET /ent/invoices/*|GET /ent/deals|POST /ent/deals|POST /ent/deals/*/*
GET /org|GET /org/public-page|PUT /org/public-page|GET /org/enquiries|POST /org/enquiries/*
GET /business/account|GET /business/brands|POST /business/brands|PUT /business/brands/*|POST /business/brands/*/archive|GET /business/audiences|POST /business/audiences|DELETE /business/audiences/*
GET /business/campaigns|POST /business/campaigns|GET /business/campaigns/archived|GET /business/campaigns/templates|POST /business/campaigns/estimate|POST /business/campaigns/quote|POST /business/campaigns/from-package
PUT /business/campaigns/*|DELETE /business/campaigns/*|POST /business/campaigns/*/*|GET /business/campaigns/*/groups|PUT /business/campaigns/*/groups|GET /business/campaigns/*/billing-events|POST /business/campaigns/*/billing-events/*/dispute
GET /business/campaigns/*/delivery|GET /business/campaigns/*/results|GET /business/campaigns/*/bill-preview|GET /business/campaigns/*/suggestions|PUT /business/campaigns/*/budget|GET /business/campaigns/*/versions
GET /business/campaigns/*/creatives|GET /business/campaigns/*/measurement|GET /business/campaigns/*/audience|POST /business/campaigns/*/qr/*|GET /business/campaigns/*/qr-codes
GET /business/campaigns/*/report|GET /business/campaigns/*/report.csv|GET /business/campaigns/*/report.pdf|GET /business/campaigns/*/placements|GET /business/campaigns/*/bid|PUT /business/campaigns/*/bid
GET /business/creatives|POST /business/creatives/*/copy|PUT /business/creatives/*|POST /business/creatives/*/submit|DELETE /business/creatives/*|GET /business/packages|POST /business/promo
GET /business/leads|PATCH /business/leads/*|GET /business/learn-route/listings|GET /business/ads/options|POST /business/ads/easy
GET /business/billing|PUT /business/billing|GET /business/billing/statement|GET /business/billing/receipts/*/pdf|POST /business/billing/recharge|GET /business/invoices|GET /business/invoices/*|GET /business/invoices/*/pdf|POST /business/wallet/topup|GET /business/wallet/auto-topup
GET /business/measure|GET /business/experiments|POST /business/experiments|POST /business/experiments/*/end|GET /business/webhook
""".replace("\n", "|").split("|") if x}
NS, LINK, STATE, SITE, TTL = "entSso", "entSsoLink", "entSsoState", "_site", 600
ALGS = ["RS256", "ES256", "PS256"]
FREE = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com", "yahoo.com", "yahoo.in", "yahoo.co.in", "ymail.com", "icloud.com", "me.com", "rediffmail.com",
        "proton.me", "protonmail.com", "aol.com", "zoho.com", "zohomail.in", "mail.com", "gmx.com"}
FAILED = "Company sign-in did not work. Try again, or sign in with a code"
NOT_CONNECTED = "Connect your account first: sign in the usual way, open Company, then Settings, and press Connect company sign-in"
DOMAIN = r"^[a-z0-9-]+(\.[a-z0-9-]+)+$"


def feature_on(db: Session, u=None) -> bool:
    from .realtime import feature
    return on(db, u, "entSso") if u is not None else feature(db, None, "entSso") is True

def _row(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def _site(db: Session) -> str: return str(_row(db, SITE).get("returnUrl") or "")

def _https(v: str, what: str, deep: bool = True) -> str:
    from .biz_webhooks import _url_problem
    v = v.strip(); p = urlsplit(v)
    if p.fragment or p.query: raise HTTPException(400, f"{what}: leave out everything after ? or #")
    if deep and (bad := _url_problem(v)): raise HTTPException(400, f"{what}: {bad}")
    return v


# ---------------- the company's own servers ----------------
def _ask(method: str, url: str, form: dict | None = None, auth: tuple[str, str] | None = None) -> dict:
    """One answer of at most 256 KB as JSON, over a connection whose address was checked. A redirect, an error or anything else that isn't JSON: refused."""
    import httpcore
    from .biz_webhooks import _url_problem
    from .link_preview import CheckedBackend, Refused
    if _url_problem(url): raise HTTPException(502, FAILED)
    h = [("accept", "application/json")]
    if auth:
        from urllib.parse import quote
        h.append(("authorization", "Basic " + base64.b64encode(f"{quote(auth[0], safe='')}:{quote(auth[1], safe='')}".encode()).decode()))
    if form is not None: h.append(("content-type", "application/x-www-form-urlencoded"))
    try:
        with httpcore.ConnectionPool(network_backend=CheckedBackend(), retries=0, max_connections=1) as pool, \
                pool.stream(method, url, headers=h, content=urlencode(form).encode() if form is not None else None, extensions={"timeout": {"connect": 5, "read": 5, "write": 5, "pool": 5}}) as r:
            body = b""
            for part in r.iter_stream():
                body += part
                if len(body) > 262_144: raise HTTPException(502, FAILED)
            if r.status != 200: raise HTTPException(502, FAILED)
        out = json.loads(body)
    except (httpcore.TimeoutException, httpcore.NetworkError, httpcore.ProtocolError, Refused, ValueError, OSError): raise HTTPException(502, FAILED)
    if not isinstance(out, dict): raise HTTPException(502, FAILED)
    return out

def discover(issuer: str) -> dict:
    d = _ask("GET", issuer.rstrip("/") + "/.well-known/openid-configuration")
    if d.get("issuer") != issuer or not all(isinstance(d.get(k), str) and d[k].startswith("https://") for k in ("authorization_endpoint", "token_endpoint", "jwks_uri")): raise HTTPException(502, FAILED)
    return d

def claims_of(token: str, jwks: dict, issuer: str, client_id: str, nonce: str) -> dict:
    try:
        head = jwt.get_unverified_header(token); keys = [k for k in jwks.get("keys") or [] if isinstance(k, dict) and k.get("use", "sig") == "sig" and k.get("kty") in ("RSA", "EC")]
        key = next((k for k in keys if k.get("kid") == head.get("kid")), keys[0] if len(keys) == 1 and not head.get("kid") else None)
        if not key or head.get("alg") not in ALGS: raise HTTPException(401, FAILED)
        c = jwt.decode(token, jwt.PyJWK(key, algorithm=head["alg"]).key, algorithms=[head["alg"]], audience=client_id, issuer=issuer, leeway=60, options={"require": ["exp", "iat", "iss", "aud", "sub"]})
    except (jwt.PyJWTError, ValueError, TypeError): raise HTTPException(401, FAILED)
    if not isinstance(c.get("sub"), str) or not c["sub"] or not secrets.compare_digest(str(c.get("nonce") or "").encode(), nonce.encode()): raise HTTPException(401, FAILED)
    if isinstance(c.get("aud"), list) and len(c["aud"]) > 1 and c.get("azp") != client_id: raise HTTPException(401, FAILED)
    return c


# ---------------- the way there and back ----------------
def _ready(db: Session, cid: str) -> dict:
    """The company's approved setup, while the company is open and the website's address is known; else 404."""
    c = _row(db, cid); co = db.get(EntCompany, cid)
    if c.get("status") != "on" or not co or co.status != "on" or not (co.features or {}).get("panel") or not _site(db): raise HTTPException(404, "Company sign-in isn't open for this address")
    return c

def _begin(db: Session, cid: str, uid: str | None) -> dict:
    c = _ready(db, cid); back = _site(db); db.commit(); d = discover(c["issuer"])      # nothing is held while the company's server answers
    sid, nonce, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    db.execute(delete(M.KV).where(M.KV.ns == STATE, kv_ms("at") < M.now_ms() - TTL * 1000).execution_options(synchronize_session=False))
    db.add(M.KV(ns=STATE, key=hashlib.sha256(sid.encode()).hexdigest(), value={"cid": cid, "uid": uid, "nonce": nonce, "verifier": encrypt(verifier), "back": back, "at": M.now_ms()})); db.commit()
    q = {"response_type": "code", "client_id": c["clientId"], "redirect_uri": back, "scope": "openid email", "state": sid, "nonce": nonce, "code_challenge_method": "S256",
         "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")}
    return {"url": d["authorization_endpoint"] + ("&" if "?" in d["authorization_endpoint"] else "?") + urlencode(q), "state": sid}

def _company_of(db: Session, domain: str) -> str | None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "on")):
        if domain in (r.value.get("domains") or []): return r.key
    return None

def _member(db: Session, u: M.User, cid: str) -> bool:
    adv, _ = BA.membership(db, u); return bool(adv) and adv.id == cid


class StartIn(BaseModel): email: str = Field(min_length=5, max_length=200)
class FinishIn(BaseModel): code: str = Field(min_length=1, max_length=4096); state: str = Field(min_length=20, max_length=100)

@router.get("/auth/company/config")
def public_config(db: Session = Depends(get_db)): return {"enabled": feature_on(db) and bool(_site(db))}

@router.post("/auth/company/start")
def start(b: StartIn, req: Request, db: Session = Depends(get_db)):
    from .ratelimit import client_ip, enforce
    if not feature_on(db): raise HTTPException(404, "Not available")
    enforce("login", ip=client_ip(req))
    cid = _company_of(db, b.email.strip().lower().rpartition("@")[2])
    if not cid: raise HTTPException(404, "Company sign-in isn't open for this address")
    return _begin(db, cid, None)

@router.post("/auth/company/finish")
def finish(b: FinishIn, req: Request, db: Session = Depends(get_db)):
    from .ratelimit import client_ip, enforce
    from .routes_config import optional_user
    if not feature_on(db): raise HTTPException(404, "Not available")
    enforce("login", ip=client_ip(req))
    gone = db.execute(delete(M.KV).where(M.KV.ns == STATE, M.KV.key == hashlib.sha256(b.state.encode()).hexdigest()).returning(M.KV.value)).scalar(); db.commit()      # used once, whatever comes next
    if not gone or M.now_ms() - gone["at"] > TTL * 1000: raise HTTPException(401, "That took too long. Start again")
    cid = gone["cid"]; c = _ready(db, cid); db.commit()
    d = discover(c["issuer"]); secret = decrypt(c.get("secret")) or ""
    form = {"grant_type": "authorization_code", "code": b.code, "redirect_uri": gone["back"], "code_verifier": decrypt(gone["verifier"]) or ""}
    ways = d.get("token_endpoint_auth_methods_supported") or ["client_secret_basic"]; basic = bool(secret) and "client_secret_basic" in ways
    if not basic: form |= {"client_id": c["clientId"], **({"client_secret": secret} if secret else {})}
    got = _ask("POST", d["token_endpoint"], form, (c["clientId"], secret) if basic else None)
    who = claims_of(str(got.get("id_token") or ""), _ask("GET", d["jwks_uri"]), c["issuer"], c["clientId"], gone["nonce"])
    mail = str(who.get("email") or "").strip().lower()
    if mail.rpartition("@")[2] not in (c.get("domains") or []) or who.get("email_verified") in (False, "false"): raise HTTPException(403, "Your company's sign-in did not give an address of your company")
    if _ready(db, cid) != c: raise HTTPException(409, "Your company just changed its sign-in. Start again")
    tag = hashlib.sha256(json.dumps([cid, c["issuer"], who["sub"]]).encode()).hexdigest()
    return _link(db, req, gone["uid"], cid, tag, optional_user) if gone.get("uid") else _sign_in(db, req, cid, tag)

def _by_tag(db: Session, tag: str) -> M.KV | None: return db.scalar(select(M.KV).where(M.KV.ns == LINK, M.KV.value["tag"].as_string() == tag).limit(1))

def _link(db: Session, req: Request, uid: str, cid: str, tag: str, viewer) -> dict:
    u = viewer(db, req.headers.get("authorization", ""))
    if not u or u.id != uid: raise HTTPException(401, "Sign in again, then connect company sign-in")      # the person who started it, and nobody else
    if not on(db, u, "entSso") or not _member(db, u, cid) or is_staff(u): raise HTTPException(403, "Only a person of this company can connect")
    kv_lock(db, LINK, "_lock", {}); old = _by_tag(db, tag)
    if old and old.key != uid: raise HTTPException(409, "That company sign-in is already connected to another LoopVib account")
    db.merge(M.KV(ns=LINK, key=uid, value={"cid": cid, "tag": tag, "tv": u.token_version or 0, "at": M.now_ms()})); note_act(db, cid, u, "sso.connect")
    db.add(M.Notice(user_id=uid, kind="system", title="Company sign-in connected", body="Your company's own sign-in now opens the company's part of the Ads website for you. It can't open your chats, posts or settings. Not you? Disconnect it on the Company page.", route="Devices")); db.commit()
    return {"linked": True}

def _linked(db: Session, u: M.User) -> dict:
    """The person's connection while it counts: made before a "sign out everywhere", a new password or a recovery, it counts no more."""
    r = db.get(M.KV, (LINK, u.id)); v = (r.value or {}) if r else {}
    return v if v and v.get("tv") == (u.token_version or 0) else {}

def _mark(v: dict) -> str: return f"sesco_{hashlib.sha256((v['cid'] + v['tag'] + str(v['at'])).encode()).hexdigest()[:12]}_"

def new_sid(db: Session, u: M.User) -> str:
    v = _linked(db, u)
    if not v: raise HTTPException(403, NOT_CONNECTED)
    return _mark(v) + secrets.token_hex(8)

def only_name(j: dict) -> dict:
    """What the company's sign-in learns of the person: who they are on the page, not their address, phone or settings."""
    return {k: j.get(k) for k in ("id", "shortId", "handle", "name", "role", "avatar")}

def opens(method: str, path: str) -> bool:
    p = path.rstrip("/").split("/")
    return any(m == method and len(q := o.split("/")) == len(p) and all(y == "*" or x == y for x, y in zip(p, q)) for m, o in OPEN)

def may(db: Session, u: M.User, sid: str, method: str, path: str) -> bool:
    """security.py, every request of a sign-in made here: an open page, the same connection, the company still open with its sign-in, and the person still in it."""
    if not opens(method, path): return False
    v = _linked(db, u); c = _row(db, v["cid"]) if v else {}
    return bool(v) and sid.startswith(_mark(v)) and c.get("status") == "on" and on(db, u, "entSso") and not is_staff(u) and _member(db, u, v["cid"])

def _sign_in(db: Session, req: Request, cid: str, tag: str) -> dict:
    from .routes_deactivate import refused
    from .routes_security import sign_in_or_challenge
    from .serial import user_admin_json
    r = _by_tag(db, tag); u = db.get(M.User, r.key) if r else None
    if not u or not _linked(db, u): raise HTTPException(403, NOT_CONNECTED)
    if refused(u) or is_staff(u) or not on(db, u, "entSso") or not _member(db, u, cid): raise HTTPException(403, "This account can't use company sign-in. Sign in with a code")
    audit(db, u.handle, "auth.login.company", cid)
    return sign_in_or_challenge(db, u, req, "company", {"user": only_name(user_admin_json(u))})


# ---------------- the company's page ----------------
class SsoIn(BaseModel):
    issuer: str = Field(min_length=12, max_length=300); clientId: str = Field(min_length=1, max_length=300); clientSecret: str = Field(default="", max_length=500)
    domains: list[str] = Field(min_length=1, max_length=10)

def drop_links(db: Session, cid: str) -> None:
    db.execute(delete(M.KV).where(M.KV.ns == LINK, M.KV.value["cid"].as_string() == cid).execution_options(synchronize_session=False))

def _view(x: Ctx) -> dict:
    c = _row(x.db, x.id); v = _linked(x.db, x.u); boss = x.role in ("owner", "admin")
    return {"status": c.get("status") or "none", "connected": v.get("cid") == x.id, "canManage": boss, "returnUrl": _site(x.db),
            **({"issuer": c.get("issuer", ""), "clientId": c.get("clientId", ""), "hasSecret": bool(c.get("secret")), "domains": c.get("domains") or [], "note": c.get("note", "")} if boss else {})}

@router.get("/ent/sso")
def get_sso(x: Ctx = Depends(company("entSso"))): return _view(x)

@router.put("/ent/sso")
def put_sso(b: SsoIn, x: Ctx = Depends(company("entSso", "manage"))):
    iss = _https(b.issuer, "Address of your sign-in"); ds = list(dict.fromkeys(d.strip().lower().lstrip("@") for d in b.domains if d.strip()))
    if not ds or any(len(d) > 120 or not re.match(DOMAIN, d) for d in ds): raise HTTPException(400, "Write each email domain like nilafoods.in")
    if (f := next((d for d in ds if d in FREE), None)): raise HTTPException(400, f"{f} is open to everybody. Use your company's own email domain")
    x.db.commit(); discover(iss); x.lock(); r = kv_lock(x.db, NS, x.id, {}); old = dict(r.value or {})
    same = old.get("issuer") == iss and old.get("clientId") == b.clientId.strip()
    sec = encrypt(b.clientSecret.strip()) if b.clientSecret.strip() else old.get("secret") if same else None      # a kept secret is never sent to another address
    if old.get("issuer") and not same: drop_links(x.db, x.id)
    r.value = {"issuer": iss, "clientId": b.clientId.strip(), "secret": sec, "domains": ds, "status": "waiting", "note": "", "by": x.u.id, "at": M.now_ms()}
    x.act("sso.save", note=", ".join(ds)[:200]); x.db.commit(); return _view(x)

@router.delete("/ent/sso")
def remove_sso(x: Ctx = Depends(company("entSso", "manage"))):
    x.db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == x.id)); drop_links(x.db, x.id); x.act("sso.remove"); x.db.commit(); return _view(x)

@router.post("/ent/sso/link")
def connect(x: Ctx = Depends(company("entSso")), _=Depends(require_step_up("passkey", always=True))):
    if is_staff(x.u): raise HTTPException(403, "Staff accounts sign in the usual way")
    return _begin(x.db, x.id, x.u.id)

@router.delete("/ent/sso/link")
def disconnect(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always open, also with the switch off or after leaving the company: the account is the person's own."""
    db.execute(delete(M.KV).where(M.KV.ns == LINK, M.KV.key == u.id)); audit(db, u.handle, "ent.sso.disconnect", ""); db.commit(); return {"connected": False}


# ---------------- staff ----------------
class SiteIn(BaseModel): returnUrl: str = Field(max_length=300); reason: str = Field(min_length=10, max_length=300)
class WhyIn(BaseModel): reason: str = Field(min_length=10, max_length=300); at: int = 0      # at: the setup the person on staff has read

def _staff_on(db: Session) -> None:
    if not feature_on(db): raise HTTPException(404, "Company sign-in is switched off")

@router.get("/admin/ent/sso")
def staff_list(a: M.User = Depends(staff), _: M.User = Depends(MKT), db: Session = Depends(get_db)):
    _staff_on(db); rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key != SITE))]
    names = dict(db.execute(select(A.Advertiser.id, A.Advertiser.business_name).where(A.Advertiser.id.in_([r.key for r in rows]))).all()) if rows else {}
    return {"returnUrl": _site(db), "items": [{"companyId": r.key, "name": names.get(r.key, r.key), **{k: r.value.get(k) for k in ("issuer", "domains", "status", "note", "at")}} for r in sorted(rows, key=lambda r: (r.value.get("status") != "waiting", -(r.value.get("at") or 0)))]}

@router.put("/admin/ent/sso/site")
def staff_site(b: SiteIn, a: M.User = Depends(staff), _: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """The page of the Ads website that people come back to. Each company enters this address in its own system."""
    _staff_on(db); v = _https(b.returnUrl, "Address of the Ads website", deep=False)
    if v and not v.startswith("https://") and not (v.startswith(("http://127.0.0.1:", "http://localhost:")) and _local()): raise HTTPException(400, "Use an https address")
    r = kv_lock(db, NS, SITE, {}); r.value = {"returnUrl": v}; audit(db, a.handle, "ent.sso.site", f"{v}: {b.reason}"[:500]); db.commit(); return {"returnUrl": v}

def _local() -> bool:
    from .config import IS_PROD
    return not IS_PROD

@router.post("/admin/ent/sso/{cid}/{what}")
def staff_decide(cid: str, what: Literal["approve", "refuse", "stop"], b: WhyIn, a: M.User = Depends(staff), _: M.User = Depends(MKT), db: Session = Depends(get_db)):
    _staff_on(db); kv_lock(db, NS, SITE, {}); r = db.get(M.KV, (NS, cid[:40]), with_for_update=True)
    if not r or cid == SITE: raise HTTPException(404, "No such setup")
    v = dict(r.value); want = {"approve": ("waiting", "refused", "stopped"), "refuse": ("waiting",), "stop": ("on",)}[what]
    if v.get("status") not in want: raise HTTPException(409, f"This setup is {v.get('status')}")
    if what == "approve" and b.at != v.get("at"): raise HTTPException(409, "The company changed this setup after you opened it. Read it again")
    if v.get("by") == a.id: raise HTTPException(403, "Somebody else decides: you made this setup")
    if what == "approve":
        if not _site(db): raise HTTPException(409, "First save the address of the Ads website")
        if (o := next((d for d in v["domains"] if (_company_of(db, d) or cid) != cid), None)): raise HTTPException(409, f"{o} already belongs to another company's sign-in")
    r.value = {**v, "status": {"approve": "on", "refuse": "refused", "stop": "stopped"}[what], "note": "" if what == "approve" else b.reason}
    note_act(db, cid, a, f"sso.{what}", note=b.reason); db.commit()
    return {"companyId": cid, "status": r.value["status"]}
