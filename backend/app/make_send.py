"""Make and send (owner, 16 Dec, SHOP_PLAN 13:00): one form for everything staff publish. It grows from the Promotion Centre: what is made IS a promotion (promotions.py), with its draft, second
person, versions, places, dates, stop and results. New here, all behind `makeSend` (OFF):
  style.to      where it goes: "shown" (banner places, as before) and, once when it starts, "glow" (LoopVib's own page), "hoods" (the board of public Hoods), "chat" (LoopVib's one-way channel
                in Hush: who follows it, can be muted), "notice" (campaigns.py: people who agreed to news, one a day)
  style.repeat  {every: day|week, times}: what is sent is sent again. What is shown has segment.days and segment.hours
  segment.people   everyone, buyers, stores, drivers, creators
  GET, PUT /admin/make        places on or off, most per person a day, quiet hours, LoopVib's account
  GET /admin/make/library, /bin, /results, /roles    PUT /admin/make/roles/{id}    POST /admin/make/{id}/copy|delete|restore    GET /admin/make/{id}/sent
Private chats, private groups and closed Hoods are no place and can't become one: PLACES is all there is, and a Hood must be open to everyone.
KV (marketing staff's own tools): makesend "settings", makesend "{promotion}:{place}:{n}" (what went out), makebin "{promotion}", makeroles "{staff}"."""
import datetime as dt, logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .kvutil import kv_lock, kv_put
from .perms import STAFF_ROLES, perm
from .security import audit

log = logging.getLogger("vibeloop.makesend"); router = APIRouter(tags=["promotions"]); MKT = perm("marketing"); OWNER = perm("roles.manage")
BASE["features"].setdefault("makeSend", False)
NS, BIN, ROLES = "makesend", "makebin", "makeroles"; DAY = 86_400_000; BIN_DAYS = 30; IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
PLACES = {"shown": "Banner places", "glow": "LoopVib's page on Glow", "hoods": "Public Hoods", "chat": "LoopVib chat in Hush", "notice": "Notification", "email": "E-mail"}
SENT = ("glow", "hoods", "chat", "notice"); PEOPLE = {"everyone": "Everyone", "buyers": "Buyers", "stores": "Stores", "drivers": "Drivers", "creators": "Creators"}
JOBS = ("writer", "checker", "sender", "results"); LIMITS = ("banner", "fullscreen", "video")
NEEDS = {"create": "writer", "edit": "writer", "rollback": "writer", "submit": "writer", "approve": "checker", "request_changes": "checker", "reject": "checker", "publish_own": "checker"}      # everything else: sender
MOST_HOODS = 200      # in one go; the next go takes the next ones


def on(db: Session) -> bool:
    from .config_resolver import resolve
    return resolve(db, None, narrow=False)["features"].get("makeSend") is True

def settings(db: Session) -> dict:
    r = db.get(M.KV, (NS, "settings")); v = r.value if r and isinstance(r.value, dict) else {}
    return {"places": {k: (v.get("places") or {}).get(k) is True or k == "shown" for k in PLACES}, "limits": {k: (v.get("limits") or {}).get(k) for k in LIMITS}, "quiet": v.get("quiet"), "account": v.get("account")}

def _account(db: Session, s: dict) -> M.User | None:
    u = db.get(M.User, s["account"]) if s["account"] else None
    return u if u and not u.suspended and not (u.settings or {}).get("deletedAt") else None

def _channel(db: Session, u: M.User | None, make: bool = False):
    from .models_channels import ChannelSub, HushChannel as C
    if not u: return None
    c = db.scalar(select(C).where(C.owner_id == u.id, C.suspended.is_(False)).order_by(C.at).limit(1))
    if not c and make: c = C(owner_id=u.id, name="LoopVib", about="News from LoopVib. Mute it any time.", public=True, subscribers=1); db.add(c); db.flush(); db.add(ChannelSub(channel_id=c.id, user_id=u.id))
    return c

def why_not(db: Session, place: str, s: dict) -> str | None:
    if place == "email": return "E-mail isn't connected"
    if place in ("glow", "chat") and not _account(db, s): return "Choose LoopVib's own account first"
    if place == "chat":
        from .config_resolver import resolve
        if resolve(db, None, narrow=False)["features"].get("broadcastChannels") is not True: return "Channels are switched off"
    return None


# ---------------------------------------------------------------- who may do what, and where
def _mine(db: Session, a: M.User) -> dict | None:
    """None: no limits of their own (the owner, or nobody gave them a part): the marketing permission counts, as before."""
    if a.role == "owner": return None
    r = db.get(M.KV, (ROLES, a.id)); return r.value if r and isinstance(r.value, dict) and r.value.get("roles") else None

def _inside(db: Session, areas: list[str], zone: dict) -> bool:
    from .shop_base import where_pin
    if "IN" in areas: return True
    if zone.get("shapes"): return False
    spots = [*(zone.get("states") or []), *(zone.get("districts") or [])]
    for pin in zone.get("pins") or []: w = where_pin(db, pin); spots.append(w.get("district") or w.get("state_code") or "?")
    return bool(spots) and zone.get("strict") is True and all(x in areas or x.partition(":")[0] in areas for x in spots)

def may(db: Session, a: M.User, action: str, zone: dict | None) -> None:
    """Asked by promotions.py for every step. zone: where the promotion goes."""
    if not on(db) or (m := _mine(db, a)) is None: return
    job = NEEDS.get(action, "sender")
    if job not in m["roles"]: raise HTTPException(403, f"Your part here: {', '.join(m['roles'])}. This step needs a {job}")
    if zone is not None and not _inside(db, m.get("areas") or [], zone): raise HTTPException(403, "This goes further than your places. Choose only your own, with nobody else")

def second_person(p, a: M.User) -> None:
    """Goes to everyone: whoever made it or changed it last can't be the one who says yes."""
    to = (p.style or {}).get("to"); z = p.zone or {}; people = (p.segment or {}).get("people") or "everyone"
    if to and people == "everyone" and not (z.get("states") or z.get("districts") or z.get("pins") or z.get("shapes")) and a.id in (p.created_by, p.edited_by): raise HTTPException(403, "This goes to everyone. Somebody else must say yes")


# ---------------------------------------------------------------- the rules of what is made
class Repeat(BaseModel): every: Literal["day", "week"]; times: int = Field(ge=1, le=60)

def validate(db: Session, b) -> None:
    to = b.style.to; people = b.segment.people
    if not to and not b.style.repeat and people == "everyone": return
    if not on(db): raise HTTPException(403, "Make and send is switched off")
    if set(to) - set(PLACES): raise HTTPException(400, "Choose the places from the list")
    if people not in PEOPLE: raise HTTPException(400, "Choose who it is for")
    out = [x for x in to if x != "shown"]
    if b.style.repeat and not out: raise HTTPException(400, "Banners repeat by their days and hours. Again and again is for what is sent")
    if not out: return
    s = settings(db); from .promotions import OWN_CLASSES
    if b.klass not in OWN_CLASSES: raise HTTPException(400, "Only LoopVib's own news is sent. Partners and stores are shown in banner places")
    for x in out:
        if not s["places"][x]: raise HTTPException(400, f"{PLACES[x]} is switched off")
        if (w := why_not(db, x, s)): raise HTTPException(400, f"{PLACES[x]}: {w}")
    z = b.zone; area = z.states or z.districts or z.pins or z.shapes or z.excludeStates or z.excludePins or z.excludeDistricts
    for x in ("glow", "chat"):
        if x in out and (area or people != "everyone" or b.segment.adultsOnly): raise HTTPException(400, f"{PLACES[x]} is for everyone in India. For fewer people choose a notification or a banner")
    if "hoods" in out and (z.pins or z.shapes or z.excludeStates or z.excludePins or z.excludeDistricts or people != "everyone" or b.segment.adultsOnly): raise HTTPException(400, "Hoods can be chosen by state or city, for everyone in them")
    if "notice" in out:
        g = b.segment
        if z.shapes or z.excludeStates or z.excludePins or z.excludeDistricts or g.langs or g.platforms or g.devices or g.plans or g.accounts or g.gender != "all" or g.newWithinDays or g.olderThanDays or g.adultsOnly: raise HTTPException(400, "A notification goes by place and by who people are. Take the other rules off, or use a banner")
        if len((b.text or b.title).strip()) > 500: raise HTTPException(400, "A notification has at most 500 letters")


# ---------------------------------------------------------------- sending
def rows_of(db: Session, pid: str) -> list[M.KV]: return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{pid}:", autoescape=True)).order_by(M.KV.key)))
def quiet(s: dict, now: int) -> bool:
    if not s["quiet"]: return False
    h, (a, z) = dt.datetime.fromtimestamp(now / 1000, IST).hour, s["quiet"]; return a <= h < z if a < z else h >= a or h < z

def due(p, now: int) -> int:
    """How many times it should have gone out by now."""
    r = (p.style or {}).get("repeat"); a = p.start_at or p.updated_at
    if now < a: return 0
    return 1 if not r else min(r["times"], 1 + (now - a) // (DAY * (7 if r["every"] == "week" else 1)))

def _words(p) -> str: return "\n".join(x for x in (p.title, p.text) if x)

def _glow(db: Session, p, s: dict) -> dict:
    u = _account(db, s); m = p.media or {}; kind = {"image": "photo", "video": "motion"}.get(m.get("kind"), "thought"); url = m.get("url") if str(m.get("url") or "").startswith("/media/") else None
    from .language_pulse import detect
    x = M.Post(author_id=u.id, kind=kind if url else "thought", text=_words(p), media_url=url, media_kind=m.get("kind") if url else None, lang=detect(p.text or p.title)); db.add(x); db.flush()
    if url: from . import render; render.enqueue(db, x, u)
    return {"ref": [x.id], "n": 1}

def _chat(db: Session, p, s: dict) -> dict:
    from .routes_channels import put
    u = _account(db, s); c = _channel(db, u, make=True); m = (p.media or {}).get("url"); x, n = put(db, c, u, _words(p)[:2000], m if str(m or "").startswith("/media/") else None); return {"ref": [x.id], "n": n}

def _notice(db: Session, p, s: dict) -> dict:
    from .campaigns import Campaign
    z = p.zone or {}; link = str((p.cta or {}).get("deepLink") or ""); page, _, q = link.partition("open/")[2].partition("?")
    from urllib.parse import parse_qsl
    c = Campaign(title=p.title[:120], body=(p.text or p.title)[:500], route=page or None, push=True, status="scheduled", created_by=p.created_by, created_handle=p.created_handle, approved_by=p.reviewer or "",
                 segment={"countries": [], "states": z.get("states") or [], "districts": z.get("districts") or [], "pins": z.get("pins") or [], "includeTeens": (p.segment or {}).get("includeTeens") is True, "audience": {"everyone": "all"}.get(x := (p.segment or {}).get("people") or "everyone", x), **({"open": dict(parse_qsl(q))} if q else {})})
    db.add(c); db.flush(); return {"ref": [c.id], "n": None}      # campaigns.py sends it, in batches, and counts

def _towns(db: Session, p, after: str) -> list[str]:
    """Open Hoods nobody has to ask to join. A Hood can say no to LoopVib's posts (its board's settings)."""
    T, K = M.Town, M.KV; z = p.zone or {}; st = {x.upper() for x in z.get("states") or []}; di = {x.lower() for x in z.get("districts") or []}; q = select(T.id).where(T.open.is_(True), T.approval.is_(False), T.suspended.is_(False), T.id > after)
    q = q.where(T.id.not_in(select(K.key).where(K.ns == "townboardcfg", K.value["official"].as_boolean().is_(False))))
    if st or di:
        name = func.lower(func.concat(K.value["state"].as_string(), ":", func.replace(func.coalesce(K.value["district"].as_string(), ""), " ", "-")))
        q = q.where(T.id.in_(select(K.key).where(K.ns == "town_region", or_(K.value["state"].as_string().in_(st), name.in_(di)))))
    return list(db.scalars(q.order_by(T.id).limit(MOST_HOODS)))

def _hoods(db: Session, p, s: dict, had: dict) -> dict:
    """One of ours on a board: the new one takes the place of the old one, so a board never fills up with us."""
    ids = _towns(db, p, had.get("after") or ""); B, K = M.TownBoard, M.KV
    for bid in db.scalars(select(K.key).where(K.ns == "townboard", K.value["official"].as_boolean().is_(True), K.value["town"].as_string().in_(ids))).all() if ids else []: _off_board(db, bid)
    for t in ids: x = B(town_id=t, text=f"LoopVib: {_words(p)}"[:1000]); db.add(x); db.flush(); kv_put(db, "townboard", x.id, {"town": t, "pinned": False, "official": True, "promo": p.id})
    n = (had.get("n") or 0) + len(ids); return {"n": n, "ref": [], **({"after": ids[-1], "state": "waiting"} if len(ids) == MOST_HOODS else {"after": None})}

def _off_board(db: Session, bid: str) -> None:
    from .town_board import forget_post
    forget_post(db, bid)
    if (x := db.get(M.TownBoard, bid)): db.delete(x)

DO = {"glow": _glow, "chat": _chat, "notice": _notice}

def send_one(db: Session, p, place: str, k: int, now: int) -> bool:
    r = kv_lock(db, NS, f"{p.id}:{place}:{k:03d}", {}); had = dict(r.value or {})
    if had.get("state") in ("sent", "taken_back", "failed"): return False
    s = settings(db); why = None if s["places"][place] else f"{PLACES[place]} is switched off"; why = why or why_not(db, place, s)
    if why: r.value = {"state": "failed", "why": why, "at": now, "version": p.version, "n": 0}; return True
    x = _hoods(db, p, s, had) if place == "hoods" else DO[place](db, p, s)
    r.value = {"state": "sent", "at": now, "version": p.version, **x}; return True

def send_due(db: Session) -> int:
    """Every 20 seconds, with the campaigns. Each step is saved with its mark, so a restart never sends twice."""
    from .promo_settings import live
    from .brand_cross import may_run
    from .promotions import Promotion as P, effective
    from .reach_stop import stopped
    if not on(db) or not live(db) or stopped(db): return 0
    now = M.now_ms(); s = settings(db); n = 0
    if quiet(s, now): return 0
    for pid in db.scalars(select(P.id).where(P.status == "live", P.channel == "card")).all():
        p = db.get(P, pid, with_for_update={"skip_locked": True}, populate_existing=True); to = [x for x in (p.style or {}).get("to") or [] if x in SENT] if p else []
        if not to or effective(p, now) != "live" or not may_run(db, p, {}): db.rollback(); continue
        done = {r.key for r in rows_of(db, pid) if r.value.get("state") != "waiting"}; todo = [(x, k) for x in to for k in [due(p, now) - 1] if k >= 0 and f"{pid}:{x}:{k:03d}" not in done]      # what was missed while it was off is not sent afterwards
        if not todo: db.rollback(); continue
        for x, k in todo:
            try: n += send_one(db, p, x, k, now); db.commit()
            except Exception:      # noqa: BLE001  the other places go on
                db.rollback(); log.exception("make and send %s %s", pid, x); kv_put(db, NS, f"{pid}:{x}:{k:03d}", {"state": "failed", "why": "It could not be sent", "at": now, "n": 0}); db.commit()
            p = db.get(P, pid)
    return n

def take_back(db: Session, p) -> int:
    """Stopped: what stands somewhere is taken away. A notification that was read can't be taken back; one that waits is not sent."""
    from .models_channels import ChannelPost, HushChannel
    n = 0
    for r in rows_of(db, p.id):
        v = r.value; place = r.key.split(":")[1]
        if v.get("state") not in ("sent", "waiting"): continue
        for ref in v.get("ref") or []:
            if place == "glow" and (x := db.get(M.Post, ref)): x.hidden = True
            if place == "chat" and (x := db.get(ChannelPost, ref)) and not x.deleted:
                x.deleted = True
                if (c := db.get(HushChannel, x.channel_id)): c.posts = max(0, (c.posts or 0) - 1)
            if place == "notice":
                from .campaigns import Campaign
                if (c := db.get(Campaign, ref, with_for_update=True)) and c.status in ("scheduled", "sending"): c.status = "cancelled"
        if place == "hoods":
            for bid in db.scalars(select(M.KV.key).where(M.KV.ns == "townboard", M.KV.value["promo"].as_string() == p.id)).all(): _off_board(db, bid)
        r.value = {**v, "state": "taken_back", "backAt": M.now_ms()}; n += 1
    return n

def over_limit(db: Session, u: M.User, rows: list) -> set[str]:
    """The promotions this person has had enough of today: the admin's most per kind, all of them together. What people must know is never counted out."""
    if not rows or not on(db) or not any((lim := settings(db)["limits"]).values()): return set()
    from .promotions import Promotion as P, PromotionEvent as E, _day
    kind = lambda f: f if f in ("fullscreen", "video") else "banner"      # noqa: E731
    got: dict = {}
    for f, n in db.execute(select(P.format, func.count()).join(E, E.promotion_id == P.id).where(E.user_id == u.id, E.day == _day(M.now_ms()), E.type == "serve", P.klass != "essential").group_by(P.format)): got[kind(f)] = got.get(kind(f), 0) + n
    return {p.id for p in rows if p.klass != "essential" and lim.get(kind(p.format)) and got.get(kind(p.format), 0) >= lim[kind(p.format)]}

def people_ids(db: Session, who: str, ids: list[str]) -> set[str]:
    """Which of these accounts are buyers, stores, drivers."""
    from . import models_shop as S
    if who == "stores": return set(db.scalars(select(S.ShopStore.owner_id).where(S.ShopStore.owner_id.in_(ids), S.ShopStore.state.in_(("open", "paused"))))) | set(db.scalars(select(S.ShopStaff.user_id).where(S.ShopStaff.user_id.in_(ids), S.ShopStaff.role == "manager")))
    if who == "buyers": return set(db.scalars(select(S.ShopOrder.buyer_id).where(S.ShopOrder.buyer_id.in_(ids)).distinct()))
    if who == "drivers":
        try: from .models_shop_drivers import ShopDriver as D
        except ImportError: return set()
        return set(db.scalars(select(D.user_id).where(D.user_id.in_(ids), D.state == "open")))
    if who == "creators": return set(db.scalars(select(M.Post.author_id).where(M.Post.author_id.in_(ids)).distinct()))
    return set(ids)


# ---------------------------------------------------------------- the admin
def _need_on(db: Session) -> None:
    if not on(db): raise HTTPException(403, "Make and send is switched off")

def _out(db: Session, a: M.User) -> dict:
    s = settings(db); u = _account(db, s); c = _channel(db, u); m = _mine(db, a)
    return {"on": on(db), "places": [{"id": k, "name": n, "on": s["places"][k], "ready": (w := why_not(db, k, s)) is None, "why": w} for k, n in PLACES.items()], "people": [list(x) for x in PEOPLE.items()], "limits": s["limits"], "quiet": s["quiet"],
            "account": {"id": u.id, "name": u.name, "handle": u.handle} if u else None, "channel": {"id": c.id, "name": c.name} if c else None, "binDays": BIN_DAYS, "mine": {"roles": m["roles"], "areas": m.get("areas") or []} if m else {"roles": list(JOBS), "areas": ["IN"]}}

@router.get("/admin/make")
def get_make(a: M.User = Depends(MKT), db: Session = Depends(get_db)): return _out(db, a)

class Why(BaseModel): reason: str = Field(min_length=5, max_length=300)
class MakeIn(Why):
    places: dict[str, bool] | None = None; limits: dict[str, int | None] | None = None; quiet: list[int] | None = Field(default=None, max_length=2); accountHandle: str | None = Field(default=None, max_length=60)

@router.put("/admin/make")
def put_make(b: MakeIn, a: M.User = Depends(OWNER), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, "settings", {}); v = dict(r.value or {})
    if b.accountHandle is not None:
        u = db.scalar(select(M.User).where(M.User.handle == "@" + b.accountHandle.strip().lstrip("@").lower()))
        if not u or u.suspended or (u.settings or {}).get("deletedAt"): raise HTTPException(404, "No account with this name")
        v["account"] = u.id
    if b.limits is not None:
        if set(b.limits) - set(LIMITS) or any(n is not None and not 1 <= n <= 100 for n in b.limits.values()): raise HTTPException(400, "Between 1 and 100 a day, or empty for no limit")
        v["limits"] = {**(v.get("limits") or {}), **b.limits}
    if "quiet" in b.model_fields_set:
        if b.quiet and (len(b.quiet) != 2 or any(not 0 <= h <= 23 for h in b.quiet) or b.quiet[0] == b.quiet[1]): raise HTTPException(400, "Quiet hours: from and to, 0 to 23")
        v["quiet"] = b.quiet or None
    if b.places is not None:
        if set(b.places) - set(PLACES) or "shown" in b.places: raise HTTPException(400, "Choose the places from the list. Banner places have their own switches")
        r.value = dict(v); db.flush(); s = settings(db)
        for k, x in b.places.items():
            if x and (w := why_not(db, k, s)): raise HTTPException(409, f"{PLACES[k]}: {w}")
        v["places"] = {**(v.get("places") or {}), **b.places}
    r.value = dict(v); audit(db, a.handle, "make.settings", f"{b.model_dump(exclude_unset=True, exclude={'reason'})}: {b.reason}"[:300]); db.commit(); return _out(db, a)

@router.get("/admin/make/library")
def library(kind: str = Query("", pattern="^(image|video)?$"), a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """Pictures and videos that promotions have used, newest first, each once."""
    from .promotions import Promotion as P
    from . import story3d
    out = [{"url": x["url"], "show": x["show"], "kind": x["kind"], "title": x["story"]["title"], "at": x["at"]} for x in story3d.staff_items(db, a) if not kind or x["kind"] == kind]      # one's own 3D stories first
    seen = {x["url"] for x in out}
    for m, t, at in db.execute(select(P.media, P.title, P.updated_at).where(P.media.is_not(None), P.id.not_in(select(M.KV.key).where(M.KV.ns == BIN)), func.coalesce(P.style["booking"].as_string(), "") == "").order_by(P.updated_at.desc()).limit(500)):
        if isinstance(m, dict) and m.get("url") and m["url"] not in seen and (not kind or m.get("kind") == kind): seen.add(m["url"]); out.append({"url": m["url"], "kind": m.get("kind"), "title": t, "at": at})
    return {"items": out[:200]}

@router.get("/admin/make/bin")
def get_bin(a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from .promotions import Promotion as P, pj
    rows = db.execute(select(P, M.KV.value).join(M.KV, (M.KV.ns == BIN) & (M.KV.key == P.id)).where(M.KV.value["gone"].is_(None) | M.KV.value["gone"].as_boolean().is_(False)).order_by(P.updated_at.desc()).limit(500))
    return {"items": [{**pj(p, a), "deletedAt": v["at"], "deletedBy": v["by"], "goneAt": v["at"] + BIN_DAYS * DAY} for p, v in rows]}

def binned(db: Session) -> set[str]: return set(db.scalars(select(M.KV.key).where(M.KV.ns == BIN)))

@router.post("/admin/make/{pid}/copy")
def copy(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from . import promotions as PM
    _need_on(db); p = db.get(PM.Promotion, pid)
    if not p or pid in binned(db): raise HTTPException(404, "Promotion not found")
    if (p.style or {}).get("booking"): raise HTTPException(409, "This one belongs to a store's booking")
    b = PM._as_input(p); b = b.model_copy(update={"title": f"{b.title[:112]} (copy)", "startAt": None, "endAt": None, "style": b.style.model_copy(update={"yearly": False})}); may(db, a, "create", p.zone); PM._manage(db, a, p.brand_id)
    x = PM.Promotion(created_by=a.id, created_handle=a.handle); PM._apply(x, b, a); db.add(x); db.flush(); PM._log(db, x, "create", a, f"copy of {pid}"); db.commit(); return PM.pj(x, a)

@router.post("/admin/make/{pid}/delete")
def delete(pid: str, b: Why, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """Into the bin. After 30 days its words and picture are gone; the numbers stay."""
    from . import promotions as PM
    _need_on(db); p = PM._get(db, pid); may(db, a, "edit", p.zone); PM._manage(db, a, p.brand_id)
    if pid in binned(db): raise HTTPException(409, "It is in the bin already")
    if PM.effective(p) in ("live", "scheduled", "paused", "on_hold"): raise HTTPException(409, "Stop it first")
    if (p.style or {}).get("booking"): raise HTTPException(409, "This one belongs to a store's booking")
    take_back(db, p); kv_put(db, BIN, pid, {"at": M.now_ms(), "by": a.handle, "was": p.status}); p.status = "archived"; PM._log(db, p, "archive", a, f"bin: {b.reason}"); db.commit(); return {"ok": True, "goneAt": M.now_ms() + BIN_DAYS * DAY}

@router.post("/admin/make/{pid}/restore")
def restore(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from . import promotions as PM
    _need_on(db); p = PM._get(db, pid); may(db, a, "edit", p.zone); PM._manage(db, a, p.brand_id); r = db.get(M.KV, (BIN, pid), with_for_update=True)
    if not r or r.value.get("gone"): raise HTTPException(404, "It isn't in the bin")
    db.delete(r); p.status, p.reviewer, p.reason = "draft", None, ""; p.updated_at = M.now_ms(); PM._log(db, p, "edit", a, "back from the bin"); db.commit(); return PM.pj(p, a)      # back as a draft: it is looked at again

def empty_bin(db: Session) -> int:
    from .promotions import Promotion as P, PromotionVersion as V
    from sqlalchemy import update
    n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == BIN, M.KV.value["gone"].is_(None), M.KV.value["at"].as_float() < M.now_ms() - BIN_DAYS * DAY).limit(100).with_for_update(skip_locked=True)).all():
        if (p := db.get(P, r.key)): p.title, p.text, p.media, p.cta, p.style = "Deleted", "", None, None, {}; db.execute(update(V).where(V.promotion_id == p.id).values(snapshot={}))
        r.value = {**r.value, "gone": True}; n += 1
    db.commit(); return n

@router.get("/admin/make/{pid}/sent")
def sent(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from .campaigns import Campaign
    out = []
    for r in rows_of(db, pid):
        _, place, k = r.key.split(":"); v = r.value; n = v.get("n"); c = db.get(Campaign, v["ref"][0]) if place == "notice" and v.get("ref") else None
        if c: n = c.targeted or 0
        out.append({"place": place, "name": PLACES[place], "day": dt.datetime.fromtimestamp(v["at"] / 1000, IST).strftime("%Y-%m-%d"), "time": int(k) + 1, "state": "waiting" if c and c.status in ("scheduled", "sending") and v["state"] == "sent" else v["state"], "n": n or 0, "why": v.get("why") or (c.note if c else None) or None, "at": v["at"]})
    return {"items": out}


# ---------------------------------------------------------------- parts for staff
class RolesIn(Why): roles: list[Literal["writer", "checker", "sender", "results"]] = Field(max_length=4); areas: list[str] = Field(default_factory=list, max_length=60)

@router.get("/admin/make/roles")
def get_roles(a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from .perms import user_perms
    us = [u for u in db.scalars(select(M.User).where(M.User.role.in_(STAFF_ROLES), M.User.role != "owner", M.User.suspended.is_(False)).order_by(M.User.name)) if {"marketing.read", "marketing.write"} & user_perms(db, u)]
    v = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == ROLES))}; return {"items": [{"id": u.id, "name": u.name, "roles": (v.get(u.id) or {}).get("roles") or [], "areas": (v.get(u.id) or {}).get("areas") or []} for u in us]}

@router.put("/admin/make/roles/{uid}")
def put_roles(uid: str, b: RolesIn, a: M.User = Depends(OWNER), db: Session = Depends(get_db)):
    from .shop_banners import area_name
    u = db.get(M.User, uid)
    if not u or u.role not in STAFF_ROLES or u.role == "owner": raise HTTPException(404, "No such person in the staff")
    if bool(b.roles) != bool(b.areas): raise HTTPException(400, "Choose the part and the place. Both empty: no limits")
    for x in b.areas: area_name(db, x)
    if b.roles: kv_put(db, ROLES, uid, {"roles": sorted(set(b.roles)), "areas": sorted(set(b.areas))})
    elif (r := db.get(M.KV, (ROLES, uid))): db.delete(r)
    audit(db, a.handle, "make.roles", f"{uid} {sorted(set(b.roles))} {b.areas}: {b.reason}"[:300]); db.commit(); return {"id": uid, "name": u.name, "roles": sorted(set(b.roles)), "areas": sorted(set(b.areas))}


# ---------------------------------------------------------------- what came of it
@router.get("/admin/make/results")
def results(frm: str = Query("", alias="from", pattern=r"^(\d{4}-\d{2}-\d{2})?$"), to: str = Query("", pattern=r"^(\d{4}-\d{2}-\d{2})?$"), by: Literal["day", "place", "state", "kind", "item"] = "day", format: Literal["json", "csv", "xlsx", "pdf"] = "json", a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """Counted, never guessed. People: each once. A day with fewer than a handful of people still shows only numbers, no names."""
    from .promotions import Promotion as P, PromotionEvent as E, _day
    if on(db) and (m := _mine(db, a)) is not None: need = m.get("areas") or []
    else: need = ["IN"]
    now = M.now_ms(); z = to or _day(now); f = frm or _day(now - 29 * DAY); from .promotions import SURFACES  # noqa: F401
    state = func.coalesce(func.upper(M.User.state), ""); col = {"day": E.day, "place": func.coalesce(E.place, ""), "state": state, "kind": P.format, "item": P.title}[by]; key = [P.id, P.title] if by == "item" else [col]
    q = select(*key, E.type, func.count(), func.count(func.distinct(E.user_id))).select_from(E).join(P, P.id == E.promotion_id).outerjoin(M.User, M.User.id == E.user_id).where(E.day >= f, E.day <= z, E.type.in_(("serve", "render", "click", "complete", "hide")))
    if "IN" not in need: q = q.where(state.in_({x.partition(":")[0] for x in need}))      # an event keeps the person, and a person a state: a city's own number is not known
    got: dict = {}
    for r in db.execute(q.group_by(*key, E.type)): got.setdefault(tuple(r[:len(key)]), {})[r[-3]] = (r[-2], r[-1])
    g = lambda v, t, i: v.get(t, (0, 0))[i]      # noqa: E731
    head = [{"day": "Day", "place": "Place", "state": "State", "kind": "Kind", "item": "Title"}[by], "People", "Seen", "Seen per person", "Tapped", "Watched to the end", "Hidden"]
    rows = [[str(k[-1]) or "Not known", p := max(g(v, "serve", 1), g(v, "render", 1)), n := max(g(v, "render", 0), g(v, "serve", 0)), round(n / p, 1) if p else 0, g(v, "click", 1), g(v, "complete", 1), g(v, "hide", 1)] for k, v in got.items()]
    rows.sort(key=(lambda r: r[0]) if by == "day" else (lambda r: -r[1]))
    if format == "json": return {"head": head, "rows": rows[:1000], "from": f, "to": z}
    safe = lambda v: "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v      # noqa: E731
    text = [[safe(str(c)) for c in r] for r in rows]
    if format == "csv":
        import csv, io
        o = io.StringIO(); csv.writer(o).writerows([head, *text]); data, kind = ("﻿" + o.getvalue()).encode(), "text/csv; charset=utf-8"
    else:
        from .lead_billing import export_bytes
        data, kind = export_bytes(format, f"Results {f} to {z}", head, text)
    audit(db, a.handle, "make.results", f"{by} {f} {z} {format}"); db.commit()
    return Response(data, media_type=kind, headers={"Content-Disposition": f'attachment; filename="results-{by}.{format}"', "Cache-Control": "no-store"})
