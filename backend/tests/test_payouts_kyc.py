import base64, hashlib, hmac, json, time
import pytest
from app.db import SessionLocal
from app import models as M
from app import ledger as L
from app.payouts import CreatorKyc
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


class FakeResp:
    def __init__(self, code, body): self.status_code, self._b = code, body
    def json(self): return self._b

@pytest.fixture()
def providers(monkeypatch):
    st = {"calls": [], "cf_status": "PENDING"}
    def post(url, json=None, headers=None, **k):
        st["calls"].append((url, json, headers or {}))
        if url.endswith("/contacts"): return FakeResp(200, {"id": "cont_1"})
        if url.endswith("/fund_accounts"): return FakeResp(200, {"id": "fa_1"})
        if url.endswith("/payouts"): return FakeResp(200, {"id": "pout_1", "status": "processing"})
        if url.endswith("/transfers"): return FakeResp(200, {"cf_transfer_id": "cft_1", "status": st["cf_status"]})
        return FakeResp(400, {"message": "bad"})
    from app.providers import razorpayx, cashfree_payouts
    monkeypatch.setattr(razorpayx.httpx, "post", post); monkeypatch.setattr(cashfree_payouts.httpx, "post", post)
    return st

def setup(c, admin):
    c.put("/admin/money/settings", json={"money": True, "holdDays": 0, "minPayout": 1000}, headers=admin)
    c.put("/admin/integrations", json={"razorpayx": {"keyId": "rzp_test_x", "keySecret": "s", "accountNumber": "2323230000000000", "webhookSecret": "rzpx_wh"},
                                       "cashfreePayouts": {"clientId": "cf", "clientSecret": "s", "webhookSecret": "cfp_wh"}}, headers=admin)
    db = SessionLocal(); L.adjust(db, "usr_riya", 100000, "test credit", "kyc-seed-0001", "t"); db.commit(); db.close()

def request_payout(c, riya, rupees=100):
    t = c.post("/approvals", headers=riya, json={"action": "payout", "payload": f"{rupees:g}"}).json()["token"]
    return c.post("/payouts", headers=riya, json={"amount": rupees, "approvalToken": t})

def approve(c, admin, pid):
    at = c.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{pid}:approved"}).json()["token"]
    c.post(f"/admin/payouts/{pid}/decide", headers=admin, json={"decision": "approved", "approvalToken": at})

KYC = {"legalName": "Riya Kapoor", "pan": "abcde1234f", "bankAccount": "123456789012", "ifsc": "HDFC0001234"}


def test_kyc_submit_validate_mask_verify(client, admin, riya):
    assert client.get("/me/kyc", headers=riya).json() == {"status": "none", "required": True}
    assert client.put("/me/kyc", json={**KYC, "pan": "12345"}, headers=riya).status_code == 422
    assert client.put("/me/kyc", json={**KYC, "pan": "ABCDE12345"}, headers=riya).status_code == 400
    assert client.put("/me/kyc", json={**KYC, "ifsc": "HDFC1234"}, headers=riya).status_code == 400
    assert client.put("/me/kyc", json={"legalName": "Riya", "pan": "ABCDE1234F"}, headers=riya).status_code == 400  # no bank/UPI
    k = client.put("/me/kyc", json=KYC, headers=riya).json()
    assert k["status"] == "pending" and k["pan"] != "ABCDE1234F" and k["pan"].endswith("234F") and "123456789012" not in json.dumps(k)
    db = SessionLocal(); row = db.get(CreatorKyc, "usr_riya"); assert "ABCDE1234F" not in row.pan_enc; db.close()  # encrypted at rest
    assert client.post("/admin/kyc/usr_riya", json={"status": "rejected"}, headers=admin).status_code == 400  # needs a reason
    assert client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=riya).status_code == 403
    assert client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin).json()["status"] == "verified"
    assert client.put("/me/kyc", json={**KYC, "bankAccount": "999999999999"}, headers=riya).json()["status"] == "pending"  # change → re-verify


def test_payout_request_blocked_without_kyc(client, admin, riya):
    setup(client, admin)
    assert request_payout(client, riya).status_code == 403
    client.put("/admin/kyc/settings", json={"required": False}, headers=admin)
    assert request_payout(client, riya).status_code == 200


def test_razorpayx_send_and_webhook(client, admin, riya, providers):
    setup(client, admin)
    client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    p = request_payout(client, riya).json()
    assert client.post(f"/admin/payouts/{p['id']}/send", json={"provider": "razorpayx"}, headers=admin).status_code == 409  # not approved
    approve(client, admin, p["id"])
    s = client.post(f"/admin/payouts/{p['id']}/send", json={"provider": "razorpayx"}, headers=admin).json()
    assert s["status"] == "processing" and s["ref"] == "pout_1"
    url, body, hdrs = providers["calls"][-1]
    assert body["amount"] == 10000 and body["mode"] == "IMPS" and hdrs["X-Payout-Idempotency"] == p["id"]
    fa = next(c for c in providers["calls"] if c[0].endswith("/fund_accounts"))[1]
    assert fa["bank_account"] == {"name": "Riya Kapoor", "ifsc": "HDFC0001234", "account_number": "123456789012"}
    ev = json.dumps({"event": "payout.processed", "payload": {"payout": {"entity": {"id": "pout_1", "status": "processed", "utr": "UTR555", "notes": {"payoutId": p["id"]}}}}}).encode()
    assert client.post("/webhooks/razorpayx", content=ev, headers={"X-Razorpay-Signature": "bad"}).status_code == 401
    good = {"X-Razorpay-Signature": hmac.new(b"rzpx_wh", ev, hashlib.sha256).hexdigest(), "X-Razorpay-Event-Id": "evx1"}
    assert client.post("/webhooks/razorpayx", content=ev, headers=good).json()["status"] == "paid"
    e = client.get("/me/earnings", headers=riya).json()
    assert e["paid"] == 10000 and e["available"] == 90000
    t = client.get(f"/admin/payouts/{p['id']}/transfer", headers=admin).json()
    assert t["status"] == "paid" and t["ref"] == "UTR555"


def test_cashfree_payout_fails_and_money_returns(client, admin, riya, providers):
    setup(client, admin)
    client.put("/me/kyc", json={"legalName": "Riya Kapoor", "pan": "ABCDE1234F", "vpa": "riya@okhdfc"}, headers=riya)
    client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    p = request_payout(client, riya).json(); approve(client, admin, p["id"])
    client.post(f"/admin/payouts/{p['id']}/send", json={"provider": "cashfreePayouts"}, headers=admin)
    body = providers["calls"][-1][1]
    assert body["transfer_id"] == p["id"] and body["transfer_mode"] == "upi" and body["beneficiary_details"]["beneficiary_instrument_details"] == {"vpa": "riya@okhdfc"}
    assert client.get("/me/earnings", headers=riya).json()["available"] == 90000
    ts = str(int(time.time())); ev = json.dumps({"type": "TRANSFER_FAILED", "data": {"transfer": {"transfer_id": p["id"], "status": "FAILED", "status_description": "Invalid VPA"}}}).encode()
    sig = base64.b64encode(hmac.new(b"cfp_wh", ts.encode() + ev, hashlib.sha256).digest()).decode()
    assert client.post("/webhooks/cashfree-payouts", content=ev, headers={"x-webhook-timestamp": ts, "x-webhook-signature": sig}).json()["status"] == "failed"
    assert client.get("/me/earnings", headers=riya).json()["available"] == 100000
    db = SessionLocal(); assert db.query(M.Notice).filter_by(user_id="usr_riya", title="Payout failed").count() == 1; db.close()


def test_send_requires_verified_kyc_and_config(client, admin, riya, providers):
    setup(client, admin)
    client.put("/admin/kyc/settings", json={"required": False}, headers=admin)
    p = request_payout(client, riya).json(); approve(client, admin, p["id"])
    assert client.post(f"/admin/payouts/{p['id']}/send", json={"provider": "razorpayx"}, headers=admin).status_code == 409  # never send to unverified details
    client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)


def test_the_company_account_number_is_masked_and_kept(client, admin):
    from app.db import SessionLocal
    from app.routes_integrations import get_config
    put = lambda n: client.put("/admin/integrations", headers=admin, json={"razorpayx": {"keyId": "rzp_test_x", "keySecret": "s", "accountNumber": n}})  # noqa: E731
    assert put("2323230000004321").status_code == 200
    shown = client.get("/admin/integrations", headers=admin).json()["razorpayx"]["accountNumber"]; assert shown == "••••4321"
    assert put(shown).status_code == 200
    with SessionLocal() as db: assert get_config(db, "razorpayx")["accountNumber"] == "2323230000004321"
