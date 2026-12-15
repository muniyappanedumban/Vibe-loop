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


def test_six_digit_code_after_scan(client, riya, admin):
    """Owner 15 Dec: with qrPairCode on, the phone gets 6 numbers; the computer signs in only after typing them; 5 wrong = over."""
    set_features(client, admin, qrPair=True, qrPairCode=True)
    try:
        d, n = _ask(client); poll = {"requestId": d["requestId"], "secret": d["secret"]}
        ok = client.post(f"/me/qr-pair/{d['requestId']}", headers=riya, json={"n": n, "approve": True}).json()
        code = ok["code"]; assert len(code) == 6 and code.isdigit()
        assert client.post("/auth/qr-pair/poll", json=poll).json()["status"] == "code"
        bad = "000000" if code != "000000" else "111111"
        r = client.post("/auth/qr-pair/code", json={**poll, "code": bad}); assert r.status_code == 400 and "4 tries" in r.text
        assert client.post("/auth/qr-pair/code", json={**poll, "secret": "y" * 32, "code": code}).status_code == 400
        out = client.post("/auth/qr-pair/code", json={**poll, "code": code}).json()
        assert out["status"] == "approved" and (out.get("token") or out.get("ticket") or out.get("challenge"))
        assert client.post("/auth/qr-pair/code", json={**poll, "code": code}).status_code == 404                     # used once
        d, n = _ask(client); poll = {"requestId": d["requestId"], "secret": d["secret"]}
        code = client.post(f"/me/qr-pair/{d['requestId']}", headers=riya, json={"n": n, "approve": True}).json()["code"]
        bad = "000000" if code != "000000" else "111111"
        for _ in range(5): client.post("/auth/qr-pair/code", json={**poll, "code": bad})
        assert client.post("/auth/qr-pair/code", json={**poll, "code": code}).status_code == 404                     # locked out
    finally: set_features(client, admin, qrPair=False, qrPairCode=False)
