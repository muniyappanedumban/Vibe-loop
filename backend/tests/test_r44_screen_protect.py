"""R44 item 3 (owner spec 21:20): screenshot protection has two layers per mode. Admin offers it (OFF by default); the person's own on/off
counts only while offered. In force = admin_on AND user_on, for Hush and Glow separately. All 4 combinations per mode are checked.
The server never promises more than a phone can do (iPhone can't block)."""
import pytest
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "screenProtection", True)   # the global master; its own case below


def admin(monkeypatch, module, on: bool):
    d = BASE.setdefault("defaults", {}); m = dict(d.get(module) or {}); m["screenshotProtection"] = on
    monkeypatch.setitem(d, module, m)


def user(module, on: bool):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        if module == "hush": s = dict(u.settings or {}); s["hush"] = {**(s.get("hush") or {}), "blockScreenshots": on}; u.settings = s
        else: so = dict(u.social or {}); so["screenProtect"] = {"glow": on}; u.social = so
        db.commit()


def test_off_by_default_and_not_offered(client, riya):
    from app.user_app import BY_PATH
    assert BY_PATH["defaults.hush.screenshotProtection"]["default"] is False and BY_PATH["defaults.glow.screenshotProtection"]["default"] is False
    r = client.get("/me/screen-protection", headers=riya).json()
    assert r["hush"] == {"offered": False, "mine": False, "inForce": False} == r["glow"] and "iPhone" in r["limits"]["ios"]


@pytest.mark.parametrize("module", ["hush", "glow"])
@pytest.mark.parametrize("admin_on,user_on", [(False, False), (False, True), (True, False), (True, True)])
def test_in_force_is_admin_and_user(client, riya, monkeypatch, module, admin_on, user_on):
    admin(monkeypatch, module, admin_on); user(module, user_on)
    other = "glow" if module == "hush" else "hush"; admin(monkeypatch, other, True); user(other, False)   # the other mode is its own
    r = client.get("/me/screen-protection", headers=riya).json()
    assert r[module] == {"offered": admin_on, "mine": user_on, "inForce": admin_on and user_on}, r
    assert r[other]["inForce"] is False


@pytest.mark.parametrize("module", ["hush", "glow"])
def test_the_person_can_turn_it_on_only_while_offered_and_off_always(client, riya, monkeypatch, module):
    on = (lambda v: client.patch("/me/hush-settings", headers=riya, json={"blockScreenshots": v})) if module == "hush" else (lambda v: client.put("/me/screen-protection", headers=riya, json={"glow": v}))
    admin(monkeypatch, module, False)
    assert on(True).status_code == 403 and on(False).status_code == 200
    admin(monkeypatch, module, True)
    assert on(True).status_code == 200 and client.get("/me/screen-protection", headers=riya).json()[module]["inForce"] is True
    admin(monkeypatch, module, False)       # the admin takes it back: not in force, the person's choice is kept for later
    r = client.get("/me/screen-protection", headers=riya).json()[module]; assert r == {"offered": False, "mine": True, "inForce": False}


def test_an_unreadable_admin_value_is_not_offered(monkeypatch):
    from app import screen_protect as SP
    import app.user_app as UA
    monkeypatch.setattr(UA, "setting", lambda db, path, user=None: "yes")
    import app.realtime as RT; monkeypatch.setattr(RT, "feature", lambda db, u, flag, side=None: True)   # master on: only the per-mode value is asked
    assert SP.offered(None, None, "hush") is False


def test_iphone_screenshot_tells_the_others_only_while_in_force(client, riya, monkeypatch):
    from app.ratelimit import limiter
    cid = client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]
    admin(monkeypatch, "hush", False); user("hush", True)
    assert client.post(f"/conv/{cid}/screenshot", headers=riya).status_code == 403          # not offered: not in force
    admin(monkeypatch, "hush", True); limiter.reset()
    assert client.post(f"/conv/{cid}/screenshot", headers=riya).status_code == 200
    assert client.post(f"/conv/{cid}/screenshot", headers=riya).status_code == 200          # a repeat is answered without a second notice (test_screenshot_quiet)
    with SessionLocal() as db:
        from sqlalchemy import select
        n = db.scalars(select(M.Notice).where(M.Notice.user_id == "u2", M.Notice.kind == "screenshot")).all()
        assert len(n) == 1 and "blocked there" in n[0].body and not db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == cid)).all()



def test_the_global_master_off_offers_nothing(client, riya, monkeypatch):
    admin(monkeypatch, "hush", True); admin(monkeypatch, "glow", True); user("hush", True)
    monkeypatch.setitem(BASE["features"], "screenProtection", False)
    r = client.get("/me/screen-protection", headers=riya).json()
    assert r["hush"] == {"offered": False, "mine": True, "inForce": False} and r["glow"]["offered"] is False
    assert client.patch("/me/hush-settings", headers=riya, json={"blockScreenshots": True}).status_code == 403
