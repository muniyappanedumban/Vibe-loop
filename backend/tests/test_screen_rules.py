"""R160: account, safety, law and money-owed screens can't be switched off, by any layer, and an old layer that did is ignored."""
from app.screen_rules import ESSENTIAL, keep, validate


def test_refused_when_saved(client, admin):
    assert validate({"screens": {"DeleteAccount": False}}) and validate({"screens": {"Blog": False}}) is None
    r = client.put("/admin/config/zone:IN-SOUTH?was=none", headers=admin, json={"screens": {"SpeakUp": False}})
    assert r.status_code in (400, 409, 422) and "can't be switched off" in r.text, r.text
    r = client.put("/admin/config/base", headers=admin, json={"screens": {"MyData": False}})
    assert r.status_code >= 400 and "can't be switched off" in r.text, r.text


def test_an_old_layer_is_ignored():
    assert keep({"DeleteAccount": False, "Blog": False}) == {"DeleteAccount": True, "Blog": False}
    assert {"SignIn", "DeleteAccount", "MyData", "SpeakUp", "Payouts", "AccountStanding", "AppPin", "Passkeys", "ChangePassword", "HushBlocked", "HushPrivacy", "EmergencyInfo", "Wallet"} <= ESSENTIAL


def test_a_screen_can_still_be_switched_off(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"screens": {"Blog": False}}).status_code == 200
    from app.cache import cache
    cache.clear()
    try:
        from app.config_resolver import resolve
        from app.db import SessionLocal
        with SessionLocal() as db: assert resolve(db, None)["screens"].get("Blog") is False
    finally:
        client.put("/admin/config/base", headers=admin, json={"screens": {"Blog": True}}); cache.clear()
