"""R152 part B: the order of the check, asked directly (no database). What the routes promise is in test_r152_acceptance.py."""
from types import SimpleNamespace as NS
import pytest
from app import feature_center as F, models as M

K, DAY = "addons.glow.kudos", 86_400_000

def viewer(plan="", lists=None, kinds=("general",), zone="south", prefs=None, client=None, **u):
    v = F.Viewer(None, NS(**{"id": "x", "role": "user", "verified": False, "created_at": 0, "city": "Salem", "profile": {"birthDate": "2000-01-01"}, "settings": {}, "suspended": False, **u}), {}, zone, client)
    v.__dict__.update(info={"kinds": list(kinds), "lists": lists or {}}, plan=plan, prefs=prefs or {}); v.listed = v.own = True; return v

ALL = {"minAge": 18, "enabled": False, "status": "planned", "audience": {"general": False, "freePlan": False}, "regions": ["north"], "platforms": ["ios"], "modes": {"glow": False}}

def test_the_first_no_wins_in_the_order_of_the_specification():
    rule, seen = dict(ALL), []
    v = viewer(client={"platform": "android"}, prefs={K: {"glow": False}}, profile={"birthDate": "2015-01-01"})
    take = {"legal": "minAge", "disabled": "enabled", "status": "status", "region": "regions", "platform": "platforms", "mode": "modes", "plan": "audience"}
    while (w := F.why(K, rule, v)) and len(seen) < 12:
        seen.append(w)
        if w == "pref_off": break
        if w == "audience": rule["audience"] = {"freePlan": False}
        else: rule.pop(take[w])
    assert seen == ["legal", "disabled", "status", "audience", "region", "platform", "mode", "plan", "pref_off"]

def test_lists():
    deny, allow = viewer(lists={K: {"glow": "deny"}}), viewer(lists={K: {"glow": "allow"}})
    assert F.why(K, {}, deny) == "denied" and F.why(K, {"audience": {"general": False, "freePlan": False}, "regions": ["north"]}, allow) is None
    for r, w in (({"enabled": False}, "disabled"), ({"status": "maintenance"}, "status"), ({"platforms": ["ios"]}, None)): assert F.why(K, r, allow) == w
    assert F.why(K, {}, viewer(lists={K: {"hush": "deny"}})) is None

@pytest.mark.parametrize("rule,who,out", [
    ({"audience": {"newUsers": False}}, {"created_at": 10 ** 14}, "audience"), ({"audience": {"newUsers": False}}, {}, None), ({"audience": {"existingUsers": False}}, {}, "audience"),
    ({"audience": {"creators": False}}, {"kinds": ["creators"]}, "audience"), ({"audience": {"creators": False}}, {"kinds": ["creators", "businesses"]}, None), ({"audience": {"verifiedOnly": True}}, {}, "audience"),
    ({"notRegions": ["south"]}, {}, "region"), ({"cities": ["salem"]}, {}, None), ({"notCities": ["salem"]}, {}, "region"), ({"plans": {"pro": False}}, {"plan": "pro"}, "plan"), ({"plans": {"pro": False}}, {}, None),
    ({"audience": {"paidPlan": False}}, {"plan": "pro"}, "plan"), ({"startsOff": True}, {}, "pref_off"), ({"startsOff": True}, {"prefs": {K: {"glow": True}}}, None), ({"userOff": False}, {"prefs": {K: {"glow": False}}}, None),
    ({"status": "testing"}, {"role": "moderator"}, None), ({"status": "planned"}, {"role": "owner"}, "status"), ("broken", {}, "disabled")])
def test_each_rule(rule, who, out): assert F.why(K, rule, viewer(**who)) == out

def test_nobody_signed_in():
    v = F.Viewer(None, None, {}, "south", None)
    for r, w in (({}, None), ({"audience": {"creators": False}}, "audience"), ({"audience": {"freePlan": False}}, "plan"), ({"minAge": 18}, "legal"), ({"status": "testing"}, "status")): assert F.why(K, r, v) == w

def test_essential_features_have_no_rule_and_the_98_add_ons_are_there():
    assert all(F.why(k, ALL, viewer()) is None and F.essential(k) for k in ("e2ee", "speakUp", "safeSearch", "addons.hush.safeArrival"))
    assert len(F.addons()) == 98 and set(F.addons()) <= F.ids() and all(F.about(k)["name"] and F.about(k)["category"] in F.CATEGORIES for k in F.ids())

def test_a_paid_plan_gives_access(monkeypatch):      # it crashed: the answer had no parts
    from app import access as A, entitlements as E
    monkeypatch.setattr(A, "_switch", lambda *a: True); monkeypatch.setattr(A, "_subjects", lambda *a: [("user", "x")]); monkeypatch.setattr(E, "has", lambda *a, **k: True)      # has() now also takes rules=
    db = NS(scalars=lambda q: NS(all=list), get=lambda *a: None)
    r = A.access(db, NS(id="x", suspended=False, settings={}), "hd_export"); assert r["allowed"] and r["why"] == "plan"

def test_one_switch_changes_nothing_else(client, admin):      # needs a database
    body = {"limits": {"postVideoMaxSec": 45}, "features": {"relatedPosts": False}}
    assert client.put("/admin/config/base", headers=admin, json=body).status_code == 200
    for k in ("relatedPosts", "addons.glow.kudos"): assert client.put(f"/admin/features/center/{k}/switch", headers=admin, json={"on": True, "reason": "a test of one switch"}).status_code == 200
    now = client.get("/admin/config/layers", headers=admin).json(); text = str(now)
    assert "'postVideoMaxSec': 45" in text and "'relatedPosts': True" in text
    from app.db import SessionLocal
    db = SessionLocal(); rows = db.query(M.Audit).filter(M.Audit.action == "feature.switch").all(); db.close()      # LV-G04: every switch change is in the audit log, with who and the reason
    assert len(rows) == 2 and all("a test of one switch" in r.detail and r.actor for r in rows)
    assert client.put("/admin/features/center/nothing/switch", headers=admin, json={"on": True, "reason": "a test of one switch"}).status_code == 404

def test_the_app_gets_core_features_too_and_can_undo_its_choices(client, riya, monkeypatch):      # needs a database
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "extensions", True); cache.clear()
    def mine(): r = client.get("/me/extensions?mode=glow", headers=riya).json(); return r, {x["id"]: x for x in r["items"]}
    _, m = mine(); assert not {"jobs", "staff_scopes", "hiddenVault"} & set(m)
    monkeypatch.setitem(BASE["features"], "jobs", True); cache.clear(); assert "jobs" in mine()[1]
    assert client.put("/me/extensions/push", headers=riya, json={"on": False}).status_code == 403
    for b in ({"on": False}, {"hidden": True}): assert client.put(f"/me/extensions/{K}", headers=riya, json=b).status_code == 200
    for k in (K, "hiddenVault", "addons.hush.safeArrival"): assert client.post(f"/me/extensions/{k}/opened", headers=riya).status_code == 200
    r, m = mine(); assert m[K]["why"] == "pref_off" and m[K]["available"] and not m[K]["on"] and m[K]["hidden"] and r["recent"] == [K]
    for k in ("hiddenVault", "addons.hush.safeArrival"): assert client.put(f"/me/extensions/{k}", headers=riya, json={"pinned": True}).status_code == 200
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db:
        v = db.get(M.KV, (F.LAYOUT, "usr_riya")); assert "hiddenVault" not in str(v.value)                # not stored either
        v.value = {**v.value, "recent": ["hiddenVault", K]}; db.commit(); assert F._layout(db, "usr_riya")["recent"] == [K]
    hush = {x["id"]: x for x in client.get("/me/extensions?mode=hush", headers=riya).json()["items"]}; assert hush["addons.hush.safeArrival"]["canSwitchOff"] is False

def test_only_the_latest_bulk_off_comes_back():
    closed = {"a": 5, "b": 5, "c": 8}
    assert F.back_on(closed, {"a", "b", "c", "alone"}) == {"c"} and F.back_on(closed, {"a", "b", "alone"}) == {"a", "b"} and F.back_on(closed, {"alone"}) == set() == F.back_on({}, {"a"})
    assert F.shown(None) == {} and F.shown("broken") == {"enabled": False} and F.shown({"minAge": 18}) == {"minAge": 18}

def test_nothing_comes_back_on_by_accident(client, admin):      # needs a database
    C, why = "/admin/features/center", "a test of going back"
    A, B, D = "addons.glow.kudos", "addons.hush.pacts", "addons.glow.vibeMeter"
    def now(): r = client.get(C, headers=admin).json(); return r["version"], {x["id"]: x["rule"] for x in r["items"]}
    put = lambda k, rule, was: client.put(f"{C}/{k}", headers=admin, json={"rule": rule, "was": was, "reason": why}).status_code  # noqa: E731
    bulk = lambda **b: client.post(f"{C}/bulk", headers=admin, json={"reason": why, **b}).json()  # noqa: E731
    back = lambda v, seen: client.post(f"{C}/rollback", headers=admin, json={"version": v, "seen": seen, "reason": why}).status_code  # noqa: E731
    assert put(A, {"enabled": False}, {}) == 200                                          # switched off alone
    v1, _ = now(); off = bulk(category="nonessential", enabled=False)["changed"]; assert B in off and D in off and A not in off
    assert put(B, {"minAge": 18}, {}) == 409 and back(v1, v1) == 409                      # a page opened before the bulk OFF
    assert now()[1][B] == {"enabled": False}
    assert put(D, {"enabled": False, "minAge": 18}, {"enabled": False}) == 200            # another feature, seen as it is now
    on = bulk(category="nonessential", enabled=True); assert set(on["changed"]) == set(off) and A in on["skipped"]
    v, rules = now(); assert rules[A] == {"enabled": False} and rules[B] == {} and rules[D] == {"minAge": 18}
    assert bulk(category="nonessential", enabled=True)["changed"] == [] and client.put(f"{C}/{A}", headers=admin, json={"rule": {}, "reason": why}).status_code == 422
    assert back(v1, v) == 200 and now()[1][D] == {}


def test_every_switch_has_a_plain_line_and_none_uses_old_or_machine_words():
    """Easy admin (13 Dec): the admin shows each switch with a name and one line on what people notice."""
    import re
    from app import feature_center as FC, feature_registry as FR
    lines = FC.switch_lines(); assert lines
    bad = re.compile(r"\b(Blink|Flick|Squad|Hood|Adworks|Adforge|Vibe[L]oop|endpoint|flag|cache|layer|lifetime)\b", re.I)
    for k, v in lines.items():
        assert set(v) - {"ready"} == {"name", "line"} and v.get("ready", False) is False and 3 <= len(v["name"]) <= 40 and 10 <= len(v["line"]) <= 140, k
        assert not bad.search(v["name"] + " " + v["line"]), k
    keys = [e["key"] for e in FR.registry() if e["key"] in FC.ids()]
    assert [k for k in keys if not FC.about(k)["purpose"]] == []
    inv = FC.inventory(); k = next(k for k in inv if inv[k].get("purpose"))
    assert FC.about(k)["purpose"] == inv[k]["purpose"]                      # Part A's list wins where it has the switch
    seen: dict = {}
    for k in keys: seen.setdefault(FC.about(k)["name"].strip().lower(), []).append(k)
    assert {n: ks for n, ks in seen.items() if len(ks) > 1} == {}      # two switches with one name can't be told apart in the admin (26 Dec: nine pairs)
    assert not [k for k in keys if FC.about(k).get("notReady")]      # a line may only say "not built" when test_dead_switches.WAITING names it
    assert not re.search(r"\bRJI\b", json_text := " ".join(v["name"] + " " + v["line"] for v in lines.values())) and "RAJI" in json_text
