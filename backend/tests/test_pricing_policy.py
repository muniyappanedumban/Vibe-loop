"""India pricing correctness gate (owner spec 28 Nov: India Pricing/Payments/Revenue, vlq #323, QA lane vibeloop6).

Live (active) prices may only be the APPROVED amounts:
  professional service fees ₹1–₹9 · prepaid credit packs ₹10–₹1,000 · company verification review ₹49 (refundable).
Every other catalogue line (§2 proposals, §12 historical V2 ₹19/₹29/₹49 fees, install packages, lead bundles, §13 percentage
fees / ₹299 verification / Pro plans) must exist only as a DISABLED sandbox SKU. One price table only, no Hush ad SKU,
candidate fee ₹0. Skips where the price book (#278) isn't in the checkout."""
import pytest
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

PACK_SECTIONS = {"credit_packs"}
REVIEW = ("verification", 4900)


def _book():
    try: from app import price_book as PB
    except ImportError: pytest.skip("NOT RUN: price book (#278) not in this checkout")
    return PB


def _owner_fixed() -> dict:
    """Lines the owner approved at one exact amount (.coord/OWNER_DECISION_GLOW_AD_RATES_APPROVED_2026-11-28.md: "Glow ad rates
    as proposed"). Only that amount may be live; any other amount on those lines still fails below."""
    return dict(getattr(_book(), "OWNER_APPROVED", {}))


def test_only_approved_prices_are_active(client):
    PB = _book()
    with SessionLocal() as db:
        PB.ensure(db); db.commit()
        bad = []
        for i in db.query(PB.PriceItem).filter(PB.PriceItem.active.is_(True)):
            ok = (i.code in _owner_fixed() and i.price == _owner_fixed()[i.code]) \
                 or (i.section in PACK_SECTIONS and 1000 <= i.price <= 100000) \
                 or (i.section == REVIEW[0] and i.price == REVIEW[1] and i.refundable) \
                 or (i.section not in PACK_SECTIONS and i.section != REVIEW[0] and 100 <= i.price <= 900)
            if not ok: bad.append(f"{i.code} ₹{i.price / 100:g} (active)")
    assert not bad, "active prices outside the approved ranges (must be disabled sandbox SKUs):\n" + "\n".join(bad)


def test_public_pricing_shows_only_approved(client):
    _book()
    items = client.get("/pricing").json()["items"]
    out = [f"{x['code']} ₹{x['price'] / 100:g}" for x in items
           if not ((_owner_fixed().get(x["code"]) == x["price"]) or (x["section"] in PACK_SECTIONS and 1000 <= x["price"] <= 100000) or (x["section"] == REVIEW[0] and x["price"] == REVIEW[1])
                   or (x["section"] not in PACK_SECTIONS | {REVIEW[0]} and 100 <= x["price"] <= 900))]
    assert not out, "GET /pricing shows unapproved prices: " + ", ".join(out)


def test_hush_ad_skus_off_and_placement_limited_and_no_candidate_fee(client):
    """Owner 28 Nov: Hush ads are admin-controlled incl. admin-set pricing. So a Hush ad SKU MAY exist, but only as a
    proposed/OFF line until the admin activates it, and only for hush_inbox / hush_moods / hush_channels / hush_directory —
    never chats, calls, Vault, payments, security or support. Candidate fee is always ₹0."""
    PB = _book()
    ALLOWED = {"hush_inbox", "hush_moods", "hush_channels", "hush_directory"}
    FORBIDDEN = ("chat", "thread", "conversation", "call", "vault", "locked", "payment", "security", "support", "signin", "sign_in")
    with SessionLocal() as db:
        PB.ensure(db); db.commit()
        items = list(db.query(PB.PriceItem))
    # a Hush AD sku = an ads-section line (or a sponsor/promotion line) that mentions Hush; Hush lead forms (consented) aren't ads
    hush_ads = [i for i in items if "hush" in i.code.lower() and (i.section in ("ads", "hush_ads") or any(w in i.code.lower() for w in ("sponsor", "promot")))]
    for i in hush_ads:
        assert not i.active, f"{i.code} is live — Hush ad SKUs ship OFF (admin activates)"
        place = ((getattr(PB, "META", {}).get(i.section) or {}).get("placement") or "")
        assert not any(w in i.code.lower() for w in FORBIDDEN), f"{i.code}: Hush ads never in chats/calls/Vault/payments/security/support"
        if place: assert place in ALLOWED, f"{i.code}: placement {place} not allowed"
    codes = [i.code.lower() for i in items]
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


def test_service_price_within_admin_range(client, admin):
    """P-07 (owner 28 Nov): professionals set their own price only inside the admin range (e.g. ₹500–₹1,000); no range → refused."""
    PB = _book()
    if not hasattr(PB, "check_range"): pytest.skip("NOT RUN: price ranges (#318 check_range) not in this checkout")
    from fastapi import HTTPException
    with SessionLocal() as db:
        with pytest.raises(HTTPException) as e: PB.check_range(db, "qa_services", 75000)
        assert e.value.status_code == 409                                    # fails closed until admin sets a range
    r = client.put("/admin/prices/ranges/qa_services", headers=admin, json={"min": 50000, "max": 100000, "note": "QA ₹500–₹1,000"})
    assert r.status_code in (200, 202), r.text
    if r.status_code == 202: pytest.skip("range is waiting for a second approver (maker-checker on)")
    with SessionLocal() as db:
        for bad in (40000, 150000):
            with pytest.raises(HTTPException) as e: PB.check_range(db, "qa_services", bad)
            assert e.value.status_code == 400
        PB.check_range(db, "qa_services", 75000)                              # inside: accepted
    assert client.get("/pricing/ranges").json()["ranges"]["qa_services"] == {"min": 50000, "max": 100000}


def test_professional_service_price_end_to_end(client, admin, riya):
    """P-07 end-to-end: a verified professional sets a paid service only inside the admin range for its category."""
    try: from app import routes_services as RS
    except ImportError: pytest.skip("NOT RUN: services (#450 / pro-screens) not in this checkout")
    if not hasattr(RS, "price_range"): pytest.skip("NOT RUN: service price ranges (#450 / pro-screens) not in this checkout")
    _book()
    from app import models as M
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: db.merge(M.KV(ns="pro_verify", key=uid, value={"status": "verified"})); db.commit()
    svc = lambda p: [{"title": "Coaching call", "description": "One hour", "durationMin": 60, "pricePaise": p, "mode": "video", "active": True, "category": "coaching"}]  # noqa: E731
    assert client.put("/me/services", headers=riya, json=svc(0)).status_code == 200          # free is always allowed
    assert client.put("/me/services", headers=riya, json=svc(75000)).status_code == 409      # no admin range yet → fail closed
    r = client.put("/admin/prices/ranges/service_range.coaching", headers=admin, json={"min": 50000, "max": 100000, "note": "QA"})
    if r.status_code == 202: pytest.skip("range awaits a second approver (maker-checker on)")
    assert r.status_code == 200, r.text
    assert client.put("/me/services", headers=riya, json=svc(40000)).status_code == 400
    assert client.put("/me/services", headers=riya, json=svc(150000)).status_code == 400
    assert client.put("/me/services", headers=riya, json=svc(75000)).status_code == 200



def test_orders_are_inr_only(client, riya):
    """India-only: the server refuses any non-INR order, and amounts are whole paise above zero."""
    from fastapi import HTTPException
    from app import routes_money as RM, models as M
    import inspect
    if "INR" not in inspect.getsource(RM.create_order): pytest.skip("NOT RUN: INR order guard (#352) not in this checkout")
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        for cur, amt in (("USD", 500), ("inr ", 500), ("INR", 0), ("INR", 12.5)):
            with pytest.raises(HTTPException) as e:
                RM.create_order(db, u, kind="service", ref_id="x", creator_id=None, amount=amt, currency=cur, provider="razorpay", description="qa")
            assert e.value.status_code == 400, (cur, amt)


def test_price_register_matches_code():
    """docs/registers/INDIA_PRICING_REGISTERS.md PRICE_BOOK rows must match price_book.SEED (no drift)."""
    import pathlib, re
    PB = _book()
    doc = pathlib.Path(__file__).resolve().parents[2] / "docs/registers/INDIA_PRICING_REGISTERS.md"
    if not doc.exists(): pytest.skip("NOT RUN: pricing registers (#352) not in this checkout")
    text = doc.read_text()
    missing = [PB.code_of(s, n) for s, _a, n, *_ in PB.SEED if PB.code_of(s, n) not in text]
    assert not missing, f"{len(missing)} SKUs missing from the register: {missing[:5]}"
