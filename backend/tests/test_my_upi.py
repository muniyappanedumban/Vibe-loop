"""My UPI ID and QR (admin page myupi): the QR is made and read here, a refused form changes nothing. Burn Rate: typed bills and books only."""
import base64
from app.burn_rate import summary
R = {"reason": "test of my upi"}

def test_the_qr_made_here_reads_back_as_the_same_upi_id(client, admin, riya):
    q = client.get("/admin/money/upi-qr", params={"upiId": "my.shop-1@okaxis", "payee": "Test Co"}, headers=admin); assert q.status_code == 200, q.text
    img = q.json()["picture"].split(",")[1]
    assert client.post("/admin/money/upi-qr/read", headers=admin, json={"image": img}).json() == {"upiId": "my.shop-1@okaxis", "payee": "Test Co"}
    assert client.get("/admin/money/upi-qr", params={"upiId": "bad"}, headers=admin).status_code == 422
    for h in (riya, {}):
        assert client.post("/admin/money/upi-qr/read", headers=h, json={"image": img}).status_code in (401, 403)
        assert client.get("/admin/money/upi-qr", params={"upiId": "a1@bank"}, headers=h).status_code in (401, 403)

def test_pictures_without_a_upi_code_are_refused(client, admin):
    import cv2, numpy as np
    enc = lambda a: base64.b64encode(cv2.imencode(".png", a)[1].tobytes()).decode()
    code = cv2.QRCodeEncoder.create().encode("https://example.com/pay"); web = cv2.resize(cv2.copyMakeBorder(code, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255), None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    for image in (enc(np.full((200, 200), 255, np.uint8)), enc(web), base64.b64encode(b"x" * 80).decode(), "!" * 60): assert client.post("/admin/money/upi-qr/read", headers=admin, json={"image": image}).status_code == 422

def test_a_refused_form_changes_nothing(client, admin):
    assert client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "ifsc": "bad", **R}).status_code == 422
    assert {k["kind"]: k["mode"] for k in client.get("/admin/money/pay-modes", headers=admin).json()["kinds"]}["subscription"] == "gateway"

def test_burn_rate(client, admin, riya):
    d = client.get("/admin/finance/burn-rate", headers=admin).json(); assert d["cash"] is None and d["average"]["burn"] is None
    m = d["months"][1]["month"]; assert client.put(f"/admin/costs/{m}", headers=admin, json={"bills": [{"service": "Servers", "amount": 2_000_000}], "budget": None, "v": 0}).status_code == 200
    d = client.put("/admin/finance/burn-rate", headers=admin, json={"cash": 10_000_000, "asOf": "2026-01-01", "v": 0}).json(); assert d["average"]["out"] >= 2_000_000 and d["cash"] == 10_000_000
    assert client.put("/admin/finance/burn-rate", headers=admin, json={"cash": 1, "asOf": "2026-01-01", "v": 0}).status_code == 409      # somebody else saved meanwhile
    assert client.put("/admin/finance/burn-rate", headers=admin, json={"cash": 1, "asOf": "2999-01-01", "v": 1}).status_code == 422
    assert client.get("/admin/finance/burn-rate", headers=riya).status_code in (401, 403)

def test_runway():
    row = lambda out, inn, running=False: {"running": running, "bills": out, "out": out, "in": inn}
    assert summary([row(9, 0, True), row(200, 100), row(400, 100)], 1000) == {"months": 2, "out": 300, "in": 100, "burn": 200, "runway": 5.0}
    assert summary([row(100, 300)], 1000)["runway"] is None and summary([row(200, 100)], None)["runway"] is None and summary([row(0, 0)], 5)["burn"] is None
