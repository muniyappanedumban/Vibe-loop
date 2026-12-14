"""R82: the owner's GST number series (OFF until set, consecutive per FY, never for test money, prefix fixed once used) and ad prices
by place + platform fees (the quote and the approval use the same price)."""
from app.db import SessionLocal
from app import models as M
from tests.test_r67_my_invoices import order
from tests.conftest import login
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
import pytest

GST = {"enabled": True, "gstin": "33ABCDE1234F1Z5", "rateBps": 1800, "stateCode": "33"}
SERIES = {"enabled": True, "invoicePrefix": "VL", "creditPrefix": "VLCN", "digits": 5, "caReference": "CA R. Iyer, 3 Dec 2026", "reason": "owner R82 test"}


def gst_on():
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="gst", value=GST)); db.commit()


def book(ref, test=False):
    from app import gst
    with SessionLocal() as db: gst.snapshot(db, "platform_sale", ref, 10000, "usr_riya", buyer_state="33", test_mode=test); db.commit()


def test_series_off_by_default_then_consecutive_and_owner_only(client, admin, riya):
    gst_on(); a = order("usr_riya"); book(f"sale:{a}")
    r = client.get(f"/me/invoices/{a}", headers=riya).json()
    assert r["taxInvoice"] is False and r["tax"]["number"] is None                         # OFF: a receipt with tax details
    assert client.put("/admin/finance/gst-series", json=SERIES, headers=riya).status_code == 403
    assert client.put("/admin/finance/gst-series", json={**SERIES, "caReference": ""}, headers=admin).status_code == 400   # CA first
    assert client.put("/admin/finance/gst-series", json={**SERIES, "invoicePrefix": "VLXYZ1", "digits": 6}, headers=admin).status_code == 400  # > 16 chars
    s = client.put("/admin/finance/gst-series", json=SERIES, headers=admin).json()
    assert s["series"]["inv"]["next"].startswith("VL/") and s["series"]["inv"]["issued"] == 0
    b, c, t = order("usr_riya"), order("usr_riya"), order("usr_riya", test=True)
    book(f"sale:{b}"); book(f"sale:{c}"); book(f"sale:{t}", test=True)
    nb, nc = (client.get(f"/me/invoices/{x}", headers=riya).json() for x in (b, c))
    assert nb["taxInvoice"] and nb["document"] == "Tax invoice" and nb["tax"]["number"].endswith("/00001") and nc["tax"]["number"].endswith("/00002")
    assert len(nb["tax"]["number"]) <= 16
    assert client.get(f"/me/invoices/{t}", headers=riya).json()["taxInvoice"] is False       # test money: never numbered
    assert client.put("/admin/finance/gst-series", json={**SERIES, "invoicePrefix": "VX"}, headers=admin).status_code == 409   # series already used this FY
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "gst.series").count() == 1


def test_credit_notes_have_their_own_series(client, admin, riya):
    gst_on(); client.put("/admin/finance/gst-series", json=SERIES, headers=admin)
    a = order("usr_riya"); book(f"sale:{a}")
    from app import gst
    with SessionLocal() as db: t = gst.credit_note(db, f"sale:{a}", "refund:rf1", 5000); db.commit(); ref = t.ref
    from app.gst_series import number_for
    with SessionLocal() as db: assert number_for(db, ref).startswith("VLCN/") and number_for(db, ref).endswith("/00001")


def test_fy_is_indian_and_ist():
    from app.gst_series import fy
    import datetime as dt
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    ms = lambda *a: int(dt.datetime(*a, tzinfo=ist).timestamp() * 1000)   # noqa: E731
    assert fy(ms(2027, 3, 31, 23, 59)) == "26-27" and fy(ms(2027, 4, 1, 0, 1)) == "27-28"


@pytest.mark.usefixtures("dated")
def test_place_rate_and_fees_in_the_quote_match_what_approval_locks(client, admin, riya):
    a, cp = setup(client, admin, riya)
    pol = client.put("/admin/ads/policy", json={"cpmRate": 15000, "placeRates": [{"id": "metro", "name": "Metro states", "states": ["MH", "KA"], "cpmRate": 30000}]}, headers=admin)
    assert pol.status_code == 200, pol.text
    # C41: a platform fee change waits for a second person (the money approval), so the fee is asked on its own and approved
    from tests.test_makerchecker import finance_staff
    fee = client.put("/admin/ads/policy", json={"fees": [{"id": "platform", "name": "Platform fee", "bps": 1000}]}, headers=admin)
    assert fee.status_code == 202 and fee.json()["approvalRequired"], fee.text
    assert client.post(f"/admin/approvals/requests/{fee.json()['request']['id']}/approve", headers=finance_staff(client), json={"note": "checked"}).status_code == 200
    assert client.put("/admin/ads/policy", json={"fees": [{"id": "x", "name": "Too much", "bps": 6000}]}, headers=admin).status_code == 400
    assert client.put("/admin/ads/policy", json={"placeRates": [{"id": "x", "name": "Bad", "states": ["Maharashtra"], "cpmRate": 100}]}, headers=admin).status_code == 400
    q = client.post("/business/campaigns/quote", json={"pricing": "cpm", "budget": 100_000, "startAt": 0, "endAt": 86_400_000,
                                                       "targeting": {"zone": {"states": ["KA"]}}}, headers=riya).json()
    assert q["slab"] == {"id": "metro", "name": "Metro states"} and q["rate"] == {"cpm": 33000, "base": 30000} and q["fees"][0]["amount"] == 3000
    india = client.post("/business/campaigns/quote", json={"pricing": "cpm", "budget": 100_000, "startAt": 0, "endAt": 86_400_000}, headers=riya).json()
    assert india["slab"] is None and india["rate"]["cpm"] == 16500
    from app.ad_pricing import price
    from app.routes_advertisers import policy
    with SessionLocal() as db: assert price(policy(db), {"zone": {"states": ["KA"]}})["cpm"] == q["rate"]["cpm"]


@pytest.mark.usefixtures("dated")
def test_all_india_can_pay_the_top_place_rate_when_the_owner_says_so(client, admin, riya):
    setup(client, admin, riya)
    client.put("/admin/ads/policy", json={"cpmRate": 15000, "placeRates": [{"id": "metro", "name": "Metro", "states": ["MH"], "cpmRate": 30000}]}, headers=admin)
    body = {"pricing": "cpm", "budget": 100_000, "startAt": 0, "endAt": 86_400_000}
    assert client.post("/business/campaigns/quote", json=body, headers=riya).json()["rate"]["cpm"] == 15000          # default: base rate
    assert client.put("/admin/ads/policy", json={"allIndiaUsesHighest": True}, headers=admin).status_code == 200
    q = client.post("/business/campaigns/quote", json=body, headers=riya).json()
    assert q["rate"]["cpm"] == 30000 and q["slab"]["id"] == "metro"
