"""L1469: privacy, safety and account recovery are never behind a plan. A plan layer may not switch them off, the owner neither."""


def put(client, h, layer, body): return client.put(f"/admin/config/{layer}", headers=h, json=body)


def test_a_plan_layer_cannot_take_safety_or_privacy(client, admin):
    for k in ("speakUp", "safetyNumbers"):      # a protected switch, an essential one
        r = put(client, admin, "plan:free", {"features": {k: False}})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "no_paywall", r.text
    r = put(client, admin, "plan:free", {"safety": {"appeals": False}})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "no_paywall", r.text


def test_ordinary_plan_rules_still_work(client, admin):
    assert put(client, admin, "plan:free", {"features": {"polls": False}}).status_code == 200      # an ordinary feature may be per plan
    assert put(client, admin, "plan:pro", {"features": {"speakUp": True}}).status_code == 200      # turning a protection ON for a plan only adds


def test_an_old_or_approved_plan_layer_never_takes_them():
    """vibeloop4 FIX 1 and LOW 1: whatever a plan layer already holds, the resolver leaves protections as the base has them."""
    from app import settings_guard as SG
    from app.config_resolver import BASE, resolve_with
    old = {"features": {"speakUp": False, "polls": False}, "safety": {"appeals": False}}
    assert SG.strip_paywall(old) == {"features": {"polls": False}, "safety": {}}
    cfg = resolve_with({"plan:free": old}, "IN", "", "", "en", plan="free")
    assert cfg["features"]["speakUp"] == BASE["features"]["speakUp"] and cfg["features"]["polls"] is False
    assert SG._get({"a": {"b": {"c": 1}}}, "a.b.c") == 1 and SG._get({"a": 1}, "a.b.c") is None      # LOW 2: any depth, never a crash


def test_an_approved_change_is_still_refused(client, admin):
    from app.db import SessionLocal
    from app import models as M
    from app.routes_config import save_layer
    from fastapi import HTTPException
    import pytest
    with SessionLocal() as db:
        a = db.get(M.User, "usr_admin")
        with pytest.raises(HTTPException) as e: save_layer(db, a, "plan:free", {"features": {"speakUp": False}}, asked_by="usr_admin")
        assert e.value.status_code == 403 and e.value.detail["code"] == "no_paywall"
