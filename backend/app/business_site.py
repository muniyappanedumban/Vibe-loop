"""The public page of a verified business, on the website without signing in: /_site/b/<id> (owner docs B 4; features["publicSite.business"], OFF: 404).
Only for a business that asked for one: PUT /org/public-page {on, about}. KV biz_page/<org> = {owner, on, about}. It shows the business, its state, its words and its
updates: never a person, an address, a phone number or an e-mail. Search engines may list it: the business is told so when it switches it on."""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M, models_ads as A, public_site as S
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .geo_india import STATES
from .job_board import _clean
from .kvutil import kv_ms, kv_put
from .leaving import away_sql
from .routes_org import _need, my_org
from .routes_trust import assert_not_restricted
from .security import audit, current_user

BASE["features"].setdefault("publicSite.business", False); META["publicSite.business"] = ("business", "vibeloop2", "normal", [])
BASE["features"].setdefault("businessPages", True); META["businessPages"] = ("business", "vibeloop2", "normal", [])      # ON: the released app has it. Companies, their pages and enquiries
router = APIRouter(tags=["business"])
GST = {code: gst for code, _, _, gst in STATES}; STATE = {gst: code for code, gst in GST.items()}
UPD, ENQ, KEEP = "biz_update", "org_enquiry", 90 * 86_400_000      # routes_business_buzz, routes_company_enquiry
ORG = aliased(M.KV); AREA = func.substr(func.coalesce(ORG.value[("legal", "gstin")].as_string(), ORG.value[("legal", "area")].as_string()), 1, 2)      # no GSTIN is needed: the address names the state too
NS = "biz_page"; NAMES = {c: n for c, n, *_ in STATES}

def on(db: Session) -> bool: return resolve(db, None)["features"].get("publicSite.business") is True

def businesses(uid: str):
    """Verified, not stopped, the owner's account is there, and no block between us."""
    return (select(A.Advertiser, AREA).join(ORG, and_(ORG.ns == "org", ORG.key == A.Advertiser.id)).join(M.User, M.User.id == A.Advertiser.owner_id)
            .where(ORG.value[("verification", "status")].as_string() == "verified", A.Advertiser.status.not_in(("suspended", "rejected")), M.User.suspended == False, away_sql(A.Advertiser.owner_id, uid)))  # noqa: E712

def need_pages(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "businessPages"): raise HTTPException(404, "Not available")

def one(db: Session, u: M.User, oid: str) -> A.Advertiser:
    """This business, if this person may see it: 404 otherwise, also across a block and while its owner is leaving."""
    need_pages(db, u); r = db.execute(businesses(u.id).where(A.Advertiser.id == oid)).first()
    if not r: raise HTTPException(404, "Company not found")
    return r[0]

def kind(c: dict) -> str:
    from html import escape as E
    return "" if (c.get("category") or "other") == "other" else f" · {E(c['category'])}"

def card(a: A.Advertiser, area: str | None) -> dict: return {"id": a.id, "name": a.business_name, "category": a.category, "state": STATE.get(area or "")}

def live(now: int): return and_(M.KV.ns == UPD, kv_ms("at") > now - KEEP, or_(M.KV.value["validUntil"].as_string().is_(None), kv_ms("validUntil") > now))

def sweep(db: Session) -> int:
    """Hourly (routes_org.expiry_loop): after 90 days both are gone, whether anybody looks or not."""
    n = db.execute(delete(M.KV).where(M.KV.ns.in_((UPD, ENQ)), kv_ms("at") < M.now_ms() - KEEP).execution_options(synchronize_session=False)).rowcount; db.commit(); return n

def mine(db: Session, oid: str) -> dict:
    r = db.get(M.KV, (NS, oid)); v = r.value if r else {}
    return {"on": bool(v.get("on")), "about": v.get("about", ""), "path": f"/b/{oid}"}

class PageIn(BaseModel): on: bool; about: str = Field(default="", max_length=600)

@router.get("/org/public-page")
def get_page(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv, _, role = my_org(db, u); _need(role); return {**mine(db, adv.id), "open": on(db)}

@router.put("/org/public-page")
def put_page(b: PageIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    assert_not_restricted(u); adv, _, role = my_org(db, u); _need(role)
    if b.on and not on(db): raise HTTPException(409, "Public business pages aren't open yet")
    if b.on and not db.execute(businesses(u.id).where(A.Advertiser.id == adv.id)).first(): raise HTTPException(409, "Only a verified business can show a public page. Get verified first, under Trustcheck.")
    if b.about.strip(): _clean(b.about)
    from . import biz_webpage as W
    if W.on(db) and b.about.strip() != mine(db, adv.id)["about"]: raise HTTPException(409, "Words are checked before they are public now. Change them on your website page")
    kv_put(db, NS, adv.id, {"owner": adv.owner_id, "on": b.on, "about": b.about.strip()}); audit(db, u.handle, "org.public_page", f"{adv.id} {'on' if b.on else 'off'}"); db.commit(); return {**mine(db, adv.id), "open": on(db)}

@S.router.get("/b/{oid}", response_class=HTMLResponse)
def business(oid: str, req: Request, db: Session = Depends(get_db)):
    from . import biz_webpage as W
    if not on(db): return S.not_found(req)
    web = W.on(db); w = None
    if web: oid, w = W.public(db, oid)
    if not (p := mine(db, oid))["on"]: return S.not_found(req)
    r = db.execute(businesses("").where(A.Advertiser.id == oid)).first()      # "": nobody signed in
    if not r: return S.not_found(req)
    c = card(*r); E = S.E; where = NAMES.get(c["state"], "India")
    rows = db.scalars(select(M.KV).where(live(M.now_ms()), M.KV.key.startswith(oid + ":", autoescape=True)).order_by(kv_ms("at").desc()).limit(10)).all() if resolve(db, None)["features"].get("businessBuzz") is True else []
    when = lambda v: f'<p class="muted">{E(_day(v["startAt"]))}{" · " + E(v["place"]) if v.get("place") else ""}</p>' if v.get("startAt") else ""      # noqa: E731
    news = "".join(f'<div class="card"><p>{E(x.value["text"])}</p>{when(x.value)}</div>' for x in rows)
    if w: W.seen(db, oid, req); return _own_page(req, r[0].id, c, where, w, news)
    body = f'<h1>{E(c["name"])}</h1><p class="muted">Verified business{kind(c)} · {E(where)}</p><p>{E(p["about"])}</p>' + (f'<h2>Updates</h2><div class="grid">{news}</div>' if news else "")
    out = S.page(req, f'{c["name"]} · LoopVib', (p["about"] or f'{c["name"]}, a verified business in {where}.')[:200], body, f"/b/{oid}")
    out.headers["Cache-Control"] = "public, max-age=60"; return out      # switched off, or an update removed: not on show for an hour

def ad_pages(db: Session, oid: str, now: int) -> list[A.Campaign]:
    """Campaigns that may have a page of their own: staff said yes, they run now, and they aren't for adults only (nobody's age is known on the website)."""
    if resolve(db, None)["features"].get("adsManager") is not True: return []
    xs = db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == oid, A.Campaign.status.in_(("approved", "active")), A.Campaign.start_at <= now, A.Campaign.end_at > now).order_by(A.Campaign.start_at.desc()).limit(50))
    return [c for c in xs if not (c.targeting or {}).get("adultsOnly") and ((c.creative or {}).get("title") or (c.creative or {}).get("body"))]

@S.router.get("/b/{oid}/ad/{cid}", response_class=HTMLResponse)
def ad_page(oid: str, cid: str, req: Request, db: Session = Depends(get_db)):
    """The website page of one campaign (module 58): the words and picture staff have seen, marked as an ad, with the business behind it. Gone when the campaign stops. Not for search engines."""
    from . import biz_webpage as W
    if not on(db) or not W.on(db): return S.not_found(req)
    oid, w = W.public(db, oid)
    r = db.execute(businesses("").where(A.Advertiser.id == oid)).first() if w and mine(db, oid)["on"] else None
    c = next((x for x in ad_pages(db, oid, M.now_ms()) if x.id == cid), None) if r else None
    if not c: return S.not_found(req)
    E = S.E; v = c.creative or {}; name = r[0].business_name; title = v.get("title") or name; back = f"/b/{w.get('word') or oid}"; base = S.cfg(req)["base"]; img = v.get("mediaUrl") or ""; img = img if img.startswith("/media/") else ""; url = v.get("url") or ""
    body = f'<p class="muted">Ad · {E(name)} · Verified business</p><h1>{E(title)}</h1>' + (f'<img src="{E(img)}" alt="{E(title)}" style="width:100%;max-height:420px;object-fit:cover;border-radius:20px">' if img else "") \
        + "".join(f"<p>{E(x.strip())}</p>" for x in (v.get("body") or "").split("\n") if x.strip()) + (f'<p><a rel="sponsored nofollow noopener" href="{E(url)}">{E(v.get("cta") or "Open the website")}</a></p>' if url.startswith("https://") else "") \
        + f'<p><a href="{E(base + back)}">More about {E(name)}</a></p>'
    out = S.page(req, f"{title} · {name}", (v.get("body") or title)[:200], body, f"{back}/ad/{c.id}", index=False, og_image=base + img if img else None); out.headers["Cache-Control"] = "public, max-age=60"; return out

def _day(ms: int) -> str:
    from datetime import datetime, timedelta, timezone
    d = datetime.fromtimestamp(ms / 1000, timezone(timedelta(hours=5, minutes=30))); return f"{d.day} {d:%b %Y}, {d:%H:%M}"

def _own_page(req: Request, oid: str, c: dict, where: str, w: dict, news: str) -> HTMLResponse:
    """The version staff said yes to (biz_webpage.py): its words, parts, picture and the contact line the business chose to show."""
    E = S.E; base = S.cfg(req)["base"]; title = w.get("title") or c["name"]; path = f"/b/{w.get('word') or oid}"; img = w.get("image"); t = w.get("contact") or ""
    mail = "@" in t; phone = "".join(x for x in t if x.isdigit() or x == "+") if t and not mail else ""
    line = f'<p>Contact: <a href="{"mailto:" + E(t) if mail else "tel:" + E(phone)}">{E(t)}</a></p>' if t else ""
    text = lambda s: "".join(f"<p>{E(x.strip())}</p>" for x in s.split("\n") if x.strip())      # noqa: E731
    parts = "".join(f'<section class="card"><h2>{E(x["title"])}</h2>{text(x["text"])}</section>' for x in w.get("parts") or [])
    body = f'<h1>{E(title)}</h1><p class="muted">{E(c["name"])} · Verified business{kind(c)} · {E(where)}</p>' + (f'<img src="{E(img)}" alt="{E(w.get("imageText") or title)}" style="width:100%;max-height:420px;object-fit:cover;border-radius:20px">' if img else "") \
        + text(w.get("about") or "") + line + (f'<div class="grid">{parts}</div>' if parts else "") + (f'<h2>Updates</h2><div class="grid">{news}</div>' if news else "")
    desc = w.get("desc") or (w.get("about") or f'{c["name"]}, a verified business in {where}.')[:200]
    ld = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": c["name"], "description": desc, "url": base + path, "address": {"@type": "PostalAddress", "addressRegion": where, "addressCountry": "IN"},
          **({"image": base + img} if img else {}), **({"email": t} if mail else {"telephone": phone} if phone else {})}
    out = S.page(req, f"{title} · LoopVib", desc, body, path, index=bool(w.get("search")), ld=[ld], og_image=base + img if img else None)
    out.headers["Cache-Control"] = "public, max-age=60"; return out
