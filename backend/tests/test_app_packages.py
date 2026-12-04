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
    assert client.get("/app/pinning").json() == {"on": False, "hosts": {}}          # OFF: phones never pin
    monkeypatch.setitem(BASE["features"], "certPinning", True)
    assert client.get("/app/pinning").json() == {"on": True, "hosts": {"api.vibeloop.app": [P1, P2]}}
    monkeypatch.setitem(BASE["features"], "certPinning", False)
    assert client.get("/app/pinning").json()["on"] is False                          # the remote off switch, asked before pinning starts


def test_package_switches_start_off():
    for k in ("certPinning", "shareReceive", "view360Sphere"): assert BASE["features"][k] is False
