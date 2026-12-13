"""R168 VibeControl home + settings registry (features.vibeControl, OFF): every row points at where the setting lives and the one route that
changes it; the three layers (platform default < my choice < mandatory) in that order; admin rules versioned with rollback."""
import pytest
from fastapi.routing import APIRoute
from app import models as M, settings_registry as SR
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from app.main import app


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "vibeControl", True); cache.clear(); yield; cache.clear()


def test_every_row_has_a_real_route_and_section(client, riya):
    """Each row's change route answers (not 404): no row points at nothing."""
    missing = [x["change"] for x in SR.ROWS if client.get(x["change"], headers=riya).status_code == 404 and client.options(x["change"]).status_code == 404]
    assert not missing, missing
    assert {x["section"] for x in SR.ROWS} <= {k for k, _ in SR.SECTIONS}


def test_off(client, riya):
    assert client.get("/me/vibecontrol", headers=riya).status_code == 404


def test_layers(client, riya, on):
    def val(i):
        d = client.get("/me/vibecontrol", headers=riya).json()
        return next(s for sec in d["sections"] for s in sec["settings"] if s["id"] == i)
    assert val("talk.whoCanCall")["value"] == "friends" and val("talk.whoCanCall")["may"] is True       # the default
    client.patch("/me/hush-settings", headers=riya, json={"whoCanCall": "nobody"})
    assert val("talk.whoCanCall")["value"] == "nobody"                                                   # my choice
    with SessionLocal() as db: v = SR.save_rules(db, {"talk.whoCanCall": {"default": "everyone", "userOverride": False}}, "staff", "test"); db.commit()
    w = val("talk.whoCanCall"); assert w["value"] == "nobody" and w["may"] is False and w["why"] == "set by VibeLoop"   # my choice is kept; the lock wins for changes
    with SessionLocal() as db: SR.save_rules(db, {"talk.whoCanCall": {"minAppVersion": "9.0.0"}}, "staff", "test2"); db.commit()
    assert val("talk.whoCanCall")["why"] == "update the app"
    with SessionLocal() as db: assert len(db.get(M.KV, ("appcfg", "settingsRulesLog")).value["items"]) == 2 and v == 1      # versions kept for rollback


def test_check_write_and_effective(db_session=None):
    from app import settings_registry as R
    from fastapi import HTTPException
    class U: settings = {"hush": {"whoCanCall": "nobody"}}; social = {}; profile = {}; handle = "x"
    class D: info = {"vc_rules": {"talk.whoCanCall": {"userOverride": False, "default": "friends"}, "talk.silenceUnknown": {"minAppVersion": "9.0.0"}}}
    try: R.check_write(D(), U(), {"settings.hush.whoCanCall": "everyone"}); assert False
    except HTTPException as e: assert e.status_code == 403
    from app.feature_registry import CLIENT
    t = CLIENT.set({"platform": "android", "version": None})
    try: R.check_write(D(), U(), {"settings.hush.silenceUnknown": True}); assert False      # an app with no version = too old
    except HTTPException as e: assert e.status_code == 403
    finally: CLIENT.reset(t)
    assert R.effective(D(), U(), "talk.whoCanCall") == "friends"
    D.info = {"vc_rules": {}}
    R.check_write(D(), U(), {"settings.hush.whoCanCall": "everyone"})
    try: R.check_write(D(), U(), {"settings.hush.whoCanCall": "martians"}); assert False
    except HTTPException as e: assert e.status_code == 400
    assert R.effective(D(), U(), "talk.whoCanCall") == "nobody"


def test_min_app_version_uses_client_record():
    from app import settings_registry as R
    from app.feature_registry import CLIENT
    from fastapi import HTTPException
    class U: settings = {"hush": {}}; social = {}; profile = {}; handle = "x"
    class D: info = {"vc_rules": {"talk.silenceUnknown": {"minAppVersion": "2.0.0"}}}
    ch = {"settings.hush.silenceUnknown": True}
    for client, ok in ((None, True), ({"platform": "android", "version": "2.1.0"}, True), ({"platform": "android", "version": "1.9.9"}, False), ({"platform": "ios", "version": None}, False)):
        t = CLIENT.set(client)
        try:
            R.check_write(D(), U(), ch); assert ok
        except HTTPException as e: assert not ok and e.status_code == 403
        finally: CLIENT.reset(t)
    t = CLIENT.set({"platform": "ios", "version": None})
    try: R.check_write(D(), U(), {"settings.hush.silenceUnknown": None})      # unchanged (not set) is never refused
    finally: CLIENT.reset(t)


def test_held_rule_wins_for_readers(client, riya):
    from app import settings_registry as R, models as M
    from app.db import SessionLocal
    from app.v2common import prof
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "who_can_message": "everyone"}; db.commit()
        assert prof(u)["who_can_message"] == "everyone"
        R.save_rules(db, {"talk.whoCanMessage": {"userOverride": False, "default": "friends"}}, "test", "held"); db.commit(); db.info.pop("vc_rules", None); db.info.pop("vc_eff", None)
        assert prof(u)["who_can_message"] == "friends"      # the stored "everyone" no longer acts
        R.save_rules(db, {}, "test", "back"); db.commit(); db.info.pop("vc_rules", None); db.info.pop("vc_eff", None)
        assert prof(u)["who_can_message"] == "everyone"


def test_held_rule_makes_accounts_private(client, riya):
    from app import settings_registry as R, models as M
    from app.db import SessionLocal
    from app.private_account import is_private
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); was = is_private(u)
        R.save_rules(db, {"shield.private": {"userOverride": False, "default": True}}, "test", "held"); db.commit(); db.info.pop("vc_rules", None); db.info.pop("vc_eff", None)
        assert is_private(db.get(M.User, "usr_riya")) is True      # the rule holds: private, whatever was stored
        R.save_rules(db, {}, "test", "back"); db.commit(); db.info.pop("vc_rules", None); db.info.pop("vc_eff", None)
        assert is_private(db.get(M.User, "usr_riya")) is was


def test_a_rule_never_makes_anyone_public(client, riya):
    from app import settings_registry as R, models as M
    from app.db import SessionLocal
    from app.private_account import is_private, set_private
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); set_private(u, True); db.commit()
        R.save_rules(db, {"shield.private": {"userOverride": False, "default": False}}, "test", "public?"); db.commit(); db.info.pop("vc_rules", None); db.info.pop("vc_eff", None)
        assert is_private(db.get(M.User, "usr_riya")) is True      # chose private: stays private
        R.save_rules(db, {"shield.private": {"userOverride": False}}, "test", "row default"); db.commit(); db.info.pop("vc_rules", None); db.info.pop("vc_eff", None)
        assert is_private(db.get(M.User, "usr_riya")) is True
        R.save_rules(db, {}, "test", "back"); db.commit()


def test_turning_private_on_is_never_refused():
    from app import settings_registry as R
    class U: settings = {}; social = {}; profile = {"social_private": False}; handle = "x"
    class D: info = {"vc_rules": {"shield.private": {"userOverride": False}}}
    R.check_write(D(), U(), {"profile.social_private": True})      # allowed
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException): R.check_write(D(), type("V", (), {"settings": {}, "social": {}, "profile": {"social_private": True}, "handle": "y"})(), {"profile.social_private": False})


@pytest.fixture()
def keep_riya():
    """The save tests change riya's own settings; put every column back afterwards."""
    import copy
    from sqlalchemy import inspect
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); cols = [c.key for c in inspect(M.User).column_attrs]; was = {c: copy.deepcopy(getattr(u, c)) for c in cols}
    yield
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        for c, v in was.items(): setattr(u, c, v)
        db.commit()


def test_hush_switches_save_and_survive_a_new_session(client, riya, on, keep_riya):
    """R185 §9: every plain on/off row saved through /me/hush-settings reads back changed in a new sign-in (stored on the server, not the app)."""
    from tests.conftest import login
    rows = [x for x in SR.ROWS if x["change"] == "/me/hush-settings" and x["kind"] == "bool" and not x["gate"] and x["store"].startswith("settings.hush.")]
    assert rows
    for x in rows:
        key = x["store"].rsplit(".", 1)[1]; want = not x["default"]
        r = client.patch("/me/hush-settings", headers=riya, json={key: want})
        if r.status_code == 403: continue      # offered only while an admin switch is on (e.g. screenshot protection); refusal is the right answer
        assert r.status_code == 200, (x["id"], r.text)
        again = login(client, "riya@vibeloop.app")
        d = client.get("/me/vibecontrol", headers=again).json()
        got = next(s for sec in d["sections"] for s in sec["settings"] if s["id"] == x["id"])
        assert got["value"] is want, (x["id"], got)


@pytest.mark.parametrize("rid,route,body,want", [
    ("hush.photoVisibility", "/me/hush-settings", {"photoVisibility": "friends"}, "friends"),
    ("talk.whoCanCall", "/me/hush-settings", {"whoCanCall": "nobody"}, "nobody"),
    ("talk.allowUrgent", "/me/hush-settings", {"allowUrgent": "friends"}, "friends"),
    ("talk.defaultFade", "/me/hush-settings", {"defaultFadeSec": 86400}, 86400),
    ("talk.whoCanMessage", "/me/profile", {"who_can_message": "friends"}, "friends"),
    ("talk.readReceipts", "/me/profile", {"chat_read_receipts": False}, False),
    ("shield.lastSeen", "/me/profile", {"last_seen_visible": False}, False),
    ("shield.private", "/me/profile", {"social_private": True}, True),
    ("shield.hideLikes", "/social-prefs", {"privacy": {"hideLikes": True}}, True),
    ("shield.commentGuard", "/social-prefs", {"privacy": {"commentGuard": False}}, False),
    ("shield.guardWords", "/social-prefs", {"privacy": {"guardWords": ["spoiler"]}}, ["spoiler"]),
    ("hush.moodAudience", "/me/hush-settings", {"mood": {"audience": "close"}}, "close"),
])
def test_choice_rows_save_and_survive_a_new_session(client, riya, on, keep_riya, rid, route, body, want):
    """R185 §9: choice and profile rows saved through their own route read back changed in a new sign-in."""
    from tests.conftest import login
    r = (client.put if route == "/social-prefs" else client.patch)(route, headers=riya, json=body)
    assert r.status_code == 200, (rid, r.text)
    d = client.get("/me/vibecontrol", headers=login(client, "riya@vibeloop.app")).json()
    got = next(s for sec in d["sections"] for s in sec["settings"] if s["id"] == rid)
    assert got["value"] == want, (rid, got)


def test_photo_hide_list_saves_while_offered(client, riya, on, keep_riya, monkeypatch):
    """The gated list row (photoExcept): saved and read back while the admin offers it."""
    from tests.conftest import login
    monkeypatch.setitem(BASE["features"], "photoExcept", True); cache.clear()
    assert client.patch("/me/hush-settings", headers=riya, json={"photoHideFrom": ["u1"]}).status_code == 200
    d = client.get("/me/vibecontrol", headers=login(client, "riya@vibeloop.app")).json()
    got = next(s for sec in d["sections"] for s in sec["settings"] if s["id"] == "hush.photoHideFrom")
    assert got["value"] == ["u1"], got
