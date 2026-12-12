"""Brand QR Connect: OFF by default; a code only for an approved ad, opening that ad's own destination; it stops with the campaign or the ad;
scans are counted per day, nobody is recorded."""
from app.db import SessionLocal
from tests.test_ad_creatives import fake_provider, go_live, setup, upload  # noqa: F401
import pytest


def qr_on(client, admin):
    """Adds the switch to the base features already there (money and ads are mirrored into them by the money settings)."""
    base = (client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {})
    r = client.put("/admin/config/base", headers=admin, json={**base, "features": {**(base.get("features") or {}), "adworks.qrConnect": True}}); assert r.status_code == 200, r.text


pytestmark = pytest.mark.usefixtures("dated")


def _creative(client, admin, riya, cp, approve=True):
    cr = client.post(f"/business/campaigns/{cp['id']}/creatives", headers=riya, json={"format": "image", "title": "Masala dosa", "cta": "Order now",
                     "url": "https://dosa.example.in/menu", "media": [{"mediaId": upload(client, riya)}]}).json()
    client.post(f"/business/creatives/{cr['id']}/submit", headers=riya)
    if approve: assert client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve"}, headers=admin).status_code == 200
    return cr["id"]


def test_off_by_default(client, admin, riya):
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); crid = _creative(client, admin, riya, cp)
    assert client.post(f"/business/campaigns/{cp['id']}/qr/{crid}", headers=riya).status_code == 404
    assert client.get("/q/anything").status_code == 404


def test_a_code_opens_the_approved_ad_and_stops_with_it(client, admin, riya):
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); qr_on(client, admin)
    pending = _creative(client, admin, riya, cp, approve=False)
    assert client.post(f"/business/campaigns/{cp['id']}/qr/{pending}", headers=riya).status_code == 409      # not approved
    crid = _creative(client, admin, riya, cp)
    r = client.post(f"/business/campaigns/{cp['id']}/qr/{crid}", headers=riya).json()
    assert r["target"] == "website" and r["path"].startswith("/q/")
    assert client.post(f"/business/campaigns/{cp['id']}/qr/{crid}", headers=riya).json()["code"] == r["code"]   # one per ad
    s = client.get(r["path"], follow_redirects=False)
    assert s.status_code == 302 and s.headers["location"] == "https://dosa.example.in/menu"
    day_counts = client.get(f"/business/campaigns/{cp['id']}/qr-codes", headers=riya).json()["items"][0]["scans"]
    assert sum(day_counts.values()) == 1
    assert client.post(f"/business/campaigns/{cp['id']}/pause", headers=riya).status_code == 200
    assert client.get(r["path"], follow_redirects=False).status_code == 404                                                   # campaign paused
    assert client.post(f"/business/campaigns/{cp['id']}/resume", headers=riya).status_code == 200
    assert client.get(r["path"], follow_redirects=False).status_code == 302
    client.put("/admin/money/settings", json={"ads": False, "reason": "qr test"}, headers=admin)
    try: assert client.get(r["path"], follow_redirects=False).status_code == 404                                         # ads switch off
    finally: client.put("/admin/money/settings", json={"ads": True, "reason": "qr test"}, headers=admin)
    client.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "suspended", "note": "qr test"}, headers=admin)
    try: assert client.get(r["path"], follow_redirects=False).status_code == 404                                         # advertiser suspended
    finally: client.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified", "note": "qr test"}, headers=admin)
    client.put("/admin/ads/brand-safety", json={"blockedTerms": [], "reviewTerms": [], "blockedDomains": ["dosa.example.in"]}, headers=admin)
    assert client.get(r["path"], follow_redirects=False).status_code == 404                                                   # destination blocked since
    client.put("/admin/ads/brand-safety", json={"blockedTerms": [], "reviewTerms": [], "blockedDomains": []}, headers=admin)


def test_only_the_campaigns_own_business(client, admin, riya):
    from tests.conftest import login
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); qr_on(client, admin)
    crid = _creative(client, admin, riya, cp); other = login(client, "u5@demo.vibeloop.app")
    assert client.post(f"/business/campaigns/{cp['id']}/qr/{crid}", headers=other).status_code in (403, 404)
    assert client.get(f"/business/campaigns/{cp['id']}/qr-codes", headers=other).status_code in (403, 404)
