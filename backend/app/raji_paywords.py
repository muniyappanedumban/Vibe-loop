"""What RAJI may say about payments (owner, 17 Dec, REST_23 section Z2): it never names a price, plan, fee or pay page whose kind of payment isn't switched on for this
person. It then says only that this isn't open now. Receipts, refunds and what the person already paid may always be explained.

The one place that decides is money_pauses.shown(db, u, kind) (vibeloop5); this file only reads it. Where that function isn't there yet, nothing changes.
tidy(db, u, text) works on every answer that comes from a help page, a source or a model: a sentence about a kind that is off is left out, the rest stays."""
import re
from sqlalchemy.orm import Session
from . import models as M

CLOSED = "This isn't open right now."
KINDS = [      # kind of payment, words that name it. Only words about buying: "plan my day" or a festival plan is no price.
    ("join_fee", r"\bverification amounts?\b|\bjoining fees?\b|\bfee to join\b"), ("join_second", r"\bfee (?:of|for) (?:another|a second|your second) account\b"), ("edition_fee", r"\b(?:creator|brand) edition\b"),
    ("rji", r"\braji plans?\b"), ("subscription", r"\b(?:paid|monthly|yearly|premium|free|loopvib|your|our|this|that|a|the|which|any|higher|bigger|advanced|these|those|all|every|other|another) plans?\b(?! (?:of|for) (?:the|my|your) (?:day|week|trip|event|festival))|\bopen plans\b|\bplans (?:page|and prices)\b|\bsubscri\w+|\bupgrad\w+|\bpremium\b|\brenew\w*|प्लान|सदस्यता"),
    ("membership", r"\bmemberships?\b|\bpaid members?\b"), ("tip", r"\b(?:send|give|leave|get|receive)\b.{0,16}\btips?\b|\btip jar\b"), ("gift", r"\b(?:buy|send|paid)\b.{0,16}\bgifts?\b"),
    ("ad_topup", r"\btop.?ups?\b|\badd money\b|\bad (?:wallet|credits?|budget)\b"), ("service", r"\b(?:verification|badge|check(?:ing)?) (?:fee|price|costs?)\b|\bpaid badge\b"),
    ("ticket", r"\b(?:buy|paid)\b.{0,16}\btickets?\b|\bticket price\b"), ("coaching", r"\bpaid (?:coaching|session|class)\b"), ("lift_fee", r"\blift fee\b")]
WORDS = [(k, re.compile(rx, re.I)) for k, rx in KINDS]
AMOUNT = re.compile(r"(?:₹|\brs\.?|\binr)\s?\d|\b\d[\d,]*\s?(?:rupees|रुपये)", re.I)
ALWAYS = re.compile(r"\brefund\w*|\breceipts?\b|\binvoices?\b|\bmoney back\b|\byou (?:have )?(?:already )?paid\b|\balready paid\b|\bwas (?:charged|taken)\b|\bcancel\w*|\bpayment (?:failed|is being checked|went through)\b|रिफंड|रसीद", re.I)
PAGES = {"Subscription": "subscription", "RjiPlans": "rji", "ShopPlans": "shop_fee", "CallPlanNew": "subscription", "BizWallet": "ad_topup", "AdWallet": "ad_topup", "JoinFee": "join_fee"}


def part(module: str, name: str):
    """A function of a part that is joined at another time (the joining fee, the bills, payments shown); None while it isn't there."""
    import importlib, importlib.util
    return getattr(importlib.import_module(f"app.{module}"), name, None) if importlib.util.find_spec(f"app.{module}") else None

def shown(db: Session, u: M.User | None, kind: str) -> bool:
    ask = part("money_pauses", "shown"); return ask is None or ask(db, u, kind) is True      # before that part is there: as today

def _off(db: Session, u, seen: dict, kind: str) -> bool:
    if kind not in seen: seen[kind] = not shown(db, u, kind)
    return seen[kind]

def tidy(db: Session, u: M.User | None, text: str | None, ours: bool = True) -> str | None:
    """`text` without the sentences about a kind of payment that is off. ours: an amount without any other word is taken for a price of ours (a help page, not somebody's sum)."""
    if not text: return text
    seen: dict = {}; keep = []; cut = False
    for s in re.split(r"(?<=[.!?।])\s+|(?<=\n)", text):
        bad = not ALWAYS.search(s) and (any(rx.search(s) and _off(db, u, seen, k) for k, rx in WORDS) or (ours and AMOUNT.search(s) and not any(rx.search(s) for _, rx in WORDS) and _off(db, u, seen, "subscription")))
        cut = cut or bad
        if not bad: keep.append(s)
    if not cut: return text
    left = " ".join(x.strip() for x in keep if x.strip()); return left if len(left) >= 12 else CLOSED

def may_open(db: Session, u: M.User | None, route: str | None) -> bool:
    k = PAGES.get(route or ""); return k is None or shown(db, u, k)

def answer(db: Session, u: M.User | None, a: dict) -> dict:
    """One answer of RAJI on its way out: the words, the words of its sources and its button."""
    out = {**a}
    for k in ("say", "answer", "text"):
        if isinstance(out.get(k), str): out[k] = tidy(db, u, out[k])
    if out.get("sources"): out["sources"] = [{**x, **({"says": tidy(db, u, x["says"])} if x.get("says") else {})} if isinstance(x, dict) else x for x in out["sources"]]
    if isinstance(out.get("open"), str) and not may_open(db, u, out["open"]): out["open"] = None
    if out.get("actions"): out["actions"] = [x for x in out["actions"] if may_open(db, u, x.get("route"))]
    return out
