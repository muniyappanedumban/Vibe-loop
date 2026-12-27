"""What each kind of account gets, on one page for staff (owner, 17 Dec, joining and fees). It only reads: the switches, the price book, the plans and the special levels decide; nothing is kept here.
  GET /admin/account-kinds   (joining.read) -> {items: [{id, name, starts, opens: [], ends, on, page}]}"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import resolve
from .db import get_db
from .perms import perm

router = APIRouter(tags=["account-kinds"])
PERIOD = {"month": "a month", "year": "a year", "week": "a week"}


def rows(db: Session) -> list[dict]:
    from .price_book import PriceItem
    from .routes_subs import plan_features
    from .special_accounts import KEY, levels
    f = resolve(db)["features"]; on = lambda k: f.get(k) is True      # noqa: E731
    fee = lambda k, t: "They sign up and prove the phone number. " + (f"Then {t}, once." if on(k) else "No fee now.")      # noqa: E731
    out = [{"id": "first", "name": "First account", "starts": fee("joinFee", "the verification amount"), "opens": ["Home, chats, posts and everything that needs no plan"], "ends": "Never. A later price or switch doesn't close it.", "on": True, "page": "joinfees"},
           {"id": "second", "name": "Another account", "starts": fee("joinSecond", "the fee for another account"), "opens": ["The same as a first account"], "ends": "Never.", "on": True, "page": "joinfees"},
           {"id": "young", "name": "Under 18", "starts": "They sign up. No verification amount.", "opens": ["What is safe for their age"], "ends": "The rules for grown-ups start at 18.", "on": True, "page": "safetydesk"}]
    checks = db.scalars(select(PriceItem.code).where(PriceItem.active.is_(True), (PriceItem.code.like("badges.%") | PriceItem.code.like("trust.%")))).all()
    out.append({"id": "verified", "name": "Verified", "starts": "They ask, staff check the papers. " + ("Some checks cost something; the money is for the check, not for a yes." if checks else "The check is free now."),
                "opens": ["The mark on their profile"], "ends": "On the last day of the mark, or when staff take it away.", "on": True, "page": "trustdesk"})
    ads = False
    for p in db.scalars(select(M.Plan).where(M.Plan.active.is_(True), M.Plan.demo.is_(False), M.Plan.id.not_like("%--%")).order_by(M.Plan.sort, M.Plan.name)):
        keys = plan_features(db, p.id); ads = ads or "ads_manager" in keys
        out.append({"id": f"plan:{p.id}", "name": f"Plan {p.name}", "starts": f"They pay for {PERIOD.get(p.period, p.period)}.", "opens": [k.replace("_", " ").capitalize() for k in keys] or ["Nothing yet: choose what this plan opens"], "ends": "At the end of the paid time.", "on": True, "page": "plans"})
    out.append({"id": "ads", "name": "Ads Manager, app and website", "starts": "A plan or a level opens both." if ads else "Every business can use it now.", "opens": ["Make ads, see results and bills"], "ends": "With the plan or the level." if ads else "When the business is stopped.", "on": True, "page": "adsdesk"})
    for l in levels(db).values():
        pays = bool(l.get("fee")) and on("joinEditions")
        out.append({"id": f"level:{l['id']}", "name": l["name"], "starts": ("They pay, without a staff yes." if pays and l.get("auto") else "Staff say yes" + (", then they pay." if pays else ".")),
                    "opens": [*(k.replace("_", " ").capitalize() for k in l["tools"]), *(["A badge"] if l["badge"] else []), *(["A contact person"] if l["contact"] else [])] or ["No benefits yet"],
                    "ends": f"After {l.get('feeDays') or 30} paid days, or on its last day." if pays else "On its last day.", "on": on(KEY) and l["on"], "page": "special"})
    return out + [{"id": "staff", "name": "Staff", "starts": "The owner gives a role.", "opens": ["The pages of that role, nothing else"], "ends": "When the role is taken away.", "on": True, "page": "roles"},
                  {"id": "stopped", "name": "Stopped by staff", "starts": "Staff stop an account, with a reason.", "opens": ["Help, complaints, their own data, deleting the account"], "ends": "When staff open it again. A stop wins over everything above.", "on": True, "page": "users"}]


@router.get("/admin/account-kinds")
def kinds(a: M.User = Depends(perm("joining.read")), db: Session = Depends(get_db)): return {"items": rows(db)}
