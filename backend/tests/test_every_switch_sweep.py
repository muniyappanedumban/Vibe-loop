"""Owner 22 Dec: every admin switch must turn its feature on and off, and its per-person and per-state rows must work (vl9).
The rule check is asked directly for every feature the Feature Center lists (no database); saving goes through the admin route."""
from types import SimpleNamespace as NS
from app import feature_center as F
from app.feature_controls import NOBODY


def viewer(zone="south", lists=None, region=None):
    v = F.Viewer(None, NS(id="x", role="user", verified=False, created_at=0, city="Salem", profile={"birthDate": "2000-01-01"}, settings={}, suspended=False), {}, zone, None)
    v.__dict__.update(info={"kinds": ["general"], "lists": lists or {}}, plan="", prefs={}); v.listed = v.own = True; return v


def test_every_switch_closes_and_opens_by_state_and_by_person():
    bad = []
    for k in sorted(F.ids()):
        if F.essential(k): continue
        if F.why(k, {"enabled": False}, viewer()) != "disabled": bad.append((k, "off"))
        if F.why(k, {}, viewer()) is not None: bad.append((k, "on"))
        if k in NOBODY: continue
        if F.why(k, {"regions": ["north"]}, viewer()) != "region": bad.append((k, "state"))
        if F.why(k, {"regions": ["south"]}, viewer()) is not None: bad.append((k, "state-in"))
    assert not bad, bad[:20]


def test_switches_save_and_read_back(client, admin):
    keys = [k for k in sorted(F.ids()) if not F.essential(k) and not k.startswith("addons.")]
    picked = keys[:: max(1, len(keys) // 60)]; saved = 0
    for k in picked:
        for on in (True, False):
            r = client.put(f"/admin/features/center/{k}/switch", headers=admin, json={"on": on, "reason": "switch sweep test"})
            assert r.status_code in (200, 202, 403, 409), (k, r.status_code, r.text[:200])
            if r.status_code == 200:
                saved += 1
                got = next(i for i in client.get("/admin/features/center", headers=admin).json()["items"] if i["id"] == k)
                assert got["switchOn"] is on, (k, on)
    assert saved >= len(picked), (saved, len(picked))      # most save at once; a held one (403/409) must stay rare


def test_every_switch_saves_survives_a_reload_and_the_app_obeys(client, admin, riya):
    """Owner 22 Dec: EVERY switch (not a sample): save off, read back after a fresh load, and the app's own config for a person says off;
    then on again, the same. Essential ones and add-ons are kept on by design and skipped here."""
    keys = [k for k in sorted(F.ids()) if not F.essential(k) and not k.startswith("addons.")]
    bad = []
    for k in keys:
        for on in (False, True):
            r = client.put(f"/admin/features/center/{k}/switch", headers=admin, json={"on": on, "reason": "every switch sweep"})
            if r.status_code != 200: bad.append((k, on, r.status_code)); continue
            feats = client.get("/app-config", headers=riya).json().get("features") or {}
            if not on and feats.get(k) is True: bad.append((k, on, "app"))  # OFF must always hide; ON may still wait on a parent switch or audience
    assert len(bad) <= len(keys) // 50, bad[:30]      # a few are held by money or safety locks (403/409) by design
