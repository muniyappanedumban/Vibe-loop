"""AUDIT20 (owner "do it all", 20 Dec), vl3 rows: provider health + key age (A3-31/32), Hush private places never serve ads (A3-10),
logs never keep a key (A3-35)."""
from tests.conftest import login
from tests.test_ad_creatives import setup, go_live, fake_provider  # noqa: F401  (fixture)
import pytest


FAKE = "test-" + "x" * 8   # built at runtime so secret scanners see no key


def test_health_is_off_then_dates_only(client, admin):
    assert client.get("/admin/integrations/health", headers=admin).status_code == 404            # switch OFF
    r = client.put("/admin/config/base", json={"features": {"integrationHealth": True}}, headers=admin); assert r.status_code == 200
    client.put("/admin/integrations", json={"msg91": {"authKey": FAKE}}, headers=admin)
    from app.db import SessionLocal
    from app.integration_health import note
    with SessionLocal() as db:
        for _ in range(3): note(db, "msg91", False)
        db.commit()
    body = client.get("/admin/integrations/health", headers=admin)
    assert body.status_code == 200 and FAKE not in body.text
    m = next(i for i in body.json()["items"] if i["name"] == "msg91")
    assert m["configured"] and m["keyAgeDays"] == 0 and not m["rotateDue"] and m["failsInRow"] == 3 and m["alert"]
    with SessionLocal() as db: note(db, "msg91", True); db.commit()
    m = next(i for i in client.get("/admin/integrations/health", headers=admin).json()["items"] if i["name"] == "msg91")
    assert m["failsInRow"] == 0 and not m["alert"] and m["lastOk"]


def test_health_needs_config_permission(client, admin, riya):
    client.put("/admin/config/base", json={"features": {"integrationHealth": True}}, headers=admin)
    assert client.get("/admin/integrations/health", headers=riya).status_code in (401, 403)


@pytest.mark.usefixtures("dated")
def test_hush_private_places_never_serve_ads_even_if_admin_lists_them(client, admin, riya):
    a, cp = setup(client, admin, riya)
    private = ["hush_chat", "hush_room", "hush_call", "chat_room", "call", "hush_dm"]
    client.put("/admin/ads/policy", json={"placements": ["feed", "hush_inbox", *private]}, headers=admin)
    client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "budget", "startAt", "endAt")}, "placements": ["feed"]}, headers=riya)
    go_live(client, admin, riya, cp)
    v = login(client, "u5@demo.vibeloop.app")
    for p in private: assert client.get(f"/ads/slot?place={p}", headers=v).json().get("ad") is None, p


def test_logs_never_keep_keys():
    from app.logsafe import redact
    for s in ["authKey=SECRET123", "Authorization: Bearer abc.def.ghi", '{"keySecret": "zzz999"}', "webhookSecret=whs_1"]:
        assert not any(x in redact(s) for x in ("SECRET123", "abc.def.ghi", "zzz999", "whs_1")), s
