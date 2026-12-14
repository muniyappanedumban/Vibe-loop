"""Brand QR Connect (owner's 396 list, s23; register L353; tab vibeloop4): a campaign's own QR code. features.adworks.qrConnect, OFF.
A code points at one APPROVED creative's own destination (its website, its app store page, its group or lead form in the app), never a
new address: the QR opens what review already passed. It works only while the switch is on, the campaign is approved or active,
the creative is still approved and the serving gates allow it (ads switch, reach stop, advertiser not suspended); the link is checked again on every scan (safe_links + the staff blocklist).
  POST /business/campaigns/{cid}/qr/{creativeId}   make the code: the business's own account (my_adv), and biz_access asks campaigns.write; one per creative
  GET  /business/campaigns/{cid}/qr-codes          this campaign's codes with scans per day (campaigns.read)
  GET  /q/{code}                                   the scan: 302 to the destination, or 404
The app draws the QR from the returned link (react-native-qrcode-svg is installed); the web Ads Manager shows the link (no QR package there).
Scans keep no IP, device id or person: only a count per code per day. Stored in kv adqr (codes) and adqr_n (daily counts)."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import ip_limit
from .security import audit, current_user

BASE["features"].setdefault("adworks.qrConnect", False); META["adworks.qrConnect"] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads"])
NS, COUNT, MAX_PER_CAMPAIGN = "adqr", "adqr_n", 20
LIVE = ("approved", "active")


def _on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "adworks.qrConnect") is True


def _target(c, cr) -> str:
    """What the code opens, in words for the advertiser; the destination itself is always the creative's own url."""
    if cr.format == "lead_form" or cr.lead_form: return "lead form"
    if cr.format == "group_invite": return "group"
    if (c.objective or "") == "app_installs": return "app"
    return "website"


def _dest_ok(db: Session, url: str) -> bool:
    from .safe_links import problem
    from .routes_ad_creatives import safety_settings
    return bool(url) and problem(url, safety_settings(db)["blockedDomains"]) is None


def _serving(db: Session, c) -> bool:
    """The gates ad serving asks too (tests/test_ads_serve_gates.py): the platform ads switch, the reach stop, an advertiser who may advertise."""
    from .ad_hold import OFF
    from .reach_stop import stopped
    from .routes_advertisers import A
    from .routes_money import settings
    s = settings(db); a = db.get(A.Advertiser, c.advertiser_id)
    return bool(s.get("money") and s.get("ads")) and not stopped(db) and a is not None and a.status not in OFF


def _mine(db: Session, u: M.User, cid: str):
    from .routes_advertisers import A, my_adv
    a = my_adv(db, u); c = db.get(A.Campaign, cid[:40])
    if not c or c.advertiser_id != a.id: raise HTTPException(404, "Campaign not found")
    return a, c


def _scans(db: Session, code: str) -> dict:
    rows = db.scalars(select(M.KV).where(M.KV.ns == COUNT, M.KV.key.like(f"{code}:%"))).all()
    return {r.key.split(":", 1)[1]: int((r.value or {}).get("n") or 0) for r in rows}


@router.post("/business/campaigns/{cid}/qr/{crid}")
def make(cid: str, crid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db): raise HTTPException(404, "Not found")
    a, c = _mine(db, u, cid)
    from .routes_ad_creatives import AdCreative
    cr = db.get(AdCreative, crid[:40])
    if not cr or cr.campaign_id != c.id: raise HTTPException(404, "Creative not found")
    if cr.status != "approved": raise HTTPException(409, "Only an approved ad gets a QR code")
    if not _dest_ok(db, cr.url): raise HTTPException(409, "This ad has no destination a QR code may open")
    idx = kv_lock(db, NS, f"c:{c.id}", {"codes": {}}); codes = dict((idx.value or {}).get("codes") or {})
    if cr.id in codes: db.commit(); return {"code": codes[cr.id], "path": f"/q/{codes[cr.id]}", "target": _target(c, cr)}
    if len(codes) >= MAX_PER_CAMPAIGN: raise HTTPException(400, f"At most {MAX_PER_CAMPAIGN} QR codes per campaign")
    code = secrets.token_urlsafe(9)[:12]
    db.add(M.KV(ns=NS, key=code, value={"campaign": c.id, "creative": cr.id, "advertiser": a.id, "at": M.now_ms()}))
    idx.value = {"codes": {**codes, cr.id: code}}
    audit(db, u.handle, "business.qr", f"{c.id} {cr.id} {code}"); db.commit()
    return {"code": code, "path": f"/q/{code}", "target": _target(c, cr)}


@router.get("/business/campaigns/{cid}/qr-codes")
def mine(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db): raise HTTPException(404, "Not found")
    _, c = _mine(db, u, cid)
    r = db.get(M.KV, (NS, f"c:{c.id}")); codes = ((r.value or {}).get("codes") or {}) if r else {}
    return {"items": [{"creativeId": crid, "code": code, "path": f"/q/{code}", "scans": _scans(db, code)} for crid, code in codes.items()]}


@router.get("/q/{code}", dependencies=[Depends(ip_limit("promo_link"))])
def scan(code: str, db: Session = Depends(get_db)):
    if not _on(db): raise HTTPException(404, "Not found")
    r = db.get(M.KV, (NS, code[:12])); v = (r.value or {}) if r and not code.startswith("c:") else {}
    from .routes_advertisers import A
    from .routes_ad_creatives import AdCreative
    c = db.get(A.Campaign, v.get("campaign")) if v else None
    cr = db.get(AdCreative, v.get("creative")) if v else None
    if not c or c.status not in LIVE or not cr or cr.status != "approved" or cr.campaign_id != c.id or not _dest_ok(db, cr.url): raise HTTPException(404, "Not found")
    if not _serving(db, c): raise HTTPException(404, "Not found")
    day = str(M.now_ms() // 86_400_000)
    n = kv_lock(db, COUNT, f"{code[:12]}:{day}", {"n": 0}); n.value = {"n": int((n.value or {}).get("n") or 0) + 1}; db.commit()
    return RedirectResponse(cr.url, status_code=302, headers={"Cache-Control": "no-store", "Referrer-Policy": "strict-origin-when-cross-origin"})
