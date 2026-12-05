"""R168 VibeGovern admin side: rules over the one settings registry, ?was version check, a second person for privacy/safety/money rows, rollback, counts only."""
from app import models as M
from app.db import SessionLocal


def get(client, h): return client.get("/admin/settings-registry", headers=h).json()


def test_staff_read_and_save_a_low_row(client, admin, riya):
    assert client.get("/admin/settings-registry", headers=riya).status_code in (401, 403)
    r = get(client, admin); assert any(x["id"] == "shield.hideLikes" for x in r["rows"]) and "versions" in r
    ok = client.put("/admin/settings-registry", headers=admin, json={"rules": {"shield.hideLikes": {"enabled": False, "junk": 1}}, "was": r["version"], "reason": "trial in one zone"})
    assert ok.status_code == 200, ok.text
    after = get(client, admin); row = next(x for x in after["rows"] if x["id"] == "shield.hideLikes")
    assert row["rule"] == {"enabled": False} and after["version"] == r["version"] + 1      # unknown keys are dropped
    assert client.put("/admin/settings-registry", headers=admin, json={"rules": {}, "was": r["version"], "reason": "stale page"}).status_code == 409


def test_a_high_row_waits_for_a_second_person(client, admin):
    from tests.test_makerchecker import finance_staff
    v = get(client, admin)["version"]
    r = client.put("/admin/settings-registry", headers=admin, json={"rules": {"shield.private": {"default": True}}, "was": v, "reason": "private by default"})
    assert r.status_code == 202 and r.json()["approvalRequired"], r.text
    assert get(client, admin)["version"] == v      # nothing saved yet
    rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=finance_staff(client), json={"note": "checked with legal"}).status_code == 200
    assert next(x for x in get(client, admin)["rows"] if x["id"] == "shield.private")["rule"] == {"default": True}


def test_rollback_and_counts_only(client, admin):
    v0 = get(client, admin)["version"]
    client.put("/admin/settings-registry", headers=admin, json={"rules": {"shield.hideLikes": {"enabled": False}}, "was": v0, "reason": "first change"})
    client.put("/admin/settings-registry", headers=admin, json={"rules": {}, "was": v0 + 1, "reason": "second change"})
    back = client.post(f"/admin/settings-registry/rollback/{v0 + 1}", headers=admin, json={"was": v0 + 2, "reason": "undo the second"})
    assert back.status_code == 200, back.text
    assert next(x for x in get(client, admin)["rows"] if x["id"] == "shield.hideLikes")["rule"] == {"enabled": False}
    c = client.get("/admin/settings-registry/shield.hideLikes/choices", headers=admin).json()
    assert isinstance(c["counts"], dict) and all(n % 10 == 0 for n in c["counts"].values())      # rounded, folded: never one person
