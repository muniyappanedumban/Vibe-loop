"""Somebody who bought, sold or drove in the shop leaves. The money records stay without what only concerns the person; everything else goes.
Runs before the general rules of routes_trust (which delete carts, saved addresses, wishes, points, repeats, holds and driver rows, and unlink bookings, prints and jobs)."""
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session
from . import models_shop as S
from .models_shop_drivers import ShopJob as Job
from .models import Review, now_ms

def erase(db: Session, uid: str) -> None:
    from .shop_pay import closing; closing(db, uid)      # money left in a wallet is noted for staff to send back
    for h in db.scalars(select(S.ShopHold).where(S.ShopHold.user_id == uid, S.ShopHold.state == "held").order_by(S.ShopHold.stock_id).with_for_update()):      # what they held can be sold again
        db.execute(update(S.ShopStock).where(S.ShopStock.id == h.stock_id).values(held=S.ShopStock.held - h.qty)); h.state = "freed"
    mine = select(S.ShopOrder.id).where(S.ShopOrder.buyer_id == uid); parts = select(S.ShopOrderPart.id).where(S.ShopOrderPart.order_id.in_(mine))
    db.execute(update(S.ShopOrderPart).where(S.ShopOrderPart.order_id.in_(mine)).values(collect_code=None, door_code=None), execution_options={"synchronize_session": False})
    db.execute(update(S.ShopOrder).where(S.ShopOrder.buyer_id == uid).values(address=None, place={}, call_on_arrival=False, url=None))
    from .money_sending import erase as sending; sending(db, uid)      # their questions about payments, and a hold
    db.execute(update(S.ShopProblem).where(S.ShopProblem.buyer_id == uid).values(text="", media=[]))
    from .shop_book_more import leaving; leaving(db, uid)      # their tables, booking fees and places in a waiting line
    for who, why in ((S.ShopBooking.user_id == uid, None), (S.ShopBooking.store_id.in_(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid)), "The store closed")):      # the place is free again
        db.execute(update(S.ShopBooking).where(who, S.ShopBooking.state.in_(("asked", "pay", "yes", "search")), S.ShopBooking.from_at > now_ms()).values(state="cancelled", state_at=now_ms(), why=why, code=None), execution_options={"synchronize_session": False})
    db.execute(update(S.ShopBooking).where(S.ShopBooking.user_id == uid).values(code=None, note="", data={}))
    db.execute(update(S.ShopPrint).where(S.ShopPrint.user_id == uid, S.ShopPrint.state.in_(("asked", "accepted", "printed"))).values(state="cancelled", state_at=now_ms()))
    db.execute(update(S.ShopPrint).where(S.ShopPrint.user_id == uid).values(files=[], code=None, note="", data={}, ticket_hash=None, ticket_until=None, gone_at=now_ms()))      # the files themselves go with the person's other files
    db.execute(update(Job).where(or_(Job.buyer_id == uid, Job.order_ref.in_(parts))).values(to_enc=None, to_lat=None, to_lng=None, to_area="", code_enc=None, home=None), execution_options={"synchronize_session": False})
    db.execute(update(Job).where(Job.driver_id == uid).values(live=None))
    db.execute(update(Job).where(Job.sender_id == uid).values(from_addr="", from_lat=None, from_lng=None), execution_options={"synchronize_session": False})      # where their store was
    db.execute(update(Job).where(Job.driver_id == uid, Job.state == "taken").values(state="open", driver_id=None))      # not picked up yet: another driver can take it
    db.execute(update(S.ShopBanner).where(S.ShopBanner.person_id == uid).values(creative={}, change=None, words=[]))
    from .shop_store_reviews import forget; forget(db, select(Review.id).where(Review.author_id == uid))      # what their reviews said before
    rated = list(db.scalars(select(Review.target_id).where(Review.author_id == uid, Review.type == "product")))      # their reviews go, and their stars with them
    db.execute(delete(Review).where(Review.author_id == uid, Review.type == "product"), execution_options={"synchronize_session": False})
    from .shop_reviews import recount
    for pid in sorted(rated): recount(db, pid)
    from .shop_rewards import erase as friends; friends(db, uid)
    from .models import KV; db.execute(delete(KV).where(KV.ns == "shopquiet", KV.key.like(f"{uid}:%")))      # their choice about ringing orders
    from .shop_doors import erase as doors; doors(db, uid)      # where they came from
    from .shop_chat_order import erase as menus; menus(db, uid)      # the menu of their stores, and when a store's menu came to them
    stores = select(S.ShopStore.id).where(S.ShopStore.owner_id == uid)
    from .shop_trial import left; left(db, uid)      # test stores they could use, and the test of their own store
    db.execute(update(S.ShopItem).where(S.ShopItem.store_id.in_(stores), S.ShopItem.state != "blocked").values(state="hidden"), execution_options={"synchronize_session": False})
    db.execute(update(S.ShopStore).where(S.ShopStore.owner_id == uid).values(state="closed", about="", logo=None, banner=None, address="", pin="", town="", district="", lat=None, lng=None, hours={}, site_url=None, app_url=None, settings={}))
    from .shop_bids import erase as bids; bids(db, uid)      # their bids, and the live bids of their own stores
    from .shop_supply import erase as supply; supply(db, uid)      # a store's suppliers, their papers and files
    from .shop_street import erase as street; street(db, uid)      # delivery runs of their street
    from .shop_pantry import erase as pantry; pantry(db, uid)
    from .models_food import SpecialDay as Day
    db.execute(update(Day).where(Day.store_id.in_(stores)).values(state="gone", name="", data={}, by_id=None), execution_options={"synchronize_session": False}); db.execute(update(Day).where(Day.by_id == uid).values(by_id=None), execution_options={"synchronize_session": False})      # special days of their stores, and who wrote one
    from .shop_brands import erase as brands; brands(db, uid)      # papers of a brand
    from .shop_problems import erase as problems; problems(db, uid)      # staff's notes about their orders, lifts and visits
    from .shop_price_many import erase as prices; prices(db, uid)      # the last change of all their prices
    from .shop_agreements import erase as agreements; agreements(db, uid)      # what was not agreed goes; what was stays without the person
    from .shop_banners import erase as banners; banners(db, uid)      # their banners stop; the days and the price stay as a money record

def copy(db: Session, uid: str) -> list[dict]:
    """The person's saved addresses, opened, for their own copy of their data."""
    from .crypto_store import decrypt
    return [{"id": a.id, "label": a.label, "address": decrypt(a.body)} for a in db.scalars(select(S.ShopAddress).where(S.ShopAddress.user_id == uid))]
