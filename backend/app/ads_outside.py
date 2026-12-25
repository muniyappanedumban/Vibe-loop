"""Outside ad and counting services (owner 26 Dec, ads text §30): Google Analytics, Google Ads and Meta. adsOutside, OFF. Nobody needs them: LoopVib counts its own ads itself.
A place for the keys (Plugs, kept encrypted), a state that is never nicer than the truth, and a list of what went wrong.
  GET  /admin/ads/outside                      the three services: state, the last answer, the last errors
  POST /admin/integrations/{name}/test         "Check now": the same door as every other key; it asks check() here
NOTHING ABOUT A PERSON GOES OUT. The only calls are the checks a staff member presses, each with a made-up event and only to the fixed addresses below. Sending real events is not written:
it has to be tried with real keys, and each person has to say yes to it first. NOT TRIED AGAINST THE REAL SERVICES YET (the tests answer in their place).
Google's own check never says whether a key is right (its documents say so), and then neither do we. KV adsoutside/<name> = {last, errors}."""
import hashlib, re, time
import httpx
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from . import models as M
from .perms import perm

KEY, NS = "adsOutside", "adsoutside"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-outside"]); READ = perm("adreview")
SERVICES = {"googleAnalytics": "Google Analytics", "googleAds": "Google Ads", "metaAds": "Meta ads (Facebook and Instagram)"}
WAIT = httpx.Timeout(15.0)
SAYS = {"off": "Switched off", "needs_key": "Needs a key", "saved": "Key saved, not checked yet", "answered": "Answered", "refused": "Refused the last check"}


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, KEY) is True

def _ask(method: str, url: str, **kw) -> tuple[int, dict]:
    """One call. No redirects; an answer that isn't readable is an empty one; the address never goes into an error."""
    r = httpx.request(method, url, timeout=WAIT, follow_redirects=False, **kw)
    try: j = r.json()
    except ValueError: j = {}
    return r.status_code, j if isinstance(j, dict) else {}

def _said(j: dict, code: int) -> str:
    e = j.get("error"); return str((e.get("message") if isinstance(e, dict) else j.get("error_description") or e) or f"answer {code}")[:200]

def _analytics(c: dict) -> dict:
    if not re.fullmatch(r"G-[A-Z0-9]{4,20}", c["measurementId"]): return {"ok": False, "message": "A measurement ID starts with G- and has capital letters and numbers"}
    code, j = _ask("POST", "https://www.google-analytics.com/debug/mp/collect", params={"measurement_id": c["measurementId"], "api_secret": c["apiSecret"]}, json={"client_id": "loopvib.check", "events": [{"name": "loopvib_check", "params": {}}]})
    if code != 200 or "validationMessages" not in j: return {"ok": False, "message": f"Google Analytics didn't take the test event: {_said(j, code)}"}
    if j["validationMessages"]: return {"ok": False, "message": f"Google Analytics: {str((j['validationMessages'][0] or {}).get('description') or 'the test event was refused')[:200]}"}
    return {"ok": True, "message": "Google Analytics read a made-up test event. It never says whether the key itself is right."}

def _google_ads(c: dict) -> dict:
    v = c.get("apiVersion") or "v26"; who = re.sub(r"\D", "", c["customerId"])
    if not re.fullmatch(r"v\d{1,3}", v): return {"ok": False, "message": "The version looks like v26"}
    if len(who) != 10: return {"ok": False, "message": "A customer ID has 10 numbers"}
    code, j = _ask("POST", "https://oauth2.googleapis.com/token", data={"client_id": c["clientId"], "client_secret": c["clientSecret"], "refresh_token": c["refreshToken"], "grant_type": "refresh_token"})
    if code != 200 or not j.get("access_token"): return {"ok": False, "message": f"Google refused the sign-in: {_said(j, code)}"}
    code, j = _ask("GET", f"https://googleads.googleapis.com/{v}/customers:listAccessibleCustomers", headers={"Authorization": f"Bearer {j['access_token']}", "developer-token": c["developerToken"]})
    if code == 404: return {"ok": False, "message": f"Google Ads has no {v} any more. Put the newest version in Plugs"}
    if code != 200: return {"ok": False, "message": f"Google Ads refused the key: {_said(j, code)}"}
    if f"customers/{who}" not in (j.get("resourceNames") or []): return {"ok": False, "message": "The key works, but it doesn't open this customer ID"}
    return {"ok": True, "message": "Google Ads accepted the key for this customer ID."}

def _meta(c: dict) -> dict:
    v = c.get("apiVersion") or "v27.0"
    if not re.fullmatch(r"v\d{1,3}\.\d", v): return {"ok": False, "message": "The version looks like v27.0"}
    if not re.fullmatch(r"\d{5,25}", c["pixelId"]): return {"ok": False, "message": "A pixel ID has only numbers"}
    if not c.get("testEventCode"): return {"ok": False, "message": "Add the test event code from Meta's Events Manager first. Without it the check would count as a real event"}
    ev = {"event_name": "LoopVibCheck", "event_time": int(time.time()), "action_source": "system_generated", "user_data": {"external_id": [hashlib.sha256(b"loopvib-check").hexdigest()]}}      # nobody: a made-up name
    code, j = _ask("POST", f"https://graph.facebook.com/{v}/{c['pixelId']}/events", json={"data": [ev], "test_event_code": c["testEventCode"], "access_token": c["accessToken"]})
    if code != 200 or not j.get("events_received"): return {"ok": False, "message": f"Meta refused the test event: {_said(j, code)}"}
    return {"ok": True, "message": "Meta received one made-up test event. It counts nowhere."}

CHECKS = {"googleAnalytics": _analytics, "googleAds": _google_ads, "metaAds": _meta}

def check(db: Session, name: str, cfg: dict) -> dict:
    """The key test of one service: nothing is sent while the switch is off or Connect holds the service back. What it says is kept, without a key in it."""
    from . import connect as K
    from .routes_integrations import SPEC
    if not on(db): return {"ok": False, "message": f"“Outside ad services” is switched off (Feature switches: {KEY}). Nothing was sent"}
    if why := K.allow(db, name, "ads"): return {"ok": False, "message": f"Nothing was sent: {why}"}
    t = time.perf_counter()
    try: res = CHECKS[name](cfg)
    except httpx.HTTPError as e: res = {"ok": False, "message": f"{SERVICES[name]} didn't answer ({type(e).__name__})"}
    K.record(name, res["ok"], (time.perf_counter() - t) * 1000)
    for k in SPEC[name][1]:
        if cfg.get(k): res["message"] = res["message"].replace(cfg[k], "••••")
    old = _kept(db, name); one = {"at": M.now_ms(), "ok": res["ok"], "words": res["message"]}
    kv_put(db, NS, name, {"last": one, "errors": ([] if res["ok"] else [one]) + (old.get("errors") or [])[:19]}); return res

def _kept(db: Session, name: str) -> dict: r = db.get(M.KV, (NS, name)); return dict(r.value) if r and isinstance(r.value, dict) else {}

@router.get("/admin/ads/outside")
def outside(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .routes_integrations import get_config, _raw
    out = []; is_on = on(db)
    for k, name in SERVICES.items():
        v = _kept(db, k); last = v.get("last") or {}; has = get_config(db, k) is not None
        fresh = last and last["at"] >= (_raw(db, k).get("updatedAt") or 0)      # a key that changed since is not a checked one
        st = "off" if not is_on else "needs_key" if not has else "saved" if not fresh else "answered" if last["ok"] else "refused"
        out.append({"id": k, "name": name, "state": st, "says": SAYS[st], "at": last.get("at") if fresh else None, "words": last.get("words") if fresh else None, "errors": [{"at": e["at"], "words": e["words"]} for e in v.get("errors") or []]})
    return {"on": is_on, "services": out, "sending": False}
