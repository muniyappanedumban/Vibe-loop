"""Stage / Aura: off by default, admin on/off, readable text, festival themes only where readable."""
from app import config_resolver as R
from app import designs as D


def _theme(layer, campaign=None): return R.resolve_with({"base": layer}, "IN", "GLOBAL", "starter", "en", campaign=campaign)


def test_off_by_default_and_the_theme_is_unchanged():
    c = _theme({}); assert "designs" not in c["theme"] and "designs" not in c
    assert c["theme"]["hash"] == R.theme_hash({k: c["theme"][k] for k in ("social", "chat")})


def test_every_combination_of_switches():
    for st in (True, False):
        for au in (True, False):
            for df in D.NAMES:
                for uc in (True, False):
                    d = _theme({"designs": {"stage": st, "aura": au, "default": df, "userChoice": uc}})["theme"].get("designs")
                    on = [n for n, x in (("stage", st), ("aura", au)) if x]
                    if not on: assert d is None; continue
                    assert list(d["looks"]) == on and d["default"] == (df if df in on else on[0]) and d["userChoice"] == (uc and len(on) == 2)


def test_switching_changes_the_hash_so_phones_apply_it():
    h = {_theme({"designs": x})["theme"]["hash"] for x in ({}, {"stage": True}, {"aura": True}, {"stage": True, "aura": True}, {"stage": True, "aura": True, "default": "aura"})}
    assert len(h) == 5


def test_a_zone_can_differ():
    ls = {"base": {"designs": {"stage": True, "aura": True}}, "zone:IN-ALL": {"designs": {"aura": False}}}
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
    for bad in ({"stage": 1}, {"default": "tiles"}, {"tiles": True}, {"userChoice": "yes"}): assert R.validate_layer("base", {"designs": bad}, {}), bad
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


def test_admin_saves_it_and_the_app_gets_it(client, admin):
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**cur, "designs": {"tiles": True}}).status_code == 400
    try:
        assert client.put("/admin/config/base", headers=admin, json={**cur, "designs": {"stage": True, "aura": True, "default": "aura"}}).status_code == 200
        d = client.get("/app-config").json()["theme"]["designs"]; assert d["default"] == "aura" and set(d["looks"]) == {"stage", "aura"}
    finally: assert client.put("/admin/config/base", headers=admin, json=cur).status_code == 200
    assert "designs" not in client.get("/app-config").json()["theme"]


def test_people_and_strangers_cannot_switch(client):
    assert client.put("/admin/config/base", json={"designs": {"stage": True}}).status_code in (401, 403)


def test_both_off_gives_exactly_the_config_of_before(monkeypatch):
    camp = {"key": "x", "endAt": 1, "theme": {"social": {"accent": "#FF9933"}}}
    before = {k: v for k, v in R.BASE.items() if k != "designs"}
    for layer in ({}, {"theme": {"social": {"preset": "ocean"}}, "features": {"live": False}}):
        for c in (None, camp):
            off = [_theme({**layer, **x}, c) for x in ({}, {"designs": {}}, {"designs": {"stage": False, "aura": False, "default": "aura", "userChoice": False}})]
            with monkeypatch.context() as m:
                m.setattr(R, "BASE", before); m.setattr(D, "resolve", lambda *a: None); old = _theme(layer, c)
            assert all(o == old for o in off)
