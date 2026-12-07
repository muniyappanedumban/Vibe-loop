"""R71 (owner confirmed): the Ads Manager's suggestions are OFF until features["adworks.ai"] is on, only for the advertiser's own campaign,
come from plain rules today (model "rules" v1, said so in every item) and are never applied for anyone."""
import pytest
from app.config_resolver import BASE
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

def test_off_when_switched_off_and_own_campaign_only(client, admin, riya, monkeypatch):
    import app.config_resolver as _CR; [monkeypatch.setitem(_CR.BASE["features"], _k, False) for _k in ("adworks.ai",)]   # R112 put these ON in BASE; this test checks the switch when OFF
    a, cp = setup(client, admin, riya)
    assert client.get(f"/business/campaigns/{cp['id']}/suggestions", headers=riya).json() == {"enabled": False, "items": []}
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}   # the admin turns it on, as on All Switches
    assert client.put("/admin/config/base", json={**b, "features": {**(b.get("features") or {}), "adworks.ai": True}}, headers=admin).status_code == 200
    r = client.get(f"/business/campaigns/{cp['id']}/suggestions", headers=riya).json()
    assert r["enabled"] is True and all(i["model"] == {"name": "rules", "version": "1"} and i["kind"] and i["title"] and i["explain"] for i in r["items"])
    from tests.conftest import login
    other = login(client, "u5@demo.vibeloop.app")
    assert client.get(f"/business/campaigns/{cp['id']}/suggestions", headers=other).status_code == 404

def test_rules_read_the_campaign():
    from app.models_ads import Campaign as N      # the real class: its numbers are read through its session
    from app.ads_suggestions import suggestions
    from app.db import SessionLocal
    now = 10 * 86_400_000
    c = N(status="active", start_at=now - 5 * 86_400_000, end_at=now + 5 * 86_400_000, budget=100000, spent=5000, creative={}, post_id=None, impressions=4000, clicks=2)
    with SessionLocal() as db: kinds = [i["kind"] for i in suggestions(db, c, now)]
    assert "precheck" in kinds and "budget" in kinds and "quality" in kinds and "summary" in kinds


def test_status_lines_follow_the_real_campaign_states():
    """vibeloop3: campaigns use pending / changes / approved (routes_advertisers), not other names."""
    from app.models_ads import Campaign as N      # the real class: its numbers are read through its session
    from unittest.mock import patch
    from app.ads_suggestions import suggestions
    now = 10 * 86_400_000
    def c(st, start): return N(status=st, creative={"x": 1}, post_id=None, budget=10**7, start_at=start, end_at=start + 7 * 86_400_000, spent=0, impressions=0, clicks=0)
    with patch("app.routes_advertisers.policy", return_value={"minBudget": 0}):
        kinds = lambda st, start=now - 1: [i["title"] for i in suggestions(None, c(st, start), now) if i["kind"] == "health"]   # noqa: E731
        assert kinds("pending") == kinds("draft") == ["Not running yet"]
        assert kinds("changes") == ["Sent back by review"]
        assert kinds("approved", now + 3600_000) == ["Approved, starts later"]
        assert kinds("active") == []
