"""R90 payment notices for advertisers (owner docs ADV §14): in-app notices to the advertiser's owner when their ad money changes.
  - wallet topped up            (already in routes_advertisers.on_topup_paid)
  - low wallet balance          once each time the balance falls under the admin's threshold, ads policy "lowBalanceNotice"
                                (paise; 0 = off, the default); armed again by the next top-up
  - campaign paused for money   once per campaign, when a fixed-price campaign can't start for lack of balance or spend limit
  - spend refunded              each refund finance makes
Notices only: nothing here moves money. Each is written in the caller's transaction, so a rolled-back change sends nothing."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A

NS = "adnote"


def _owner(db: Session, adv_id: str) -> str | None:
    a = db.get(A.Advertiser, adv_id); return a.owner_id if a else None


def _send(db: Session, adv_id: str, title: str, body: str) -> None:
    uid = _owner(db, adv_id)
    if uid: db.add(M.Notice(user_id=uid, kind="business", title=title, body=body[:300], route="Business"))


def _once(db: Session, key: str) -> bool:
    """True the first time for this key (the row is the record that it was sent). One statement that never fails: two paid views at once
    can't both send, and neither can break the spend's transaction with a duplicate key."""
    from sqlalchemy.dialects.postgresql import insert
    r = db.execute(insert(M.KV).values(ns=NS, key=key, value={"at": M.now_ms()}).on_conflict_do_nothing(index_elements=["ns", "key"]).returning(M.KV.key))
    return r.first() is not None


def after_spend(db: Session, adv_id: str, threshold: int) -> None:
    if not threshold or threshold <= 0 or db.scalar(select(M.KV.key).where(M.KV.ns == NS, M.KV.key == f"low:{adv_id}")) is not None: return
    from .routes_advertisers import wallet
    left = wallet(db, adv_id)
    if left < threshold and _once(db, f"low:{adv_id}"):
        _send(db, adv_id, "Ad wallet running low", f"₹{max(left, 0) / 100:g} left. Top up so your campaigns keep running.")


def after_topup(db: Session, adv_id: str) -> None:
    from sqlalchemy import delete
    db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == f"low:{adv_id}"))


def paused_for_money(db: Session, c) -> None:
    if _once(db, f"paused:{c.id}"):
        _send(db, c.advertiser_id, "Campaign paused: add money", f"“{c.name}” couldn't start: the wallet (or your monthly spend limit) doesn't cover ₹{c.budget / 100:g}. Top up, then resume it.")


def refunded(db: Session, c, amount: int, reason: str) -> None:
    _send(db, c.advertiser_id, "Ad spend refunded", f"₹{amount / 100:g} returned to your ad wallet for “{c.name}”: {reason}")
