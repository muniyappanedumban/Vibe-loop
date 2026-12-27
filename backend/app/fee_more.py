"""More ways to write a fee (owner's list, 27 Dec, section 12; switch feeMore, OFF). The table, the desks and the calculation stay the shop's one: shop_fee_rules, Shop, Plans and fees, shop_money.quote.
What a rule may say more:
  for whom   how it is paid (payWay), the kind of account (account)
  how much   a minute, a guest, a piece, each with some free; price steps, hours and days also for delivery people and for lifts
  which      a priority (rank): the higher one counts, then the closest, then the newer. "Not together with": of two such fees only the one with the higher priority is taken
  words      its own name on the bill, and whether it comes back when the person cancels
  new fees   convenience (LoopVib's, by the way of paying), pickup (the store's, for collecting; also with shopPickupPlan), cancel_fee (cancel_rules.py)
While the switch is OFF a rule that uses any of this doesn't count, so every price is as before; it is kept and counts again when the switch is on. An order keeps the price it was made with."""
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_money as MO
from .config_resolver import BASE
from .feature_registry import META

KEY = "feeMore"
SA.PARTS.setdefault(KEY, ("More kinds of fees", "Fees by way of paying, account, minute, guest or piece, with a priority, an own name and fees that don't go together.", "Extras"))
BASE["features"].setdefault(KEY, False); META.setdefault(KEY, ("core", "vibeloop15", "high", []))      # also for lifts, which work without the shop
NEW = MO.MORE; SCOPE = ("payWay", "account"); FIELDS = ("perMinute", "freeMinutes", "perGuest", "freeGuests", "perItem", "freeItems", "rank", "notWith", "refundable", "name"); TIME = ("steps", "hours", "days")
PAY = ("upi", "cards", "cash", "seller_upi", "gift"); ACCOUNT = ("general", "professional", "organisation", "verified")

def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "feeMore") is True

def uses(kind: str, rule: dict) -> bool:
    """Does this rule say something only this part understands? A banner package always had a name."""
    sc = rule.get("scope") or {}; early = kind in MO.LIFT or sc.get("side") == "driver"
    return kind in NEW or any(rule.get(k) is not None for k in FIELDS if k != "name" or kind != "banner") or any(k in sc for k in SCOPE) or early and any(rule.get(k) is not None for k in TIME)

def plain(db: Session, rows: list) -> list:
    """The rows that count now (shop_base.fee_rules)."""
    more = [r for r in rows if uses(r.kind, r.rule)]
    return rows if not more or on(db) else [r for r in rows if r not in more]

def accounts(db: Session, u: M.User | None) -> list[str] | None:
    """general, professional or organisation, and verified: read only while some rule may ask for it."""
    if u is None or not on(db): return None
    from .ad_pricing import account_types
    return account_types(db, u)

def who(db: Session, u: M.User | None, rules: list[dict], pay: str | None) -> dict:
    """What a price also looks at. Nothing while no rule asks."""
    ask = {k for r in rules for k in SCOPE if k in (r.get("scope") or {})}
    return ({"payWay": pay} if pay in PAY and "payWay" in ask else {}) | ({"account": a} if "account" in ask and (a := accounts(db, u)) else {})

def stays(lines: list[dict]) -> dict: return {"stays": True} if any(l.get("stays") and l["gross"] for l in lines) else {}


# ---------------------------------------------------------------- the desks (shop_pay_desks.py asks here)
MORE = {"perMinute": ("For each minute", "paise"), "freeMinutes": ("Minutes included", "number"), "perGuest": ("For each guest", "paise"), "freeGuests": ("Guests included", "number"), "perItem": ("For each piece", "paise"), "freeItems": ("Pieces included", "number"),
        "rank": ("Priority, 0 to 1000. The higher one counts first; empty: the closest place or group", "number")}
FOR = (("payWay", "Ways to pay (upi, cards, cash)"), ("account", "Kinds of account (general, professional, organisation, verified)"))

def fields(db: Session, side: str, texts) -> list[dict]:
    """The fields the desk shows more. texts: the ones for steps, hours and days, which delivery people's and lift fees get only with this part."""
    if not on(db): return []
    from .shop_papers import FEES
    f = [{"key": "name", "name": "Its name on the bill", "note": "Empty: the usual name", "kind": "text", "value": None}, *({"key": k, "name": n, "kind": t, "value": None} for k, (n, t) in MORE.items()), *([{"key": k, "name": n, "note": t, "kind": "text", "value": None} for k, n, t in texts] if side != "store" else []),
         {"key": "keep", "name": "It stays when the person cancels", "note": "Said before paying", "kind": "switch", "value": False}]
    if side == "store": f.append({"key": "notWith", "name": "Not together with", "note": "The fee with the higher priority is taken. With commas: " + ", ".join(f"{k} ({FEES[k]})" for k in KINDS), "kind": "text", "value": None})
    return [*f, *({"key": f"for_{k}", "name": n, "note": "Empty: everyone. Several with commas", "kind": "text", "value": None} for k, n in FOR if side != "driver" and (k != "payWay" or side == "store"))]
KINDS = ("buyer_fee", "convenience", "packing", "pickup", "delivery", "courier", "night", "festival", "weather", "demand")      # the ones a buyer sees together

def _list(v, name: str, may) -> list[str]:
    out = [x for x in (y.strip() for y in str(v or "").split(",")) if x]
    if bad := [x for x in out if x not in may]: raise HTTPException(422, f"{name}: {bad[0][:30]} is not in the list")
    return out

def read(db: Session, side: str, v: dict, number) -> tuple[dict, dict]:
    """(more of the rule, more of the scope) from the form."""
    if not on(db): return {}, {}
    out = {k: n for k, (name, _t) in MORE.items() if (n := number(v.get(k), name)) is not None}; sc = {}
    if t := str(v.get("name") or "").strip(): out["name"] = t
    if v.get("keep") is True: out["refundable"] = False
    if side == "store" and (x := _list(v.get("notWith"), "Not together with", KINDS)): out["notWith"] = x
    if side == "store" and (x := _list(v.get("for_payWay"), "Ways to pay", PAY)): sc["payWay"] = x
    if side != "driver" and (x := _list(v.get("for_account"), "Kinds of account", ACCOUNT)): sc["account"] = x
    if v.get("kind") == "sale_fee" and "payWay" in sc: raise HTTPException(422, "The fee on sales can't depend on how the buyer pays")
    return out, sc

def facts(rule: dict, money) -> list:
    from .shop_papers import FEES
    return [*([["Its name on the bill", "", rule["name"]]] if rule.get("name") else []), *([n.split(".")[0], "", money(rule[k]) if t == "paise" else rule[k]] for k, (n, t) in MORE.items() if rule.get(k) is not None),
            *([["When the person cancels", "", "It stays"]] if rule.get("refundable") is False else []), *([["Not together with", "", ", ".join(FEES.get(k, k) for k in rule["notWith"])]] if rule.get("notWith") else [])]
