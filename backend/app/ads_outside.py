"""Outside ad and counting services (owner 26 Dec, ads text §30): Google Analytics, Google Ads and Meta. adsOutside, OFF. Nobody needs them: LoopVib counts its own ads itself.
A place for the keys (Plugs, kept encrypted), a state that is never nicer than the truth, and a list of what went wrong.
  GET  /admin/ads/outside                      the three services: state, the last answer, the last errors
  GET  /business/campaigns/{cid}/outside-draft?to=meta|google|work      adsOutsideDraft, OFF: the same campaign as it would look there, what does not fit, and what it waits for.
       ONLY A DRAFT: nothing is sent, no key is read, and there is no code here that could make or pay for an ad outside. Sending waits for the owner's ad accounts, the apps' reviews and his yes.
  POST /admin/integrations/{name}/test         "Check now": the same door as every other key; it asks check() here
NOTHING ABOUT A PERSON GOES OUT. The only calls are the checks a staff member presses, each with a made-up event and only to the fixed addresses below. Sending real events is not written:
it has to be tried with real keys, and each person has to say yes to it first. NOT TRIED AGAINST THE REAL SERVICES YET (the tests answer in their place).
Google's own check never says whether a key is right (its documents say so), and then neither do we. KV adsoutside/<name> = {last, errors}."""
import hashlib, re, time
import httpx
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from . import models as M
from .perms import perm
from .security import current_user

KEY, NS = "adsOutside", "adsoutside"
DRAFT = "adsOutsideDraft"; BASE["features"].setdefault(DRAFT, False); META.setdefault(DRAFT, ("glow", "vibeloop15", "normal", ["adsManager"]))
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
    from .realtime import feature
    return {"on": is_on, "services": out, "sending": False, "draftOn": feature(db, None, DRAFT) is True, "drafts": [{"id": k, "name": n, "waits": WAITS[k]} for k, n in PLACES.items()]}


# ---------------------------------------------------------------- the same campaign as a draft for another ad service (E077)
PLACES = {"meta": "Meta ads (Facebook and Instagram)", "google": "Google Ads", "work": "LinkedIn ads"}
OWNER = "The owner's yes: an ad there costs money, paid to that company"
WAITS = {"meta": ["A Meta app with the right ads_management, allowed by Meta's app review", "The number of the owner's ad account, with a way to pay in it", "A Facebook Page the ad is shown from", OWNER],
         "google": ["A Google Ads developer token with access to real accounts", "A sign-in (OAuth) of the ad account's owner", "The customer number of the owner's ad account, with a way to pay in it", OWNER],
         "work": ["A LinkedIn app that was given the Advertising API", "A sign-in with the right rw_ads", "The number of the owner's ad account and of the company page", OWNER]}
# letters, as their own help pages give them (read 26 Dec 2026). (name of the field, where it comes from, letters shown without a cut, most letters or None)
FIELDS = {"meta": (("Main text", "body", 125, None), ("Headline", "title", 40, None)), "google": (("Headline", "title", 30, 30), ("Description", "body", 90, 90)), "work": (("Text above the picture", "body", 150, 3000), ("Headline", "title", 70, 200))}
GOALS = {"meta": {"reach": "Awareness", "local": "Awareness", "store_visits": "Awareness", "video_views": "Engagement", "engagement": "Engagement", "followers": "Engagement", "enquiries": "Leads", "leads": "Leads", "app_installs": "App promotion", "app_engagement": "App promotion", "sales": "Sales", "conversions": "Sales", "products": "Sales"},
         "google": {"leads": "Leads", "enquiries": "Leads", "sales": "Sales", "conversions": "Sales", "products": "Sales", "app_installs": "App promotion", "app_engagement": "App promotion", "reach": "Awareness", "video_views": "Awareness", "local": "Local store visits", "store_visits": "Local store visits"},
         "work": {"reach": "Brand awareness", "local": "Brand awareness", "engagement": "Engagement", "followers": "Engagement", "video_views": "Video views", "leads": "Lead generation", "enquiries": "Lead generation", "sales": "Website conversions", "conversions": "Website conversions", "app_installs": "Website visits"}}

def draft(c, ads: list, to: str) -> dict:
    """Pure: the fields as they would stand there and what must be put right first. ads: the campaign's creatives."""
    ad = next((x for x in ads if x.status == "approved"), None) or (ads[0] if ads else None); checks = []; add = lambda ok, say, level="stop": checks.append({"ok": ok, "level": level, "say": say})  # noqa: E731
    fields = [{"name": "Name", "value": c.name}, {"name": "Goal", "value": GOALS[to].get(c.objective) or ("Traffic" if to != "work" else "Website visits")}, {"name": "Country", "value": "India"}, {"name": "Begins as", "value": "Paused"}]
    add(ad is not None, "The campaign has an ad"); add(c.status in ("approved", "active", "completed"), "Our team approved this campaign here first"); add(bool(ad) and ad.status == "approved", "Our team approved this ad here first")
    for name, src, nice, most in FIELDS[to]:
        v = " ".join(str(getattr(ad, src, "") or "").split()); fields.append({"name": name, "value": v, "letters": len(v), "nice": nice, "most": most}); add(bool(v), f"{name}: there are words")
        if v and most: add(len(v) <= most, f"{name}: at most {most} letters (it has {len(v)})")
        if v and nice != most: add(len(v) <= nice, f"{name}: up to {nice} letters stay whole (it has {len(v)})", "hint")
    if to == "google": add(False, "Google's search ads need at least 3 headlines and 2 descriptions. Write the others there", "hint")
    url = getattr(ad, "url", "") or ""; fields.append({"name": "Link", "value": url}); add(url.startswith("https://"), "The ad opens an https page")
    if to != "google": add(bool(ad) and bool(ad.media), "There is a picture or a video")
    t = c.targeting or {}; cat = str(t.get("category") or "").lower()
    if cat in ("alcohol", "dating", "finance_risky"): add(False, "This kind of ad needs that company's own permission first")
    if to == "meta" and ad is not None and (ad.format == "job_ad" or cat == "finance_risky"): add(False, "Jobs and money ads must be named as a special kind there, and fewer choices about people are allowed", "hint")
    left = [w for k, w in (("interests", "interests"), ("langs", "languages"), ("cities", "towns"), ("zone", "states and PIN codes"), ("radius", "the circle on the map"), ("polygon", "the area on the map"), ("age", "age"), ("gender", "women or men"), ("hours", "hours of the day")) if t.get(k)]
    if left: add(False, f"Choose again there, because it does not come along: {', '.join(left)}", "hint")
    return {"to": to, "name": PLACES[to], "fields": fields, "checks": checks, "ready": all(x["ok"] for x in checks if x["level"] == "stop"), "waits": WAITS[to], "sending": False,
            "note": "This is only a draft to copy. LoopVib has not sent anything and can't. No customer lists and nothing about people is in it."}

@router.get("/business/campaigns/{cid}/outside-draft")
def outside_draft(cid: str, to: Literal["meta", "google", "work"], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy import select
    from .realtime import feature
    from .routes_ad_creatives import AdCreative
    from .routes_advertisers import owned_campaign
    if feature(db, u, DRAFT) is not True: raise HTTPException(404, "Not available")
    _, c = owned_campaign(db, u, cid); return draft(c, list(db.scalars(select(AdCreative).where(AdCreative.campaign_id == c.id).order_by(AdCreative.at))), to)
