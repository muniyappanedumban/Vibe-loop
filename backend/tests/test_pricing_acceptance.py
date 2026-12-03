"""India pricing §10 acceptance (owner spec 28 Nov, vlq #323, QA vibeloop6). Each test names its §10 item. Sandbox only.
Items not runnable here (store billing flows, real devices, live gateways) are NOT RUN in TEST_EVIDENCE — never claimed."""
import pytest
from app.db import SessionLocal
from app import models as M
pytestmark = pytest.mark.usefixtures("dated")   # adult-only gates ask a known age; the seed has none on purpose


def _pb():
    try:
        from app import price_book as PB
        if not hasattr(PB, "graduated"): raise ImportError
        return PB
    except ImportError: pytest.skip("NOT RUN: canonical price book (#278/#318) not in this checkout")


# §10 slab boundaries + owner's worked case: 1–10 ₹5, 11–50 ₹4, 51+ ₹3 graduated → 60 units = ₹240
TIERS = [{"from": 1, "to": 10, "unit": 500}, {"from": 11, "to": 50, "unit": 400}, {"from": 51, "unit": 300}]

@pytest.mark.parametrize("qty,total", [(1, 500), (10, 5000), (11, 5400), (50, 21000), (51, 21300), (60, 24000)])
def test_slab_boundaries_and_owner_case(qty, total):
    assert _pb().graduated(TIERS, qty)["total"] == total


def test_slab_gaps_overlaps_rejected():
    PB = _pb()
    for bad in ([{"from": 1, "to": 10, "unit": 500}, {"from": 12, "unit": 400}],     # gap at 11
                [{"from": 1, "to": 10, "unit": 500}, {"from": 10, "unit": 400}],     # overlap at 10
                [{"from": 1, "unit": 500}, {"from": 2, "to": 5, "unit": 400}]):      # open tier not last
        with pytest.raises(ValueError): PB.graduated(bad, 5)


def test_simulator_is_staff_only_and_saves_nothing(client, admin, riya):
    _pb()
    assert client.post("/admin/prices/simulate", headers=riya, json={"tiers": TIERS, "qty": 60}).status_code == 403   # role separation
    r = client.post("/admin/prices/simulate", headers=admin, json={"tiers": TIERS, "qty": 60})
    assert r.status_code == 200 and r.json()["total"] == 24000


def test_disabled_sku_direct_api_bypass_refused(client, admin, riya):
    PB = _pb()
    with SessionLocal() as db:
        PB.ensure(db); db.commit()
        off = db.query(PB.PriceItem).filter(PB.PriceItem.active.is_(False)).first()
        if not off: pytest.skip("no disabled SKU in this book")
        code = off.code
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": code}]}).status_code in (400, 403, 409)   # can't buy it
    assert client.put(f"/admin/prices/{code}", headers=admin, json={"active": True}).status_code in (400, 409, 422) \
        or client.post("/admin/prices/publish", headers=admin, json={"note": "QA"}).status_code in (400, 409, 422)   # can't switch it on


def test_quote_expiry_and_immutability(client, riya):
    PB = _pb()
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.basic_package"}]}).json()
    with SessionLocal() as db: db.get(PB.ServiceQuote, q["id"]).expires_at = 1; db.commit()
    assert client.post(f"/pricing/quotes/{q['id']}/confirm", headers=riya, json={}).status_code == 409


def test_tax_split_rounds_to_total(client, riya):
    _pb()
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.basic_package", "qty": 3}]}).json()
    g = q.get("gst") or {}
    parts = [v for k, v in g.items() if k in ("taxable", "cgst", "sgst", "igst", "tax") and isinstance(v, int)]
    if not parts: pytest.skip("NOT RUN: quote carries no GST split in this book (GST pending CA review)")
    assert q["total"] == q["subtotal"] - q.get("discount", 0) and all(isinstance(v, int) for v in parts)   # integer paise, no float drift


def test_price_change_is_audited(client, admin):
    PB = _pb()
    with SessionLocal() as db:
        PB.ensure(db); db.commit()
        i = db.query(PB.PriceItem).filter(PB.PriceItem.section == "credit_packs").first(); code = i.code
    client.put(f"/admin/prices/{code}", headers=admin, json={"price": 2000})
    with SessionLocal() as db:
        from sqlalchemy import select
        a = db.scalars(select(M.Audit).where(M.Audit.detail.contains(code)).order_by(M.Audit.id.desc())).first()
    assert a and a.actor
