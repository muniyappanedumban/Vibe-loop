"""Tracking links (owner 19 Dec, gap part 1, vibeloop10). features.trackLinks OFF (needs shop, shopDrivers); OFF = 404 everywhere.
The buyer of an order makes a link that someone else can open without signing in: it ends by itself (1-72 hours), the buyer can take it back,
it may ask a password, and the buyer sees how often it was opened. The page shows the store's name, the steps and the driver's first name only:
never a phone number, an address, the door code or a place on the map.
  POST   /shop-jobs/of/{ref}/links            {hours, password?} -> {token, url, until}
  GET    /shop-jobs/of/{ref}/links            -> {links, help}
  DELETE /shop-jobs/of/{ref}/links/{token}
  GET    /t/{token}                           the public page (asks the password in the page itself)
  POST/GET/DELETE /lift/rides/{rid}/links[/{token}]   the same for a Lift ride ("My ride home"): lift_more.share_view, rider only, the driver's place only while riding and fresh
  POST   /t/{token}                           {password?} -> the steps; 404 for every failure (unknown, ended, taken back, wrong password, switch off)
"""
import hashlib, hmac, secrets
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, shop_drivers as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import ip_limit, write_limit
from .security import current_user

BASE["features"].setdefault("trackLinks", False); META["trackLinks"] = ("shop", "vibeloop10", "medium", ["shop", "shopDrivers"])
router = APIRouter(tags=["shop-drivers"])
NS, MOST = "tracklink", 5      # links one order may have at once
HELP = "A tracking link lets someone follow this order without signing in. It ends by itself, you can take it back at any time, and it never shows a phone number or an address."
RIDE = {"asking": "Looking for a driver", "booked": "A driver is coming", "here": "The driver is here", "riding": "On the way", "done": "Arrived", "cancelled": "Cancelled", "ended": "Ended", "not_there": "Ended"}
SHOWN = {"open": "Waiting for a driver", "taken": "A driver is on the way to the store", "picked": "On the way", "at_door": "At the door", "delivered": "Delivered", "cancelled": "Cancelled", "going_back": "Going back to the store", "came_back": "Back at the store"}

def _on(db: Session, u: M.User | None, kind: str = "shop") -> bool:
    from .realtime import feature
    if feature(db, u, "trackLinks") is not True: return False
    if kind == "lift":
        from . import lift as LF
        return u is not None and LF.on(db, u)
    return S.on(db, u)

def _gate(db: Session, u: M.User, kind: str = "shop"):
    if not _on(db, u, kind): raise HTTPException(404, "Not available")
    from .feature_center import need
    need(db, u, "trackLinks")

def _help(db: Session, u: M.User) -> str | None:
    from .realtime import feature
    return HELP if feature(db, u, "rji") is True else None      # RAJI 1.0 explains it only where RAJI is on

def _hash(pw: str, salt: str) -> str: return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()

def _rows(db: Session, ref: str) -> list[M.KV]: return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{ref}:%"))))
def _view(k: M.KV) -> dict:
    v = k.value; return {"token": k.key.split(":", 1)[1], "url": "/t/" + k.key.split(":", 1)[1], "until": v["until"], "opens": v.get("opens", 0), "password": bool(v.get("pw")), "live": not v.get("off") and v["until"] > M.now_ms()}

class LinkIn(BaseModel): hours: int = Field(24, ge=1, le=72); password: str = Field("", max_length=32)

def _ride(db: Session, rid: str, u: M.User) -> dict:
    from .lift_more import share_view
    v = share_view(db, rid, u.id)
    if not v: raise HTTPException(404, "Not found")
    return v

def _make(db: Session, u: M.User, ref: str, b: "LinkIn", kind: str) -> dict:
    if b.password and len(b.password) < 4: raise HTTPException(422, "Use 4 or more characters for the password")
    if sum(_view(k)["live"] for k in _rows(db, ref)) >= MOST: raise HTTPException(409, f"An order can have {MOST} links at once. Take one back first.")
    tok = secrets.token_urlsafe(18); salt = secrets.token_hex(8); now = M.now_ms()
    db.add(M.KV(ns=NS, key=f"{ref}:{tok}", value={"by": u.id, "ref": ref, "kind": kind, "at": now, "until": now + b.hours * 3_600_000, "opens": 0, **({"pw": _hash(b.password, salt), "salt": salt} if b.password else {})})); db.commit()
    return {"token": tok, "url": "/t/" + tok, "until": now + b.hours * 3_600_000, "password": bool(b.password)}

@router.post("/shop-jobs/of/{ref}/links")
def make(ref: str, b: LinkIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    _gate(db, u); j = S._of(db, ref, u)
    if j.state in S.OVER: raise HTTPException(409, "This order is over")
    return _make(db, u, ref, b, "shop")

@router.post("/lift/rides/{rid}/links")
def make_ride(rid: str, b: LinkIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    _gate(db, u, "lift")
    from .models_lift import OVER
    if _ride(db, rid, u)["state"] in OVER: raise HTTPException(409, "This ride is over")
    return _make(db, u, "lift." + rid, b, "lift")

@router.get("/lift/rides/{rid}/links")
def mine_ride(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u, "lift"); _ride(db, rid, u); return {"links": sorted((_view(k) for k in _rows(db, "lift." + rid)), key=lambda x: -x["until"]), "help": _help(db, u)}

@router.delete("/lift/rides/{rid}/links/{token}")
def take_back_ride(rid: str, token: str, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    _gate(db, u, "lift"); _ride(db, rid, u); return _off(db, "lift." + rid, token)

@router.get("/shop-jobs/of/{ref}/links")
def mine(ref: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); S._of(db, ref, u); return {"links": sorted((_view(k) for k in _rows(db, ref)), key=lambda x: -x["until"]), "help": _help(db, u)}

@router.delete("/shop-jobs/of/{ref}/links/{token}")
def take_back(ref: str, token: str, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    _gate(db, u); S._of(db, ref, u); return _off(db, ref, token)

def _off(db: Session, ref: str, token: str) -> dict:
    k = db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.key == f"{ref}:{token}").with_for_update())
    if not k: raise HTTPException(404, "Not found")
    k.value = {**k.value, "off": True}; db.commit(); return {"ok": True}

def _find(db: Session, token: str, lock: bool = False) -> M.KV:
    q = select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"%:{token}"))
    k = db.scalar(q.with_for_update() if lock else q) if len(token) <= 40 and token.replace("-", "").replace("_", "").isalnum() else None
    owner = db.get(M.User, k.value["by"]) if k else None
    if not k or k.key.split(":", 1)[1] != token or k.value.get("off") or k.value["until"] <= M.now_ms() or not owner or owner.suspended or not _on(db, owner, k.value.get("kind", "shop")): raise HTTPException(404, "This link has ended")
    return k

class OpenIn(BaseModel): password: str = Field("", max_length=32)

@router.post("/t/{token}", dependencies=[Depends(ip_limit("track_link"))])
def open_link(token: str, b: OpenIn, db: Session = Depends(get_db)):
    k = _find(db, token, True); v = k.value
    if v.get("pw") and not hmac.compare_digest(v["pw"], _hash(b.password, v["salt"])): raise HTTPException(404, "This link has ended")      # the same answer as an ended link
    if v.get("kind") == "lift":
        from .lift_more import share_view
        x = share_view(db, v["ref"][5:], v["by"])
        if not x: raise HTTPException(404, "This link has ended")
        k.value = {**v, "opens": v.get("opens", 0) + 1}; db.commit(); car = x.get("vehicle") or {}
        return {"store": None, "ride": True, "state": x["state"], "shown": RIDE.get(x["state"], x["state"]), "steps": [{"to": s["to"], "shown": RIDE.get(s["to"], s["to"]), "at": s["at"]} for s in x["steps"]],
                "driver": x.get("driverFirstName"), "car": " ".join(filter(None, (car.get("colour"), car.get("name")))) or None, "place": x.get("place"), "dueAt": None, "until": v["until"]}
    j = db.scalar(select(S.ShopJob).where(S.ShopJob.order_ref == v["ref"]))
    if not j: raise HTTPException(404, "This link has ended")
    k.value = {**v, "opens": v.get("opens", 0) + 1}; w = db.get(M.User, j.driver_id) if j.driver_id and j.state in ("taken", "picked", "at_door") else None; db.commit()
    return {"store": j.from_name, "state": j.state, "shown": SHOWN.get(j.state, j.state), "steps": [{"to": s.get("to"), "shown": SHOWN.get(s.get("to"), s.get("to")), "at": s.get("at")} for s in j.steps or []],
            "driver": w.name.split(" ")[0] if w else None, "dueAt": j.due_at, "until": v["until"]}

PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Order tracking · LoopVib</title><style>
:root{--bg:#F6F8FF;--card:rgba(255,255,255,.78);--ink:#0E1430;--soft:#5A6385;--blue:#2F6BFF}
@media(prefers-color-scheme:dark){:root{--bg:#070B1A;--card:rgba(22,28,56,.72);--ink:#EEF1FF;--soft:#A4ACCB}}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif;display:flex;justify-content:center;padding:24px}
main{max-width:440px;width:100%;background:var(--card);backdrop-filter:blur(18px);border-radius:20px;padding:24px;box-shadow:0 8px 30px rgba(47,107,255,.15)}
h1{font-size:20px;margin:0 0 4px}p{color:var(--soft);margin:4px 0}ol{padding-left:20px}li{margin:6px 0}
input,button{font:inherit;padding:10px 14px;border-radius:12px;border:1px solid var(--soft);width:100%;box-sizing:border-box;margin-top:8px}
button{background:var(--blue);color:#fff;border:0}</style></head><body><main id="m"><h1>Order tracking</h1><p>Loading…</p></main>
<script>const T=encodeURIComponent(decodeURIComponent(location.pathname.split('/').pop()||''));const m=document.getElementById('m');const e=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const mapAt=p=>{const a=Number(p.lat),b=Number(p.lng),u=navigator.userAgent;return /Android/.test(u)?'geo:'+a+','+b+'?q='+a+','+b:/iPhone|iPad|Mac/.test(u)?'maps:?q='+a+','+b:'https://www.openstreetmap.org/?mlat='+a+'&mlon='+b+'#map=16/'+a+'/'+b};
async function go(pw){const r=await fetch('/t/'+T,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({password:pw||''})});
if(!r.ok){m.innerHTML='<h1>Order tracking</h1><p>This link has ended, or the password is not right.</p><input id=p type=password placeholder="Password, if you were given one"><button id=b>Open</button>';document.getElementById('b').onclick=()=>go(document.getElementById('p').value);return}
const d=await r.json();m.innerHTML='<h1>'+e(d.shown)+'</h1><p>'+(d.ride?'Ride'+(d.driver?' with '+e(d.driver):'')+(d.car?' · '+e(d.car):''):'From '+e(d.store)+(d.driver?' · brought by '+e(d.driver):''))+'</p>'+(d.place?'<p><a href="'+mapAt(d.place)+'" rel="noopener">Where the ride is now</a> · '+new Date(d.place.at).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata'})+'</p>':'')+'<ol>'+d.steps.map(s=>'<li>'+e(s.shown)+' · '+new Date(s.at).toLocaleTimeString()+'</li>').join('')+'</ol>'}
go('')</script></body></html>"""

@router.get("/t/{token}", response_class=HTMLResponse, dependencies=[Depends(ip_limit("track_link"))])
def page(token: str, db: Session = Depends(get_db)):
    _find(db, token)      # no count here: the page asks POST, which counts once
    return HTMLResponse(PAGE, headers={"X-Robots-Tag": "noindex", "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
