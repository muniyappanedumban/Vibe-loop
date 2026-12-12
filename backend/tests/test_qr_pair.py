"""Owner 12 Dec (e): sign a computer in by QR. OFF = 404. The QR never carries the poll secret; one approval, one use;
expired and denied requests never sign in; another person can't look at or approve someone's request with a wrong nonce."""
from tests.test_v5 import set_features


def _ask(client):
    r = client.post("/auth/qr-pair", headers={"user-agent": "Chrome on Mac"}); assert r.status_code == 200, r.text
    d = r.json(); rid, n = d["qr"].removeprefix("vibeloop://pair/").split(".", 1)
    assert rid == d["requestId"] and d["secret"] not in d["qr"]
    return d, n


def test_off_by_default(client, riya):
    assert client.post("/auth/qr-pair").status_code == 404
    assert client.post("/auth/qr-pair/poll", json={"requestId": "abc", "secret": "x" * 24}).status_code == 404


def test_scan_look_approve_sign_in_once(client, riya, admin):
    set_features(client, admin, qrPair=True)
    try:
        d, n = _ask(client); poll = {"requestId": d["requestId"], "secret": d["secret"]}
        assert client.post("/auth/qr-pair/poll", json=poll).json()["status"] == "pending"
        assert client.post(f"/me/qr-pair/{d['requestId']}/look", headers=riya, json={"n": "wrongnonce1"}).status_code == 404
        seen = client.post(f"/me/qr-pair/{d['requestId']}/look", headers=riya, json={"n": n}).json()
        assert seen["device"] == "Chrome on Mac" and "expiresAt" in seen
        assert client.post("/auth/qr-pair/poll", json={**poll, "secret": "y" * 32}).status_code == 400
        assert client.post(f"/me/qr-pair/{d['requestId']}", headers=riya, json={"n": n, "approve": True}).json()["status"] == "approved"
        assert client.post(f"/me/qr-pair/{d['requestId']}", headers=admin, json={"n": n, "approve": True}).status_code == 404   # approved once
        out = client.post("/auth/qr-pair/poll", json=poll).json()
        assert out["status"] == "approved" and (out.get("token") or out.get("ticket") or out.get("challenge"))
        assert client.post("/auth/qr-pair/poll", json=poll).json()["status"] == "expired"                                    # used once
    finally: set_features(client, admin, qrPair=False)


def test_denied_never_signs_in(client, riya, admin):
    set_features(client, admin, qrPair=True)
    try:
        d, n = _ask(client)
        assert client.post(f"/me/qr-pair/{d['requestId']}", headers=riya, json={"n": n, "approve": False}).json()["status"] == "denied"
        assert client.post("/auth/qr-pair/poll", json={"requestId": d["requestId"], "secret": d["secret"]}).json()["status"] == "denied"
    finally: set_features(client, admin, qrPair=False)
