"""The owner's own apps inside LoopVib (16 Dec): each one that is a row of App Family; the first ones stand in app/data/own_apps.json. The contract for both sides: .coord/OWN_APPS_API.md.
features.ownApps, OFF, doesn't need the shop. Each app's own switch, place and links are its App Family row; what may be done inside, per place, is shop_own_apps.may (the desk "Our own apps").

  GET    /own-apps?platform=        the apps for this person; PUT /own-apps/{id} {on?, tell?}
  POST   /own-apps/{id}/join        -> {url}: the OTHER app's own sign-in page. No password ever passes through LoopVib
  POST   /own-apps/{id}/joined      {state, code}: the short code that page gave back becomes a limited token
  DELETE /own-apps/{id}/join        taken apart, always allowed
  GET    /own-jobs?side=store|driver   orders, rides and parcels those apps hold for this store or driver
  POST   /own-jobs/{id}/{step}      accept, refuse, ready, picked_up, done
  POST   /own-apps/events/{id}      signed messages of the other app's server
ONE PLACE DECIDES: the app that holds the order. We mark "asking", save, ask without a lock, and believe only its answer; "taken" means somebody accepted it there. No answer: it stays "asking" and the same tap asks again with the same key.
Nothing here calls a server until staff fill in its address, key and signing secret and switch it on (Admin, Plugs)."""
import base64, hashlib, hmac, json, logging, re, secrets, time
from typing import Literal
from urllib.parse import quote, urlsplit
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, onetap_connect as K, routes_app_family as F
from .config_resolver import BASE
from .crypto_store import decrypt, encrypt
from .db import get_db
from .feature_registry import META
from .models_onetap import OneTapEvent, OneTapOrder
from .ratelimit import ip_limit, write_limit
from .security import audit, current_user

log = logging.getLogger("vibeloop.ownapps"); router = APIRouter(tags=["own apps"]); SWITCH = "ownApps"
BASE["features"].setdefault(SWITCH, False); META.setdefault(SWITCH, ("core", "vibeloop4", "normal", []))
WRITE = write_limit("shop"); L, J = S.ShopOwnLink, S.ShopOwnJob; MIN = 60_000
from .shop_own_apps import ROWS  # noqa: E402
CODE = {r["app"]: r["plug"] for r in ROWS if r.get("plug")}      # App Family id -> its connection in Admin, Plugs (onetap_connect.PLUG). An app without one can be opened and installed, not joined
PARTS = {"store": "stores", "driver": "drivers"}; STEPS = {"accept": ("new",), "refuse": ("new",), "ready": ("accepted",), "picked_up": ("accepted", "ready"), "done": ("accepted", "ready", "picked_up")}
STATES = ("new", "accepted", "ready", "picked_up", "done", "cancelled", "refused", "elsewhere"); OVER = ("done", "cancelled", "refused", "elsewhere")
ON_JOB: list = []      # f(db, job): a new one came or one changed (the ringing part, the driver's list)

def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, SWITCH) is True
def need(db: Session, u: M.User) -> None:
    if not on(db, u): raise HTTPException(404, "Not available")

def may(db: Session, app: str, part: str, u: M.User, store: S.ShopStore | None = None) -> bool:
    """The admin's lines per app and place. Without that desk nothing is open."""
    try: from .shop_own_apps import may_for
    except ModuleNotFoundError: return part in ("shown", "opens")      # the App Family row alone decides then
    return may_for(db, app, part, u, store)

def row_of(db: Session, aid: str) -> dict:
    a = F.live(db)["apps"].get(aid)
    if not a or a.get("selfApp") or not a.get("enabled"): raise HTTPException(404, "Not found")
    return a
def server(db: Session, aid: str): return K.connector(CODE[aid], db) if aid in CODE else K.NotConnected("food")
def link_of(db: Session, uid: str, aid: str, lock: bool = False) -> S.ShopOwnLink | None:
    q = select(L).where(L.user_id == uid, L.app == aid); return db.scalar(q.with_for_update().execution_options(populate_existing=True) if lock else q)
def _link(db: Session, uid: str, aid: str) -> S.ShopOwnLink:
    db.execute(insert(L).values(id=M.nid("sow"), user_id=uid, app=aid, wanted=True, tell=False, state="no", roles=[], at=M.now_ms()).on_conflict_do_nothing(constraint="uq_shop_own_link_once")); return link_of(db, uid, aid, True)
def hidden(db: Session, uid: str) -> set[str]: return set(db.scalars(select(L.app).where(L.user_id == uid, L.wanted.is_(False))))


# ---------------------------------------------------------------- the person
def listed(db: Session, u: M.User, platform: str) -> dict:
    have = {x.app: x for x in db.scalars(select(L).where(L.user_id == u.id))}; out = []
    for aid, a in sorted(F.live(db)["apps"].items(), key=lambda kv: kv[1].get("order", 99)):
        if a.get("selfApp") or not a.get("enabled"): continue
        if not may(db, aid, "shown", u) or not F._for(db, a, u): continue      # partner apps: stores or drivers only
        x = have.get(aid); here = F._shown_here(a, u); url = lambda p: (a.get(p) or {}).get("url") if (a.get(p) or {}).get("enabled", True) else None  # noqa: E731, B023
        out.append({"id": aid, "name": a["name"], "line": a.get("tagline", ""), "iconUrl": a.get("iconUrl") or None, "here": here, "link": F._link(a, platform) if here and may(db, aid, "opens", u) else None, "stores": {"android": url("android") or None, "ios": url("ios") or None},
                    "on": x.wanted if x else True, "tell": bool(x and x.tell), "canJoin": here and may(db, aid, "inside", u) and server(db, aid).connected, "joined": {"asked": "waiting", "yes": "yes"}.get(x.state, "no") if x else "no"})
    return {"items": out}

@router.get("/own-apps")
def apps(platform: Literal["android", "ios", "web"] = "android", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); return listed(db, u, platform)

class ChoiceIn(BaseModel): on: bool | None = None; tell: bool | None = None
@router.put("/own-apps/{aid}")
def choose(aid: str, b: ChoiceIn, platform: Literal["android", "ios", "web"] = "android", u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    need(db, u); row_of(db, aid); x = _link(db, u.id, aid)
    if b.on is not None: x.wanted = b.on
    if b.tell is not None: x.tell = b.tell
    db.commit(); return listed(db, u, platform)

def _back(aid: str) -> str:
    import os
    return (os.environ.get("SITE_URL", "").rstrip("/") or "https://vibeloop.app") + f"/own-apps/back/{aid}"      # the other app knows this address already; it sends people nowhere else

class JoinIn(BaseModel): as_: Literal["buyer", "store", "driver"] = Field("buyer", alias="as"); storeId: str | None = Field(None, max_length=40)
@router.post("/own-apps/{aid}/join")
def join(aid: str, b: JoinIn | None = None, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The other app makes the sign-in page; we only open it. What comes back is useless without the secret we keep (PKCE)."""
    from .adult import is_known_adult
    need(db, u); a = row_of(db, aid); b = b or JoinIn(); s = None
    if not is_known_adult(u): raise HTTPException(403, "Only for adults")
    if b.as_ == "store":
        from .shop_base import store_of
        if not b.storeId: raise HTTPException(422, "Choose your store")
        s = store_of(db, u, b.storeId, "owner")
    c = server(db, aid)
    if not F._shown_here(a, u) or not may(db, aid, PARTS.get(b.as_, "inside"), u, s): raise HTTPException(404, "Not available here")
    if not c.connected: raise HTTPException(503, f"{a['name']} can't be joined yet")
    x = _link(db, u.id, aid)
    if x.state == "yes" and b.as_ in (x.roles or []) and (b.as_ != "store" or x.store_id == s.id): raise HTTPException(409, "It is joined already")
    state, secret = secrets.token_urlsafe(24), secrets.token_urlsafe(48); x.ask_enc = encrypt(json.dumps({"state": state, "secret": secret, "as": b.as_, "store": s.id if s else None})); x.ask_until = M.now_ms() + 10 * MIN
    if x.state != "yes": x.state = "asked"
    db.commit()
    try: r = c._call("POST", "/v1/join", {"state": state, "challenge": base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()).rstrip(b"=").decode(), "back": _back(aid), "as": b.as_}); r.raise_for_status(); url = str(r.json().get("url") or "")
    except Exception as e: log.error("own app %s: join failed (%s)", CODE[aid], type(e).__name__); raise HTTPException(502, f"{a['name']} didn't answer. Please try again") from None      # noqa: BLE001
    if not ours(a, url, c): raise HTTPException(502, f"{a['name']} gave an address that isn't its own. Nothing was opened")
    return {"url": url}

def ours(a: dict, url: str, c=None) -> bool:
    """https on an address staff wrote down for this app (App Family: hosts), or its server's own."""
    try: p = urlsplit(url); h = (p.hostname or "").lower(); ok = p.scheme == "https" and not p.username and not p.password and p.port in (None, 443)
    except ValueError: return False
    return bool(ok and h and (h in (a.get("hosts") or []) or (c is not None and c.connected and h == urlsplit(c.base).hostname)))

class JoinedIn(BaseModel): state: str = Field(min_length=20, max_length=60); code: str = Field(min_length=8, max_length=400)
@router.post("/own-apps/{aid}/joined")
def joined(aid: str, b: JoinedIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    need(db, u); a = row_of(db, aid); x = link_of(db, u.id, aid, True); ask = json.loads(decrypt(x.ask_enc)) if x and x.ask_enc else None
    if not ask or (x.ask_until or 0) < M.now_ms() or not hmac.compare_digest(ask["state"], b.state): raise HTTPException(409, "This took too long. Please join again")
    x.ask_enc = None; db.commit(); c = server(db, aid)      # one code, one try
    if not c.connected: raise HTTPException(503, f"{a['name']} can't be joined now")
    try: r = c._call("POST", "/v1/join/token", {"code": b.code, "secret": ask["secret"]}); r.raise_for_status(); j = r.json(); token, person = str(j["token"]), str(j["person"])
    except Exception as e: _not_joined(db, u.id, aid); log.error("own app %s: joining didn't work (%s)", CODE[aid], type(e).__name__); raise HTTPException(502, f"{a['name']} didn't say yes. Please try again") from None      # noqa: BLE001
    if not 16 <= len(token) <= 2000 or not 1 <= len(person) <= 200: _not_joined(db, u.id, aid); raise HTTPException(502, "The answer couldn't be read")
    h = person_hash(aid, person)
    if db.scalar(select(L.id).where(L.app == aid, L.person_hash == h, L.user_id != u.id)): _not_joined(db, u.id, aid); raise HTTPException(409, "That account is joined to another LoopVib account. Take it apart there first")
    x = link_of(db, u.id, aid, True); same = x.person_hash == h
    if not same: db.execute(delete(J).where(J.link_id == x.id))
    x.token_enc, x.person_hash, x.state, x.joined_at = encrypt(token), h, "yes", M.now_ms(); x.roles = sorted({*((x.roles or []) if same else []), ask["as"]}); x.store_id = ask["store"] or (x.store_id if same else None)
    try: db.flush()
    except IntegrityError: db.rollback(); _not_joined(db, u.id, aid); raise HTTPException(409, "That account is joined to another LoopVib account. Take it apart there first") from None      # two people at the same moment: the first one has it
    audit(db, u.handle, "ownapp.join", f"{aid} {ask['as']}"); db.commit(); return {"joined": "yes"}

def person_hash(aid: str, person: str) -> str:
    from .hmac_keys import mac
    return mac(f"ownapp.{aid}", person.encode(), 64)
def _not_joined(db: Session, uid: str, aid: str) -> None:
    x = link_of(db, uid, aid, True)
    if x and x.state == "asked": x.state = "no"
    db.commit()

@router.delete("/own-apps/{aid}/join")
def apart(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Works after a switch-off too. Here it ends at once; the other app is told, and its token ends there by itself when it isn't used."""
    x = link_of(db, u.id, aid, True)
    if not x or x.state == "no": return {"joined": "no"}
    token = x.token_enc; _cut(db, x); audit(db, u.handle, "ownapp.apart", aid); db.commit()
    if token and (c := server(db, aid)).connected:
        try: c._call("DELETE", "/v1/join", None, {"X-Person": decrypt(token)})
        except Exception as e: log.warning("own app %s: not told (%s)", CODE.get(aid, "?"), type(e).__name__)      # noqa: BLE001
    return {"joined": "no"}

def _cut(db: Session, x: S.ShopOwnLink) -> None:
    db.execute(delete(J).where(J.link_id == x.id)); db.execute(delete(OneTapOrder).where(OneTapOrder.user_id == x.user_id, OneTapOrder.app == CODE.get(x.app, ""), OneTapOrder.client_key.like("in-%")))
    x.state, x.token_enc, x.ask_enc, x.person_hash, x.roles, x.store_id, x.joined_at = "no", None, None, None, [], None, None


# ---------------------------------------------------------------- orders, rides and parcels for a store or a driver
def job_json(j: S.ShopOwnJob, name: str) -> dict:
    b = json.loads(decrypt(j.body)) if j.body else {}
    return {"id": j.id, "source": j.app, "sourceName": name, "side": j.side, "kind": j.kind, "number": j.ref, "state": "asking" if j.asking else j.state, "storeId": j.store_id, "total": j.total, "answerBy": j.answer_by, "at": j.at,
            "title": b.get("title", ""), "from": b.get("from"), "to": b.get("to"), "lines": b.get("lines", []), "minutes": b.get("minutes"), "url": b.get("url"), "next": [k for k, f in STEPS.items() if j.state in f and not (j.asking and j.asking != k)]}

def _job_ok(db: Session, u: M.User, app: str, kind: str, side: str, s: S.ShopStore | None) -> bool:
    """A driver who switched the app off gets no new jobs of it; a running one stays. A store's orders don't depend on what its owner hides for themselves."""
    if side == "driver" and db.scalar(select(L.wanted).where(L.user_id == u.id, L.app == app)) is False: return False
    return may(db, app, PARTS[side], u, s) and (kind != "parcel" or may(db, app, "parcels", u, s))
def jobs_of(db: Session, u: M.User, side: str, store: S.ShopStore | None = None, over: bool = False) -> list[dict]:
    """For the one list of a store (vibeloop10) and of a driver (vibeloop6): newest first. An app the admin closed here shows only what is running."""
    w = [J.store_id == store.id] if store else [J.user_id == u.id]; names = {k: v["name"] for k, v in F.live(db)["apps"].items()}; ok: dict = {}
    rows = db.scalars(select(J).where(*w, J.side == side, J.state.in_(OVER) if over else J.state.not_in(OVER)).order_by(J.at.desc(), J.id).limit(100))
    return [job_json(j, names.get(j.app, j.app)) for j in rows if j.state != "new" or ok.setdefault((j.app, j.kind), on(db, u) and _job_ok(db, u, j.app, j.kind, side, store))]

@router.get("/own-jobs")
def jobs(side: Literal["store", "driver"], storeId: str | None = None, over: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .shop_base import store_of
    if side == "store" and not storeId: raise HTTPException(422, "Choose your store")
    return {"items": jobs_of(db, u, side, store_of(db, u, storeId, "orders") if side == "store" else None, over)}

class StepIn(BaseModel): why: str = Field("", max_length=300)
@router.post("/own-jobs/{jid}/{step}")
def step(jid: str, step: Literal["accept", "refuse", "ready", "picked_up", "done"], b: StepIn | None = None, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .shop_base import store_of
    j = db.get(J, jid); s = None
    if not j: raise HTTPException(404, "Not found")
    if j.side == "store": s = store_of(db, u, j.store_id or "", "orders")
    elif j.user_id != u.id: raise HTTPException(404, "Not found")
    j = db.get(J, jid, with_for_update=True, populate_existing=True); names = F.live(db)["apps"].get(j.app, {}).get("name", j.app); to = {"accept": "accepted", "refuse": "refused"}.get(step, step)
    if j.state == to: return job_json(j, names)      # the same tap again
    if j.state not in STEPS[step] or (j.asking and j.asking != step): raise HTTPException(409, "This can't be done now. Open it again to see what can")
    if step == "accept" and not (on(db, u) and _job_ok(db, u, j.app, j.kind, j.side, s)): raise HTTPException(404, "Not available here")      # what is running can always be finished
    x = db.get(L, j.link_id); c = server(db, j.app)
    if not c.connected or not x.token_enc: raise HTTPException(503, f"{names} can't be reached now. Please use its own app")
    j.asking = step; ref, token = j.ref, decrypt(x.token_enc); db.commit()
    try:
        r = c._call("POST", f"/v1/jobs/{quote(ref, safe='')}/{step}", {"why": (b.why if b else "")}, {"X-Person": token, "Idempotency-Key": f"{jid}-{step}"}); v = r.json() if r.status_code in (200, 409) else None
        if v is None: raise ValueError(r.status_code)
    except Exception as e: log.error("own app job: no answer (%s)", type(e).__name__); raise HTTPException(502, f"{names} didn't answer yet. Tap again: it is never done twice") from None      # noqa: BLE001
    j = db.get(J, jid, with_for_update=True, populate_existing=True)
    if not j: raise HTTPException(404, "Not found")
    j.asking = ""
    if r.status_code == 409 and v.get("code") != "taken": db.commit(); raise HTTPException(409, str(v.get("message") or f"{names} said no")[:200])
    if r.status_code == 409: j.state, j.updated_at = "elsewhere", M.now_ms()      # its own word, with or without a count
    else: _take(j, str(v.get("state")), v.get("version"))
    _shelf(db, j)
    for f in ON_JOB: f(db, j)
    db.commit()
    if r.status_code == 409: raise HTTPException(409, {"code": "taken", "message": f"This was already accepted in {names}"})
    return job_json(j, names)

def _shelf(db: Session, j: S.ShopOwnJob) -> None:
    """One stock: what a store said yes to in the other app leaves the same shelf, and comes back when it is cancelled. Each once."""
    from . import shop_stock as K2
    s = db.get(S.ShopStore, j.store_id) if j.side == "store" and j.store_id else None
    if not s: return
    if j.state in ("accepted", "ready", "picked_up", "done"):
        short = K2.sold_elsewhere(db, s, j.id, [(x.get("sku", ""), x["qty"]) for x in (json.loads(decrypt(j.body)) if j.body else {}).get("lines", [])])
        if short:
            from .shop_base import people_of, tell
            for uid in people_of(db, s, "stock", "orders"): tell(db, uid, "Count your shelf", f"Order {j.ref} needs more than the count says: {', '.join(short)[:200]}", "ShopStoreStock", s.id)
    elif j.state in ("cancelled", "refused", "elsewhere"): K2.give_back(db, j.id, s.id)

def _take(j: S.ShopOwnJob, state: str, version) -> bool:
    """Newer by the other app's count, and not after an end. "elsewhere" is no end: who took it can give it back."""
    if state not in STATES or type(version) is not int or version <= j.version or j.state in ("done", "cancelled", "refused"): return False
    j.state, j.version, j.asking, j.updated_at = state, version, "", M.now_ms(); return True


# ---------------------------------------------------------------- messages from the other app's server
class Spot(BaseModel): name: str = Field("", max_length=120); text: str = Field("", max_length=300); lat: float | None = Field(None, ge=-90, le=90); lng: float | None = Field(None, ge=-180, le=180)
class Line(BaseModel): name: str = Field(max_length=120); qty: int = Field(1, ge=1, le=999); sku: str = Field("", max_length=60)      # the store's own code: one shelf for both apps
class JobIn(BaseModel):
    ref: str = Field(min_length=1, max_length=80); side: Literal["store", "driver"]; kind: Literal["order", "parcel", "ride"]; state: Literal[STATES]; version: int = Field(ge=1, le=2_000_000_000); title: str = Field("", max_length=120)  # type: ignore[valid-type]
    total: int | None = Field(None, ge=0, le=10**10); minutes: int | None = Field(None, ge=0, le=10_000); answerBy: int | None = Field(None, ge=0); lines: list[Line] = Field(default_factory=list, max_length=60); from_: Spot | None = Field(None, alias="from"); to: Spot | None = None; url: str | None = Field(None, max_length=400)
class OrderIn(BaseModel): ref: str = Field(min_length=1, max_length=80); state: Literal[K.STATES]; totalMinor: int = Field(ge=0, le=2_000_000_000); currency: str = Field("INR", pattern=r"^[A-Z]{3}$"); text: str = Field("", max_length=4000)  # type: ignore[valid-type]
class EventIn(BaseModel): id: str = Field(min_length=8, max_length=80); type: Literal["order", "job", "left"]; person: str = Field(min_length=1, max_length=200); order: OrderIn | None = None; job: JobIn | None = None

@router.post("/own-apps/events/{aid}")
async def event(aid: str, request: Request, _ip=Depends(ip_limit("own_events")), db: Session = Depends(get_db)):
    """Signed as our own calls are: hex HMAC-SHA256(secret, "<seconds>.POST.<path>.<body>"), at most 5 minutes old, each id once. The same 401 for every wrong one."""
    from .route_path import route_path
    from starlette.concurrency import run_in_threadpool
    raw = b""
    async for part in request.stream():
        raw += part
        if len(raw) > 64_000: raise HTTPException(413, "Too long")
    return await run_in_threadpool(_event, db, aid, route_path(request.scope), dict(request.headers), raw)

def _event(db: Session, aid: str, path: str, h: dict, raw: bytes) -> dict:
    c = server(db, aid); ts = h.get("x-timestamp", ""); sig = h.get("x-signature", "")
    if not c.connected or not re.fullmatch(r"\d{9,11}", ts) or abs(time.time() - int(ts)) > 300 or not hmac.compare_digest(hmac.new(c.secret, f"{ts}.POST.{path}.".encode() + raw, hashlib.sha256).hexdigest().encode(), sig.encode()): raise HTTPException(401, "Not signed")
    try: b = EventIn.model_validate_json(raw)
    except ValueError: raise HTTPException(422, "This message can't be read") from None
    if db.execute(insert(OneTapEvent).values(app=CODE[aid], event_id=f"o:{b.id}"[:80], at=M.now_ms()).on_conflict_do_nothing().returning(OneTapEvent.event_id)).scalar() is None: return {"ok": True, "again": True}
    x = db.scalar(select(L).where(L.app == aid, L.person_hash == person_hash(aid, b.person), L.state == "yes")); u = db.get(M.User, x.user_id, with_for_update=True) if x else None; x = db.get(L, x.id, with_for_update=True, populate_existing=True) if x else None
    if not u or not x or x.state != "yes" or (u.settings or {}).get("deletedAt"): db.commit(); return {"ok": True, "known": False}      # nothing is kept about somebody who isn't joined
    if b.type == "left": _cut(db, x)
    elif b.type == "order" and b.order: _order(db, x, u, b.order)
    elif b.type == "job" and b.job: _job(db, x, u, b.job)
    else: raise HTTPException(422, "Something is missing")
    db.commit(); return {"ok": True}

def _order(db: Session, x: S.ShopOwnLink, u: M.User, o: OrderIn) -> None:
    from .routes_onetap_orders import take
    if "buyer" not in (x.roles or []): return
    app = CODE[x.app]; got = db.scalar(select(OneTapOrder.id).where(OneTapOrder.user_id == u.id, OneTapOrder.app == app, OneTapOrder.remote_ref == o.ref))
    if not got:
        if not (on(db, u) and may(db, x.app, "inside", u)): return
        got = db.scalar(insert(OneTapOrder).values(id=M.nid("oto"), user_id=u.id, app=app, client_key="in-" + hashlib.sha256(o.ref.encode()).hexdigest()[:36], asked_hash="", remote_ref=o.ref, state="unknown", at=M.now_ms(), updated_at=M.now_ms()).on_conflict_do_nothing(constraint="uq_onetap_once").returning(OneTapOrder.id))
    if got: take(db, got, K.Answer(o.ref, o.state, o.totalMinor, o.currency, o.text))

def _job(db: Session, x: S.ShopOwnLink, u: M.User, b: JobIn) -> None:
    from .shop_base import people_of, tell
    if b.side not in (x.roles or []): return
    s = db.get(S.ShopStore, x.store_id) if b.side == "store" and x.store_id else None
    if b.side == "store" and not s: return
    j = db.scalar(select(J).where(J.link_id == x.id, J.side == b.side, J.ref == b.ref).with_for_update().execution_options(populate_existing=True)); new = j is None
    if new:
        if b.state != "new" or not (on(db, u) and _job_ok(db, u, x.app, b.kind, b.side, s)): return
        j = J(link_id=x.id, user_id=u.id, store_id=s.id if s else None, app=x.app, ref=b.ref, side=b.side, kind=b.kind, state="new", asking="", version=0); db.add(j)
    if not _take(j, b.state, b.version): return
    a = F.live(db)["apps"].get(x.app, {}); d = b.model_dump(by_alias=True, include={"title", "lines", "minutes", "from_", "to", "url"})
    if d.get("url") and not ours(a, d["url"], server(db, x.app)): d["url"] = None
    j.body, j.total, j.answer_by = encrypt(json.dumps(d)), b.total, b.answerBy; db.flush(); _shelf(db, j)
    if new:
        for uid in people_of(db, s, "orders") if s else [u.id]: tell(db, uid, f"New {b.kind} from {a.get('name', x.app)}", "Open it to say yes or no", "ShopStoreOrders" if s else "OwnApp", s.id if s else x.app)
    for f in ON_JOB: f(db, j)


# ---------------------------------------------------------------- the clock (onetap's hourly one)
def sweep(db: Session) -> dict:
    """Finished ones lose their words after the admin's days; "tell me when it comes here" is said once."""
    from .routes_onetap_orders import _keep_days
    from .shop_base import tell
    old = M.now_ms() - _keep_days(db) * 86_400_000; gone = db.execute(delete(J).where(J.updated_at < old, J.state.in_(OVER))).rowcount; db.commit(); n = 0
    for aid, a in F.live(db)["apps"].items():
        if a.get("selfApp") or not a.get("enabled"): continue
        last = ""
        while rows := db.execute(select(L, M.User).join(M.User, M.User.id == L.user_id).where(L.app == aid, L.tell, L.id > last).order_by(L.id).limit(500)).all():
            last = rows[-1][0].id
            for x, u in rows:
                if on(db, u) and F._shown_here(a, u): x.tell = False; n += 1; tell(db, u.id, f"{a['name']} is here now", a.get("tagline", ""), "OwnApp", aid)
            db.commit()
    return {"gone": gone, "told": n}

try:      # the desk's lines that need a server open only while it is connected
    from .shop_own_apps import joined as _tell_desk
    for _a in CODE: _tell_desk(_a, lambda db, a=_a: server(db, a).connected)
except ModuleNotFoundError: pass
