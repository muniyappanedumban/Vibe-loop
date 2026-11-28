"""India pricing correctness gate (owner spec 28 Nov: India Pricing/Payments/Revenue, vlq #323, QA lane vibeloop6).

Live (active) prices may only be the APPROVED amounts:
  professional service fees ₹1–₹9 · prepaid credit packs ₹10–₹1,000 · company verification review ₹49 (refundable).
Every other catalogue line (§2 proposals, §12 historical V2 ₹19/₹29/₹49 fees, install packages, lead bundles, §13 percentage
fees / ₹299 verification / Pro plans) must exist only as a DISABLED sandbox SKU. One price table only, no Hush ad SKU,
candidate fee ₹0. Skips where the price book (#278) isn't in the checkout."""
import pytest
from app.db import SessionLocal

PACK_SECTIONS = {"credit_packs"}
REVIEW = ("verification", 4900)


def _book():
    try: from app import price_book as PB
    except ImportError: pytest.skip("NOT RUN: price book (#278) not in this checkout")
    return PB


def test_only_approved_prices_are_active(client):
    PB = _book()
    with SessionLocal() as db:
        PB.ensure(db); db.commit()
        bad = []
        for i in db.query(PB.PriceItem).filter(PB.PriceItem.active.is_(True)):
            ok = (i.section in PACK_SECTIONS and 1000 <= i.price <= 100000) \
                 or (i.section == REVIEW[0] and i.price == REVIEW[1] and i.refundable) \
                 or (i.section not in PACK_SECTIONS and i.section != REVIEW[0] and 100 <= i.price <= 900)
            if not ok: bad.append(f"{i.code} ₹{i.price / 100:g} (active)")
    assert not bad, "active prices outside the approved ranges (must be disabled sandbox SKUs):\n" + "\n".join(bad)


def test_public_pricing_shows_only_approved(client):
    _book()
    items = client.get("/pricing").json()["items"]
    out = [f"{x['code']} ₹{x['price'] / 100:g}" for x in items
           if not ((x["section"] in PACK_SECTIONS and 1000 <= x["price"] <= 100000) or (x["section"] == REVIEW[0] and x["price"] == REVIEW[1])
                   or (x["section"] not in PACK_SECTIONS | {REVIEW[0]} and 100 <= x["price"] <= 900))]
    assert not out, "GET /pricing shows unapproved prices: " + ", ".join(out)


def test_no_hush_ad_sku_and_no_candidate_fee(client):
    PB = _book()
    with SessionLocal() as db:
        PB.ensure(db); db.commit()
        codes = [i.code.lower() for i in db.query(PB.PriceItem)]
    assert not [c for c in codes if "hush" in c and ("ad" in c.split("_") or "sponsor" in c or "promot" in c)], "Hush ad SKU found"
    assert not [c for c in codes if "candidate" in c or "application_fee" in c or "interview_fee" in c], "candidate fee SKU found"


def test_admin_cannot_activate_out_of_range_price(client, admin):
    PB = _book()
    with SessionLocal() as db:
        PB.ensure(db); db.commit()
        item = db.query(PB.PriceItem).filter(PB.PriceItem.section != "credit_packs", PB.PriceItem.section != "verification").first()
        code = item.code
    r = client.put(f"/admin/prices/{code}", headers=admin, json={"price": 1900, "active": True})
    if r.status_code == 200:   # a draft may hold it, but publishing must refuse an out-of-range active price
        p = client.post("/admin/prices/publish", headers=admin, json={"note": "QA out-of-range check"})
        assert p.status_code in (400, 409, 422), f"₹19 active service fee was published (HTTP {p.status_code})"
    else:
        assert r.status_code in (400, 409, 422)


def test_ads_rate_card_single_source():
    """P-05: one ads rate card (§7 proposed CPM ₹20, min budget/top-up ₹50); the auction floor can't exceed it."""
    from app import ads_auction as AU, routes_advertisers as RA
    card = getattr(AU, "AD_RATE_DEFAULTS", None) or getattr(RA, "AD_RATE_DEFAULTS", None)
    if card is None: pytest.skip("NOT RUN: single ads rate card (#320) not in this checkout")
    assert card["cpmRate"] == 2000 and card["minBudget"] == 5000 and card["minTopup"] == 5000
    pol = RA.POLICY_DEFAULTS
    assert all(pol[k] == card[k] for k in ("cpmRate", "minBudget", "minTopup"))          # policy reads the card, no second copy
    assert AU.AUCTION_DEFAULTS["floorCpm"] <= card["cpmRate"]                            # a floor above the CPM means no ad can win


def test_seeded_plans_are_off(client, admin, riya):
    """P-03: §13 Pro plans are reference-only — the seeded demo plans (₹99 / ₹299) must not be buyable."""
    client.put("/admin/money/settings", json={"money": True, "subscriptions": True}, headers=admin)
    live = [p for p in client.get("/money/plans", headers=riya).json() if p.get("price")]
    assert not [p["id"] for p in live if p["id"] in ("plan_backstage", "plan_creator_pro")], f"seeded plans still on sale: {live}"


def test_user_budget_within_admin_range(client, admin, riya):
    """P-07 (owner 28 Nov): users raise/lower their own budget only inside the admin min–max (example ₹500–₹1,000)."""
    from app import routes_advertisers as RA
    if "maxBudget" not in RA.POLICY_DEFAULTS: pytest.skip("NOT RUN: admin budget range (#320 maxBudget) not in this checkout")
    from app import models as M
    from tests.test_adworks import on, business, post
    on(client, admin, minBudget=50000, maxBudget=100000)
    business(client, admin, riya); now = M.now_ms()
    mk = lambda b: client.post("/business/campaigns", headers=riya, json={"name": "Range check", "postId": post(client, riya), "budget": b,  # noqa: E731
                                                                         "startAt": now, "endAt": now + 86_400_000})
    assert mk(40000).status_code == 400 and mk(150000).status_code == 400      # below min / above max → refused
    assert mk(75000).status_code == 200                                        # inside → accepted
