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


# ---- 27 Dec, owner: "everything easy". One press, one Yes at most, Undo, and a group button.
def _on(c, h, k): return c.get(f"/admin/turn-on/{k}", headers=h).json()["on"]


def test_the_one_yes_names_money_and_protection_only(client, admin):
    from app.settings_guard import money_switches
    assert client.get("/admin/turn-on/taxRules", headers=admin).json()["asks"] == [] or "taxRules" in money_switches()
    assert client.get("/admin/turn-on/voiceOnce", headers=admin).json()["asks"] == []
    k = next(k for k in sorted(money_switches()) if k in BASE["features"] and not BASE["features"][k])
    assert client.get(f"/admin/turn-on/{k}", headers=admin).json()["asks"][0] == {"key": k, "name": client.get(f"/admin/turn-on/{k}", headers=admin).json()["name"], "why": "money"}


def test_undo_takes_back_this_press_and_leaves_what_changed_since(client, admin, riya):
    key = "storyAddYours"; r = client.put(f"/admin/turn-on/{key}", headers=admin).json(); also = [x["key"] for x in r["also"]]; assert r["on"] and r["undo"]
    assert client.post("/admin/turn-on-undo", headers=riya, json={"id": r["undo"]}).status_code == 403
    d = client.post("/admin/turn-on-undo", headers=admin, json={"id": r["undo"]}); assert d.status_code == 200, d.text
    assert set(d.json()["back"]) == {key, *also} and not any(_on(client, admin, k) for k in (key, *also))
    assert client.post("/admin/turn-on-undo", headers=admin, json={"id": r["undo"]}).status_code == 409      # once
    first = client.put("/admin/turn-on/voiceOnce", headers=admin).json()["undo"]; second = client.put(f"/admin/turn-on/{key}", headers=admin).json()["undo"]
    assert client.post("/admin/turn-on-undo", headers=admin, json={"id": first}).status_code == 409      # nothing older
    assert client.put(f"/admin/features/center/{key}/switch", headers=admin, json={"on": False, "reason": "somebody else"}).status_code == 200
    d = client.post("/admin/turn-on-undo", headers=admin, json={"id": second}).json(); assert key in d["left"] and _on(client, admin, "voiceOnce")
    client.put("/admin/features/center/voiceOnce/switch", headers=admin, json={"on": False, "reason": "clean up"})


def test_undo_puts_a_limit_back(client, admin):
    assert client.put("/admin/features/modes/voiceOnce", headers=admin, json={"mode": "off", "reason": "closed by hand"}).status_code == 200
    r = client.put("/admin/turn-on/voiceOnce", headers=admin).json(); assert "voiceOnce" not in FR_modes()
    assert client.post("/admin/turn-on-undo", headers=admin, json={"id": r["undo"]}).status_code == 200 and FR_modes()["voiceOnce"]["mode"] == "off"
    client.put("/admin/features/modes/voiceOnce", headers=admin, json={"mode": "on", "reason": "clean up"})


def FR_modes():
    from app.db import SessionLocal
    with SessionLocal() as db: return FR.modes(db)


def test_the_group_button_leaves_out_money_held_and_untried_parts(client, admin, riya):
    from app import launch_control as L
    from app.db import SessionLocal
    from app.engines27 import NEW_KEYS
    from app.settings_guard import money_switches
    with SessionLocal() as db: rows = {r["id"]: r for r in L.rows(db)}
    good = next(k for k, r in rows.items() if r["state"] == "needs" and not r["blocks"] and not r["alone"] and not L.held(k) and (r["built"] or "").startswith("Tests:") and not FR.META[k][3])
    money = next(k for k in sorted(money_switches()) if rows.get(k, {}).get("state") == "needs"); eng = next(k for k in NEW_KEYS if k in rows and L.held(k)); body = {"keys": [good, money, eng, "walkHome", "nosuch"]}
    assert client.post("/admin/turn-on-many", headers=riya, json=body).status_code == 403
    d = client.post("/admin/turn-on-many", headers=admin, json={**body, "dryRun": True}).json()
    assert [x["id"] for x in d["on"]] == [good] and {money, eng} <= {x["id"] for x in d["left"]} and all(x["why"] for x in d["left"]) and not _on(client, admin, good)
    d = client.post("/admin/turn-on-many", headers=admin, json=body).json(); assert _on(client, admin, good) and not _on(client, admin, money) and not _on(client, admin, eng)
    assert client.post("/admin/turn-on-undo", headers=admin, json={"id": d["undo"]}).json()["back"] and not _on(client, admin, good)


def test_a_sign_only_where_it_would_not_work(client, admin):
    got = {i["id"]: i for i in client.get("/admin/launch", headers=admin).json()["items"]}
    assert got["voiceOnce"]["state"] == "needs" and got["voiceOnce"]["blocks"] is None      # it works when pressed: no sign
    assert all(i["blocks"] for i in got.values() if i["why"] == "Not built yet, or no screen uses it") and not any(i["blocks"] for i in got.values() if i["state"] == "on")


def test_the_go_list_names_real_engines_and_nothing_that_waits():
    from app import feature_center as FC, launch_control as L
    h = L._hold(); assert not set(h["go"]) & set(h["hold"]) and not (set(h["go"]) | set(h["hold"])) - set(FC.ids()) and len(h["go"]) == len(set(h["go"]))
    assert all(L.held(k) is None for k in h["go"]) and all(L.held(k) for k in h["hold"])


def test_raji_for_everybody_never_comes_along_silently(client, admin):
    """The owner keeps RAJI for chosen people: a part that needs it asks one Yes, and the group button leaves it out."""
    from app.launch_control import held, own_risk
    k = next(k for k, m in sorted(FR.META.items()) if "rji" in m[3] and k in BASE["features"] and not BASE["features"][k] and not held(k) and not own_risk(k, set()))
    assert "rji" in [a["key"] for a in client.get(f"/admin/turn-on/{k}", headers=admin).json()["asks"]] or _on(client, admin, "rji")
    if not _on(client, admin, "rji"): assert k in [x["id"] for x in client.post("/admin/turn-on-many", headers=admin, json={"keys": [k], "dryRun": True}).json()["left"]]
