"""One settings centre (owner's list of 27 Dec, section 26; vibeloop7). features.settingsCentre, OFF: 404 and the card isn't there.

  GET /admin/settings-centre   the 24 kinds of settings: for each the one place where its values are kept, what stands there, for which service and area,
                               whether this person may change it, and the last change (who, when) from the audit log

It holds no value itself: a second copy of a setting could say something else than the real one. Values, checks, save and cancel stay on the places named here."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm, user_perms

KEY = "settingsCentre"
BASE["features"].setdefault(KEY, False); META[KEY] = ("admin", "vibeloop7", "normal", [])
router = APIRouter(tags=["admin"])
desk = lambda k: f"shop?desk={k}"
# (name, for which service, for whom it can differ, [(place, page, what stands there, right to change it, audit lines that begin with)])
KINDS: list[tuple[str, str, str, list[tuple[str, str, str, str, tuple[str, ...]]]]] = [
    ("General", "All of LoopVib", "Everyone", [("General settings", "settings", "Name, languages and the basic rules", "config", ("config.",)), ("Company and legal details", "companylegal", "Company name, addresses, numbers", "config", ("legal.company", "company.account"))]),
    ("Registration", "Accounts", "Everyone, country", [("Identity checks", "identity", "What a person shows before an account opens", "config", ()), ("Papers of stores", desk("ask-papers"), "Papers a store has to send", "config", ("shop.ask-papers.",))]),
    ("Booking", "Stores and home services", "Store kind, place", [("Shop rules", desk("rules"), "How long an answer may take, how late a change is allowed", "config", ("shop.rules.",)), ("Special days", desk("special-days"), "Days with other hours", "shop_stores", ("shop.special-days.",))]),
    ("Restaurants", "Food", "Store kind, place", [("Kinds of stores", desk("kinds"), "What a kind of store may do and must show", "config", ("shop.kinds.",)), ("Hygiene", desk("hygiene"), "Hygiene checks of kitchens", "shop_stores", ("shop.hygiene.",))]),
    ("Table reservation", "Food", "Place", [("Services in each place", desk("@places"), "Where table booking is open", "config", ("shop.places",)), ("Shop rules", desk("rules"), "Booking times and changes", "config", ("shop.rules.",))]),
    ("Food ordering", "Food", "Place, store kind", [("Opening", desk("opening"), "What has to be ready before ordering opens", "config", ("shop.opening.",)), ("Times", desk("times"), "Hours and answer times", "config", ("shop.times.",))]),
    ("Takeaway", "Food", "Place", [("Services in each place", desk("@places"), "Where collecting is open", "config", ("shop.places",)), ("Times", desk("times"), "Hours and answer times", "config", ("shop.times.",))]),
    ("Rides and parcels", "Lift", "State, district", [("Lift places", desk("lift-places"), "Where lifts are open", "config", ("shop.lift-places.",)), ("Vehicles", desk("lift-vehicles"), "Vehicles and their papers", "shop_drivers", ("shop.lift-vehicles.",))]),
    ("Scheduling", "All services", "Date, place", [("Planned changes", "schedules", "Switches that change by themselves on a date", "config", ("config.feature_schedules",)), ("Special days", desk("special-days"), "Days with other hours", "shop_stores", ("shop.special-days.",))]),
    ("Pricing", "All services", "Country, zone, plan", [("All prices", "workpricing", "The price book", "pricing", ("price.",)), ("Lift prices", desk("lift-prices"), "Price of a lift", "shop_money", ("shop.lift-prices.",))]),
    ("Slabs", "Creators, fees", "Person's tier", [("Creator tiers", "slabs", "Steps by followers and earnings", "config", ("config.slabs", "tier.")), ("Fees of stores", desk("fees"), "Fee steps for stores", "shop_money", ("shop.fees.",))]),
    ("Zones", "Delivery, rides, prices", "Zone", [("Zones", "zones", "Areas drawn on the map", "config", ("config.zones",)), ("India locations", "geo", "States, districts, towns and pin codes", "config", ("geo.",))]),
    ("Plans", "People, stores, drivers", "Country, plan", [("Plans and prices", "plans", "What each plan holds and costs", "finance", ("money.plans", "price.publish")), ("Plans of stores", desk("plans"), "Plans for stores and drivers", "shop_money", ("shop.plans.",))]),
    ("Subscriptions", "People", "Person, plan", [("Subscriptions", "subsdesk", "Who has which plan, and until when", "finance", ("subscriptions.",))]),
    ("Coupons", "Plans, shop", "Code, person, store", [("Coupon codes", "coupons", "Codes for plans", "finance", ("coupon.",)), ("Shop codes", desk("codes"), "Codes for orders", "shop_money", ("shop.codes.",))]),
    ("Payments", "All services", "Country, place", [("Ways to pay", "paymethods", "Which ways to pay are shown", "finance", ("money.methods",)), ("Payments", "myupi", "The company's own account", "finance", ())]),
    ("GST and tax", "All services", "Service, state", [("GST and invoices", "taxdesk", "Numbers, rates and papers", "finance", ("tax.", "gst."))]),
    ("Settlement", "Stores, drivers, creators", "Person, store", [("Money to stores", desk("to-stores"), "What stores are paid, and when", "shop_money", ("shop.to-stores.",)), ("Money to drivers", desk("to-drivers"), "What drivers are paid", "shop_money", ("shop.to-drivers.",)), ("Payouts", "payouts", "What creators are paid", "finance", ("payout",))]),
    ("Banners", "All services", "Place, zone, language, date", [("Banner places", desk("banner-places"), "Where a banner may stand", "config", ("shop.banner-places.",)), ("Promotion Centre", "promocentre", "Our own banners and messages", "marketing", ("promotions.", "promo."))]),
    ("Notifications", "All services", "Language, person", [("Notice wording", "noticewords", "The words of every notice", "config", ("notice.",)), ("Push notifications", "push", "Sending and failures", "marketing", ("push.",))]),
    ("Support", "All services", "Subject, team", [("Support desk", "supportdesk", "Hours, teams, answer times", "support", ("support.",))]),
    ("RAJI 1.0", "RAJI", "Person, plan", [("RAJI", "rjiai", "What RAJI may do, limits and words", "config", ("rji.", "raji."))]),
    ("Security", "Staff, accounts", "Role, staff member", [("Roles and permissions", "roles", "What each role may do", "owner", ("roles.",)), ("Staff access limits", "staffaccess", "Addresses, hours and areas of staff", "security", ("staff.",)), ("Emergency stops", "flags", "Stops a part at once", "config", ("kill.",))]),
    ("Audit", "All of LoopVib", "Everyone", [("Change history", "audit", "Who changed what. It can't be changed or deleted", "", ()), ("How long things are kept", "retention", "Days each kind of record is kept", "privacy", ("retention.",))]),
]


@router.get("/admin/settings-centre")
def centre(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, a, "settingsCentre") is not True: raise HTTPException(404, "Not found")
    mine = set(user_perms(db, a)); logs = a.role == "owner" or "audit.read" in mine; last: dict[tuple, dict | None] = {}
    def changed(begin: tuple) -> dict | None:
        if not begin or not logs: return None
        if begin not in last:
            A = M.Audit; r = db.scalar(select(A).where(A.at >= M.now_ms() - 365 * 86_400_000, or_(*[A.action.startswith(x, autoescape=True) for x in begin])).order_by(A.id.desc()).limit(1))
            last[begin] = {"by": r.actor, "at": r.at} if r else None
        return last[begin]
    return {"seesHistory": logs, "kinds": [{"name": n, "service": s, "scope": sc, "places": [{"name": p, "href": f"#/{h}", "about": w, "right": r, "mayChange": bool(r) and (a.role == "owner" or f"{r}.write" in mine), "last": changed(b)} for p, h, w, r, b in ps]}
                                             for n, s, sc, ps in KINDS]}
