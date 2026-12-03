"""EM-13-115: monetization eligibility — per-rule reasons, admin criteria (finance), adult rule can't be switched off."""
from app.db import SessionLocal
from app import models as M
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


def set_user(c, h, **profile):
    uid = c.get("/me", headers=h).json()["id"]
    with SessionLocal() as db:
        u = db.get(M.User, uid); u.profile = {**(u.profile or {}), **profile}; u.email_verified = True; db.commit(); return u.id


def test_rules_and_admin_criteria(client, admin, riya):
    set_user(client, riya, birthDate="1995-01-01", teen=False)
    r = client.get("/me/monetization/eligibility", headers=riya).json()
    ids = {x["id"]: x for x in r["rules"]}
    assert {"adult", "good_standing", "account_age", "followers", "posts", "copyright", "verified_contact"} <= set(ids)
    assert ids["adult"]["ok"] and all("fix" in x and "need" in x for x in r["rules"])
    # staff lower the bar to zero → eligible; reason required; audited
    assert client.put("/admin/monetization/eligibility", json={"minAccountDays": 0, "minFollowers": 0, "minPosts": 0, "maxCopyrightStrikes": 0}, headers=admin).status_code == 422
    body = {"enabled": True, "minAccountDays": 0, "minFollowers": 0, "minPosts": 0, "maxCopyrightStrikes": 0, "reason": "launch criteria"}
    assert client.put("/admin/monetization/eligibility", json=body, headers=admin).json()["adultOnly"] is True
    assert client.get("/me/monetization/eligibility", headers=riya).json()["eligible"] is True
    # raise followers far above → not eligible, with the failing rule named
    client.put("/admin/monetization/eligibility", json={**body, "minFollowers": 1_000_000}, headers=admin)
    r = client.get("/me/monetization/eligibility", headers=riya).json()
    assert r["eligible"] is False and [x["id"] for x in r["rules"] if not x["ok"]] == ["followers"]


def test_teen_never_eligible_even_with_rules_off(client, admin, riya):
    set_user(client, riya, teen=True)
    client.put("/admin/monetization/eligibility", json={"enabled": False, "minAccountDays": 0, "minFollowers": 0, "minPosts": 0, "maxCopyrightStrikes": 0, "reason": "test"}, headers=admin)
    r = client.get("/me/monetization/eligibility", headers=riya).json()
    assert r["eligible"] is False and not next(x for x in r["rules"] if x["id"] == "adult")["ok"]


def test_admin_needs_finance(client, riya):
    assert client.get("/admin/monetization/eligibility", headers=riya).status_code == 403
    assert client.get("/me/monetization/eligibility").status_code == 401


def test_earn_apply_gated_by_criteria(client, admin, riya):
    set_user(client, riya, birthDate="1995-01-01", teen=False)
    x = client.put("/admin/monetization/eligibility", json={"enabled": True, "minAccountDays": 0, "minFollowers": 1_000_000, "minPosts": 0, "maxCopyrightStrikes": 0, "reason": "test"}, headers=admin); assert x.status_code == 200, x.text
    r = client.post("/me/earn/apply", json={"features": ["gifts"]}, headers=riya)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "not_eligible" and r.json()["detail"]["rules"][0]["id"] == "followers"
    client.put("/admin/monetization/eligibility", json={"enabled": False, "minAccountDays": 0, "minFollowers": 0, "minPosts": 0, "maxCopyrightStrikes": 0, "reason": "test"}, headers=admin)
    assert client.post("/me/earn/apply", json={"features": ["gifts"]}, headers=riya).status_code == 200


def test_tips_need_an_eligible_recipient(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M
    client.put("/admin/money/settings", json={"money": True, "tips": True}, headers=admin)
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    with SessionLocal() as db: u = db.get(M.User, "u4"); u.profile = {**(u.profile or {}), "teen": True}; db.commit()
    assert client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).status_code == 409
