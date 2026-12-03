"""Owner R32 (server half): personalised ads are the admin's switch, OFF by default. A person's earlier opt-in alone never turns them on;
until the owner decides R32-consent, the admin switch AND a consent on record are both needed (fail-safe)."""
import pytest
from app.db import SessionLocal
from app import models as M
from app.ads_auction import personalized
pytestmark = pytest.mark.usefixtures("dated")


def _me(uid="usr_riya"):
    db = SessionLocal(); u = db.get(M.User, uid); db.expunge(u); db.close(); return u


def test_off_by_default_even_with_a_persons_opt_in(client, riya, admin):
    client.put("/me/ad-preferences", json={"personalized": True}, headers=riya)         # an older build's opt-in
    assert client.get("/admin/ads/policy", headers=admin).json()["personalization"] is False
    assert personalized(_me()) is False
    assert client.get("/me/ad-preferences", headers=riya).json()["personalized"] is False


def test_admin_switch_decides(client, riya, admin):
    client.put("/me/ad-preferences", json={"personalized": True}, headers=riya)
    assert client.put("/admin/ads/policy", json={"personalization": True}, headers=admin).status_code == 200
    assert personalized(_me()) is True
    assert client.put("/admin/ads/policy", json={"personalization": False}, headers=admin).status_code == 200
    assert personalized(_me()) is False                                                  # off at once, no cache
    assert client.put("/admin/ads/policy", json={"personalization": "yes"}, headers=admin).status_code == 400
    assert client.put("/admin/ads/policy", json={"personalization": True}, headers=riya).status_code == 403


def test_admin_on_never_personalises_without_consent_on_record(client, riya, admin):
    client.put("/admin/ads/policy", json={"personalization": True}, headers=admin)
    assert personalized(_me()) is False                                                  # R32-consent: owner decides before this changes
