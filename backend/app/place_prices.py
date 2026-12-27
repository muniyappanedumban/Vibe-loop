"""Prices by place for everything LoopVib itself prices (owner, 26 Dec): one rule engine, the price book's own (price_book.add_rule: state, zone, district, city, PIN code, person, dates;
a second person approves every rule). This file only names the prices that live outside the price book, and rules for a whole group.

  plan:<id> · seats:<plan> (more people on it, plan_seats) · rji:<tier>:<period> · myday:plan:<period> · myday:part:<part> · gift:<id> · early:drop      one price
  all:<group> · all:everything                                                                         each price of a group, by a percentage

A price's own rule comes before its group's, a group's before "everything". Creators', stores' and businesses' own prices are never touched; ads, leads, the Shop's fees and Lift have their own
place prices (WHERE says which page). No rule = nothing changes.

  GET /admin/prices/by-place?state=&district=&city=&pin=     every price, how many rules it has, and what a person at that place pays"""
from types import SimpleNamespace
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm

router = APIRouter()
NEVER = ("join", "credit_packs")      # no group rule: the joining fee has its own places; a credit pack is money put aside, not a price
GROUPS = {"plan": "LoopVib plans", "seats": "More people on a plan", "rji": "RAJI plans", "myday": "My Day", "gift": "Gifts", "early": "Early access"}
WHERE = {"subscription": "here", "rji": "here", "myday": "here", "early": "here", "gift": "here", "service": "here", "join_fee": "here", "join_second": "here", "cater_fee": "shop", "edition_fee": "here",      # kind of payment -> where its place price is set
         "ad_topup": "adspricing", "apply_fee": "leads", "shop_fee": "shop", "shop_order": "shop", "shop_banner": "shop", "lift_fee": "shop"}      # everything else: the seller's own price


def others(db: Session) -> list[SimpleNamespace]:
    """The prices outside the price book, in the shape of its items. Only what has a price now."""
    from . import early_access as EA, models_earn as E, my_day as MD, rji_plans as RP
    from .routes_money import price_for
    out = []
    def add(code: str, name: str, price, on: bool = True):
        if price: out.append(SimpleNamespace(code=code, section=code.split(":")[0], name=name, price=int(price), active=bool(on)))
    for p in db.scalars(select(M.Plan).order_by(M.Plan.sort, M.Plan.id)): add(f"plan:{p.id}", f"{p.name}, {p.period}", (price_for(db, p.prices or {}, "IN") or {}).get("amount"), p.active)
    steps = {r.key.split(":", 1)[1]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "plans", M.KV.key.like("seatsteps:%")))}
    for p in db.scalars(select(M.Plan).where(M.Plan.id.in_(steps)).order_by(M.Plan.sort, M.Plan.id)): add(f"seats:{p.id}", f"{p.name}, {p.period}: one more person", steps[p.id]["slab"]["tiers"][0]["unit"], p.active)
    for t, x in RP.plans(db).items():
        if t != "free" and not x["custom"]:
            for k in ("month", "quarter", "year"): add(f"rji:{t}:{k}", f"{x['name']}, {k}", x.get(k), x["on"])
    c = MD.config(db)
    for k in ("month", "quarter", "year"): add(f"myday:plan:{k}", f"My Day plan, {k}", MD.plan_price(c["plan"], k), c["plan"]["on"])
    for p in MD.PARTS: add(f"myday:part:{p}", f"My Day: {p}, one day", c["parts"][p]["price"], c["parts"][p]["access"] == "paid")
    for g in db.scalars(select(E.GiftItem).order_by(E.GiftItem.sort, E.GiftItem.price)): add(f"gift:{g.id}", g.name, g.price, g.active)
    add("early:drop", "Early access to a Drop", EA.settings(db)["pricePaise"])
    return out


def groups(db: Session) -> dict[str, str]:
    from . import price_book as PB
    secs = [s for s in db.scalars(select(PB.PriceItem.section).distinct().order_by(PB.PriceItem.section)) if s not in NEVER]
    return {"everything": "Every price LoopVib sets", **GROUPS, **{s: s.replace("_", " ").capitalize() for s in secs}}


def find(db: Session, code: str) -> SimpleNamespace | None:
    """A price or a group outside the price book; None = no such thing."""
    if code.startswith("all:"):
        n = groups(db).get(code[4:]); return SimpleNamespace(code=code, section="all", name=n, price=0, active=True) if n else None
    return next((x for x in others(db) if x.code == code), None) if ":" in code else None


def chain(code: str) -> list[str]:
    """Whose rules count for this price, the nearest first."""
    sec = code.split(":")[0] if ":" in code else code.split(".")[0]
    return [code] if sec in (*NEVER, "all") else [code, f"all:{sec}", "all:everything"]


def price_at(db: Session, u: M.User | None, code: str, base: int | None) -> int | None:
    """What this person pays: the base price, or the rule for where they live. A price that isn't set stays unset."""
    if not base or u is None: return base
    from . import price_book as PB
    k = ("price_rules", code); has = db.info.get(k)
    if has is None: has = db.info[k] = PB.any_rules(db, code)
    if not has: return base
    r = PB.rule_for(db, code, PB._where(db, u), base); return max(100, r["price"]) if r else base


@router.get("/admin/prices/by-place")
def by_place(state: str = Query("", pattern=r"^([A-Za-z]{2})?$"), district: str = Query("", max_length=80), city: str = Query("", max_length=60), pin: str = Query("", pattern=r"^([1-9][0-9]{5})?$"),
             a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    from . import config_resolver as R, geo_india as G, money_pauses as MP, price_book as PB
    PB.ensure(db); st = state.upper(); row = db.get(G.GeoPin, pin) if pin else None
    if row:
        if st and st != row.state_code: raise HTTPException(400, "That PIN code is in another state")
        st = row.state_code; d = db.get(G.GeoDistrict, row.district_id) if row.district_id else None; district = district or (d.name if d else "")
    place = any((st, district, city, pin)); w = {"state": st, "zone": R.zone_for("IN", R.zones(db), st, district, pin), "district": district, "city": city or district, "area": pin, "now": M.now_ms()}
    book = {r.key: list(r.value or []) for r in db.scalars(select(M.KV).where(M.KV.ns == "priceRules"))}; names = groups(db); out = []
    items = [*db.scalars(select(PB.PriceItem).order_by(PB.PriceItem.order_no)), *others(db)]
    for i in items:
        r = PB.rule_for(db, i.code, w, i.price, book) if place else None; can = ":" in i.code or PB.status_of(i.section, i.code) == "approved"
        out.append({"code": i.code, "group": i.section, "name": i.name, "price": i.price, "on": i.active, "rules": len(book.get(i.code) or []), "here": r["price"] if r else i.price, "why": r["note"] if r else None, "canRule": can})
    db.commit()
    return {"items": out, "groups": [{"code": f"all:{k}", "name": n, "rules": len(book.get(f"all:{k}") or [])} for k, n in names.items()], "zones": sorted(R.zones(db)), "place": {k: w[k] for k in ("state", "zone", "district", "city")} | {"pin": pin} if place else None,
            "kinds": [{"kind": k, "name": n, "where": WHERE.get(k)} for k, n in MP.NAMES.items()]}
