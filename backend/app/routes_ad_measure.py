"""ADS-3 ad measurement: conversions, attribution, A/B tests, reach & frequency, aggregate insights, Ad Library.

Conversions come in three ways:
  api    POST /measure/conversions with the advertiser's secret key (X-VL-Key), batches of ≤100 events
  pixel  GET /measure/px.gif?p=<public pixel id>&e=purchase&eid=…&v=…&vlclid=… from the advertiser's website
  app    POST /ads/app-events by a signed-in LoopVib user (in-app shops)
Matching is privacy-safe: a signed LoopVib click id (vlclid, added to landing URLs) or SHA-256 of a normalised email /
phone that we compare against our own users' hashes. Raw emails/phones are never accepted. Events are deduplicated by
eventId per advertiser.

Attribution (last touch, per advertiser): a click on one of the advertiser's campaigns within 7 days → "click";
otherwise an impression within 1 day → "view"; otherwise unattributed. An admin can make both shorter for each campaign goal
(ads policy "windows": {goal: {clickDays 1–7, viewDays 0–1}}), never longer. Teens are never matched: their conversions are
stored unattributed and never linked to the person.

Insights are aggregate only (country, age band) with buckets under 20 people suppressed. Never messages, moods,
health, contacts or minors. A/B tests split viewers deterministically between 2–4 campaigns of one advertiser.
The Ad Library is public to signed-in users: every ad that ran in the last 90 days, who paid, when, where, and
spend/impression ranges."""
import base64, datetime as dt, hashlib, hmac, math, re, secrets
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, JSON, select, func, and_, or_, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from .db import Base, get_db
from . import models as M
from .kvutil import kv_by
from . import models_ads as A
from .security import current_user, audit

from .ratelimit import ip_limit as _ip_limit   # security O3
router = APIRouter()
DAY = 86_400_000
CLICK_WINDOW, VIEW_WINDOW = 7 * DAY, 1 * DAY
EVENTS = ("purchase", "signup", "lead", "add_to_cart", "app_install", "first_open", "download", "subscribe", "custom")   # first_open: R114 port (#178)
K_MIN = 20
GIF = bytes.fromhex("47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b")


class AdConversion(Base):
    __tablename__ = "ad_conversions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("cvn"))
    advertiser_id: Mapped[str] = mapped_column(String(40), index=True)
    event: Mapped[str] = mapped_column(String(14)); event_id: Mapped[str] = mapped_column(String(80))
    value: Mapped[int] = mapped_column(Integer, default=0)                 # paise
    source: Mapped[str] = mapped_column(String(6))                         # api | pixel | app
    user_id: Mapped[str | None] = mapped_column(String(40), nullable=True)  # matched LoopVib user (never teens)
    campaign_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    attribution: Mapped[str] = mapped_column(String(5), default="none")    # click | view | none
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)
    __table_args__ = (UniqueConstraint("advertiser_id", "event_id", name="uq_ad_conversions_adv_event"),)


class AdExperiment(Base):
    __tablename__ = "ad_experiments"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("abx"))
    advertiser_id: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(80))
    campaign_ids: Mapped[list] = mapped_column(JSON, default=list)
    metric: Mapped[str] = mapped_column(String(14), default="purchase")    # a conversion event, or "click"
    status: Mapped[str] = mapped_column(String(8), default="running", index=True)  # running | ended
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


# ---------------- keys + click ids ----------------
def _keys(db: Session, adv_id: str) -> dict:
    r = db.get(M.KV, ("adMeasure", adv_id)); return dict((r.value if r else None) or {})

def _save_keys(db: Session, adv_id: str, v: dict): db.merge(M.KV(ns="adMeasure", key=adv_id, value=v))

def _sha(s: str) -> str: return hashlib.sha256(s.encode()).hexdigest()

def _box(adv_id: str, legacy: bool = False):
    """Each advertiser has a key of its own: what one was given is noise for every other. legacy: the old JWT-derived key (rollover only)."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from .hmac_keys import subkey, legacy_secret
    return AESGCM(hmac.new(legacy_secret(), b"adclick:v1:" + adv_id.encode(), hashlib.sha256).digest() if legacy else subkey("ads.clickbox:" + adv_id))

def click_id(uid: str, cid: str, at: int, adv_id: str) -> str:
    """What the advertiser's website gets: sealed and different each time, so it says neither who it is nor that two clicks are the same person. Good for the click window."""
    nonce = secrets.token_bytes(12)
    return "v2." + base64.urlsafe_b64encode(nonce + _box(adv_id).encrypt(nonce, f"{uid}|{cid}|{at}".encode(), b"vlclid")).decode().rstrip("=")

def parse_click(v: str | None, adv_id: str | None = None) -> tuple[str, str, int] | None:
    """(person, campaign, time); None for what is forged, another advertiser's, or older than the click window. Ids from before (readable, signed) still count until theirs is over."""
    try:
        if (v or "").startswith("v2."):
            raw = base64.urlsafe_b64decode(v[3:] + "=" * (-len(v[3:]) % 4))
            from .hmac_keys import legacy_ok
            try: plain = _box(adv_id or "").decrypt(raw[:12], raw[12:], b"vlclid")
            except Exception:
                if not legacy_ok(): raise
                plain = _box(adv_id or "", legacy=True).decrypt(raw[:12], raw[12:], b"vlclid")
            uid, cid, at = plain.decode().split("|")
        else:
            uid, cid, at, mac = (v or "").split(".")
            from .hmac_keys import mac as _mac, legacy_ok, legacy_secret
            msg = f"vlclid:{uid}.{cid}.{at}".encode()
            if not (hmac.compare_digest(mac, _mac("ads.click", msg, 20)) or (legacy_ok() and hmac.compare_digest(mac, hmac.new(legacy_secret(), msg, hashlib.sha256).hexdigest()[:20]))): return None
        at = int(at); return (uid, cid, at) if M.now_ms() - CLICK_WINDOW <= at <= M.now_ms() + 300_000 else None
    except Exception: return None

def norm_phone(p: str) -> str:
    d = "".join(ch for ch in p if ch.isdigit()); return d[-10:] if len(d) >= 10 else d


# ---------------- attribution ----------------
def match_user(db: Session, adv_id: str, ev: dict) -> tuple[M.User | None, str | None]:
    """→ (user, campaign hint from vlclid)."""
    if (c := parse_click(ev.get("vlclid"), adv_id)):
        uid, cid, _ = c
        camp = db.get(A.Campaign, cid)
        if camp and camp.advertiser_id == adv_id: return db.get(M.User, uid), cid
    em, ph = (ev.get("emailSha256") or "").lower(), (ev.get("phoneSha256") or "").lower()
    found = None
    if em or ph:      # all of them, also after the one is found: how long the answer takes must say nothing
        for u in db.scalars(select(M.User).where(M.User.id.in_(select(A.AdEvent.user_id).where(A.AdEvent.kind != "invalid",  # refused events don't make someone a viewer
                A.AdEvent.campaign_id.in_(select(A.Campaign.id).where(A.Campaign.advertiser_id == adv_id))).distinct()))):
            if em and u.email and _sha(u.email.strip().lower()) == em and found is None: found = u
            if ph and getattr(u, "phone", None) and _sha(norm_phone(u.phone)) == ph and found is None: found = u
    return found, None

def window(pol: dict, objective: str | None, kind: str) -> int:
    d = ((pol.get("windows") or {}).get(objective or "") or {}).get("clickDays" if kind == "click" else "viewDays")
    full = CLICK_WINDOW if kind == "click" else VIEW_WINDOW; return full if d is None else min(full, d * DAY)

def check_windows(v) -> dict:
    from .ads_goals import OBJECTIVES
    num = lambda x, lo, hi: type(x) is int and lo <= x <= hi  # noqa: E731
    if not isinstance(v, dict) or any(g not in OBJECTIVES or not isinstance(w, dict) or set(w) != {"clickDays", "viewDays"} or not num(w["clickDays"], 1, 7) or not num(w["viewDays"], 0, 1) for g, w in v.items()):
        raise HTTPException(400, "windows: {goal: {clickDays 1–7, viewDays 0–1}}")
    return v

def attribute(db: Session, adv_id: str, u: M.User | None, at: int, hint: str | None, clicked: int | None = None) -> tuple[str | None, str]:
    from .ads_auction import trackable
    if not trackable(u, db): return None, "none"   # not a known adult, or switched off: not attributed; the conversion itself still counts
    from .routes_advertisers import policy
    pol = policy(db)
    def last(kind: str, win: int) -> str | None:
        t = func.max(A.AdEvent.at)
        rows = db.execute(select(A.AdEvent.campaign_id, A.Campaign.objective, t).join(A.Campaign, A.Campaign.id == A.AdEvent.campaign_id).where(A.AdEvent.user_id == u.id, A.AdEvent.kind == kind,
                          A.Campaign.advertiser_id == adv_id, A.AdEvent.at <= at, A.AdEvent.at >= at - win).group_by(A.AdEvent.campaign_id, A.Campaign.objective).order_by(t.desc())).all()
        return next((c for c, o, seen in rows if at - seen <= window(pol, o, kind)), None)      # the newest that is still in its own goal's window
    if (c := last("click", CLICK_WINDOW)): return c, "click"
    h = db.get(A.Campaign, hint) if hint else None
    if h and (clicked is None or at - clicked <= window(pol, h.objective, "click") + 300_000): return hint, "click"        # vlclid proves the click even if the click event was deduped
    if (c := last("impression", VIEW_WINDOW)): return c, "view"
    return None, "none"

# ---------- test events (owner's screen 13; adworks.testEvents, OFF): an id that starts with vltest_ is only shown to the business that sent it ----------
TEST, TEST_KEEP = "vltest_", 20
def tests_on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "adworks.testEvents")

def tried(db: Session, adv_id: str, ev: dict, source: str) -> dict:
    """Never a conversion: not matched to anybody, not counted, not charged. The click id is only checked for being one of theirs and recent."""
    from .kvutil import kv_lock
    now, eid = M.now_ms(), str(ev["eventId"])[:80]; at = int(ev.get("at") or now)
    why = "unknown event" if ev.get("event") not in EVENTS else "event time must be within the last 7 days" if at > now + 300_000 or at < now - 7 * DAY else None
    r = kv_lock(db, "adMeasureTest", adv_id, {}); row = {"event": str(ev.get("event"))[:14], "eventId": eid, "value": int(ev.get("value") or 0), "source": source,
        "click": None if not ev.get("vlclid") else parse_click(ev["vlclid"], adv_id) is not None, "problem": why, "at": now}
    r.value = {"items": [row, *((r.value or {}).get("items") or [])][:TEST_KEEP]}
    return {"eventId": eid, "status": "rejected", "reason": why} if why else {"eventId": eid, "status": "test"}

def record(db: Session, adv_id: str, ev: dict, source: str, user: M.User | None = None) -> dict:
    if source != "app" and str(ev.get("eventId") or "").startswith(TEST) and tests_on(db): return tried(db, adv_id, ev, source)
    from .marketing_plus import custom_event
    if ev.get("event") not in EVENTS and not custom_event(db, adv_id, ev): return {"eventId": ev.get("eventId"), "status": "rejected", "reason": "unknown event"}
    eid = str(ev.get("eventId") or "")[:80]
    if not eid: return {"eventId": None, "status": "rejected", "reason": "eventId required"}
    if source != "app" and eid.startswith("app:"): return {"eventId": eid, "status": "rejected", "reason": "event ids can't start with app:"}   # else "duplicate" would answer who bought
    now = M.now_ms(); at = int(ev.get("at") or now)
    if at > now + 300_000 or at < now - 7 * DAY: return {"eventId": eid, "status": "rejected", "reason": "event time must be within the last 7 days"}
    if db.scalar(select(AdConversion.id).where(AdConversion.advertiser_id == adv_id, AdConversion.event_id == eid)): return {"eventId": eid, "status": "duplicate"}
    hint = None
    if user is None: user, hint = match_user(db, adv_id, ev)
    pc = parse_click(ev.get("vlclid"), adv_id)   # adv_id: v2 click ids are sealed per advertiser
    cid, how = attribute(db, adv_id, user, at, hint, pc[2] if pc else None)
    from . import app_installs as AI  # R114 port (#178): install fraud checks (rejected events are never stored or attributed)
    if (why := AI.fraud(db, adv_id, ev, user, cid, how, pc[2] if pc else None, at)): return {"eventId": eid, "status": "rejected", "reason": why}
    from .ads_auction import trackable
    who = user.id if trackable(user, db) else None   # nobody else's id is kept
    cv = AdConversion(advertiser_id=adv_id, event=ev["event"], event_id=eid, value=max(0, min(int(ev.get("value") or 0), 100_000_000)), source=source,
                      user_id=who, campaign_id=cid, attribution=how, at=at)
    try:
        with db.begin_nested(): db.add(cv); db.flush()
    except IntegrityError:
        return {"eventId": eid, "status": "duplicate"}
    if cid and ev["event"] in ("app_install", "download"):
        from .ad_outcomes import bill, EVENT_KIND; bill(db, db.get(A.Campaign, cid), EVENT_KIND[ev["event"]], cv.id)   # R135 §8
    if cid:
        from .ad_outcomes import bill; bill(db, db.get(A.Campaign, cid), "action", cv.id)   # vl5 #44: a cpa campaign pays per accepted conversion (bill() checks the bid)
    return {"eventId": eid, "status": "accepted", "attribution": how, "campaignId": cid}


# ---------------- ingestion ----------------
class ConvIn(BaseModel):
    event: str = Field(max_length=14); eventId: str = Field(min_length=1, max_length=80)
    value: int = Field(default=0, ge=0, le=100_000_000); at: int | None = None
    vlclid: str | None = Field(default=None, max_length=200)
    emailSha256: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$"); phoneSha256: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$")

class BatchIn(BaseModel): events: list[ConvIn] = Field(min_length=1, max_length=100)

def _adv_by_key(db: Session, key: str) -> str:
    h = _sha(key or "")
    for r in db.scalars(select(M.KV).where(*kv_by("adMeasure", "keySha", h))):
        if hmac.compare_digest((r.value or {}).get("keySha", ""), h): return r.key
    raise HTTPException(401, "Invalid measurement key")

def measures(db: Session, adv_id: str) -> bool:
    """These two routes know no signed-in person: the switch is asked for the business's owner (it can be on for some accounts only)."""
    from .realtime import feature
    a = db.get(A.Advertiser, adv_id); u = db.get(M.User, a.owner_id) if a else None
    return u is not None and feature(db, u, "adworks.measure")

def told(r: dict) -> dict:
    """What an advertiser hears about one event: taken or not. Never whether it found somebody: a list of e-mails sent one by one must teach nothing (numbers: campaign_report)."""
    return {k: v for k, v in r.items() if k in ("eventId", "status", "reason")}

@router.post("/measure/conversions", dependencies=[Depends(_ip_limit("measure"))])
def conversions(b: BatchIn, x_vl_key: str = Header(default=""), db: Session = Depends(get_db)):
    adv = _adv_by_key(db, x_vl_key)
    if not measures(db, adv): raise HTTPException(403, "Conversion tracking is turned off")
    out = []
    for e in b.events: out.append(told(record(db, adv, e.model_dump(), "api"))); db.commit()      # one by one: a charge holds its campaign and the business, never two campaigns at once (vibeloop5)
    return {"results": out, "accepted": sum(r["status"] == "accepted" for r in out)}

@router.get("/measure/px.gif", dependencies=[Depends(_ip_limit("measure"))])
def pixel(p: str = Query(..., max_length=40), e: str = Query(..., max_length=14), eid: str = Query(..., max_length=80), v: int = Query(0, ge=0, le=100_000_000),
          vlclid: str | None = Query(None, max_length=200), db: Session = Depends(get_db)):
    """Website pixel. Only attributes with a signed vlclid (the public pixel id can't impersonate a person)."""
    r = db.scalar(select(M.KV).where(M.KV.ns == "adMeasure", M.KV.value["pixelId"].as_string() == p)) if p else None
    if r and measures(db, r.key): record(db, r.key, {"event": e, "eventId": eid, "value": v, "vlclid": vlclid}, "pixel"); db.commit()
    return Response(GIF, media_type="image/gif", headers={"Cache-Control": "no-store"})

class AppEventIn(BaseModel):
    advertiserId: str = Field(max_length=40); event: str = Field(max_length=14); eventId: str = Field(min_length=1, max_length=80); value: int = Field(default=0, ge=0, le=100_000_000)

def _app_event(u: M.User, eid: str) -> str:
    """The key that makes an event count once per person. It names nobody: keyed with the server's secret, so nobody can work it out from a list of accounts.
    After the server's secret is changed an event from before it can be counted once more."""
    from .hmac_keys import subkey
    key = subkey("ads.convdedupe")   # its own sub-key of HMAC_ROOT_KEY (rollover: an event from before the switch may count once more, as the note says)
    return "app:-:" + hmac.new(key, f"{u.id}:{eid}".encode(), hashlib.sha256).hexdigest()[:40]

def own_rows(uid: str):
    """The conversions that name this person: by user_id, or (rows from before) by an event id that begins with "app:<id>:", compared whole."""
    head = f"app:{uid}:"
    return or_(AdConversion.user_id == uid, func.substr(AdConversion.event_id, 1, len(head)) == head)

def forget(db: Session, uid: str) -> None:
    """Erasure: what the business measured stays a number; nothing in it names the person any more."""
    head = f"app:{uid}:"
    for c in db.scalars(select(AdConversion).where(own_rows(uid))):
        c.user_id = None
        if c.event_id.startswith(head): c.event_id = "app:-:" + secrets.token_hex(20)

def export(db: Session, uid: str) -> list[dict]:
    return [{"id": c.id, "advertiser": c.advertiser_id, "event": c.event, "value": c.value, "attribution": c.attribution, "at": c.at} for c in db.scalars(select(AdConversion).where(own_rows(uid)).order_by(AdConversion.at).limit(5000))]

@router.post("/ads/app-events")
def app_event(b: AppEventIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.get(A.Advertiser, b.advertiserId): raise HTTPException(404, "Business not found")
    if not measures(db, b.advertiserId): return {"eventId": b.eventId, "status": "rejected", "reason": "Conversion tracking is turned off"}
    r = record(db, b.advertiserId, {"event": b.event, "eventId": _app_event(u, b.eventId), "value": b.value}, "app", user=u); db.commit()
    return {**told(r), "eventId": b.eventId}   # the person's own name for it

@router.get("/ads/campaigns/{cid}/landing")
def landing(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Landing URL with a signed click id, for the client to open after reporting the click."""
    from .routes_ad_creatives import AdCreative
    c = db.get(A.Campaign, cid)
    if not c or c.status != "active": raise HTTPException(404, "Campaign not active")
    url = (c.creative or {}).get("url") or (db.scalar(select(AdCreative.url).where(AdCreative.campaign_id == cid, AdCreative.status == "approved", AdCreative.url != "").limit(1)) or "")
    if not url: raise HTTPException(404, "No landing page")
    from .ads_auction import trackable
    if not trackable(u, db): return {"url": url}  # no tracking id: not a known adult, or switched off
    return {"url": url + ("&" if "?" in url else "?") + "vlclid=" + click_id(u.id, cid, M.now_ms(), c.advertiser_id)}


# ---------------- advertiser setup + reports ----------------
@router.post("/business/measure/keys")
def rotate_keys(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """New secret API key (shown once) and a public pixel id. The old key stops working."""
    from .routes_advertisers import my_adv
    a = my_adv(db, u); k = _keys(db, a.id)
    key = "vlk_" + secrets.token_urlsafe(24)
    k.update({"keySha": _sha(key), "pixelId": k.get("pixelId") or "px_" + secrets.token_hex(8), "rotatedAt": M.now_ms()})
    _save_keys(db, a.id, k); audit(db, u.handle, "measure.keys", a.id); db.commit()
    return {"apiKey": key, "pixelId": k["pixelId"], "note": "Store the API key now — it isn't shown again."}

@router.get("/business/measure")
def measure_setup(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv, policy
    a = my_adv(db, u); k = _keys(db, a.id)
    return {"hasKey": bool(k.get("keySha")), "pixelId": k.get("pixelId"), "events": list(EVENTS),
            "attribution": {"clickDays": CLICK_WINDOW // DAY, "viewDays": VIEW_WINDOW // DAY, "goals": policy(db).get("windows") or {}},
            **({"tests": ((t.value if (t := db.get(M.KV, ("adMeasureTest", a.id))) else None) or {}).get("items") or []} if tests_on(db) else {})}

def _day(ms: int) -> str: from .activity import today; return today(ms)      # an India day (was UTC: F-DAY)

PEOPLE_MIN = 50
def people_by_month(db: Session, c: A.Campaign) -> list[dict]:
    """What an advertiser learns about conversions: per campaign and calendar month how many different people, in tens, from 50 on. No event name, day, arm or value. A month is counted once, from the
    3rd of the next one, and stays as it is for ever: whoever controls every event learns at most whether 50 people were passed in a month."""
    now = dt.datetime.fromtimestamp(M.now_ms() / 1000, dt.timezone.utc); start = dt.datetime.fromtimestamp(max(c.start_at or 0, c.at or 0) / 1000, dt.timezone.utc); out = []
    y, m = start.year, start.month
    while len(out) < 120:
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        if now < dt.datetime(ny, nm, 3, tzinfo=dt.timezone.utc): break
        key = f"{c.id}:{y}-{m:02}"; k = db.get(M.KV, ("adreport", key))
        if not k:
            lo, hi = (int(dt.datetime(a, b, 1, tzinfo=dt.timezone.utc).timestamp() * 1000) for a, b in ((y, m), (ny, nm)))
            n = db.scalar(select(func.count(func.distinct(AdConversion.user_id))).where(AdConversion.campaign_id == c.id, AdConversion.user_id.isnot(None), AdConversion.at >= lo, AdConversion.at < hi)) or 0
            try:
                with db.begin_nested(): k = M.KV(ns="adreport", key=key, value={"people": n // 10 * 10 if n >= PEOPLE_MIN else None}); db.add(k); db.flush()
            except IntegrityError: k = db.get(M.KV, ("adreport", key), populate_existing=True)   # asked twice at once: the first one counted
        v = (k.value or {}).get("people") if k else None
        out.append({"month": key.rsplit(":", 1)[1], "people": v if v is not None else f"fewer than {PEOPLE_MIN}"}); y, m = ny, nm
    db.commit(); return out

def campaign_report(db: Session, c: A.Campaign) -> dict:
    ev = db.execute(select(A.AdEvent.kind, A.AdEvent.user_id, A.AdEvent.cost, A.AdEvent.day).where(A.AdEvent.campaign_id == c.id)).all()
    imps = [e for e in ev if e[0] == "impression"]
    reach = len({e[1] for e in imps}); spend = sum(e[2] or 0 for e in ev)
    by_day: dict = {}
    for e in ev:
        d = by_day.setdefault(e[3], {"day": e[3], "impressions": 0, "clicks": 0, "spend": 0})
        d["impressions"] += e[0] == "impression"; d["clicks"] += e[0] == "click"; d["spend"] += e[2] or 0
    return {"campaignId": c.id, "impressions": len(imps), "reach": reach, "frequency": round(len(imps) / reach, 2) if reach else 0,
            "clicks": sum(e[0] == "click" for e in ev), "spend": spend, "conversionsByMonth": people_by_month(db, c),
            "conversionsNote": f"People, each once per campaign and month, rounded down to tens and only from {PEOPLE_MIN}; a month appears on the 3rd of the next one and doesn't change.",
            "days": sorted(by_day.values(), key=lambda d: d["day"])}

@router.get("/business/campaigns/{cid}/measurement")
def my_campaign_measurement(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import owned_campaign
    _, c = owned_campaign(db, u, cid)
    from .ad_numbers import quiet
    return quiet(db, c, campaign_report(db, c))

def age_band(u: M.User) -> str:
    """Of a known adult; anybody else has no band."""
    from .ads_auction import known_adult
    from .routes_trust import age_of
    if not known_adult(u): return "unknown"
    age = age_of(u.profile["birthDate"])
    return "18-24" if age < 25 else "25-34" if age < 35 else "35-44" if age < 45 else "45-54" if age < 55 else "55+"

@router.get("/business/campaigns/{cid}/audience")
def audience(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Aggregate reach by country and age band. Buckets with fewer than 20 people show as '<20'. Teens are not counted."""
    from .routes_advertisers import owned_campaign
    from .ads_auction import known_adult
    from .routes_money import country_of
    _, c = owned_campaign(db, u, cid)
    from collections import Counter
    seen = select(A.AdEvent.user_id).where(A.AdEvent.campaign_id == cid, A.AdEvent.kind == "impression"); by = {country_of: Counter(), age_band: Counter()}; n = 0
    for p in db.scalars(select(M.User).where(M.User.id.in_(seen)).execution_options(yield_per=2000)):      # counted one by one, never everybody who saw it in memory
        if known_adult(p):
            n += 1
            for key, c in by.items(): c[key(p)] += 1
    from . import ad_numbers as NUM, small_groups as SG
    few = NUM.on(db)
    def bucket(key):
        counts = dict(by[key])
        if few: return SG.folded(counts) if n >= SG.FLOOR else {}
        return {k: (v if v >= K_MIN else f"<{K_MIN}") for k, v in sorted(counts.items())}
    return {"reach": (NUM.reach(n) or f"<{SG.FLOOR}") if few else n if n >= K_MIN else f"<{K_MIN}", "byCountry": bucket(country_of), "byAge": bucket(age_band),
            "note": f"Aggregate only; groups under {SG.FLOOR if few else K_MIN} people are hidden. No interests, messages or moods are reported."}


# ---------------- A/B tests ----------------
class ExpIn(BaseModel):
    name: str = Field(min_length=2, max_length=80); campaignIds: list[str] = Field(min_length=2, max_length=4)
    metric: Literal[EVENTS + ("click",)] = "purchase"  # type: ignore[valid-type]

@router.post("/business/experiments")
def create_experiment(b: ExpIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    a = my_adv(db, u)
    if len(set(b.campaignIds)) != len(b.campaignIds): raise HTTPException(400, "Pick different campaigns")
    for cid in b.campaignIds:
        c = db.get(A.Campaign, cid)
        if not c or c.advertiser_id != a.id: raise HTTPException(404, "Campaign not found")
        if in_experiment(db, cid): raise HTTPException(409, f"{c.name} is already in a running test")
    x = AdExperiment(advertiser_id=a.id, name=b.name.strip(), campaign_ids=b.campaignIds, metric=b.metric)
    db.add(x); audit(db, u.handle, "experiment.create", f"{x.id} {b.campaignIds}"); db.commit()
    return exp_json(db, x)

def in_experiment(db: Session, cid: str) -> AdExperiment | None:
    for x in db.scalars(select(AdExperiment).where(AdExperiment.status == "running")):
        if cid in (x.campaign_ids or []): return x
    return None

def arm_of(x: AdExperiment, uid: str) -> str:
    h = int(hashlib.sha256(f"{x.id}:{uid}".encode()).hexdigest()[:8], 16)
    return x.campaign_ids[h % len(x.campaign_ids)]

def allowed(db: Session, cid: str, u: M.User) -> bool:
    """Delivery hook: inside a running test each viewer only ever sees their own arm."""
    x = in_experiment(db, cid)
    return x is None or arm_of(x, u.id) == cid

def exp_json(db: Session, x: AdExperiment) -> dict:
    from . import ad_numbers as NUM
    arms = []
    for cid in x.campaign_ids:
        reach = db.scalar(select(func.count(func.distinct(A.AdEvent.user_id))).where(A.AdEvent.campaign_id == cid, A.AdEvent.kind == "impression")) or 0
        if x.metric == "click":
            conv = db.scalar(select(func.count(func.distinct(A.AdEvent.user_id))).where(A.AdEvent.campaign_id == cid, A.AdEvent.kind == "click")) or 0
        else:
            conv = None   # an arm's conversions would be a small group: a test by conversions has no numbers for the advertiser
        if NUM.on(db): reach, conv = NUM.reach(reach), NUM.reach(conv) if conv is not None else None
        arms.append({"campaignId": cid, "reach": reach, "conversions": conv, "rate": round(conv / reach, 4) if reach and conv is not None else 0.0})
    best = max(arms, key=lambda r: r["rate"]); rest = [r for r in arms if r is not best]
    conf = None
    if rest and all(r["reach"] and r["conversions"] is not None for r in arms):
        o = max(rest, key=lambda r: r["rate"]); n1, n2 = best["reach"], o["reach"]
        p = (best["conversions"] + o["conversions"]) / (n1 + n2)
        se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2)) if 0 < p < 1 else 0
        if se: conf = round(0.5 * (1 + math.erf(((best["rate"] - o["rate"]) / se) / math.sqrt(2))), 3)
    return {"id": x.id, "name": x.name, "metric": x.metric, "status": x.status, "arms": arms, "leader": best["campaignId"] if best["rate"] else None,
            "confidence": conf, "significant": bool(conf and conf >= 0.95), "at": x.at}

@router.get("/business/experiments")
def list_experiments(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    a = my_adv(db, u)
    return {"experiments": [exp_json(db, x) for x in db.scalars(select(AdExperiment).where(AdExperiment.advertiser_id == a.id).order_by(AdExperiment.at.desc()))]}

@router.post("/business/experiments/{xid}/end")
def end_experiment(xid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    a = my_adv(db, u); x = db.get(AdExperiment, xid)
    if not x or x.advertiser_id != a.id: raise HTTPException(404, "Test not found")
    x.status = "ended"; db.commit(); return exp_json(db, x)


# ---------------- Ad Library ----------------
def band(v: int, edges: tuple) -> str:
    lo, f = 0, lambda n: re.sub(r"(?<=\d)(?=(\d\d)*\d{3}$)", ",", str(n))      # Indian commas: 1,00,000
    for e in edges:
        if v < e: return f"{f(lo)}–{f(e)}"
        lo = e
    return f"{f(lo)}+"

@router.get("/ads/library")
def ad_library(q: str = Query("", max_length=80), before: str = Query("", max_length=80), limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Transparency (adworks.adLibrary): ads that were shown in the last 90 days: who paid, when, where, ranges of spend and impressions.
    Nobody sees an ad here that they may not be shown: adults-only and restricted ones need a known adult, as in eligible()."""
    from .realtime import feature
    if feature(db, u, "adworks.adLibrary") is not True: raise HTTPException(404, "Not found")
    return library(db, u, q, before, limit)


@router.get("/public/ads/library", dependencies=[Depends(_ip_limit("help_search"))])
def public_ad_library(q: str = Query("", max_length=80), before: str = Query("", max_length=80), limit: int = Query(30, ge=1, le=50), db: Session = Depends(get_db)):
    """Gap L1552: the Ad Library for anyone, signed out too (adworks.adLibraryPublic, OFF; needs adworks.adLibrary too). Signed out = not a known
    adult, so adults-only and restricted ads never show here. The same ranges as inside the app; no viewer data."""
    from .realtime import feature
    if feature(db, None, "adworks.adLibrary") is not True or feature(db, None, "adworks.adLibraryPublic") is not True: raise HTTPException(404, "Not found")
    return library(db, None, q, before, limit)


def library(db: Session, u: M.User | None, q: str, before: str, limit: int) -> dict:
    from .adult import is_known_adult
    from .paging import _cursor
    from .routes_ad_creatives import AdCreative, cr_json
    from .routes_advertisers import RESTRICTED, norm_cat, prohibited
    since, C, V = M.now_ms() - 90 * DAY, A.Campaign, A.Advertiser
    s = select(C, V).join(V, V.id == C.advertiser_id).where(C.status.in_(("active", "completed", "paused")), C.end_at >= since, C.impressions > 0)
    if q.strip(): s = s.where(V.business_name.ilike("%" + re.sub(r"([\\%_])", r"\\\1", q.strip()) + "%", escape="\\"))
    if before: at, i = _cursor(before); s = s.where(or_(C.start_at < at, and_(C.start_at == at, C.id < i)))
    rows = db.execute(s.order_by(C.start_at.desc(), C.id.desc()).limit(limit + 1)).all(); nxt = None
    if len(rows) > limit: rows = rows[:limit]; nxt = f"{rows[-1][0].start_at}:{rows[-1][0].id}"
    cat = lambda c: (c.targeting or {}).get("category")
    rows = [(c, v) for c, v in rows if not prohibited(cat(c)) and ((u is not None and is_known_adult(u)) or not ((c.targeting or {}).get("adultsOnly") or norm_cat(cat(c)) in RESTRICTED))]
    by: dict[str, list] = {}
    for x in db.scalars(select(AdCreative).where(AdCreative.campaign_id.in_([c.id for c, _ in rows]), AdCreative.status == "approved")): by.setdefault(x.campaign_id, []).append(x)
    out = []
    for c, adv in rows:
        crs = by.get(c.id, [])
        t = c.targeting or {}
        out.append({"campaignId": c.id, "sponsor": adv.business_name, "verified": adv.status == "verified", "running": c.status == "active",
                    "startAt": c.start_at, "endAt": c.end_at, "placements": c.placements, "creatives": [cr_json(db, x, full=False) for x in crs],
                    "targeting": {"countries": t.get("countries") or [], "adultsOnly": bool(t.get("adultsOnly")), "interests": bool(t.get("interests"))},
                    "spendRange": "₹" + band(c.spent // 100, (1000, 10000, 100000, 1000000)), "impressionsRange": band(c.impressions, (1000, 10000, 100000, 1000000))})
    return {"ads": out, "next": nxt, "note": "Ads shown on LoopVib in the last 90 days. Ranges, not exact figures."}
