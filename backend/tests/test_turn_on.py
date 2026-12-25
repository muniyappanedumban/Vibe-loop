"""A closed part names its switch to staff, and staff turn it on there, with what it needs (owner 24 Dec)."""
import pytest
from app import config
from app.config_resolver import BASE
from app import feature_registry as FR


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def test_a_closed_page_names_its_switch_and_opens_in_one_press(client, admin):
    r = client.get("/admin/finance/tax-rules", headers=admin)
    assert r.status_code == 404 and r.headers["x-switch-off"] == "taxRules"
    look = client.get("/admin/turn-on/taxRules", headers=admin).json()
    assert look["on"] is False and look["stop"] is None and look["name"] != ""
    assert client.put("/admin/turn-on/taxRules", headers=admin).json()["on"] is True
    r = client.get("/admin/finance/tax-rules", headers=admin)
    assert r.status_code == 200 and "x-switch-off" not in r.headers


def test_what_it_needs_comes_on_with_it(client, admin):
    key = next(k for k, m in sorted(FR.META.items()) if m[3] and m[0] != "money" and k in BASE["features"] and not BASE["features"][k]
               and not any(d == "sealed" for d in m[3]) and any(BASE["features"].get(d) is False for d in m[3]))
    also = {x["key"] for x in client.get(f"/admin/turn-on/{key}", headers=admin).json()["also"]}
    assert also
    r = client.put(f"/admin/turn-on/{key}", headers=admin); assert r.status_code == 200 and r.json()["on"] is True, r.text
    assert all(client.get(f"/admin/turn-on/{k}", headers=admin).json()["on"] for k in also)


def test_sealed_never_comes_along(client, admin):
    assert "sealed" in FR.META["sealedGroups"][3]
    assert client.put("/admin/turn-on/sealedGroups", headers=admin).status_code == 409
    assert client.get("/admin/turn-on/sealed", headers=admin).json()["on"] is False


def test_a_stop_for_safety_is_not_lifted_from_here(client, admin):
    assert client.put("/admin/features/holds/taxRules", headers=admin, json={"kind": "legal", "reason": "asked by law"}).status_code == 200
    assert client.put("/admin/turn-on/taxRules", headers=admin).status_code == 409


def test_only_staff_and_only_real_switches(client, admin, riya):
    assert client.get("/admin/turn-on/taxRules", headers=riya).status_code in (401, 403)
    assert client.put("/admin/turn-on/taxRules", headers=riya).status_code in (401, 403)
    assert client.put("/admin/turn-on/nope", headers=admin).status_code == 404


def test_people_never_get_the_header(client, riya):
    assert "x-switch-off" not in client.get("/me/extensions", headers=riya).headers


def test_the_first_release_lock_is_told(client, admin, monkeypatch):
    monkeypatch.setenv("NO_LIFEREEL", "1")
    assert "first store release" in client.get("/admin/turn-on/lifeReel", headers=admin).json()["note"]


def test_many_switches_in_one_answer(client, admin, riya):
    one = client.get("/admin/turn-on/taxRules", headers=admin).json()
    many = client.get("/admin/turn-on?keys=taxRules,noSuchSwitch,ads,taxRules,adworks.simple", headers=admin).json()["items"]
    assert [x["key"] for x in many] == ["taxRules", "ads", "adworks.simple"] and many[0] == one and all(x["name"] for x in many)
    assert client.get("/admin/turn-on?keys=ads", headers=riya).status_code == 403
    assert client.get("/admin/turn-on?keys=" + ",".join(f"k{i}" for i in range(201)), headers=admin).status_code == 400
