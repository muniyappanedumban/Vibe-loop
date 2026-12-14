"""Owner decision 5: the server side of certificate pinning (and the two other package switches), all OFF."""
import base64
import hashlib
from app.config_resolver import BASE

P1, P2 = (base64.b64encode(hashlib.sha256(x).digest()).decode() for x in (b"live key", b"backup key"))


def test_pins_need_a_backup_and_only_go_out_while_on(client, admin, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.put("/admin/pinning", headers=riya, json={"hosts": {}}).status_code in (401, 403)
    assert client.put("/admin/pinning", headers=admin, json={"hosts": {"api.vibeloop.app": [P1]}}).status_code == 400      # no backup
    assert client.put("/admin/pinning", headers=admin, json={"hosts": {"api.vibeloop.app": [P1, "nope"]}}).status_code == 400
    assert client.put("/admin/pinning", headers=admin, json={"hosts": {"not a host": [P1, P2]}}).status_code == 400
    assert client.put("/admin/pinning", headers=admin, json={"hosts": {"api.vibeloop.app": [P1, P2]}}).status_code == 200
    from app import cache as C
    monkeypatch.setattr(C.cache, "get_or_set", lambda key, ttl, f: f())      # the minute's cache would hide each step here
    assert client.get("/app/pinning").json()["on"] is False                          # OFF: phones never pin
    monkeypatch.setitem(BASE["features"], "certPinning", True)
    r = client.get("/app/pinning").json(); assert r["on"] is False and r["sig"] is None   # no signing key on the server: nobody pins
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    k = Ed25519PrivateKey.generate(); raw = k.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    monkeypatch.setenv("VL_PIN_SIGNING_KEY", base64.b64encode(raw).decode())
    r = client.get("/app/pinning").json(); assert r["on"] is True and r["hosts"] == {"api.vibeloop.app": [P1, P2]} and r["until"] > r["at"]
    import json
    body = {x: r[x] for x in ("on", "hosts", "at", "until")}
    k.public_key().verify(base64.b64decode(r["sig"]), json.dumps(body, sort_keys=True, separators=(",", ":")).encode())   # raises if forged
    monkeypatch.setitem(BASE["features"], "certPinning", False)
    r = client.get("/app/pinning").json(); assert r["on"] is False and r["sig"]         # a signed "off": the remote way out

def test_package_switches_start_off():
    for k in ("certPinning", "shareReceive", "view360Sphere"): assert BASE["features"][k] is False
