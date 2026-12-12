"""R190 Admin · Appearance: Skyline (features.skyline, OFF) and its glass mode, decided by the server per person."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")


def cfg(c, h): return c.get("/app-config", headers=h).json()


def put_base(c, admin, **appearance):
    layers = c.get("/admin/config/layers", headers=admin).json()["layers"]
    base = layers.get("base") or {}
    r = c.put("/admin/config/base", headers=admin, json={**base, "appearance": {**(base.get("appearance") or {}), **appearance}})
    assert r.status_code in (200, 202), r.text
    from app.cache import cache; cache.clear()
    return r


def test_on_by_default_without_the_older_designs(client, riya, admin):
    """Owner 12 Dec: Skyline ON for everyone; the eleven older designs are no longer sent."""
    assert BASE["features"]["skyline"] is True and BASE["appearance"]["skyline"] == {"legacyDesigns": False}
    c = cfg(client, riya)
    assert c["features"]["skyline"] is True and c["theme"]["skyline"] is True and "designs" not in c["theme"]


def test_switched_off_nobody_gets_glass(client, riya, admin, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "skyline", False); cache.clear()
    put_base(client, admin, modes={"social": ["light", "dark", "glass"], "chat": ["glass"]}, defaults={"social": "glass", "chat": "glass"})
    c = cfg(client, riya)
    assert c["features"]["skyline"] is False and "skyline" not in c["theme"]
    assert c["appearance"]["modes"] == {"social": ["light", "dark"], "chat": ["system"]}
    assert c["appearance"]["defaults"] == {"social": "system", "chat": "system"}


def test_off_for_all_one_person_still_gets_skyline_with_glass(client, riya, u1, admin, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "skyline", False); monkeypatch.setitem(BASE["features"], "access_v2", True); cache.clear()
    put_base(client, admin, modes={"social": ["light", "dark", "glass"]})
    r = client.post("/admin/access/grants", headers=admin, json={"subject": "user", "subjectId": "usr_riya", "feature": "skyline", "model": "free", "reason": "Skyline device check"})
    assert r.status_code == 200, r.text
    cache.clear()
    mine, theirs = cfg(client, riya), cfg(client, u1)
    assert mine["features"]["skyline"] is True and mine["theme"]["skyline"] is True and "glass" in mine["appearance"]["modes"]["social"]
    assert theirs["features"]["skyline"] is False and "glass" not in theirs["appearance"]["modes"]["social"]


def test_the_older_designs_come_back_only_if_staff_ask(client, riya, admin):
    assert "designs" not in cfg(client, riya)["theme"]
    put_base(client, admin, skyline={"legacyDesigns": True})
    c = cfg(client, riya)
    assert c["theme"]["skyline"] is True and "designs" in c["theme"]


def test_bad_skyline_settings_are_refused(client, admin):
    base = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    for bad in ({"skyline": {"legacyDesigns": "no"}}, {"skyline": {"other": True}}, {"modes": {"social": ["neon"]}}):
        r = client.put("/admin/config/base", headers=admin, json={**base, "appearance": {**(base.get("appearance") or {}), **bad}})
        assert r.status_code == 400, (bad, r.text)


def test_glass_switched_on_then_off_in_admin_reaches_the_phone(client, riya, admin, monkeypatch):
    """The app's useSkyline reads appearance.modes (vibeloop7 0467b3813): what admin allows is what /app-config sends."""
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "skyline", True); cache.clear()
    put_base(client, admin, modes={"social": ["light", "dark", "glass"], "chat": ["dark", "glass"]})
    a = cfg(client, riya)["appearance"]["modes"]
    assert "glass" in a["social"] and "glass" in a["chat"]
    put_base(client, admin, modes={"social": ["light", "dark"], "chat": ["dark"]})
    a = cfg(client, riya)["appearance"]["modes"]
    assert a == {"social": ["light", "dark"], "chat": ["dark"]}


def test_glass_is_offered_by_default_with_skyline_on():
    """vibeloop1 12 Dec: with Skyline ON by default, both modules offer glass (else Hush drew light glass)."""
    from app.appearance_cfg import DEFAULT
    m = DEFAULT["modes"]
    assert "glass" in m["social"] and "glass" in m["chat"]
