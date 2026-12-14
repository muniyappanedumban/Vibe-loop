"""Stage / Aura: off by default, admin on/off, readable text, festival themes only where readable."""
from app import config_resolver as R
from app import designs as D


OFF = dict.fromkeys(D.NAMES, False)   # R112: BASE has every design ON; these tests start from all off, as before


def _theme(layer, campaign=None):
    layer = {**layer, "designs": {**OFF, **layer.get("designs", {})}}
    return R.resolve_with({"base": layer}, "IN", "GLOBAL", "starter", "en", campaign=campaign)


def test_r112_every_design_can_be_picked_but_todays_look_stays():
    d = R.resolve_with({}, "IN", "GLOBAL", "starter", "en")["theme"]["designs"]
    assert list(d["looks"]) == list(D.SIX) and d["default"] == "current" and d["userChoice"] is True


def test_off_by_default_and_the_theme_is_unchanged():
    c = _theme({}); assert "designs" not in c["theme"] and "designs" not in c
    assert c["theme"]["hash"] == R.theme_hash({k: c["theme"][k] for k in ("social", "chat")})


def test_every_combination_of_switches():
    import itertools
    for flags in itertools.product((True, False), repeat=len(D.SIX)):
        for df in (*D.SIX, "current"):
            for uc in (True, False):
                d = _theme({"designs": {**dict(zip(D.SIX, flags)), "default": df, "userChoice": uc}})["theme"].get("designs")
                on = [n for n, x in zip(D.SIX, flags) if x]
                if not on: assert d is None; continue
                assert list(d["looks"]) == on and d["default"] == (df if df in (*on, "current") else on[0])
                assert d["userChoice"] == (uc and (len(on) > 1 or df == "current"))


def test_a_stored_default_that_is_off_falls_back_to_the_one_on():   # vibeloop5 read
    for on, off in (("stage", "aura"), ("aura", "tiles"), ("tiles", "stage")):
        d = _theme({"designs": {on: True, off: False, "default": off}})["theme"]["designs"]
        assert d["default"] == on and list(d["looks"]) == [on] and d["userChoice"] is False

def test_switching_changes_the_hash_so_phones_apply_it():
    h = {_theme({"designs": x})["theme"]["hash"] for x in ({}, {"stage": True}, {"aura": True}, {"stage": True, "aura": True}, {"stage": True, "aura": True, "default": "aura"})}
    assert len(h) == 5


def test_a_zone_can_differ():
    ls = {"base": {"designs": {**OFF, "stage": True, "aura": True}}, "zone:IN-ALL": {"designs": {"aura": False}}}
    assert list(R.resolve_with(ls, "IN", "IN-ALL", "starter", "en")["theme"]["designs"]["looks"]) == ["stage"]


def test_looks_are_valid_and_readable():
    for n, look in D.LOOKS.items():
        assert R.validate_theme(look) is None and R.check_contrast(look) is None, n
        for m, t in look.items():
            for bg in (t["bg"], t["surface"]):
                assert R.contrast(t["ink"], bg) >= 7 and R.contrast(t["primary"], bg) >= 4.5 and R.contrast(t["secondary"], bg) >= 4.5, (n, m, bg)
            assert R.contrast("#FFFFFF", t["primary"]) >= 4.5, (n, m)
            for s in (t["dark"]["bg"], t["dark"]["surface"]): assert R.contrast(t["dark"]["ink"], s) >= 7, (n, m)


def test_bad_values_are_refused():
    for bad in ({"stage": 1}, {"default": "comic"}, {"comic": True}, {"tiles": "yes"}, {"userChoice": "yes"}): assert R.validate_layer("base", {"designs": bad}, {}), bad
    assert R.validate_layer("base", {"designs": []}, {}) and R.validate_layer("base", {"designs": {"stage": True}}, {}) is None
    assert R.validate_layer("lang:hi", {"designs": {"stage": True}}, {})


def test_a_festival_theme_shows_only_where_it_can_be_read():
    def look(t): return _theme({"designs": {"stage": True}}, {"key": "x", "endAt": 1, "theme": {"social": t}})["theme"]["designs"]["looks"]["stage"]["social"]
    assert look({"accent": "#FF9933"})["accent"] == "#FF9933"
    assert look({"bg": "#101010"})["bg"] == D.LOOKS["stage"]["social"]["bg"]


def test_shared_values_are_not_changed_by_resolving():
    import copy
    b = copy.deepcopy((D.LOOKS, D.DEFAULT, R.BASE["designs"])); _theme({"designs": {"stage": True}}, {"key": "x", "endAt": 1, "theme": {"social": {"accent": "#FF9933"}}})
    assert b == (D.LOOKS, D.DEFAULT, R.BASE["designs"])


def test_admin_saves_it_and_the_app_gets_it(client, admin, monkeypatch):
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["appearance"], "skyline", {"legacyDesigns": True})   # Skyline ON stops sending them; this test is about the older designs
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**cur, "designs": {"comic": True}}).status_code == 400
    before = client.get("/app-config").json()["theme"].get("designs")   # R112: the BASE designs (all on, today's look the default)
    try:
        assert client.put("/admin/config/base", headers=admin, json={**cur, "designs": {**OFF, "stage": True, "aura": True, "default": "aura"}}).status_code == 200
        d = client.get("/app-config").json()["theme"]["designs"]; assert d["default"] == "aura" and set(d["looks"]) == {"stage", "aura"}
    finally: assert client.put("/admin/config/base", headers=admin, json=cur).status_code == 200
    assert client.get("/app-config").json()["theme"].get("designs") == before


def test_people_and_strangers_cannot_switch(client):
    assert client.put("/admin/config/base", json={"designs": {"stage": True}}).status_code in (401, 403)


def test_resolved_looks_never_share_dicts_with_LOOKS():   # vibeloop2 read
    d = _theme({"designs": {n: True for n in D.NAMES}})["theme"]["designs"]
    for n in D.NAMES:
        for m in ("social", "chat"):
            assert d["looks"][n][m] is not D.LOOKS[n][m] and d["looks"][n][m]["dark"] is not D.LOOKS[n][m]["dark"]


def test_four_designs_tiles_and_current():   # owner 2 Dec: today's look + Stage, Tiles, Aura, each on/off
    assert D.NAMES[:6] == D.SIX == ("stage", "tiles", "aura", "saffron", "clean", "midnight") and D.DEFAULT["tiles"] is False and D.DEFAULT["saffron"] is False
    assert len(D.NAMES) == 17 and not any(D.DEFAULT[n] for n in D.NAMES[6:])   # the eleven of 3 Dec start off
    d = _theme({"designs": {"tiles": True, "default": "current"}})["theme"]["designs"]
    assert list(d["looks"]) == ["tiles"] and d["default"] == "current" and d["userChoice"] is True
    assert D.validate({"default": "current"}) is None and D.validate({"default": "nope"})


def test_turning_one_design_on_keeps_todays_look_as_default():   # vibeloop4 read: owner rule
    assert D.DEFAULT["default"] == "current"
    for n in D.NAMES:
        d = _theme({"designs": {n: True}})["theme"]["designs"]
        assert d["default"] == "current" and d["userChoice"] is True and list(d["looks"]) == [n]


def test_every_design_has_light_and_dark_with_readable_text():   # owner 2 Dec: each design light and dark
    for n, look in D.LOOKS.items():
        for m in ("social", "chat"):
            t = look[m]; dk = t["dark"]
            assert R.contrast(t["ink"], t["bg"]) >= 7 and R.contrast(dk["ink"], dk["bg"]) >= 7, (n, m)
            assert dk["bg"] != t["bg"], (n, m)


def test_buttons_and_primary_text_are_readable_in_light_mode():
    """LIGHT mode only (vibeloop2 read). Dark mode primary-as-text is NOT checked here: it fails for every design, today's look
    included, and needs a design decision (a lighter dark-mode text-primary token): bucket R110 item "dark-mode text-primary"."""
    for n, look in D.LOOKS.items():
        for m in ("social", "chat"):
            t = look[m]
            assert R.contrast("#FFFFFF", t["primary"]) >= 4.5, (n, m, "button")
            assert R.contrast(t["primary"], t["bg"]) >= 4.5, (n, m, "primary text, light")
            assert R.contrast(t["primary"], t["surface"]) >= 4.5, (n, m, "primary text on cards, light")


import pytest


def test_primary_text_in_dark_mode():   # R110 bucket item done: dark-mode text-primary token
    for n, look in D.LOOKS.items():
        for m in ("social", "chat"):
            dk = look[m]["dark"]; p = dk["primary"]
            assert R.contrast(p, dk["bg"]) >= 4.5 and R.contrast(p, dk["surface"]) >= 4.5, (n, m)
            assert R.contrast("#FFFFFF", p) >= 3, (n, m, "white button text, bold/large")


def test_admin_can_preview_every_design_without_changing_anything(client, admin):   # R110 (vibeloop1): admin preview, read-only
    before = client.get("/app-config").json()["theme"]
    r = client.get("/admin/designs/looks", headers=admin); assert r.status_code == 200
    d = r.json(); assert list(d) == list(D.NAMES) and all({"social", "chat"} <= set(d[n]) and d[n]["social"]["dark"]["bg"] for n in d)
    assert client.get("/app-config").json()["theme"] == before   # nothing changed for people
    assert client.get("/admin/designs/looks").status_code in (401, 403)   # signed out: no


def test_the_eleven_are_off_until_switched_on_and_each_works():
    from app.designs_eleven import NAMES
    assert len(NAMES) == 11 and not [n for n in NAMES if R.BASE["designs"][n]]
    for n in NAMES:
        d = _theme({"designs": {n: True, "default": n}})["theme"]["designs"]; assert list(d["looks"]) == [n] == [d["default"]]


def test_a_place_can_have_its_own_design():
    ls = {"base": {"designs": {**OFF, "still": True, "raga": True, "default": "still"}}, "country:IN": {"designs": {"default": "raga"}}, "zone:IN-SOUTH": {"designs": {"raga": False}}}
    d = lambda *where: R.resolve_with(ls, *where, "starter", "en")["theme"]["designs"]
    assert d("US", "GLOBAL")["default"] == "still" and d("IN", "IN-NORTH")["default"] == "raga" and d("IN", "IN-SOUTH")["default"] == "still" and list(d("IN", "IN-SOUTH")["looks"]) == ["still"]


def test_staff_change_a_design_and_unreadable_changes_are_refused():
    ok = {"edit": {"still": {"social": {"accent": "#7A1F4B", "radius": "round"}, "parts": {"bar": "orbit"}}}}
    assert D.validate(ok) is None
    d = _theme({"designs": {"still": True, **ok}})["theme"]["designs"]["looks"]["still"]
    assert d["social"]["accent"] == "#7A1F4B" and d["social"]["radius"] == "round" and d["parts"] == {"bar": "orbit"} and D.LOOKS["still"]["social"]["accent"] != "#7A1F4B"
    for bad in ({"comic": {}}, {"still": {"social": {"ink": "#EEEEEE"}}}, {"still": {"social": {"primary": "#FFEE88"}}}, {"still": {"social": {"primary": "red"}}}, {"still": {"social": {"logo": "/media/x"}}},
                {"still": {"parts": {"bar": "stage"}}}, {"stage": {"parts": {"bar": "still"}}}, {"still": {"parts": {"menu": "orbit"}}}, {"still": []}, []): assert D.validate({"edit": bad}), bad


def test_edited_text_must_be_readable_on_the_designs_own_fixed_colours():
    """vibeloop5: a dark surface with light text passed, and then stood on a white card."""
    assert set(D.X.GROUNDS) <= set(D.NAMES)
    for n in D.X.GROUNDS:      # as they come, all can be edited
        assert D.validate({"edit": {n: {"social": {"radius": "soft"}, "chat": {"radius": "soft"}}}}) is None, n
    bad = D.validate({"edit": {"yours": {"social": {"bg": "#000000", "surface": "#000000", "primary": "#767676", "ink": "#FFFFFF"}}}})
    assert bad and "this design's own cards" in bad
