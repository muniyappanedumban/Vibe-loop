"""vlq #350: V2 tab sets behind features.navV2 (off), editable through layers (navV2), old tab deep links aliased."""
def test_off_by_default(client):
    c = client.get("/app-config").json()
    assert [i["key"] for i in c["nav"]["social"]][:1] == ["Home"] and "navAlias" not in c and "navV2" not in c

def test_on_swaps_tabs_and_aliases(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"features": {"navV2": True}, "navV2": {"chat": [{"key": "Work", "label": "Gigs"}]}}).status_code == 200
    c = client.get("/app-config").json()
    assert [i["key"] for i in c["nav"]["social"]] == ["Today", "Explore", "Create", "Spaces", "Me"]
    assert [i["key"] for i in c["nav"]["chat"]] == ["Inbox", "Rooms", "Work", "VaultTab", "HushMe"]
    assert next(i for i in c["nav"]["chat"] if i["key"] == "Work")["label"] == "Gigs"
    assert c["navAlias"]["Home"] == "Today" and c["navAlias"]["Chats"] == "Inbox"
    assert client.put("/admin/config/base", headers=admin, json={"features": {"navV2": True}, "navV2": {"chat": [{"key": "Nope"}]}}).status_code == 400
    off = [{"key": k, "enabled": False} for k in ("Today", "Explore", "Create", "Spaces", "Me")]
    assert client.put("/admin/config/base", headers=admin, json={"features": {"navV2": True}, "navV2": {"social": off}}).status_code == 400
    client.put("/admin/config/base", headers=admin, json={})


# ---- the tabs follow the FINAL value of the switch (#496 holds / modes / rollouts, EM-02-031 schedules) ----
import time
OLD, V2 = ["Home", "Explore", "Create", "Motion", "Profile"], ["Today", "Explore", "Create", "Spaces", "Me"]
WHY = {"reason": "nav v2 launch check"}
now = lambda: int(time.time() * 1000)  # noqa: E731

def cfg(client, h=None): return client.get("/app-config", headers=h or {}).json()

def agree(c):
    """Switch, tabs and aliases always say the same thing, and the internal list never leaks."""
    on = c["features"]["navV2"]; tabs = [i["key"] for i in c["nav"]["social"]]
    assert tabs == (V2 if on else OLD) and [i["key"] for i in c["nav"]["chat"]][0] == ("Inbox" if on else "Chats")
    assert ("navAlias" in c) is on and "navV2" not in c and "_navV2" not in c
    return on

def turn_on(client, admin): assert client.put("/admin/config/base", headers=admin, json={"features": {"navV2": True}}).status_code == 200

def test_hold_and_release(client, admin, riya):
    turn_on(client, admin); assert agree(cfg(client)) and agree(cfg(client, riya))
    assert client.put("/admin/features/holds/navV2", headers=admin, json={"kind": "safety", **WHY}).status_code == 200
    assert agree(cfg(client)) is False and agree(cfg(client, riya)) is False
    assert client.request("DELETE", "/admin/features/holds/navV2", headers=admin, json=WHY).status_code == 200
    assert agree(cfg(client)) and agree(cfg(client, riya))

def test_mode_off_and_platform(client, admin):
    turn_on(client, admin)
    assert client.put("/admin/features/modes/navV2", headers=admin, json={"mode": "off", **WHY}).status_code == 200
    assert agree(cfg(client)) is False
    assert client.put("/admin/features/modes/navV2", headers=admin, json={"mode": "on", "platforms": ["ios"], **WHY}).status_code == 200
    from app import config_resolver as R
    from app.db import SessionLocal
    with SessionLocal() as db:
        assert agree(R.resolve(db, None, client={"platform": "ios", "version": "1.0"})) is True
        assert agree(R.resolve(db, None, client={"platform": "android", "version": "1.0"})) is False

def schedule(client, admin, on, start, end):
    return client.put("/admin/feature-schedules", headers=admin, json=[{"key": "nav", "feature": "navV2", "on": on, "startAt": start, "endAt": end}])

def test_schedule_on_off_and_expired(client, admin):
    assert agree(cfg(client)) is False
    assert schedule(client, admin, True, now() - 1000, now() + 600_000).status_code == 200
    assert agree(cfg(client)) is True
    assert schedule(client, admin, True, now() - 2000, now() - 1000).status_code == 200      # over: back to the old tabs
    assert agree(cfg(client)) is False
    turn_on(client, admin); schedule(client, admin, False, now() - 1000, now() + 600_000)
    assert agree(cfg(client)) is False
    client.put("/admin/feature-schedules", headers=admin, json=[])
    assert agree(cfg(client)) is True

def test_hold_wins_over_a_schedule(client, admin):
    schedule(client, admin, True, now() - 1000, now() + 600_000)
    client.put("/admin/features/holds/navV2", headers=admin, json={"kind": "legal", **WHY})
    assert agree(cfg(client)) is False
    client.request("DELETE", "/admin/features/holds/navV2", headers=admin, json=WHY)
    client.put("/admin/feature-schedules", headers=admin, json=[])

def test_rollout_gives_each_person_one_whole_tab_set(client, admin):
    from tests.test_feature_registry import second_staff, cohort_users
    from app import config_resolver as R, models as M
    from app.db import SessionLocal
    turn_on(client, admin); checker = second_staff(client)
    client.put("/admin/features/rollouts/navV2", headers=admin, json={"pct": 50, **WHY})
    client.post("/admin/features/rollouts/navV2/submit", headers=admin, json=WHY)
    ro = client.post("/admin/features/rollouts/navV2/publish", headers=checker, json=WHY).json(); assert ro["state"] == "published"
    with SessionLocal() as db:                                              # a fixed salt, so both sides of the cohort exist
        row = db.get(M.KV, ("appcfg", "featureRollouts")); v = dict(row.value); ids = [u.id for u in db.query(M.User).all()]
        from app import feature_registry as FR
        salt = next(s for s in (f"s{i}" for i in range(500)) if 0 < sum(FR.in_cohort(s, "navV2", i, 50) for i in ids) < len(ids))
        row.value = {**v, "navV2": {**v["navV2"], "salt": salt}}
        from app.routes_config import bump
        bump(db); db.commit()
    inside, outside = cohort_users("navV2", salt, 50); assert inside and outside
    with SessionLocal() as db:
        for ids, want in ((inside, True), (outside, False), (inside, True)):   # again: the shared cache entry must not carry over
            for uid in ids: assert agree(R.resolve(db, db.get(M.User, uid))) is want
    assert agree(cfg(client)) is False                                       # signed out = outside

def test_every_v2_item_off_is_refused_even_while_the_switch_is_off(client, admin):
    """A schedule could switch V2 on later and leave nobody any tab."""
    off = [{"key": k, "enabled": False} for k in V2]
    assert client.put("/admin/config/base", headers=admin, json={"navV2": {"social": off}}).status_code == 400

def test_renamed_tab_label_reaches_the_v2_set_when_a_schedule_turns_it_on(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"languages": {"strings": {"nav.Today": "Aaj"}}}).status_code == 200
    schedule(client, admin, True, now() - 1000, now() + 600_000)
    assert cfg(client)["nav"]["social"][0]["label"] == "Aaj"
    client.put("/admin/feature-schedules", headers=admin, json=[])
