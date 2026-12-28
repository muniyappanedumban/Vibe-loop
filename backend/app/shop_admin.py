"""The Shop desks of the admin (owner 16 Dec, plan .coord/SHOP_PLAN.md): one page, one way in, one set of checks. Everything starts OFF.

Other shop modules add a desk by registering a reader; nothing else has to be written in the admin:

    from . import shop_admin as SA
    @SA.desk("sellers", "Sellers", area="shop_stores")
    def sellers(db, a, q: SA.Ask): return {"head": [...], "rows": [{"id": "st_1", "cells": [...], "on": True}], "next": None}
    @SA.one("sellers")      -> {"title", "tags": [], "place": {"state": "TN", "district": "TN:dharmapuri"}, "table": {"head", "rows"}, "facts": [[name, note, value]], "actions": [{"key": "yes", "name": "Yes, open the shop"}]}
    @SA.act("sellers")      def f(db, a, rid, action, reason, values) -> {"said": "Opened"}      (don't commit, don't audit: done here)
    @SA.save("sellers")     def f(db, a, values) -> None      for "settings": [{"key", "name", "note", "kind": "switch|paise|number|text|choice", "value", "locked": bool, "choices": []}] in the reader's answer
    @SA.tile                def f(db, a, where) -> {"name", "value", "note", "desk"} or None      a number on the first page

Checked here, for every desk: the staff right of its area, the person's states and cities (a desk must use q.where, see Where), a written reason,
and a line in the history. A desk nobody registered is not shown. While `shop` is OFF only the desks that prepare the opening are shown, and those that
still hold somebody's order or money (busy=...).

Where a part is open:   open_at(db, "shopQuick", state, district, store)   one rule per India, state, district or store; the closest one wins.
The quick, normal, food, parcel, print and ride services are closed in a place until somebody opens them; the other parts follow their switch there.
May this person use a part:  on(db, u, "shopRewards")      master switch + part + Features rules (plan, place, person, app or web).
"""
import dataclasses, re
from typing import Callable
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import and_, false, not_, or_, select
from sqlalchemy.orm import Session
from . import models as M, shop_roles
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .geo_india import GeoDistrict, GeoState, ensure_seed
from .kvutil import kv_lock
from .perms import perm, user_perms
from .routes_roles import _stepup, owner_only
from .security import audit

router = APIRouter(tags=["shop-admin"])
MASTER = "shop"
# key -> (name, what people notice, group). One list: the app, the web, the server and the admin use these names.
PARTS: dict[str, tuple[str, str, str]] = {
    "shopQuick": ("Quick delivery", "Buyers see Quick when the store is open, has it, and somebody can bring it.", "Ways to deliver"),
    "shopNormal": ("Normal delivery", "Buyers choose a day and a time.", "Ways to deliver"),
    "shopSelfPickup": ("Collect from the store", "Buyers collect the order themselves.", "Ways to deliver"),
    "shopFood": ("Home food", "Home cooks and cloud kitchens sell food.", "Ways to deliver"),
    "shopParcels": ("Parcels", "People send a parcel with a delivery person.", "Ways to deliver"),
    "shopPrint": ("Printing and Xerox", "People send a file and collect the pages. The file is deleted after that.", "Ways to deliver"),
    "shopRide": ("NXA Ride", "Nothing is behind it yet: Nxa Ride opens from the page of our own apps.", "Ways to deliver"),
    "shopOnLoopvib": ("Order on LoopVib", "Buyers pay and follow the order here.", "Who takes the order"),
    "shopLinks": ("Order on the store's own website or app", "We open the store's page. The store takes the money and delivers.", "Who takes the order"),
    "shopToStore": ("Order straight from the store", "The order goes to the store in a chat. The store takes the money.", "Who takes the order"),
    "shopBookings": ("Bookings", "Book a table, a room or a visit, with a QR ticket.", "Ways to buy"),
    "shopHome": ("Home services", "People find somebody who helps at home, cooks at their home or shows them a place.", "Home services"),
    "shopHomeHelp": ("Home helpers", "Cleaning, dishes, washing and more, at the person's home.", "Home services"),
    "shopHomeCook": ("Home cooks", "Somebody cooks at the person's home.", "Home services"),
    "shopHomeGuide": ("Tour guides", "Somebody shows a city, a temple or nature.", "Home services"),
    "shopHomeOffers": ("Talk about the price", "The customer and the helper offer each other a price.", "Home services"),
    "shopHomeDates": ("Several days in one booking", "Every day, some days, a week or a month. The person chooses each day.", "Home services"),
    "shopHomeGate": ("Gate pass", "The resident makes a pass with a code for the guard.", "Home services"),
    "shopHomeMore": ("More time", "One more hour on the day, when both say yes.", "Home services"),
    "shopHomeTips": ("Thank-you", "The customer may note a tip they gave.", "Home services"),
    "shopHomeWish": ("Woman or man, a wish", "A wish changes the order of the list. Nobody is hidden.", "Home services"),
    "shopHomeNow": ("Somebody now", "People see helpers who can begin within the hour.", "Home services"),
    "shopHomeAny": ("Find somebody for me", "LoopVib asks the nearest helpers. The person says the most they pay.", "Home services"),
    "shopHomeSwap": ("Another helper when one can't come", "The same visit looks for another helper at once, at the same price.", "Home services"),
    "shopHomeFar": ("Outside the usual distance", "Helpers may come from farther away. The way there and back is shown before booking.", "Home services"),
    "shopHomeCosts": ("Costs on the way", "Bus, taxi or parking, only after the customer says yes.", "Home services"),
    "shopHomeErrands": ("Shopping for the customer", "The helper buys what is on the list, up to the agreed amount, with a receipt.", "Home services"),
    "shopHomePharmacy": ("Medicine without a prescription", "The helper may bring simple medicine from a pharmacy. Ask a lawyer first.", "Home services"),
    "shopHomePause": ("Pause the work", "The helper can note a break during the visit.", "Home services"),
    "shopRepeat": ("Order every day or week", "The same order comes again. When off, running ones finish and no new one starts.", "Ways to buy"),
    "shopLater": ("Order for later", "Choose a day for the order.", "Ways to buy"),
    "shopSlots": ("Delivery slots", "Orders for later choose one of the slots set under All times (Grocery).", "Ways to buy"),
    "shopCartRemind": ("Cart reminder", "Once, for a cart left waiting, only to people who turned it on.", "Ways to buy"),
    "shopDriverTips": ("Thank-you to the delivery person", "After an order comes, the buyer may note a tip they gave the delivery person, once. LoopVib takes no money and moves none.", "Ways to buy"),
    "shopDoorPhoto": ("Photo at the door", "Proof of delivery: when the admin rule says so, the delivery person must take the door photo before the code closes the order.", "Ways to buy"),
    "shopReturns": ("Returns without a fault", "Changed my mind or wrong size: within the product's return days, never for a product without return.", "Ways to buy"),
    "shopHubs": ("Quick-delivery hubs", "A branch marked as a hub keeps its own stock for quick orders; stock moves between hubs.", "Who sells"),
    "shopSuppliers": ("Suppliers and stock orders", "A store keeps its suppliers, orders stock from them and counts what came in.", "Who sells"),
    "kiranaCatalogue": ("Starter list for small shops", "A small shop ticks items from the admin's list and adds its own prices.", "Who sells"),
    "groupBuy": ("Group buy", "Neighbours gather for one product until the store's count is reached; each then buys in their own order.", "Ways to buy"),
    "shopCounter": ("Shop counter in Hush", "A customer opens a chat with a store; the store sends a bill of its own products to put in the cart.", "Ways to buy"),
    "multiStop": ("One trip, many stops", "A Lift driver's own trip that takes parcels sees shop deliveries on its way.", "Delivery"),
    "homeTrust": ("Helper record", "Customers see a helper's finished visits and real stars before booking.", "Who sells"),
    "shopHero": ("Trusted nearby", "A badge for helpers with the admin's lowest finished visits and stars.", "Who sells"),
    "shopReturnPickup": ("Return pickup and restock", "After the store agrees to a return: how the product comes back, and back on the shelf when it is fine.", "Ways to buy"),
    "shopGifts": ("Gift cards", "Buy shop credit for yourself or send it to someone. It pays shop orders.", "Ways to buy"),
    "parcelProof": ("Parcel proof", "A pick-up code, photos at pick-up and at the door, and who took it.", "Ways to deliver"),
    "parcelSize": ("Parcel size and value", "Declared value, things that can't be sent, and the admin's price per size.", "Ways to deliver"),
    "parcelReturns": ("Parcel returns", "Try again another day, back to the sender, and a claim when it was lost or broken.", "Ways to deliver"),
    "parcelXL": ("Parcels XL", "Heavy parcels in a small goods van or a mini truck, up to the admin's kilograms.", "Ways to deliver"),
    "shopOpenBox": ("Open-box delivery", "The buyer asks the driver to open the box at the door; a photo is taken before the code.", "Ways to deliver"),
    "shopGiftWrap": ("Gift wrap and note", "The buyer asks the store to wrap it, adds a note and asks for no price slip.", "Ways to buy"),
    "shopWeighed": ("Sold by weight", "A loose product is weighed before packing; less than ordered goes back to the buyer, more is never charged.", "Ways to buy"),
    "shopBestBefore": ("Best-before dates", "A store adds the best-before date; buyers see it and a short-date sign.", "Ways to buy"),
    "shopCakeDays": ("Cake days", "A cake is ordered for a day; the store's daily limit and how far ahead are checked.", "Ways to buy"),
    "shopRuleDesk": ("Fee rule desk", "Clashing fee rules, try a fee, a store's money check and delivery earnings.", "Ways to buy"),
    "orderSplit": ("Split orders", "Take some products out of an order, or a store sends some later in a second packet.", "Ways to buy"),
    "shopIfMissing": ("If something is missing", "The buyer says what the store does: a similar product, call me, or leave it out.", "Ways to buy"),
    "shopCombos": ("Combos", "Several products at one price.", "Ways to buy"),
    "shopBulk": ("Large orders", "A lower price for many pieces.", "Ways to buy"),
    "shopVoice": ("Order by voice", "Say what you need.", "Ways to buy"),
    "shopPicks": ("Chosen by our team", "Products our team chose, in their own row on the first page of the shop. Nobody pays for it.", "Ways to buy"),
    "shopCompare": ("Compare", "Two or three products side by side.", "Ways to buy"),
    "shopNear": ("Shops near me", "Shops near the person, on a list and on the map.", "Ways to buy"),
    "shopVideos": ("Products in videos and posts", "People choose whether they see products in videos and posts.", "Ways to buy"),
    "shopPriceDrop": ("Price drop messages", "A message when something on a person's wish list gets cheaper.", "Ways to buy"),
    "dineIn": ("Table booking", "A store that serves food shows \"Book a table\" for its bookings (shopBookings): time, people and a note; the store says yes or no.", "Ways to buy"),
    "quickStore": ("Missing items and swaps", "A store marks a line it can't find; by the buyer's choice it offers something similar for the price paid, or the line goes to money back.", "Ways to buy"),
    "priceHistory": ("Price history and alerts", "A product's real price over 90 days, and a message once when it reaches the price a person chose.", "Ways to buy"),
    "shopWishes": ("Wish list", "Keep a product for later.", "Ways to buy"),
    "shopPosts": ("Buy from a video or a post", "A product button on a video or a post.", "Ways to buy"),
    "shopCreators": ("Creators sell", "A creator sells own products or earns a share.", "Who sells"),
    "shopBranches": ("Branches and suppliers", "One store with several places. When off it is hidden and the list is kept.", "Who sells"),
    "shopDrivers": ("Delivery people", "People join to deliver.", "Who sells"),
    "shopLiveMap": ("Live map", "Before ordering: open stores and free delivery people near, without names. After it: where the order is, only while it is on the way.", "Who sells"),
    "shopOrderChat": ("Chat for each order", "A Hush chat of the buyer and the store opens for each order, with its steps and the bill.", "Extras"),
    "shopRing": ("Ring for a new order", "A store's or delivery person's phone rings for a new order or job.", "Who sells"),
    "shopBrands": ("Other brands", "A page with links to partner brands. Marked Partner or Sponsored.", "Ways to buy"),
    "shopOffers": ("Offers", "Offer codes of stores and of LoopVib.", "Extras"),
    "shopBack": ("Tell me when it is back", "One notification when a product is back or the store opens.", "Extras"),
    "shopRewards": ("Rewards", "Points for orders.", "Extras"),
    "shopReviews": ("Reviews", "Stars and words from buyers.", "Extras"),
    "storeReviews": ("Reviews of stores and deliveries", "After an order or a visit people can rate the store and how it was brought.", "Extras"),
    "reviewRules": ("Rules for reviews", "Staff take a review down only for a written reason. The writer is told why and can ask again.", "Extras"),
    "shopRaji": ("RAJI in the shop", "RAJI helps buyers, stores and delivery people.", "Extras"),
    "shopGuides": ("Guides", "Short drawn films that show how the shop works.", "Extras"),
    "shopPicture": ("Opening picture", "A picture when the shop opens, once a day. One tap skips it.", "Extras"),
    "shopGames": ("Games while you wait", "An order on its way has a button to the games. The order stays on top, nothing can be won.", "Extras"),
    "shopManyPictures": ("Pictures for many products", "A store makes one ad picture for each chosen product, in one go.", "Extras"),
    "shopHoods": ("Products on community boards", "Stores show products on a community's board. That community's admins decide.", "Extras"),
    "shopFeatured": ("Shop ads", "A store pays to be shown first. Marked Sponsored.", "Extras"),
    "shopWallet": ("Wallets", "Stores and delivery people keep money for LoopVib's plans and fees only.", "Money"),
    "shopCodeWhy": ("Why a shop code fails", "A real code that takes nothing off says why: too small an order, another place or store, ended. A guessed code hears only no.", "Money"),
    "shopTwoOffers": ("Two offers on one order", "One of the store and one of LoopVib count together when staff marked both. The bill names each and who gives it.", "Money"),
    "shopOfferMore": ("Offers in steps, free pieces", "A store's offer can give more from a higher order value, or a piece free: buy 2, get 1.", "Money"),
    "shopPlanLimits": ("Limits of a plan", "How many orders, bookings and people in the store a plan carries. Empty in the plan: no limit.", "Money"),
    "shopCash": ("Cash on delivery", "The buyer pays at the door.", "Money"),
    "shopUpi": ("UPI", "Needs a payment company.", "Money"),
    "shopCards": ("Cards and bank", "Needs a payment company.", "Money"),
}
SERVICES = ("shopQuick", "shopNormal", "shopFood", "shopParcels", "shopPrint", "shopRide", "shopHomeHelp", "shopHomeCook", "shopHomeGuide")      # closed in a place until opened there
MUST = [("Prices, the bill and My orders", "Buyer"), ("Help, money back and deleting the account", "Buyer"), ("Reporting damaged, wrong, missing or spoilt goods", "Buyer"),
        ("The store's own orders and money", "Store"), ("Every fee, before the store agrees", "Store"), ("112 and stopping a job", "Delivery"), ("What was earned", "Delivery"),
        ("A person decides before money is taken off", "Admin"), ("Money left goes back when leaving", "Admin"), ("History", "Admin")]
BASE["features"].setdefault("adminBulk", False); META["adminBulk"] = ("admin", "vibeloop7", "normal", [])      # many rows at once in every admin list
BASE["features"].setdefault(MASTER, False); META.setdefault(MASTER, ("core", "vibeloop-shop", "normal", []))
ALSO = {"shopVoice": "shopRaji", "shopHero": "homeTrust"}      # asked by the same door, so the admin page says it
for _k in PARTS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop-shop", "money" if PARTS[_k][2] == "Money" else "normal", [MASTER, ALSO[_k]] if _k in ALSO else [MASTER]))

AREAS = {"shop_stores": "Stores", "shop_drivers": "Delivery people", "shop_money": "Money", "shop_help": "Help", "marketing": "Brands", "config": "Switches", "audit": "History"}
GROUPS = ["Today", "Sellers", "Products", "Links", "Orders", "Home services", "Plans and fees", "Places", "Delivery people", "Lift", "Creators", "Offers", "Banners", "Money", "Support", "Switches", "History"]
OPENING = {"Home services", "Banners", "Plans and fees", "Places", "Switches", "History"}      # what is set before the shop opens


# ---------------------------------------------------------------- places
@dataclasses.dataclass(frozen=True)
class Where:
    """The states and districts a staff member looks after; both empty = all of India. narrow: the part of the shop a ready role is for (shop_roles.py), None = every part."""
    states: tuple[str, ...] = (); districts: tuple[str, ...] = (); narrow: shop_roles.Role | None = None
    @property
    def everywhere(self) -> bool: return not self.states and not self.districts
    @property
    def all(self) -> bool: return self.everywhere and (self.narrow is None or self.narrow.food is None)      # everything there is: somebody for restaurants only never has it
    def opens(self, desk: str) -> bool: return self.narrow is None or desk in self.narrow.desks
    def sees(self, kind: str) -> bool: return self.narrow is None or kind in self.narrow.bookings
    def takes(self, store) -> bool: return self.narrow is None or self.narrow.food is None or (store is not None and shop_roles.cooks(store.kind) is self.narrow.food)
    def covers(self, state: str | None, district: str | None = None) -> bool:
        if self.everywhere: return True
        if self.districts and state in {d.split(":")[0] for d in self.districts}: return district in self.districts
        return bool(state) and state in self.states
    def sql(self, state_col, district_col):
        """A filter for a query, or None for all of India."""
        if self.narrow is not None and self.narrow.food is not None and (of := getattr(state_col, "class_", None)) is not None:
            from .models_shop import ShopStore
            from .shop_orders import COOKS
            if not issubclass(of, ShopStore): return false()      # drivers, lifts: not this role's
            food = of.kind.op("~*")(COOKS.pattern); mine = food if self.narrow.food else not_(food); near = dataclasses.replace(self, narrow=None).sql(state_col, district_col)
            return mine if near is None else and_(near, mine)
        if self.everywhere: return None
        narrow = {d.split(":")[0] for d in self.districts}; whole = [s for s in self.states if s not in narrow]
        return or_(state_col.in_(whole), district_col.in_(self.districts))



def person(u, fallback: str = "Not there") -> dict | str:
    """A cell naming a person: the admin page links it to that person's one page (S20). CSV files get the name only."""
    return {"person": u.id, "name": f"{u.name} {u.handle}"} if u else fallback

def where_of(db: Session, a: M.User) -> Where:
    if a.role == "owner": return Where()
    from .staff_security import scope
    s = scope(db, a.id); return Where(tuple(s["zones"]), tuple(s.get("districts") or ()), shop_roles.role_of(db, a))


AREA_NS = "shop_area"; KEY = re.compile(r"^(IN|[A-Z]{2}|[A-Z]{2}:[a-z0-9-]{1,80}|store:[A-Za-z0-9_-]{1,40})$")

def _rules(db: Session, keys: list[str]) -> dict[str, dict]:
    return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == AREA_NS, M.KV.key.in_(keys))) if isinstance(r.value, dict)}

def open_at(db: Session, part: str, state: str | None = None, district: str | None = None, store: str | None = None, have: dict | None = None) -> bool:
    """Is this part open here? Only the place: ask on() or the master switch too."""
    if part not in PARTS: return False
    if have is None: have = _rules(db, [k for k in ("IN", state, district, f"store:{store}" if store else None) if k])
    said = [r.get(part) for k in ("IN", state, district) if k and isinstance(r := have.get(k), dict) and part in r]
    here = (said[-1] is True) if said else part not in SERVICES
    mine = have.get(f"store:{store}", {}) if store else {}
    return here and mine.get(part, True) is True      # a store can be narrowed, never opened where the place is closed

def live(db: Session, part: str = MASTER) -> bool:
    """The switch itself, for everyone (a job, a bill, the admin)."""
    from .config_resolver import resolve
    f = resolve(db, None, narrow=False)["features"]; return f.get(MASTER) is True and (part == MASTER or f.get(part) is True)

def on(db: Session, u: M.User | None, part: str = MASTER, state: str | None = None, district: str | None = None, store: str | None = None) -> bool:
    """May this person use this part of the shop, here? The app and the web, plans, places and single people are rules of the switch (Features page)."""
    from .feature_center import may
    return may(db, u, MASTER) and (part == MASTER or may(db, u, part) and open_at(db, part, state, district, store))

def need(db: Session, u: M.User | None, part: str = MASTER, **place) -> None:
    if not on(db, u, part, **place): raise HTTPException(404, "Not found")


# ---------------------------------------------------------------- desks
@dataclasses.dataclass
class Ask: where: Where; q: str = ""; state: str = ""; district: str = ""; tab: str = ""; after: str = ""; limit: int = 50

@dataclasses.dataclass
class Desk:
    key: str; name: str; group: str; area: str; part: str; by_place: bool; busy: Callable | None; read: Callable
    one: Callable | None = None; act: Callable | None = None; save: Callable | None = None; also: str | None = None; quiet: bool = False

DESKS: dict[str, Desk] = {}; TILES: list[Callable] = []
# Desks where rows wait for our staff, and the tabs that show them ("" = the tab it opens with). Priority, owner and due date can be kept there (work_meta.py).
WORK = {"sellers": ("", "waiting", "look"), "products": ("", "waiting"), "drivers": ("", "waiting"), "lift-vehicles": ("", "waiting"), "home-helpers": ("", "prices"), "listings": ("",), "brands": ("",),
        "banner-waiting": ("", "today", "yesterday", "older"), "hygiene": ("", "sent", "appeal", "late"), "reviews": ("", "waiting", "reported"), "store-reviews": ("", "reported"), "false-reviews": ("",), "warnings": ("", "open"),
        "help-now": ("",), "driver-help": ("",), "late-parcels": ("", "way")}

def desk(key: str, name: str, *, area: str, group: str | None = None, part: str = MASTER, by_place: bool = True, busy: Callable | None = None, also: str | None = None, quiet: bool = False):
    """quiet: only busy(db) decides if it is there, also for a desk of the opening. also: a second right the desk needs (papers); without it the desk isn't in the list. by_place=False: the rows have no place, so only staff for all of India open it. busy(db): still shown while the shop is off."""
    if area not in AREAS or not re.fullmatch(r"[a-z][A-Za-z0-9-]{1,30}", key) or (group or name) not in GROUPS: raise ValueError(f"shop desk {key}")
    def add(fn):
        if key in DESKS: raise ValueError(f"shop desk {key} is there already")
        DESKS[key] = Desk(key, name, group or name, area, part, by_place, busy, fn, also=also, quiet=quiet); return fn
    return add

def _hook(kind: str):
    def for_desk(key: str):
        def add(fn): setattr(DESKS[key], kind, fn); return fn
        return add
    return for_desk
one, act, save = _hook("one"), _hook("act"), _hook("save")
def tile(fn): TILES.append(fn); return fn


def _staff(db: Session, request: Request, u: M.User, area: str, write: bool) -> M.User: return perm(f"{area}.{'write' if write else 'read'}")(request, u, db)
def _may(db: Session, a: M.User, area: str, write: bool = False) -> bool: return f"{area}.{'write' if write else 'read'}" in user_perms(db, a)

def _shown(db: Session, d: Desk, opened: bool) -> bool: return bool(d.busy(db)) if d.quiet else (opened and (d.part == MASTER or live(db, d.part))) or d.group in OPENING or bool(d.busy and d.busy(db))

def _find(db: Session, key: str, a: M.User) -> tuple[Desk, Where]:
    d = DESKS.get(key)
    if not d or not _shown(db, d, live(db)): raise HTTPException(404, "Not found")
    w = where_of(db, a)
    if not w.opens(key): raise HTTPException(403, "Your role doesn't open this desk")
    if not d.by_place and not w.all: raise HTTPException(403, "This desk is about all of India, and your access covers some places only")
    return d, w


@router.get("/admin/shop")
def home(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    """The desks this person may open. A desk that isn't built is not in the list."""
    opened, w = live(db), where_of(db, a)
    rows = [{"key": d.key, "name": d.name, "group": d.group} for d in sorted(DESKS.values(), key=lambda d: GROUPS.index(d.group))
            if _may(db, a, d.area) and (not d.also or _may(db, a, d.also)) and w.opens(d.key) and (d.by_place or w.all) and _shown(db, d, opened)]
    tiles = [t for f in TILES if (t := f(db, a, w)) and (t.get("desk") is None or any(r["key"] == t["desk"] for r in rows))] if opened else []
    return {"on": opened, "desks": rows, "tiles": tiles, "switches": _may(db, a, "config") and w.all, "places": _may(db, a, "config"), "roles": _may(db, a, "roles"),
            "where": {"states": w.states, "districts": w.districts}}


def waiting(db: Session, a: M.User) -> list[dict]:
    """For the admin's first page (work_meta.home): how many wait at each desk this person may open. The same numbers as on the shop's own first page."""
    if not live(db): return []
    w = where_of(db, a); tiles = [t for f in TILES if (t := f(db, a, w)) and t.get("desk") in WORK and _may(db, a, (d := DESKS[t["desk"]]).area) and w.opens(d.key) and (d.by_place or w.all) and _shown(db, d, True)]
    return [{"key": f"shop-{t['desk']}", "name": f"Shop: {t['name']}", "page": "shop", "n": int(t["value"] or 0)} for t in tiles]


# perm() at the door of each: staff only, whatever a desk does later; the right of the desk's own area is asked inside (_staff)
@router.get("/admin/shop/desks/{key}")
def read(key: str, request: Request, q: str = Query("", max_length=80), state: str = Query("", max_length=4), district: str = Query("", max_length=90), tab: str = Query("", max_length=30),
         after: str = Query("", max_length=80), limit: int = Query(50, ge=1, le=100), u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    from .realtime import feature
    if key not in DESKS: raise HTTPException(404, "Not found")
    a = _staff(db, request, u, DESKS[key].area, False); d, w = _find(db, key, a)
    if (state or district) and not (w.covers(state or district.split(":")[0], district or None) or (not district and any(x.startswith(state + ":") for x in w.districts))): raise HTTPException(403, "Your access doesn't cover this place")
    return {"key": key, "name": d.name, "canChange": _may(db, a, d.area, True), "opens": d.one is not None, "byPlace": d.by_place, "work": tab in WORK.get(key, ()), "many": feature(db, a, "adminBulk") is True and many_ok(d) and _may(db, a, d.area, True), **d.read(db, a, Ask(w, q.strip(), state, district, tab, after, limit))}


def _row(db: Session, d: Desk, w: Where, a: M.User, rid: str) -> dict:
    r = d.one(db, a, rid) if d.one else None; p = (r or {}).get("place") or {}
    if not r or not w.covers(p.get("state"), p.get("district")) or not w.takes(shop_roles.store_of(db, d.key, rid) if w.narrow and w.narrow.food is not None else None): raise HTTPException(404, "Not found")      # the same answer for "not there" and "not yours"
    return r

@router.get("/admin/shop/desks/{key}/{rid}")
def read_one(key: str, rid: str, request: Request, u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    if key not in DESKS: raise HTTPException(404, "Not found")
    a = _staff(db, request, u, DESKS[key].area, False); d, w = _find(db, key, a); r = _row(db, d, w, a, rid[:80])
    return {**r, "actions": r.get("actions") or [] if _may(db, a, d.area, True) else []}


# ---------------------------------------------------------------- many rows at once (owner 27 Dec; adminBulk, OFF)
# What may be done to many at once. A yes or no about a person, a store, a paper or money is given one by one, so those words are not here, and money desks are left out as a whole.
MANY = {"on", "off", "open", "close", "pause", "go", "hide", "show", "first", "unfirst", "edit", "change", "set", "remove"}; NOT_MANY = {"opening", "always", "papers", "ask-papers", "help-now", "driver-help", "warnings", "history"}
def many_ok(d: Desk) -> bool: return bool(d.act) and d.area != "shop_money" and d.key not in NOT_MANY
class CardsIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=100)

@router.post("/admin/shop/desk-cards/{key}")
def cards(key: str, b: CardsIn, request: Request, u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    """The chosen rows with what may be done to many at once. Each change is then sent row by row to the desk's own address: the same rights, the same checks, one line each in the history."""
    from .realtime import feature
    if key not in DESKS or feature(db, u, "adminBulk") is not True or not many_ok(DESKS[key]): raise HTTPException(404, "Not found")
    a = _staff(db, request, u, DESKS[key].area, True); d, w = _find(db, key, a); out = []
    for rid in dict.fromkeys(x[:80] for x in b.ids):
        try: r = _row(db, d, w, a, rid)
        except HTTPException: continue      # gone, or in a place that isn't theirs
        out.append({"id": rid, "title": r["title"], "actions": [x for x in r.get("actions") or [] if x["key"] in MANY and not x.get("seen")]})
    return {"items": out}


class ActIn(BaseModel): action: str = Field(min_length=1, max_length=30); reason: str = Field(min_length=5, max_length=300); values: dict = Field(default_factory=dict, max_length=40)
class SaveIn(BaseModel): values: dict = Field(min_length=1, max_length=60); reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/shop/desks/{key}/{rid}")
def do(key: str, rid: str, b: ActIn, request: Request, u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    if key not in DESKS: raise HTTPException(404, "Not found")
    a = _staff(db, request, u, DESKS[key].area, True); d, w = _find(db, key, a); r = _row(db, d, w, a, rid[:80])
    if not d.act or b.action not in {x["key"] for x in r.get("actions") or []}: raise HTTPException(409, "This can't be done now. Open it again to see what can")
    out = d.act(db, a, rid[:80], b.action, b.reason.strip(), b.values); audit(db, a.handle, f"shop.{key}.{b.action}"[:80], f"{rid[:80]}: {b.reason.strip()}"); db.commit()
    return out if out is not None else {"said": "Saved"}

@router.put("/admin/shop/desks/{key}")
def settings(key: str, b: SaveIn, request: Request, u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    if key not in DESKS: raise HTTPException(404, "Not found")
    a = _staff(db, request, u, DESKS[key].area, True); d, w = _find(db, key, a)
    if not d.save: raise HTTPException(404, "Not found")
    if not w.all: raise HTTPException(403, "Rules for everyone are changed by staff for all of India")
    fields = {f["key"]: f for f in d.read(db, a, Ask(w)).get("settings") or []}
    if bad := [k for k in b.values if k not in fields]: raise HTTPException(400, f"Unknown: {bad[0][:40]}")
    if bad := [k for k in b.values if fields[k].get("locked")]: raise HTTPException(400, f"{fields[bad[0]]['name']} can't be changed")
    d.save(db, a, b.values); audit(db, a.handle, f"shop.{key}.rules"[:80], f"{', '.join(sorted(b.values))[:200]}: {b.reason.strip()}"); db.commit(); return {"said": "Saved"}


@router.get("/admin/shop/files/{key}.csv")
def file(key: str, request: Request, q: str = Query("", max_length=80), state: str = Query("", max_length=4), tab: str = Query("", max_length=30), u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    """What the desk shows, up to 5,000 lines: the same rights, the same places, the same words."""
    from datetime import datetime, timedelta, timezone
    from .csv_safe import sheet
    if key not in DESKS: raise HTTPException(404, "Not found")
    a = _staff(db, request, u, DESKS[key].area, False); d, w = _find(db, key, a)
    if state and not (w.covers(state) or any(x.startswith(state + ":") for x in w.districts)): raise HTTPException(403, "Your access doesn't cover this place")
    def word(c) -> str:
        if isinstance(c, dict) and "person" in c: return str(c.get("name") or "")
        if isinstance(c, dict): c = f"{c['paise'] / 100:.2f}" if "paise" in c else f"{datetime.fromtimestamp(c['at'] / 1000, timezone(timedelta(hours=5, minutes=30))):%Y-%m-%d %H:%M}" if c.get("at") is not None else "Not set"
        return {True: "On", False: "Off", None: ""}[c] if c is None or isinstance(c, bool) else str(c)
    lines: list = []; after, n = "", 0
    while n < 5000:
        r = d.read(db, a, Ask(w, q.strip(), state, "", tab, after, 100)); rows = [x for x in r.get("rows") or [] if x["id"] != "new"]
        if not n and not after: lines.append([str(h) for h in r.get("head") or []])
        lines += [[word(c) for c in x["cells"]] for x in rows]
        n += len(rows); last, after = after, r.get("next") or ""
        if not after or after == last: break
    audit(db, a.handle, f"shop.{key}.file"[:80], f"{n} lines"); db.commit()
    return Response("\ufeff" + sheet(lines), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="shop-{key}.csv"', "Cache-Control": "no-store"})


# ---------------------------------------------------------------- services in each place
def _names(db: Session, key: str) -> dict | None:
    if key == "IN": return {"key": key, "name": "All India", "state": None, "district": None}
    if key.startswith("store:"): return {"key": key, "name": key[6:], "state": None, "district": None}
    ensure_seed(db)      # a real place is never refused on a database that has no places yet
    if ":" in key: r = db.get(GeoDistrict, key); s = db.get(GeoState, r.state_code) if r else None; return {"key": key, "name": f"{r.name}, {s.name if s else r.state_code}", "state": r.state_code, "district": key} if r else None
    r = db.get(GeoState, key); return {"key": key, "name": r.name, "state": key, "district": None} if r else None

@router.get("/admin/shop/places")
def places(q: str = Query("", max_length=60), a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    """Places that have a rule of their own, or the states and districts with these letters."""
    ensure_seed(db); w = where_of(db, a); t = q.strip()
    if t:
        like = "%" + re.sub(r"([\\%_])", r"\\\1", t) + "%"
        keys = [*db.scalars(select(GeoState.code).where(GeoState.name.ilike(like, escape="\\")).order_by(GeoState.name).limit(10)), *db.scalars(select(GeoDistrict.id).where(GeoDistrict.name.ilike(like, escape="\\")).order_by(GeoDistrict.name).limit(40))]
    else: keys = ["IN", *db.scalars(select(M.KV.key).where(M.KV.ns == AREA_NS, M.KV.key != "IN", ~M.KV.key.like("store:%")).order_by(M.KV.key).limit(300))]
    have = _rules(db, keys); out = []
    for k in keys:
        n = _names(db, k)
        if n and (w.all or k != "IN" and w.covers(n["state"], n["district"])): out.append({**n, "own": have.get(k, {}), "now": {p: open_at(db, p, n["state"], n["district"]) for p in SERVICES}})
    return {"services": [{"key": k, "name": PARTS[k][0], "on": live(db, k)} for k in SERVICES], "places": out, "canChange": _may(db, a, "config", True)}

class PlaceIn(BaseModel): values: dict[str, bool | None] = Field(min_length=1, max_length=40); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/shop/places/{key}")
def put_place(key: str, b: PlaceIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    """null takes the rule away: the place follows its state, then all of India."""
    ensure_seed(db); n = _names(db, key) if KEY.match(key) else None
    if not n: raise HTTPException(404, "No such place")
    w = where_of(db, a)
    if not w.all and (n["state"] is None or not w.covers(n["state"], n["district"])): raise HTTPException(403, "Your access doesn't cover this place")
    if bad := [k for k in b.values if k not in PARTS]: raise HTTPException(400, f"Unknown part: {bad[0][:40]}")
    r = kv_lock(db, AREA_NS, key); v = {k: x for k, x in {**(r.value or {}), **b.values}.items() if x is not None}
    if v: r.value = v
    else: db.delete(r)
    audit(db, a.handle, "shop.places", f"{n['name']}: " + ", ".join(f"{PARTS[k][0]} {'open' if x else 'as around it' if x is None else 'closed'}" for k, x in b.values.items())[:300] + f" · {b.reason.strip()}"); db.commit()
    return {**n, "own": v, "now": {p: open_at(db, p, n["state"], n["district"]) for p in SERVICES}}


# ---------------------------------------------------------------- switches: the same ones as on the Features page, in plain groups
@router.get("/admin/shop/parts")
def parts(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    from .config_resolver import resolve
    f = resolve(db, None, narrow=False)["features"]; w = [(MASTER, ("Shop", "The main switch. Everything below needs it.", "Shop")), *PARTS.items()]
    return {"must": [{"name": n, "who": who} for n, who in MUST], "parts": [{"key": k, "name": n, "line": line, "group": g, "on": f.get(k) is True} for k, (n, line, g) in w]}


# ---------------------------------------------------------------- staff: a ready role and its places, saved together
READY = {"shop_manager": "Shop manager", "shop_finance": "Shop finance", "shop_support": "Shop support", "shop_papers": "Shop paper checker"}      # = the permission groups of the same name; three narrower ones in shop_roles.py (switch shopStaffRoles)
NAMES = {**READY, **{k: r.name for k, r in shop_roles.ROLES.items()}}

def _rights(perms) -> dict: return {k: f"{k}.write" in perms for k in ("shop_stores", "shop_drivers", "shop_money", "shop_help", "config")}

@router.get("/admin/shop/staff")
def staff(a: M.User = Depends(perm("roles.read")), db: Session = Depends(get_db)):
    """Who holds a role with a right in the shop, and where."""
    from .perms import STAFF_ROLES
    out = []
    for u in db.scalars(select(M.User).where(M.User.role.in_([r for r in STAFF_ROLES])).order_by(M.User.handle).limit(500)):
        p = user_perms(db, u)
        if not any(x.startswith("shop_") for x in p): continue
        w = where_of(db, u); names = [n["name"] for k in (*[s for s in w.states if not any(d.startswith(s + ":") for d in w.districts)], *w.districts) if (n := _names(db, k))]
        r = db.get(M.KV, ("custom_role", f"user:{u.id}")) if u.role == "custom" else None
        out.append({"id": u.id, "handle": u.handle, "name": u.name, "role": NAMES.get((r.value or {}).get("name", "")) if r else None, "kind": u.role, "places": names, **_rights(p)})
    return {"roles": [{"key": k, "name": n} for k, n in {**READY, **shop_roles.offered(db)}.items()], "people": out, "canGive": a.role == "owner"}

class StaffIn(BaseModel): role: str; states: list[str] = Field(default_factory=list, max_length=40); districts: list[str] = Field(default_factory=list, max_length=100); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/shop/staff/{uid}")
def put_staff(uid: str, b: StaffIn, a: M.User = Depends(owner_only), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change"))):
    """One save for both, so that nobody has the role for all of India first. No state and no city = all of India. Their other limits stay."""
    from .kvutil import kv_put
    from .perms import PERMISSION_GROUPS
    from .review_account import marked
    from .staff_security import SCOPE_NS, scope
    ensure_seed(db); t = db.get(M.User, uid)
    if not t or t.id == a.id or t.role in ("owner", "super_admin", "security_admin") or marked(db, t.id): raise HTTPException(404, "User not found")
    if b.role not in READY and b.role not in shop_roles.offered(db): raise HTTPException(400, "Unknown role")
    if bad := [x for x in b.states if not db.get(GeoState, x)] + [x for x in b.districts if not db.get(GeoDistrict, x)]: raise HTTPException(400, f"No such place: {bad[0][:40]}")
    new = shop_roles.ROLES.get(b.role)
    if not db.get(M.KV, ("custom_role", f"def:{b.role}")): kv_put(db, "custom_role", f"def:{b.role}", {"label": NAMES[b.role], "groups": [] if new else [b.role], "perms": new.perms if new else sorted(PERMISSION_GROUPS[b.role]), "by": a.handle, "at": M.now_ms()})
    old = scope(db, uid); old.pop("set", None); cities = sorted(set(b.districts)); states = sorted({*b.states, *(d.split(":")[0] for d in cities)})
    kv_put(db, SCOPE_NS, uid, {**old, "zones": states, "districts": cities}); kv_put(db, "custom_role", f"user:{uid}", {"name": b.role}); t.role = "custom"
    audit(db, a.handle, "shop.staff", f"{t.handle}: {NAMES[b.role]}, {', '.join([*states, *cities])[:160] or 'all of India'} · {b.reason.strip()}"); db.commit(); return {"said": "Saved"}


# ---------------------------------------------------------------- history
@desk("history", "History", area="audit", by_place=False)
def _history(db: Session, a: M.User, q: Ask) -> dict:
    s = select(M.Audit).where(or_(M.Audit.action.like("shop.%"), M.Audit.action == "feature.switch", M.Audit.action.like("roles.custom%")))
    s = s.where(or_(M.Audit.action.like("shop.%"), M.Audit.detail.like("asked: shop%"), M.Audit.action.like("roles.custom%")))
    if q.q: s = s.where(or_(M.Audit.actor.icontains(q.q, autoescape=True), M.Audit.detail.icontains(q.q, autoescape=True)))
    if q.after.isdigit(): s = s.where(M.Audit.id < int(q.after))
    rows = list(db.scalars(s.order_by(M.Audit.id.desc()).limit(q.limit + 1)))
    return {"head": ["When", "Who", "What"], "rows": [{"id": str(r.id), "cells": [{"at": r.at}, r.actor, r.detail[:200]]} for r in rows[:q.limit]], "next": str(rows[q.limit - 1].id) if len(rows) > q.limit else None}
