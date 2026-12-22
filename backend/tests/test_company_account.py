"""Owner, 16 Dec: everything LoopVib earns goes to the company's one account; never to a person's."""
import json, pathlib, re
from app import company_account as A, crypto_store as C, models as M, pay_live as P
from app.db import SessionLocal
from tests.test_admin_roles import as_role

NAME = "Acme Social Private Limited"; NUM = "9988774321"; APP = pathlib.Path(A.__file__).parent

def name(v=NAME):
    with SessionLocal() as db: db.merge(M.KV(ns="legal", key="settings", value={"businessName": v})); db.commit()

def put(c, h, num=NUM): return c.put("/admin/company/account", json={"holder": "ACME SOCIAL PVT. LTD.", "bank": "HDFC Bank", "number": num, "again": num, "ifsc": "hdfc0001234", "reason": "first account"}, headers=h)

def set_account(c, admin, num=NUM):
    name(); r = put(c, admin, num); assert r.status_code == 202, r.text
    r = c.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", json={"note": "ok"}, headers=as_role(c, "finance_admin")); assert r.json()["status"] == "executed", r.text

def said(c, admin, g="razorpay"): return {x["name"]: x["confirmed"] for x in c.get("/admin/company/account/gateways", headers=admin).json()["gateways"]}[g]


def test_a_members_account_is_refused(client, admin):
    from app.payouts import CreatorKyc
    name()
    with SessionLocal() as db: db.merge(CreatorKyc(creator_id="u1", legal_name="Riya", pan_enc="x", bank_enc=C.encrypt(json.dumps({"account": "00" + NUM, "ifsc": "HDFC0001234"})))); db.commit()
    assert put(client, admin).status_code == 422


def test_the_written_record_of_the_account_and_its_gateways(client, admin, riya):
    """What stops real money is the owner's activation (test_pay_activate); this is the record beside it."""
    ok = lambda g="razorpay", n="4321", y=True, h=admin: client.put("/admin/company/account/gateways", json={"gateway": g, "last4": n, "yes": y}, headers=h)      # noqa: E731
    assert ok(h=riya).status_code == 403 and not said(client, admin) and ok().status_code == 409
    set_account(client, admin); assert not said(client, admin) and ok(n="1111").status_code == 400 and ok(g="stripe").status_code == 422
    assert ok().status_code == 200 and said(client, admin) and not said(client, admin, "payu")
    d = client.get("/admin/company/account/gateways", headers=admin).json(); assert d["missing"] is None and {"shop_fee", "shop_wallet", "shop_banner"} <= {x["kind"] for x in d["income"]}
    name("Other Company Limited"); assert not said(client, admin)      # the name moved on
    name(); assert said(client, admin); assert ok(y=False).status_code == 200 and not said(client, admin); ok(); set_account(client, admin, "5550001111"); assert not said(client, admin)      # another account: confirm again
    with SessionLocal() as db: assert P.open_for(db, "razorpay", {"keyId": "rzp_test_x"}) and not P.open_for(db, "razorpay", {"keyId": "rzp_live_x"})      # test mode never asks; live keys nobody activated take nothing


def test_no_payment_of_ours_uses_a_persons_upi_id():
    """One door makes payment links (create_order), and upi:// links exist only between two people."""
    src = {f.name: f.read_text() for f in APP.rglob("*.py") if "i18n" not in str(f)}
    assert {n for n, s in src.items() if "upi://pay?" in s or '"upi://pay"' in s} == {"chat_upi.py", "rji_phone.py", "lift_money.py", "pay_direct.py", "money_next.py", "creator_affiliate.py"}      # lift_money: a thank-you, from the person to the driver.
    # pay_direct (owner 21 Dec, payDirectUpi/paySellerUpi OFF): the COMPANY's UPI ID typed by the admin, or a shop order paid to the store owner's own UPI ID;
    # money_next counterQr (OFF): a store's own counter QR; creator_affiliate affiliateUpiDirect (OFF): the seller pays the creator. None of them is a LoopVib payment to a person's UPI.
    assert {n for n, s in src.items() if re.search(r"ADAPTERS\[[^\]]+\]\.create_link\(", s)} == {"routes_money.py"}
    for n in ("shop_pay.py", "shop_banner_money.py", "routes_money.py", "pay_pages.py", "chat_upi.py", "rji_phone.py"): assert n in src
    assert all("upiIdEnc" not in src[n] and "vpa_enc" not in src[n] for n in src if n.startswith(("shop_pay", "shop_banner", "pay_", "routes_money", "ads")))
    assert "create_order" not in src["chat_upi.py"] and "create_order" not in src["rji_phone.py"]
