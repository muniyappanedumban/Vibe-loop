"""Admin "Plugs": provider keys (Razorpay, Cashfree, MSG91, Maps). Secrets are Fernet-encrypted at rest and never returned (masked ••••last4)."""
import httpx
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import require, audit
from . import crypto_store as C
from .providers import razorpay, cashfree, msg91, paytm, payu, phonepe
from .providers.common import TIMEOUT, err_text

router = APIRouter()
from .perms import perm
from .settings_guard import plug_key
STAFF = perm("config")
# name → (plain fields, secret fields, required for "configured")
SPEC = {"razorpay": (["mode", "keyId"], ["keySecret", "webhookSecret"], ["keyId", "keySecret"]),
        "cashfree": (["mode", "appId"], ["secretKey", "webhookSecret"], ["appId", "secretKey"]),
        "msg91": (["mode", "emailTemplateId", "emailSender", "emailFromName", "smsTemplateId", "dltTemplateId", "templateId", "sender", "enabled"], ["authKey"], ["authKey"]),  # #137: per-channel templates; "configured" = both (see public_view)
        "maps": (["mode", "provider"], ["key"], ["key"]),
        "turn": (["urls", "username"], ["credential", "sharedSecret"], ["urls"]),  # + credential or sharedSecret (checked in get_config)
        "expo": ([], ["accessToken"], []),
        "scanner": (["url", "enabled"], ["apiKey"], ["url"]),
        "razorpayx": (["mode", "keyId", "accountNumber"], ["keySecret", "webhookSecret"], ["keyId", "keySecret", "accountNumber"]),  # creator payouts
        "cashfreePayouts": (["mode", "clientId"], ["clientSecret", "webhookSecret"], ["clientId", "clientSecret"]),
        # Owner rule (27 Nov 2026): every provider key is entered here by staff, encrypted at rest — never in code or the repo.
        "payu": (["mode", "merchantKey"], ["salt", "webhookSecret"], ["merchantKey", "salt"]),
        "phonepe": (["mode", "clientId", "clientVersion"], ["clientSecret", "webhookSecret"], ["clientId", "clientSecret"]),      # webhookSecret: "username:password", as set in PhonePe's dashboard
        "paytm": (["mode", "mid", "website"], ["merchantKey"], ["mid", "merchantKey"]),
        "jioTrueConnect": (["mode", "entityId", "senderId", "templateId", "apiUrl", "enabled"], ["apiKey"], ["apiKey", "entityId", "senderId"]),
        "smtp": (["host", "port", "username", "fromEmail", "fromName", "tls", "enabled"], ["password"], ["host", "fromEmail"]),
        "ai": (["provider", "model", "enabled"], ["apiKey"], ["apiKey"]),
        "livekit": (["url", "apiKey", "urls"], ["apiSecret"], ["url", "apiKey", "apiSecret"]),  # #97 Glow Live media server (self-hosted SFU); urls: several of them, comma-separated, each room on one (routes_live.media_url)
        "travelBooking": (["provider", "url", "keyHeader", "keyPrefix", "enabled"], ["apiKey"], ["apiKey", "url"]),   # owner 20 Dec: booking key comes later; OFF until the owner switches it on
        "googleSignIn": (["clientIds", "enabled"], [], ["clientIds"])}  # #357 Sign in with Google: OAuth client id(s), comma-separated (public, not secret)  # content-safety scanner webhook (see routes_trust.scan_media)  # Expo push works without a token; the access token is optional
# Owner 5 Dec: the AI features and the assistant use Claude Haiku 5.5 (the lower-cost model). Typed names like "haiku 5.5" become the API id.
AI_DEFAULT_MODEL = "claude-haiku-5-5"
def ai_model_id(v: str) -> str:
    t = " ".join((v or "").lower().replace("_", " ").replace("-", " ").split())
    aliases = {"haiku 5.5": "claude-haiku-5-5", "haiku": "claude-haiku-5-5", "claude haiku 5.5": "claude-haiku-5-5",
               "sonnet 5.5": "claude-sonnet-5-5", "sonnet": "claude-sonnet-5-5", "opus 5.5": "claude-opus-5-5", "opus": "claude-opus-5-5"}
    return aliases.get(t, (v or "").strip()) or AI_DEFAULT_MODEL

DEFAULTS = {"razorpay": {"mode": "test", "keyId": ""}, "cashfree": {"mode": "test", "appId": ""},
            "msg91": {"mode": "test", "emailTemplateId": "", "emailSender": "", "emailFromName": "LoopVib", "smsTemplateId": "", "dltTemplateId": "", "templateId": "", "sender": "", "enabled": False}, "maps": {"mode": "test", "provider": "google"},
            "turn": {"urls": "", "username": ""}, "expo": {}, "scanner": {"url": "", "enabled": False},
            "razorpayx": {"mode": "test", "keyId": "", "accountNumber": ""}, "cashfreePayouts": {"mode": "test", "clientId": ""},
            "payu": {"mode": "test", "merchantKey": ""}, "phonepe": {"mode": "test", "clientId": "", "clientVersion": "1"}, "paytm": {"mode": "test", "mid": "", "website": ""}, "jioTrueConnect": {"mode": "test", "entityId": "", "senderId": "", "templateId": "", "apiUrl": "", "enabled": False},
            "smtp": {"host": "", "port": "587", "username": "", "fromEmail": "", "fromName": "LoopVib", "tls": True, "enabled": False},
            "ai": {"provider": "anthropic", "model": AI_DEFAULT_MODEL, "enabled": False}, "livekit": {"url": "", "apiKey": "", "urls": ""}, "googleSignIn": {"clientIds": "", "enabled": False},
            "travelBooking": {"provider": "", "url": "", "keyHeader": "Authorization", "keyPrefix": "", "enabled": False}}

# R154: one key per kind of travel partner. Stored and switched here; nothing calls them until the owner signs with a partner and that part ships.
PARTNERS = {"stays": "Hotels and stays", "trains": "Trains", "buses": "Buses", "flights": "Flights", "cabs": "Cabs", "foodOrders": "Food", "weather": "Weather"}
for _k in PARTNERS: SPEC[_k] = (["mode", "partner", "apiUrl", "enabled"], ["apiKey", "apiSecret"], ["apiKey"]); DEFAULTS[_k] = {"mode": "test", "partner": "", "apiUrl": "", "enabled": False}
# Outside ad services (ads_outside.py, 26 Dec): keys only; nothing about a person goes there.
for _k, _v in {"googleAnalytics": (["measurementId"], ["apiSecret"], ["measurementId", "apiSecret"]), "googleAds": (["customerId", "clientId", "apiVersion"], ["developerToken", "clientSecret", "refreshToken"], ["customerId", "clientId", "developerToken", "clientSecret", "refreshToken"]),
               "metaAds": (["pixelId", "testEventCode", "apiVersion"], ["accessToken"], ["pixelId", "accessToken"])}.items(): SPEC[_k] = _v; DEFAULTS[_k] = dict.fromkeys(_v[0], "")
# Owner 20 Dec (travel_status.py): the Trains key now drives live PNR status (apiUrl with {pnr}) and fares; the key goes in keyHeader.
SPEC["trains"] = (SPEC["trains"][0] + ["faresUrl", "keyHeader", "keyPrefix"], *SPEC["trains"][1:]); DEFAULTS["trains"] = {**DEFAULTS["trains"], "faresUrl": "", "keyHeader": "Authorization", "keyPrefix": ""}

def _raw(db: Session, name: str) -> dict:
    r = db.get(M.KV, ("integrations", name)); return dict(r.value) if r else dict(DEFAULTS[name])

def get_config(db: Session, name: str) -> dict | None:
    """Decrypted config for server-side use, or None when required keys are missing."""
    plain, secret, req = SPEC[name]; raw = _raw(db, name)
    cfg = {k: raw.get(k, DEFAULTS[name].get(k)) for k in plain}
    for k in secret: cfg[k] = C.decrypt(raw.get(k))
    from .pay_live import from_env
    cfg |= from_env(name)      # payment gateways: the server's secrets win over stored keys
    if name == "turn" and not (cfg.get("credential") or cfg.get("sharedSecret")): return None
    return cfg if all(cfg.get(k) for k in req) else None

def public_view(db: Session, name: str) -> dict:
    plain, secret, req = SPEC[name]; raw = _raw(db, name)
    out = {k: raw.get(k, DEFAULTS[name].get(k)) for k in plain}
    for k in secret: out[k] = C.mask(C.decrypt(raw.get(k)))  # never the secret itself
    if out.get("accountNumber"): out["accountNumber"] = C.mask(out["accountNumber"])      # the company's bank account: the last four digits
    out["configured"] = get_config(db, name) is not None
    if name == "msg91":  # #137: configured = auth key + email template/sender + SMS template; old templateId/sender count as the email ones
        from .providers import msg91 as _m
        cfg = get_config(db, name); out["configured"] = _m.fully_configured(cfg)
        out["emailTemplateId"] = out.get("emailTemplateId") or out.get("templateId") or ""; out["emailSender"] = out.get("emailSender") or out.get("sender") or ""
        out["channels"] = {"email": bool(cfg and _m.email_template(cfg) and _m.email_sender(cfg)), "sms": bool(cfg and _m.sms_template(cfg))}
    out["updatedAt"] = raw.get("updatedAt")
    return out

@router.get("/admin/integrations")
def list_integrations(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {n: public_view(db, n) for n in SPEC}

@router.put("/admin/integrations")
def put_integrations(body: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Partial update. Omitted, empty or masked (••••) secret fields keep the stored value; send null to clear a secret."""
    changed = []
    for name, vals in body.items():
        if name not in SPEC or not isinstance(vals, dict): raise HTTPException(400, f"Unknown integration: {name}")
        plain, secret, _ = SPEC[name]; raw = _raw(db, name); old = {**DEFAULTS[name], **raw}
        for k, v in vals.items():
            if k in plain:
                if k == "accountNumber" and isinstance(v, str) and v.startswith("••••"): continue      # the page sent back what it was shown
                if k == "mode" and v not in ("test", "live"): raise HTTPException(400, "mode must be test or live")
                if k == "provider" and name == "maps" and v not in ("google", "mapbox"): raise HTTPException(400, "maps provider must be google or mapbox")
                if k == "provider" and name == "ai" and v not in ("anthropic", "openai", "gemini"): raise HTTPException(400, "AI provider must be anthropic, openai or gemini")
                if k == "port" and (not str(v).isdigit() or not 1 <= int(v) <= 65535): raise HTTPException(400, "port must be 1–65535")
                if k in ("enabled", "tls"): v = bool(v)
                elif k == "port": v = str(v)
                elif not isinstance(v, str) or len(v) > 200: raise HTTPException(400, f"{name}.{k} must be text (≤200 chars)")
                if name == "ai" and k == "model": v = ai_model_id(v) if (raw.get("provider") or vals.get("provider") or "anthropic") == "anthropic" else v
                raw[k] = v.strip() if isinstance(v, str) else v
            elif k in secret:
                if v is None: raw.pop(k, None); changed.append(f"{name}.{k}:cleared"); continue
                if not isinstance(v, str) or len(v) > 500: raise HTTPException(400, f"{name}.{k} must be text")
                if not v.strip() or v.startswith("••••"): continue
                raw[k] = C.encrypt(v.strip()); changed.append(f"{name}.{k}:set")
            elif k not in ("configured", "updatedAt"): raise HTTPException(400, f"Unknown field: {name}.{k}")
        if {**DEFAULTS[name], **raw} != old: plug_key(db, a, name)      # a page that sends everything back changes nothing
        raw["updatedAt"] = M.now_ms()
        db.merge(M.KV(ns="integrations", key=name, value=raw)); changed.append(name)
    audit(db, a.handle, "integrations.put", ",".join(changed))  # names only, never values
    db.commit()
    return {n: public_view(db, n) for n in SPEC}

def test_maps(cfg: dict) -> dict:
    try:
        if cfg.get("provider") == "mapbox":
            r = httpx.get("https://api.mapbox.com/geocoding/v5/mapbox.places/Chennai.json", params={"access_token": cfg["key"], "limit": 1}, timeout=TIMEOUT)
            ok = r.status_code == 200
        else:
            r = httpx.get("https://maps.googleapis.com/maps/api/geocode/json", params={"address": "Chennai", "key": cfg["key"]}, timeout=TIMEOUT)
            ok = r.status_code == 200 and r.json().get("status") in ("OK", "ZERO_RESULTS")
            if not ok: return {"ok": False, "message": f"Google Maps rejected the key — {r.json().get('status', err_text(r))}"}
    except httpx.HTTPError as e: return {"ok": False, "message": f"Maps provider unreachable ({type(e).__name__})"}
    return {"ok": ok, "message": "Maps key works" if ok else f"Maps provider rejected the key — {err_text(r)}"}

def test_turn(cfg: dict) -> dict:
    """Config validation only — no TURN allocation is attempted from the API server."""
    urls = [x.strip() for x in (cfg.get("urls") or "").split(",") if x.strip()]
    bad = [x for x in urls if not x.startswith(("turn:", "turns:", "stun:"))]
    if not urls or bad: return {"ok": False, "message": f"URLs must start with turn:, turns: or stun: ({', '.join(bad) or 'none given'})"}
    if not any(x.startswith(("turn:", "turns:")) for x in urls): return {"ok": False, "message": "Add at least one turn: or turns: URL"}
    if cfg.get("credential") and not cfg.get("sharedSecret") and not cfg.get("username"): return {"ok": False, "message": "Static credential needs a username"}
    how = "short-lived HMAC credentials (use-auth-secret)" if cfg.get("sharedSecret") else "the static username/credential"
    return {"ok": True, "message": f"Config looks valid: {len(urls)} URL(s), clients get {how}. This checks the config only — test a real call to confirm the server relays."}

def test_expo(cfg: dict) -> dict:
    """Reachability: send to a deliberately invalid token and expect Expo to reject that token (not us)."""
    from .push import EXPO_URL
    hdr = {"Accept": "application/json", "Content-Type": "application/json"}
    if cfg.get("accessToken"): hdr["Authorization"] = f"Bearer {cfg['accessToken']}"
    try: r = httpx.post(EXPO_URL, json=[{"to": "ExponentPushToken[vibeloop-reachability-check]", "title": "test"}], headers=hdr, timeout=TIMEOUT)
    except httpx.HTTPError as e: return {"ok": False, "message": f"Expo unreachable ({type(e).__name__})"}
    if r.status_code == 401 or r.status_code == 403: return {"ok": False, "message": "Expo rejected the access token"}
    if r.status_code >= 500 or r.status_code == 429: return {"ok": False, "message": f"Expo answered {r.status_code} — try again later"}
    tok = "with your access token" if cfg.get("accessToken") else "without an access token"
    return {"ok": True, "message": f"Expo is reachable {tok} (HTTP {r.status_code}); the test token was rejected as expected — no notification was sent."}

def test_smtp(cfg: dict) -> dict:
    """Open the session exactly as a real OTP email does (providers.smtp.connect: implicit TLS on port 465, STARTTLS when
    tls is on, then login) — no email is sent."""
    import smtplib
    from .providers import smtp
    how = {"ssl": "implicit TLS", "starttls": "STARTTLS", "none": "no TLS"}[smtp.tls_mode(cfg)]
    from .safe_links import outbound_problem
    if (why := outbound_problem(cfg.get("host"))): return {"ok": False, "message": why}      # a mail service outside, never a port inside our network
    try:
        with smtp.connect(cfg, timeout=10): pass
        return {"ok": True, "message": f"SMTP server accepted the connection{' and login' if cfg.get('username') else ''} over {how} — no email was sent"}
    except smtplib.SMTPAuthenticationError: return {"ok": False, "message": "SMTP server rejected the username/password"}
    except smtplib.SMTPNotSupportedError: return {"ok": False, "message": "SMTP server doesn't offer STARTTLS on this port — use port 465 (implicit TLS) or 587"}
    except (OSError, smtplib.SMTPException) as e: return {"ok": False, "message": f"SMTP connection failed over {how} ({type(e).__name__})"}

PAID_AI_HOSTS = ("api.anthropic.com", "api.openai.com", "generativelanguage.googleapis.com")      # read by paid_ai (the owner's lock) and its test

def test_ai(cfg: dict) -> dict:
    """List models with the key (no tokens spent). Anthropic, OpenAI or Google Gemini."""
    prov = (cfg.get("provider") or "anthropic").lower(); key = cfg["apiKey"]
    try:
        if prov == "anthropic": r = httpx.get("https://api.anthropic.com/v1/models", headers={"x-api-key": key, "anthropic-version": "2023-06-01"}, timeout=TIMEOUT)
        elif prov == "openai": r = httpx.get("https://api.openai.com/v1/models", headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT)
        elif prov == "gemini": r = httpx.get("https://generativelanguage.googleapis.com/v1beta/models", params={"key": key}, timeout=TIMEOUT)
        else: return {"ok": False, "message": "Provider must be anthropic, openai or gemini"}
    except httpx.HTTPError as e: return {"ok": False, "message": f"{prov} unreachable ({type(e).__name__})"}
    if r.status_code == 200 and prov == "anthropic" and cfg.get("model"):      # the list is paged: ask for the one model by id
        try: m = httpx.get("https://api.anthropic.com/v1/models/" + __import__("urllib.parse").parse.quote(cfg["model"], safe=""), headers={"x-api-key": key, "anthropic-version": "2023-06-01"}, timeout=TIMEOUT)
        except httpx.HTTPError: m = None
        if m is not None and m.status_code == 404: return {"ok": False, "message": f"anthropic accepted the key, but there is no model named {cfg['model']}. Use {AI_DEFAULT_MODEL}"}
    if r.status_code == 200: return {"ok": True, "message": f"{prov} accepted the key" + (f" (model {cfg['model']})" if cfg.get("model") else "")}
    return {"ok": False, "message": f"{prov} rejected the key — {err_text(r)}"}

def test_stored_only(name: str):
    return lambda cfg: {"ok": True, "message": f"{name} keys are stored (encrypted). LoopVib doesn't call {name} yet, so they can't be tested live — they'll be used when that adapter ships."}

def test_onetap(app: str):
    """Food and ride partners (owner 4 Dec): one signed catalogue read. Places nothing."""
    def run(cfg: dict) -> dict:
        from . import onetap_connect as K
        if not K.safe_url(cfg.get("apiUrl")): return {"ok": False, "message": "The address must be https with a real host name"}
        if not cfg.get("apiSecret"): return {"ok": False, "message": "Add the signing secret (apiSecret) first"}
        try: K.Partner(app, K.safe_url(cfg["apiUrl"]), cfg["apiKey"], cfg["apiSecret"]).catalog()
        except K.UnsafeAddress: return {"ok": False, "message": "That address points at a private network or this server. Nothing was sent"}
        except Exception as e: return {"ok": False, "message": f"The partner didn't answer properly ({type(e).__name__})"}
        return {"ok": True, "message": "The partner answered a signed request" + ("" if cfg.get("enabled") else ". It is still switched off")}
    return run

def test_scanner(cfg: dict) -> dict:
    hdr = {"Authorization": f"Bearer {cfg['apiKey']}"} if cfg.get("apiKey") else {}
    from .safe_links import outbound_problem
    if (why := outbound_problem(cfg.get("url"), private_ok=True)): return {"ok": False, "message": why}
    try: r = httpx.post(cfg["url"], json={"ping": True}, headers=hdr, timeout=TIMEOUT)
    except httpx.HTTPError as e: return {"ok": False, "message": f"Scanner unreachable ({type(e).__name__})"}
    return {"ok": r.status_code < 400, "message": f"Scanner answered HTTP {r.status_code}"}

@router.post("/admin/integrations/{name}/test")
def test_integration(name: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if name not in SPEC: raise HTTPException(404, "Unknown integration")
    if name == "ai":
        from .ai_stop import refuse
        refuse(db)      # R114 ai_stop port: the emergency stop also stops the admin's key test (an outside AI call), configured or not
        from .paid_ai import refuse as paid_refuse; paid_refuse(db)      # the paid-AI lock: the key test is an outside paid call too
    cfg = get_config(db, name)
    if not cfg: return {"ok": False, "configured": False, "message": "Not configured — add the keys and save first"}
    from .providers import razorpayx, cashfree_payouts
    from . import ads_outside as OUT
    res = {**{k: lambda c, k=k: OUT.check(db, k, c) for k in OUT.SERVICES}, "razorpayx": razorpayx.test, "cashfreePayouts": cashfree_payouts.test, "razorpay": razorpay.test, "cashfree": cashfree.test, "msg91": msg91.test, "maps": test_maps, "turn": test_turn, "expo": test_expo, "smtp": test_smtp, "ai": test_ai, "payu": payu.test, "phonepe": phonepe.test, "paytm": paytm.test, "jioTrueConnect": test_stored_only("Jio TrueConnect"), "scanner": test_scanner, **{k: test_stored_only(t) for k, t in PARTNERS.items()}, "foodOrders": test_onetap("food"), "cabs": test_onetap("ride")}.get(name, lambda c: {"ok": True, "message": "Saved. This one has no test call; it is tried when the feature is used."})(cfg)
    from .pay_live import note_test; note_test(db, name, cfg, res["ok"])
    from .integration_health import note as health_note; health_note(db, name, bool(res["ok"]))      # AUDIT20: times and a count only
    audit(db, a.handle, "integrations.test", f"{name} ok={res['ok']}"); db.commit()
    return {**res, "configured": True, "mode": cfg.get("mode")}
