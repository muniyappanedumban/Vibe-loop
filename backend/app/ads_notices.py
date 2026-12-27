"""R90 payment notices for advertisers (owner docs ADV §14): in-app notices to the advertiser's owner when their ad money changes.
  - wallet topped up            routes_advertisers.on_topup_paid, once per order (a repeated webhook tells nobody twice)
  - low balance                 routes_ad_billing.after_spend (the advertiser's own threshold, at most once a day): not repeated here
  - campaign paused for money   once per pause, when a fixed-price campaign can't start for lack of balance or spend limit; a resume re-arms it
  - spend refunded              each refund finance makes. Finance's reason is an internal note and is NOT shown to the advertiser.
Notices only: nothing here moves money. Each is written in the caller's transaction, so a rolled-back change sends nothing."""
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from . import models as M, models_ads as A

NS = "adnote"


def _send(db: Session, adv_id: str, title: str, body: str) -> None:
    a = db.get(A.Advertiser, adv_id)
    if a: db.add(M.Notice(user_id=a.owner_id, kind="business", title=title, body=body[:300], route="Business"))


def _once(db: Session, key: str) -> bool:
    """True the first time for this key. One statement that never fails: two callers at once can't both send, and neither can break the
    caller's transaction with a duplicate key."""
    r = db.execute(insert(M.KV).values(ns=NS, key=key, value={"at": M.now_ms()}).on_conflict_do_nothing(index_elements=["ns", "key"]).returning(M.KV.key))
    return r.first() is not None


def paused_for_money(db: Session, c) -> None:
    if _once(db, f"paused:{c.id}"):
        from .models_ads import Advertiser
        from .notice_words import lang_of, say
        _send(db, c.advertiser_id, *say(db, "ads.paused", lang_of(db, o.owner_id if (o := db.get(Advertiser, c.advertiser_id)) else None), campaign=c.name, amount=f"₹{c.budget / 100:g}"))


def resumed(db: Session, c) -> None:
    db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == f"paused:{c.id}"))


def refunded(db: Session, c, amount: int) -> None:
    _send(db, c.advertiser_id, "Ad spend refunded", f"₹{amount / 100:g} returned to your ad wallet for “{c.name}”. It's in your wallet history.")
