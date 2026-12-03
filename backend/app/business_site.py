"""The public page of a verified business, on the website without signing in: /_site/b/<id> (owner docs B 4; features["publicSite.business"], OFF: 404).
Only for a business that asked for one: PUT /org/public-page {on, about}. KV biz_page/<org> = {owner, on, about}. It shows the business, its state, its words and its
updates: never a person, an address, a phone number or an e-mail. Search engines may list it: the business is told so when it switches it on."""
from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import business_pages as B, models as M, models_ads as A, public_site as S
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .geo_india import STATES
from .kvutil import kv_ms, kv_put
from .routes_org import _need, my_org
from .routes_trust import assert_not_restricted
from .security import audit

BASE["features"].setdefault("publicSite.business", False); META["publicSite.business"] = ("business", "vibeloop2", "normal", ["businessPages"])
NS = "biz_page"; NAMES = {c: n for c, n, *_ in STATES}

def on(db: Session) -> bool: f = resolve(db, None)["features"]; return f.get("publicSite.business") is True and f.get("businessPages") is True

def mine(db: Session, oid: str) -> dict:
    r = db.get(M.KV, (NS, oid)); v = r.value if r else {}
    return {"on": bool(v.get("on")), "about": v.get("about", ""), "path": f"/b/{oid}"}

class PageIn(BaseModel): on: bool; about: str = Field(default="", max_length=600)

@B.router.get("/org/public-page")
def get_page(u: M.User = Depends(B.on), db: Session = Depends(get_db)):
    adv, _, role = my_org(db, u); _need(role); return mine(db, adv.id)

@B.router.put("/org/public-page")
def put_page(b: PageIn, u: M.User = Depends(B.on), db: Session = Depends(get_db)):
    assert_not_restricted(u); adv, _, role = my_org(db, u); _need(role)
    if b.on and not on(db): raise HTTPException(409, "Public business pages aren't open yet")
    if b.on: B.one(db, u, adv.id)      # verified
    if b.about.strip(): B._clean(b.about)
    kv_put(db, NS, adv.id, {"owner": adv.owner_id, "on": b.on, "about": b.about.strip()}); audit(db, u.handle, "org.public_page", f"{adv.id} {'on' if b.on else 'off'}"); db.commit(); return mine(db, adv.id)

@S.router.get("/b/{oid}", response_class=HTMLResponse)
def business(oid: str, req: Request, db: Session = Depends(get_db)):
    if not on(db) or not (p := mine(db, oid))["on"]: return S.not_found(req)
    r = db.execute(B.businesses("").where(A.Advertiser.id == oid)).first()      # "": nobody signed in
    if not r: return S.not_found(req)
    c = B.card(*r); E = S.E; where = NAMES.get(c["state"], "India")
    rows = db.scalars(select(M.KV).where(B.live(M.now_ms()), M.KV.key.startswith(oid + ":", autoescape=True)).order_by(kv_ms("at").desc()).limit(10)).all()
    news = "".join(f'<div class="card"><p>{E(x.value["text"])}</p></div>' for x in rows)
    body = f'<h1>{E(c["name"])}</h1><p class="muted">Verified business · {E(c["category"])} · {E(where)}</p><p>{E(p["about"])}</p>' + (f'<h2>Updates</h2><div class="grid">{news}</div>' if news else "")
    out = S.page(req, f'{c["name"]} · VibeLoop', (p["about"] or f'{c["name"]}, a verified business in {where}.')[:200], body, f"/b/{oid}")
    out.headers["Cache-Control"] = "public, max-age=60"; return out      # switched off, or an update removed: not on show for an hour
