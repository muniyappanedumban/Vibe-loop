"""Is each kind of payment ready (owner, 26 Dec: "once I enable payment immediately needs works all correctly")? One answer for each kind in money_pauses.NAMES, read from where it is kept; nothing is stored here and no price is made up.
  price   set | missing | theirs (the creator, the shop or the person names it; there is nothing for us to type)
  needs   the switches of the part itself that are still OFF, by plain name. The main switches of payments aren't in it: the one tap opens them (pay_live.activate)
A kind LoopVib prices and nobody priced stays hidden for people (money_pauses.public) until a price is typed."""
from sqlalchemy import exists, literal, or_, select, tuple_, union_all
from sqlalchemy.orm import Session
from . import models as M

# the part a kind belongs to: without these switches nobody gets as far as paying
PART = {"membership": ("earn",), "gift": ("earn",), "product": ("store",), "shop": ("ads", "bizPay"), "tip": ("tips",), "ad_topup": ("ads",), "coaching": ("creatorSales", "tips"), "ticket": ("live", "scheduledLive", "liveTickets", "tips"),
        "shop_order": ("shop", "shopUpi"), "shop_fee": ("shop",), "shop_wallet": ("shopWallet",), "shop_banner": ("shopFeatured",), "lift_fee": ("lift",), "booking": ("servicePay",), "brief": ("ads", "partnerships"), "rji": ("rji",),
        "myday": ("myDay",), "early": ("earlyAccess", "tips"), "apply_fee": ("leadForms",), "join_fee": ("joinFee",), "join_second": ("joinSecond",), "edition_fee": ("joinEditions",), "cater_fee": ("shop", "catering", "cateringFees")}
JOIN = {"join_fee": ("join",), "join_second": ("second",), "edition_fee": ("creator", "brand")}
CATER = ("cater_join_business", "cater_join_owner", "cater_join_staff", "cater_join_chef", "cater_join_server", "cater_join_temp", "cater_renew", "cater_verify")      # catering_money.py: a price in the join section, or a cater_* fee rule


KEPT = (("rji", "plans"), ("myday", "config"), ("leads", "settings"), ("money", "early_access"))

class _Rows:
    """The settings already read, for the parts' own readers (they ask db.get)."""
    def __init__(self, rows: dict): self.rows = rows
    def get(self, _model, key, **_): return self.rows.get(tuple(key))

def priced(db: Session) -> dict[str, bool]:
    """Only the kinds LoopVib prices: is there a price somebody saved in admin, above nought?"""
    from . import early_access as EA, join_fee as J, lead_billing as LB, my_day as MD, price_book as PB
    from .models_earn import GiftItem
    from .models_shop import ShopFeeRule as F, ShopPlan
    # the start of every app asks this: four reads in all, and nothing remembered, so a price counts the moment it is saved
    kv = {(r.ns, r.key): r for r in db.scalars(select(M.KV).where(or_(M.KV.ns == "priceRules", tuple_(M.KV.ns, M.KV.key).in_(KEPT))))}; at = _Rows(kv); own = {k for ns, k in kv if ns == "priceRules"}
    book = {c for c, in db.execute(union_all(select(PB.PriceItem.code).where(PB.PriceItem.active.is_(True), PB.PriceItem.price > 0), select(literal("#gift")).where(exists().where(GiftItem.active.is_(True), GiftItem.price > 0)),
                                             select(literal("#plan")).where(exists().where(ShopPlan.active.is_(True), ShopPlan.price > 0))))}
    fees: dict[str, bool] = {}
    for f in db.scalars(select(F).where(F.until_at.is_(None))): fees[f.kind] = fees.get(f.kind, False) or bool((f.rule or {}).get("amount") or (f.rule or {}).get("bps"))
    r = kv.get(("rji", "plans")); raji = r.value if r and isinstance(r.value, dict) else {}      # the numbers in the code are examples, not the owner's prices
    day = MD.config(at); bill = LB.settings(at)["billing"]
    return {"subscription": any(isinstance(n, int) and n > 0 for p in db.scalars(select(M.Plan).where(M.Plan.active.is_(True))) for n in [(p.prices or {}).get("IN")]),
            "gift": "#gift" in book, "service": any(not c.startswith(("join.", "#")) for c in book),
            "rji": any((v or {}).get("on") is not False and ((v or {}).get("month") or (v or {}).get("quarter") or (v or {}).get("year")) for v in raji.values()),
            "myday": bool(day["plan"]["on"] and (day["plan"]["month"] or day["plan"].get("quarter") or day["plan"]["year"])) or any(x["access"] == "paid" and x["price"] for x in day["parts"].values()),
            "early": bool(EA.settings(at)["pricePaise"]) or "early:drop" in own, "apply_fee": bool(bill["applyFeeOn"] and bill["applyFeePaise"]),
            "shop_fee": "#plan" in book, "shop_banner": fees.get("banner", False), "lift_fee": any(fees.get(k) for k in ("lift_person", "lift_driver", "lift_open")),
            **{k: any(J.CODE[x] in book or J.CODE[x] in own for x in v) for k, v in JOIN.items()},
            "cater_fee": any(J.CODE.get(x) in book or J.CODE.get(x) in own for x in CATER) or any(v for k, v in fees.items() if k.startswith("cater_"))}

def hidden(db: Session) -> set[str]:
    """Kinds without a price: no person is shown them."""
    return {k for k, ok in priced(db).items() if not ok}

def _on(db: Session, k: str) -> bool:
    from .money_pauses import _f
    return _f(db, None, k)

def keys_for(db: Session, kinds: list[str]) -> list[str]:
    """Everything that has to be on for these parts, with what each needs. 409 with the reason when one may not be opened from here."""
    from fastapi import HTTPException
    from .turn_on import plan
    out: list[str] = []
    for k in dict.fromkeys(x for kind in kinds for x in PART.get(kind, ())):
        p = plan(db, k)
        if p["stop"]: raise HTTPException(409, p["stop"])
        out += [] if p["on"] else p["all"]
    return list(dict.fromkeys(out))

def _held(db: Session, need: list[str]) -> str | None:
    """The lines of "Before the shop opens" that aren't done yet: routes_config refuses these switches until then (shop_opening.refuse)."""
    from .shop_opening import LINES, waits
    from .turn_on import plan
    w = dict.fromkeys(x for s in need if any(s in v[3] for v in LINES.values()) or s == "shop" for k in plan(db, s)["all"] for x in waits(db, k))
    return f"Before the shop opens these come first: {', '.join(w)}" if w else None

def table(db: Session) -> list[dict]:
    """The list on the Payments page: what every kind has, and in plain words what is still missing."""
    from . import money_pauses as MP, pay_direct as PD
    from .billing_rules import route_for
    from .providers.adapters import ADAPTERS
    from .routes_money import usable
    from .sales_report import PRICE_AT
    from .turn_on import plan
    from .join_fee import missing as words
    from .join_fee import CODE; from .price_book import PriceItem as PI
    drafts = {i.code for i in db.scalars(select(PI).where(PI.draft.is_not(None))) if (i.draft or {}).get("price") or (i.draft or {}).get("active")}      # typed, and not live before a second person says yes
    typed = lambda k: any(CODE[x] in drafts for x in JOIN[k]) if k in JOIN else k == "service" and any(not c.startswith("join.") for c in drafts)      # noqa: E731
    from .config_resolver import resolve
    live = resolve(db)["screens"].get("Live") is True; legal = bool(words(db)); has = priced(db); upi, sw = bool(PD._kv(db, "direct").get("upiId")), _on(db, "payDirectUpi"); gate = any(usable(db, p) for p in ADAPTERS); out = []
    for k, name in MP.NAMES.items():
        price = "theirs" if k not in has else "set" if has[k] else "missing"; m = PD._kv(db, "modes").get(k, "gateway"); need = [{"key": s, "name": plan(db, s)["name"]} for s in PART.get(k, ()) if not _on(db, s)]
        own_way = _on(db, f"pay_{k}"); store = route_for(db, k) == "store"
        block = legal and k in JOIN and "The refund and plan texts are not published yet (Company and legal)" or (k == "ticket" and not live and "The Live page of the app is off: switch it on in Screen switches" or None) or _held(db, [x["key"] for x in need])
        miss = [*([block] if block else []), *(["Price typed. It counts when a second person publishes it" if typed(k) else "Price missing"] if price == "missing" else []), *(["Switched off in this list"] if not own_way else []), *([f"{' and '.join(x['name'] for x in need)} {'is' if len(need) == 1 else 'are'} off"] if need else []),
                *(["Sold through the app store"] if store else []), *([] if m == "seller" or upi or gate else ["No UPI ID and no payment company"])]
        out.append({"kind": k, "name": name, "price": price, "priceBy": PRICE_AT[k][0], "page": PRICE_AT[k][1], "on": own_way, "needs": need, "way": m, "upi": upi and sw and m == "direct", "canUpi": upi, "gateway": gate, "blocked": block, "open": price != "missing" and not need and not block and MP.shown(db, None, k), "missing": miss})
    return out
