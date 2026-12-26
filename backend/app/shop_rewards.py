"""More ways to get the shop's points, and points for bringing a friend (owner's list of 27 Dec 2026, sections 43 and 31). It adds to shop_loyalty.py: the same list of points (ShopPointLine), the same
way to use them, the same admin page. Both switches OFF. Points are never money, never paid out, and nothing here says what somebody could earn.
  moreRewards     points for a finished visit, home visit, lift or parcel; more points for members of a plan and during a campaign; only in some states or districts; how many points are used at once and in a month
  friendRewards   the person who invited somebody (the invite code of invite_links.py, no second code) and the new person both get points once, after the new person's first order or booking is finished
The clock gives them `waitHours` after it was finished, from the finished rows themselves, so a payment told twice or a step pressed twice gives nothing twice (each line has its own key).
  GET/PUT /admin/shop/rewards      GET /shop/points/friends      desks "points-book" and "friends" """
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_loyalty as SL, shop_orders as OR
from .config_resolver import BASE, plan_of
from .db import get_db
from .feature_registry import META
from .models_food import Brought
from .models_lift import LiftOrder
from .perms import perm
from .security import audit, current_user

MORE, FRIEND = "moreRewards", "friendRewards"
for _k, _n in ((MORE, ["shop", "shopRewards", "shopLoyalty"]), (FRIEND, ["shop", "shopRewards", "shopLoyalty", "inviteAttribution"])): BASE["features"].setdefault(_k, False); META[_k] = ("shop", "vibeloop15", "normal", _n)
router = APIRouter(tags=["shop"]); T, DAY, MOST = S.ShopPointLine, 86_400_000, 300
Service = Literal["order", "visit", "home", "lift", "parcel"]; WORD = {"order": "Order", "visit": "Visit", "home": "Visit at home", "lift": "Lift", "parcel": "Parcel"}
NO = {"phone": "Both used the same phone", "store": "Bought in a store of the person who invited", "late": "Too long after joining", "month": "That person's month is full", "gone": "The person who invited has left or is stopped"}


class Campaign(BaseModel):
    name: str = Field(min_length=2, max_length=60); fromAt: int = Field(gt=0); untilAt: int = Field(gt=0); percent: int = Field(ge=1, le=1000); services: list[Service] = Field(default_factory=list, max_length=5); places: list[str] = Field(default_factory=list, max_length=100)
    @model_validator(mode="after")
    def order(self):
        if self.untilAt <= self.fromAt: raise ValueError("A campaign ends after it begins")
        return self
class Friend(BaseModel): on: bool = False; by: int = Field(0, ge=0, le=100_000); friend: int = Field(0, ge=0, le=100_000); days: int = Field(30, ge=1, le=365); least: int = Field(0, ge=0, le=100_000_000); month: int = Field(5, ge=1, le=1000)      # least: paise of a first order
class More(BaseModel):
    visit: int = Field(0, ge=0, le=100_000); home: int = Field(0, ge=0, le=100_000); lift: int = Field(0, ge=0, le=100_000); parcel: int = Field(0, ge=0, le=100_000); waitHours: int = Field(24, ge=1, le=720)
    places: list[str] = Field(default_factory=list, max_length=800); plans: dict[str, int] = Field(default_factory=dict, max_length=30); campaigns: list[Campaign] = Field(default_factory=list, max_length=30)
    least: int = Field(0, ge=0, le=1_000_000); mostUse: int = Field(0, ge=0, le=1_000_000); mostMonth: int = Field(0, ge=0, le=10_000_000); friend: Friend = Field(default_factory=Friend)      # 0 = no limit

def rules(db: Session) -> dict:
    r = db.get(M.KV, (SL.NS, "more")); return {**More().model_dump(), **((r.value if r else None) or {})}
def _on(db: Session, u: M.User | None, part: str) -> bool:
    from .realtime import feature
    return u is not None and SL._on(db, u) and (feature(db, u, "friendRewards") if part == FRIEND else feature(db, u, "moreRewards")) is True
def _here(places: list[str], state: str | None, district: str | None) -> bool: return not places or state in places or district in places


def boosted(db: Session, u: M.User, service: str, state: str | None, district: str | None, n: int) -> int:
    """The points of one finished thing with what a plan and a running campaign add; none outside the chosen places."""
    if not _on(db, u, MORE): return n
    r, now = rules(db), M.now_ms()
    if not _here(r["places"], state, district): return 0
    more = int(r["plans"].get(plan_of(db, u) or "", 0)) + sum(c["percent"] for c in r["campaigns"] if c["fromAt"] <= now < c["untilAt"] and (not c["services"] or service in c["services"]) and _here(c["places"], state, district))
    return n + n * more // 100

def may_use(db: Session, u: M.User, n: int) -> None:
    """Before points are used: the admin's least and most. The caller holds this person's row."""
    if not _on(db, u, MORE): return
    r = rules(db)
    if r["least"] and n < r["least"]: raise HTTPException(409, f"Use at least {r['least']} points at once")
    if r["mostUse"] and n > r["mostUse"]: raise HTTPException(409, f"Use at most {r['mostUse']} points at once")
    if r["mostMonth"]:
        used = -(db.scalar(select(func.coalesce(func.sum(T.points), 0)).where(T.user_id == u.id, T.key.like("spend:%"), T.at > _month())) or 0)
        if used + n > r["mostMonth"]: raise HTTPException(409, f"At most {r['mostMonth']} points in a month. You can use {max(0, r['mostMonth'] - used)} more now")
def _month() -> int: d = dt.datetime.now(B.IST); return int(dt.datetime(d.year, d.month, 1, tzinfo=B.IST).timestamp() * 1000)

def give(db: Session, uid: str, name: str, n: int, key: str) -> bool:
    from .kvutil import insert_once
    now = M.now_ms(); return n > 0 and insert_once(db, T, user_id=uid, name=name[:80], points=n, key=key, ends_at=now + int(SL.rules(db)["days"]) * DAY, at=now)


# ---------------------------------------------------------------- the clock
def _finished(db: Session, a: int, end: int) -> tuple[list[tuple], int]:
    """(person, service, its id, name, paise or None, state, district, when, whose store) of everything finished in between; very many at once: up to one moment, the rest next time."""
    P, O, BK, ST, L = S.ShopOrderPart, S.ShopOrder, S.ShopBooking, S.ShopStore, LiftOrder
    for X, st in ((P, "delivered"), (BK, "came"), (L, "done")):
        if (at := db.scalar(select(X.state_at).where(X.state == st, X.state_at > a, X.state_at <= end).order_by(X.state_at).offset(MOST).limit(1))) is not None: end = at
    due = lambda X, st: (X.state == st, X.state_at > a, X.state_at <= end)      # noqa: E731
    out = [(o.buyer_id, "order", p.id, s.name, p.total, s.state_code, s.district, p.state_at, s.owner_id) for p, o, s in db.execute(select(P, O, ST).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).where(*due(P, "delivered"), O.way != "outside"))]
    out += [(b.user_id, "home" if (b.data or {}).get("home") else "visit", b.id, s.name, None, s.state_code, s.district, b.state_at, s.owner_id) for b, s in db.execute(select(BK, ST).join(ST, ST.id == BK.store_id).where(*due(BK, "came"), BK.user_id.is_not(None)))]
    out += [(l.person_id, "parcel" if l.service == "parcel" else "lift", l.id, WORD["parcel" if l.service == "parcel" else "lift"], None, l.state_code, l.district, l.state_at, l.driver_id) for l in db.scalars(select(L).where(*due(L, "done"), L.person_id.is_not(None)))]
    return sorted(out, key=lambda e: e[7]), end

def _phones(db: Session, uid: str) -> set: return set(db.scalars(select(M.AuthSession.device_id).where(M.AuthSession.user_id == uid, M.AuthSession.device_id != "")))

def _friend(db: Session, u: M.User, e: tuple, r: dict) -> None:
    """The first finished order or booking of somebody who said who invited them."""
    from .invite_links import BY
    from .kvutil import insert_once
    from .leaving import gone_for
    f = r["friend"]; said = db.get(M.KV, (BY, u.id)); who = db.get(M.User, (said.value or {}).get("by") or "") if said else None
    if not f["on"] or not said or db.scalar(select(Brought.id).where(Brought.user_id == u.id)) or (e[1] == "order" and (e[4] or 0) < f["least"]): return
    if db.scalar(select(S.ShopProblem.id).where(S.ShopProblem.part_id == e[2], S.ShopProblem.state != "refused").limit(1)): return      # something is wrong with this order: another one can count
    if who is None or who.suspended or gone_for(None, who): why = "gone"
    elif not _on(db, who, FRIEND): return
    elif e[8] == who.id: why = "store"
    elif _phones(db, u.id) & _phones(db, who.id): why = "phone"
    elif e[7] > (u.created_at or 0) + f["days"] * DAY: why = "late"
    elif (db.scalar(select(func.count()).select_from(Brought).where(Brought.by_id == who.id, Brought.state == "done", Brought.state_at > _month())) or 0) >= f["month"]: why = "month"
    else: why = ""
    now = M.now_ms()
    if insert_once(db, Brought, by_id=who.id if who else None, user_id=u.id, state="no" if why else "done", state_at=now, why=NO.get(why, ""), data={"by": f["by"], "friend": f["friend"], "for": e[1]}, at=now) and not why: _both(db, db.scalar(select(Brought).where(Brought.user_id == u.id)))

def _both(db: Session, b: Brought) -> None:
    if b.by_id and give(db, b.by_id, "A friend you invited", int(b.data["by"]), f"friend:{b.id}"): B.tell(db, b.by_id, "You got points", "Somebody you invited has finished a first order or booking.", "ShopPoints", "")
    if b.user_id and give(db, b.user_id, "Welcome", int(b.data["friend"]), f"friend:{b.id}"): B.tell(db, b.user_id, "You got points", "For your first order or booking, because a friend invited you.", "ShopPoints", "")

def _back(db: Session) -> int:
    """An order whose money went back loses its points too, once, from the same day they would have ended."""
    P, PB, n = S.ShopOrderPart, S.ShopProblem, 0
    rows = db.execute(select(PB, P, T).join(P, P.id == PB.part_id).join(T, T.key == "earn:" + P.id).where(PB.state == "agreed", PB.want == "money", PB.at > M.now_ms() - 90 * DAY, ~select(T.id).where(T.user_id == PB.buyer_id, T.key == "back:" + PB.id).correlate(PB).exists()).limit(MOST)).all()
    from .kvutil import insert_once
    for b, p, t in rows:
        l = db.get(S.ShopOrderLine, b.line_id) if b.line_id else None; part = t.points if l is None or not p.total else min(t.points, -(-t.points * l.price * l.qty // p.total))
        n += insert_once(db, T, user_id=t.user_id, name=t.name, points=-part, key=f"back:{b.id}", ends_at=t.ends_at, at=M.now_ms())
    return n

def sweep(db: Session) -> int:
    from .kvutil import kv_lock
    more, friends = SA.live(db, MORE), SA.live(db, FRIEND)
    if not (more or friends): return 0
    r = rules(db); end = M.now_ms() - r["waitHours"] * B.HOUR; row = kv_lock(db, SL.NS, "until"); was = (row.value or {}).get("until")
    if not isinstance(was, int): row.value = {"until": end}; db.commit(); return 0      # the first run: nothing for what was long before
    a = max(was, end - 7 * DAY); n = _back(db) if more else 0
    if a < end:
        done, end = _finished(db, a, end)
        for e in done:
            u = db.get(M.User, e[0])
            if u is None or u.suspended: continue
            if e[1] != "order" and _on(db, u, MORE): n += give(db, u.id, e[3], boosted(db, u, e[1], e[5], e[6], int(r[e[1]])), f"earn:{e[2]}")
            if _on(db, u, FRIEND): _friend(db, u, e, r)
        row.value = {"until": end}
    db.commit(); return n
OR.SWEEPS.append(sweep)


# ---------------------------------------------------------------- the person
@router.get("/shop/points/friends")
def friends(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What it gives, in points, and the points so far. Never who, and never which order."""
    f = rules(db)["friend"]
    if not _on(db, u, FRIEND) or not f["on"]: raise HTTPException(404, "Not available")
    got = db.scalar(select(func.coalesce(func.sum(T.points), 0)).where(T.user_id == u.id, T.key.like("friend:%"))) or 0
    return {"you": f["by"], "friend": f["friend"], "days": f["days"], "least": f["least"], "month": f["month"], "got": got}


# ---------------------------------------------------------------- the staff
@router.get("/admin/shop/rewards")
def get_rules(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return {**rules(db), "planNames": {p.id: p.name for p in db.scalars(select(M.Plan).order_by(M.Plan.id).limit(30))}}

@router.put("/admin/shop/rewards")
def put_rules(b: More, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .geo_india import GeoDistrict, GeoState, ensure_seed
    from .kvutil import kv_put
    ensure_seed(db); want = {*b.places, *(p for c in b.campaigns for p in c.places)}
    if bad := [p for p in sorted(want) if not db.get(GeoDistrict if ":" in p else GeoState, p)]: raise HTTPException(400, f"No such place: {bad[0][:40]}")
    if any(not 0 <= v <= 1000 for v in b.plans.values()): raise HTTPException(400, "A plan adds 0 to 1000 percent")
    if b.least and b.mostUse and b.least > b.mostUse: raise HTTPException(400, "The least points can't be more than the most")
    v = b.model_dump(); v["plans"] = {k: n for k, n in v["plans"].items() if n}; kv_put(db, SL.NS, "more", v); audit(db, a.handle, "shop.rewards.rules", str(v)[:900]); db.commit(); return get_rules(a, db)

def _page(q: SA.Ask, X, s):
    at, _, rid = q.after.partition("_")
    if at.isdigit(): s = s.where((X.at < int(at)) | ((X.at == int(at)) & (X.id < rid)))
    return s.order_by(X.at.desc(), X.id.desc()).limit(q.limit + 1)

@SA.desk("points-book", "Points given and used", area="shop_money", group="Offers", part="shopLoyalty", by_place=False)
def book(db, a, q: SA.Ask) -> dict:
    s = select(T, M.User).join(M.User, M.User.id == T.user_id); kinds = {"earned": "earn:%", "friends": "friend:%", "used": "spend:%", "back": "back:%"}
    if q.tab in kinds: s = s.where(T.key.like(kinds[q.tab]))
    if q.q: s = s.where(M.User.handle.icontains(q.q, autoescape=True) | T.name.icontains(q.q, autoescape=True))
    rows = db.execute(_page(q, T, s)).all(); last = rows[q.limit - 1][0] if len(rows) > q.limit else None
    return {"tabs": [("", "All"), ("earned", "Earned"), ("friends", "Friends"), ("used", "Used"), ("back", "Taken back")], "head": ["Who", "For", "Points", "When", "They end", "Reference"], "next": f"{last.at}_{last.id}" if last else None,
            "rows": [{"id": t.id, "cells": [SA.person(u), t.name, t.points, {"at": t.at}, {"at": t.ends_at} if t.ends_at else "Never", t.key]} for t, u in rows[:q.limit]]}

@SA.desk("friends", "Friends who were invited", area="shop_money", group="Offers", part=FRIEND, by_place=False)
def brought(db, a, q: SA.Ask) -> dict:
    s = select(Brought)
    if q.tab in ("", "no"): s = s.where(Brought.state == "no")
    elif q.tab == "done": s = s.where(Brought.state == "done")
    rows = list(db.scalars(_page(q, Brought, s))); last = rows[q.limit - 1] if len(rows) > q.limit else None; who = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_({x for b in rows for x in (b.by_id, b.user_id) if x})))}
    return {"tabs": [("", "No points given"), ("done", "Points given"), ("all", "All")], "head": ["Invited by", "New person", "Points", "Why not", "When"], "next": f"{last.at}_{last.id}" if last else None,
            "rows": [{"id": b.id, "cells": [SA.person(who.get(b.by_id), "Left"), SA.person(who.get(b.user_id), "Left"), "Given" if b.state == "done" else "Not given", b.why, {"at": b.at}]} for b in rows[:q.limit]]}

@SA.one("friends")
def one(db, a, rid) -> dict | None:
    b = db.get(Brought, rid)
    if not b: return None
    ok = b.state == "no" and b.by_id and b.user_id and a.id not in (b.by_id, b.user_id)
    return {"title": "A friend who was invited", "tags": ["Given" if b.state == "done" else "Not given"], "facts": [["Why not", "", b.why or "Nothing"], ["For the person who invited", "", f"{b.data.get('by', 0)} points"], ["For the new person", "", f"{b.data.get('friend', 0)} points"], ["First", "", WORD.get(b.data.get("for"), "")]], "actions": [{"key": "give", "name": "Give both their points"}] if ok else []}

@SA.act("friends")
def act(db, a, rid, action, reason, values) -> dict:
    b = db.get(Brought, rid, with_for_update=True, populate_existing=True)
    if b.state != "done": b.state, b.state_at = "done", M.now_ms(); b.data = {**b.data, "gaveBy": a.id}; _both(db, b)
    return {"said": "Both have their points"}


def erase(db: Session, uid: str) -> None:
    """Somebody leaves: their name goes from the list of friends (their points go with the general rules)."""
    db.execute(update(Brought).where(Brought.user_id == uid).values(user_id=None, code=""), execution_options={"synchronize_session": False}); db.execute(update(Brought).where(Brought.by_id == uid).values(by_id=None), execution_options={"synchronize_session": False})
