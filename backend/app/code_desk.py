"""One engine for codes and offers (owner, module 49, 17 Dec 2026). Nothing new beside what exists: shop offers (ShopOffer) are the engine and now also work on LoopVib's own Lift fee; plan codes and ad codes (coupons.py) keep
their sums. Here is what all of them share: one code never stands in two lists, one desk shows them all, each can be paused, and an offer can have a budget, groups of people, and "only a first order".

Rule of an offer, beside shop_money.check_offer: perPerson, budget (paise it may give away in all), groups (people_groups keys, any of them), firstOnly, for ("shop" or "lift").
What was given away is counted from the orders and fees themselves, so a cancelled order gives it back by itself. Lift: never on the fare, only on our fee; the fee's row says offer:<id>:<paise>."""
from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import coupons as CP, models as M, models_lift as L, models_shop as S, people_groups as G, shop_admin as SA, shop_base as B, shop_money as MO
from .security import audit

F, P, O = L.LiftFee, S.ShopOrderPart, S.ShopOrder; GONE = ("refused", "cancelled"); BACK = ("back", "ended")


def taken(db: Session, code: str | None) -> bool:
    """Is this code in one of the three lists? Asked before a code is made, wherever that is."""
    if not code: return False
    c = code.strip().upper()
    return bool(db.get(M.KV, (CP.NS, c)) or db.get(M.KV, (CP.ADNS, c)) or db.scalar(select(S.ShopOffer.id).where(S.ShopOffer.code == c)))

def free_or_409(db: Session, code: str | None) -> None:
    if taken(db, code): raise HTTPException(409, "This code exists already, for the shop, a plan or ads. Choose another one")

def _lift_rows(db: Session, ids: list[str], *more) -> list[tuple[str, int]]:
    """(offer, paise) of the lift fees that still count."""
    out = []
    for why in db.scalars(select(F.why).where(F.why.like("offer:%"), F.state.not_in(BACK), *more)):
        _, i, n = (why.split(":") + ["", ""])[:3]
        if i in ids and n.isdigit(): out.append((i, int(n)))
    return out

def given(db: Session, ids: list[str], but: str | None = None) -> dict[str, int]:
    """Paise each offer gave away until now. but: the order being made."""
    if not ids: return {}
    out: dict[str, int] = {}
    for k in ("offer", "offer2"):      # two offers on one part (shopTwoOffers) each carry their own sum
        which = P.quote[k]["id"].as_string(); s = select(which, func.sum(func.coalesce(P.quote[k]["off"].as_integer(), P.quote["off"].as_integer()) + func.coalesce(P.quote["freeDelivery"].as_integer(), 0))).where(which.in_(ids), P.state.not_in(GONE))
        if but: s = s.where(P.order_id != but)
        for i, n in db.execute(s.group_by(which)): out[i] = out.get(i, 0) + int(n or 0)
    for i, n in _lift_rows(db, ids): out[i] = out.get(i, 0) + n
    t = S.ShopBooking; tw = t.data["fee"]["offer"].as_string()      # a store's offer on its booking fee
    for i, n in db.execute(select(tw, func.sum(t.data["fee"]["off"].as_integer())).where(tw.in_(ids), t.state.not_in(("no", "cancelled"))).group_by(tw)): out[i] = out.get(i, 0) + int(n or 0)
    return out

WHY = {"none": "This code doesn't work here", "paused": "This code is not running now", "ended": "This code has ended", "begin": "This code has not begun yet", "other": "This code is for something else, not for the shop", "store": "This code is for another store", "place": "This code doesn't work at this place",
       "goods": "This code is not for these products or this way of delivery", "hour": "This code doesn't work on this day or at this hour", "who": "This code is not for you", "used": "You have used this code already", "up": "This code is used up", "small": "Buy for ₹{n} more to use this code", "better": "Another offer saves you more, so this code was not used"}
def why_not(db: Session, uid: str | None, code: str | None, parts: list[dict], where: dict, at: int, kind: str = "shop") -> dict | None:
    """Why a typed code took nothing off: {why, text}. parts: [{goods, where}] of the order. Said only for a code that is real; a guess hears only that it doesn't work. None: no code was typed."""
    if not (c := (code or "").strip().upper()): return None
    from .shop_papers import rupees
    o = db.scalar(select(S.ShopOffer).where(S.ShopOffer.code == c)); r = (o.rule or {}) if o else {}; sc = {**(r.get("scope") or {}), **({"store": o.store_id} if o and o.store_id else {})}
    say = lambda k, n=0: {"why": k, "text": WHY[k].replace("{n}", rupees(n))}      # noqa: E731
    if not o or o.state in ("waiting", "refused"): return say("none")
    if (r.get("for") or "shop") != kind: return say("other")
    if o.state == "ended" or (o.until_at and o.until_at <= at): return say("ended")
    if o.state != "live": return say("paused")
    if o.from_at > at: return say("begin")
    if uid and o.id in B.used_up(db, uid, [{**r, "id": o.id, "code": o.code}]): return say("used")
    if (o.most_uses is not None and o.used >= o.most_uses) or (r.get("budget") and given(db, [o.id]).get(o.id, 0) >= r["budget"]): return say("up")
    if uid and _outside(db, uid, o, r): return say("who")
    if r.get("storeBps"): sc["store"] = [i for i in sc.get("store") or [] if ((r.get("said") or {}).get(i) or [False])[0]] or ["nobody"]
    ps = [p for p in parts if not sc.get("store") or MO.fits({"store": sc["store"]}, p["where"])]
    if not ps: return say("store")
    for keys, k in ((("person", "plan", "account"), "who"), (("pin", "city", "state", "zone"), "place"), (("brand", "category", "service", "vehicle"), "goods")):
        ps = [p for p in ps if MO.fits({x: sc[x] for x in keys if sc.get(x)}, {**where, **p["where"]})]
        if not ps: return say(k)
    if not MO.now_is(r, {}, at): return say("hour")
    most = max(p["goods"] for p in ps)
    if most < (r.get("leastOrder") or 0): return say("small", r["leastOrder"] - most)
    return say("better")

def _outside(db: Session, uid: str, o, r: dict) -> bool: return o.id in not_for(db, uid, [{**r, "id": o.id, "code": o.code, "scope": {**(r.get("scope") or {}), **({"store": o.store_id} if o.store_id else {})}}])

def _accounts(db: Session, uid: str) -> list[str]:
    """Every account on the same checked number: "only a first order" is for a person, not for an account."""
    from . import phone_accounts as PH
    u = db.get(M.User, uid); first = (PH.first_of(db, u) or u) if u else None
    return list({uid, *([first.id] if first else []), *(x.id for x in PH.others(db, first))}) if first else [uid]

def not_for(db: Session, uid: str, rows: list[dict]) -> set[str]:
    """Offers this person may not use now: another group of people, or only for a first order."""
    keys = {k for o in rows for k in o.get("groups") or []}; have = G.any_of(db, uid, keys) if keys else set()
    out = {o["id"] for o in rows if o.get("groups") and not have & set(o["groups"])}
    out |= {o["id"] for o in rows if o.get("onlyFor") and o["onlyFor"] != uid}      # a points code (shop_loyalty) is only for the person who spent them
    for kind in {o.get("for") or "shop" for o in rows if o.get("firstOnly")}:
        ids = _accounts(db, uid)
        if kind == "table":      # the first booking at that store
            old = set(db.scalars(select(S.ShopBooking.store_id).where(S.ShopBooking.user_id.in_(ids), S.ShopBooking.state.in_(("asked", "pay", "yes", "came", "missed")), S.ShopBooking.data["home"].as_string().is_(None)).distinct()))
            out |= {o["id"] for o in rows if o.get("firstOnly") and o.get("for") == "table" and (o.get("scope") or {}).get("store") in old}; continue
        old = db.scalar(select(P.id).join(O, O.id == P.order_id).where(O.buyer_id.in_(ids), P.state.not_in(GONE)).limit(1)) if kind == "shop" else db.scalar(select(L.LiftOrder.id).where(L.LiftOrder.person_id.in_(ids), L.LiftOrder.state.in_(("booked", "here", "riding", "done"))).limit(1))
        if old: out |= {o["id"] for o in rows if o.get("firstOnly") and (o.get("for") or "shop") == kind}
    from .walk_unlock import locked; out |= locked(db, uid, rows)      # next phase #24: arrive offers stay shut until the person came to the store
    return out


# ---------------------------------------------------------------- LoopVib's fee of a lift
def lift_off(db: Session, u: M.User, service: str, state: str | None, district: str | None, fee: int, code: str | None = None, hold: bool = False, at: tuple | None = None) -> tuple[int, str | None]:
    """(paise off our fee, the offer). A wrong code is an answer, never a silent full price. hold: the offer's row stays locked until the lift is saved, so the last use and the last rupee are given once."""
    from .shop_pay import zone_at
    code = (code or "").strip().upper() or None
    if not B.on(db, u, "shopOffers"):
        if code: raise HTTPException(409, "This code doesn't work")
        return 0, None
    where = {k: v for k, v in {"person": u.id, "service": service, "state": state, "city": district, **zone_at(db, *(at or (None, None)))}.items() if v}
    rows = [o for o in B.offers(db, "lift") if (o["code"] == code if o["code"] else not code) and MO.fits(o["scope"], where)]
    if hold:
        for o in sorted(rows, key=lambda o: o["id"]): db.scalar(select(S.ShopOffer.id).where(S.ShopOffer.id == o["id"]).with_for_update())
        now = {o["id"]: o for o in B.offers(db, "lift")}; rows = [now[o["id"]] for o in rows if o["id"] in now]
    mine: dict[str, int] = {}
    for i, _ in _lift_rows(db, [o["id"] for o in rows], F.who_id == u.id): mine[i] = mine.get(i, 0) + 1
    rows = [o for o in rows if o["left"] is None or o["left"] > 0]; no = not_for(db, u.id, rows)
    used = {o["id"] for o in rows if (n := B.per_person(o, o["code"])) and mine.get(o["id"], 0) >= n}
    best = max(((min(MO.offer_off(o, fee, where, M.now_ms()), fee, o["room"] if o["room"] is not None else fee), o["id"]) for o in rows if o["id"] not in no | used and fee >= (o.get("leastOrder") or 0)), default=(0, None))
    if code and not best[0]: raise HTTPException(409, "You have already used this code" if used else "This code doesn't work")
    return best if best[0] else (0, None)


# ---------------------------------------------------------------- an offer that a store pays a part of
def asked(db: Session, sid: str) -> list[dict]:
    """LoopVib's shared offers this store was asked about, with its own answer. None is given away in its name before it says yes."""
    now = M.now_ms(); out = []
    for o in db.scalars(select(S.ShopOffer).where(S.ShopOffer.store_id.is_(None), S.ShopOffer.state == "live", or_(S.ShopOffer.until_at.is_(None), S.ShopOffer.until_at > now), S.ShopOffer.rule["storeBps"].as_integer() > 0).order_by(S.ShopOffer.at.desc()).limit(500)):
        if sid in ((o.rule.get("scope") or {}).get("store") or []): out.append({"id": o.id, "name": o.name, "text": o.text, "code": o.code, "from": o.from_at, "until": o.until_at, "rule": {k: o.rule.get(k) for k in ("amount", "bps", "most", "leastOrder") if o.rule.get(k)}, "storeBps": o.rule["storeBps"], "yes": ((o.rule.get("said") or {}).get(sid) or [None])[0]})
    return out

def shared(db: Session, u: M.User, sid: str, oid: str, yes: bool) -> None:
    """The store says yes or no to its part. A no counts from the next order; orders that were made keep what they were made with."""
    o = db.get(S.ShopOffer, oid, with_for_update=True, populate_existing=True)
    if not o or o.store_id or o.state != "live" or not o.rule.get("storeBps") or sid not in ((o.rule.get("scope") or {}).get("store") or []): raise HTTPException(404, "Not found")
    o.rule = {**o.rule, "said": {**(o.rule.get("said") or {}), sid: [yes, M.now_ms()]}}; audit(db, u.handle, "shop.offer.share", f"{oid} {sid} {'yes' if yes else 'no'}")

def tell_shared(db: Session, o) -> None:
    if o.rule.get("storeBps"):
        for s in db.scalars(select(S.ShopStore).where(S.ShopStore.id.in_(o.rule["scope"]["store"]))): B.tell(db, s.owner_id, "LoopVib asks your store", f"{o.name}: your store gives {o.rule['storeBps'] / 100:g}% of the discount. Say yes or no", "ShopStoreOffers", s.id)


# ---------------------------------------------------------------- uses a person should look at. Nothing is blocked by itself
def signs(db: Session, oid: str) -> list[list]:
    """What looks strange in the newest 500 orders with this offer, as [what, "", how many or who]. No address and no number is shown."""
    rows = list(db.execute(select(P.id, P.state, P.store_id, P.seller_id, O.id, O.buyer_id, O.place).join(O, O.id == P.order_id).where((P.quote["offer"]["id"].as_string() == oid) | (P.quote["offer2"]["id"].as_string() == oid)).order_by(P.at.desc()).limit(500)))
    good = [r for r in rows if r[1] not in GONE and r[5]]; out = []
    if not rows: return out
    team = {(s, i) for s, i in db.execute(select(S.ShopStaff.store_id, S.ShopStaff.user_id).where(S.ShopStaff.store_id.in_({r[2] for r in rows})))} | {(r[2], r[3]) for r in rows}
    if n := len({r[4] for r in good if (r[2], r[5]) in team}): out.append(["Look: orders by people of the same store", "", n])
    who = {r[5] for r in good}; same = {frozenset(x) for i in list(who)[:200] if len(x := set(_accounts(db, i)) & who) > 1}
    if same: out.append(["Look: people with several accounts who used it with more than one", "", len(same)])
    doors: dict = {}
    for r in good:
        if (r[6] or {}).get("lat") is not None: doors.setdefault((round(r[6]["lat"], 4), round(r[6]["lng"], 4)), set()).add(r[5])
    if n := sum(len(x) >= 3 for x in doors.values()): out.append(["Look: doors where three or more people used it", "", n])
    off: dict = {}
    for r in rows:
        if r[1] in GONE and r[5]: off[r[5]] = off.get(r[5], 0) + 1
    if n := sum(x >= 3 for x in off.values()): out.append(["Look: people who called off three or more orders with it", "", n])
    return out


# ---------------------------------------------------------------- the one desk
STATE = {"waiting": "Asks for a yes", "live": "Runs", "paused": "Paused", "ended": "Ended", "refused": "No"}
def _rows(db: Session) -> list[dict]:
    from .shop_pay_desks import _words, money
    now = M.now_ms(); offers = list(db.scalars(select(S.ShopOffer).order_by(S.ShopOffer.at.desc()).limit(500))); off = given(db, [o.id for o in offers]); names = dict(db.execute(select(S.ShopStore.id, S.ShopStore.name).where(S.ShopStore.id.in_({o.store_id for o in offers if o.store_id}))).all()); out = []
    for o in offers:
        lift = (o.rule or {}).get("for") == "lift"; used = o.used + (len(_lift_rows(db, [o.id])) if lift else 0)
        out.append({"id": f"offer-{o.id}", "code": o.code or "", "name": o.name, "for": "Lift fee" if lift else f"Booking fee, {names.get(o.store_id, '')}" if (o.rule or {}).get("for") == "table" else names.get(o.store_id, "Shop"), "gives": (_words(o.rule) or "") + (" free delivery" if o.rule.get("freeDelivery") else ""), "used": used, "most": o.most_uses, "given": off.get(o.id, 0), "budget": o.rule.get("budget"), "state": "ended" if o.until_at and o.until_at <= now else o.state, "at": o.at, "text": o.text or ""})
    for ns, what in ((CP.NS, "Plans"), (CP.ADNS, "Ad credit")):
        for r in db.scalars(select(M.KV).where(M.KV.ns == ns)):
            v = r.value; st = "ended" if v.get("endedAt") or v["endAt"] <= now else "paused" if v.get("pausedAt") else "live"
            out.append({"id": f"{'plan' if ns == CP.NS else 'ads'}-{r.key}", "code": r.key, "name": r.key, "for": what, "gives": f"{v['percent']}%" if v.get("percent") else money(v["amount"])["paise"] and f"₹{v['amount'] / 100:g}", "used": v.get("paid", v.get("used", 0)), "most": v.get("max") or None, "given": v.get("given"), "budget": v.get("budget"), "state": st, "at": v["at"], "text": v.get("text") or ""})
    return sorted(out, key=lambda x: -x["at"])

@SA.desk("codes", "All codes", area="shop_money", group="Offers", part="shopOffers", by_place=False)
def _codes(db, a, q):
    rs = [r for r in _rows(db) if (not q.tab or r["state"] == q.tab) and (not q.q or q.q.lower() in f"{r['code']} {r['name']} {r['for']}".lower())]; n = int(q.after) if q.after.isdigit() else 0
    return {"head": ["Code or offer", "For", "Gives", "Used", "Given away", "Budget", "State"], "rows": [{"id": r["id"], "cells": [r["code"] or r["name"], r["for"], r["gives"], f"{r['used']} of {r['most']}" if r["most"] else r["used"], {"paise": r["given"]} if r["given"] is not None else "", {"paise": r["budget"]} if r["budget"] else "No limit", STATE[r["state"]]], "on": r["state"] == "live"} for r in rs[n:n + q.limit]],
            "next": str(n + q.limit) if len(rs) > n + q.limit else None, "tabs": [["", "All"], ["live", "Runs"], ["paused", "Paused"], ["ended", "Ended"]]}

@SA.one("codes")
def _code(db, a, rid):
    r = next((x for x in _rows(db) if x["id"] == rid), None)
    if not r: return None
    more = signs(db, r["id"][6:]) if r["id"].startswith("offer-") else []; tag = (db.get(S.ShopOffer, r["id"][6:]).rule or {}).get("tag") if r["id"].startswith("offer-") else None
    acts = [{"key": "pause", "name": "Pause"}] if r["state"] == "live" else [{"key": "go", "name": "Go on"}] if r["state"] == "paused" else []
    return {"title": r["code"] or r["name"], "tags": [STATE[r["state"]], r["for"]], "place": {}, "facts": [["Gives", "", r["gives"]], *([["What it is for", "", r["text"]]] if r["text"] else []), ["Used", "", r["used"]], ["At most", "", r["most"] or "No limit"], ["Given away", "", {"paise": r["given"] or 0}], ["Budget", "", {"paise": r["budget"]} if r["budget"] else "No limit"], ["To end it", "", "Offers" if r["id"].startswith("offer-") else "Finance, Coupons"], *([["Partner or campaign", "", tag]] if tag else []), *(more or [["Strange uses", "", "None seen"]])], "actions": acts}

@SA.act("codes")
def _code_act(db, a, rid, action, reason, v):
    """Paused: no new use. Who opened a payment page with it already pays the price they saw."""
    kind, _, key = rid.partition("-"); want = {"pause": "live", "go": "paused"}.get(action)
    if not want: raise HTTPException(422, "Pause it or let it go on")
    if kind == "offer":
        x = db.get(S.ShopOffer, key, with_for_update=True, populate_existing=True)
        if not x or x.state != want: raise HTTPException(409, "Somebody was here before you. Look again")
        x.state = "paused" if action == "pause" else "live"
    else:
        x = db.get(M.KV, (CP.NS if kind == "plan" else CP.ADNS, key), with_for_update=True, populate_existing=True) if kind in ("plan", "ads") else None
        if not x or x.value.get("endedAt") or bool(x.value.get("pausedAt")) != (want == "paused"): raise HTTPException(409, "Somebody was here before you. Look again")
        x.value = {**x.value, "pausedAt": M.now_ms() if action == "pause" else None}
    audit(db, a.handle, f"code.{action}", f"{rid}: {reason}"[:300]); return {"said": "Paused" if action == "pause" else "It runs again"}
