"""Owner R26 (1 Dec; rows 418/793 cancelled): Hush ads exist, but each Hush placement serves only while the admin has it in the ads
policy's placements (OFF by default), only as a quiet card (image / click-to-chat), and NO_ADS still closes every slot. Row 551."""
import pytest
from tests.conftest import login
from tests.test_ad_creatives import setup, go_live, fake_provider  # noqa: F401  (fixture)
pytestmark = pytest.mark.usefixtures("dated")

ALL = ["feed", "explore", "flicks", "blinks"]


def test_hush_placement_is_off_by_default_and_refused_for_campaigns(client, admin, riya):
    from app.routes_advertisers import policy
    from app.db import SessionLocal
    with SessionLocal() as db: assert not any(p.startswith("hush_") for p in policy(db)["placements"])
    a, cp = setup(client, admin, riya)
    r = client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "budget", "startAt", "endAt")}, "placements": ["hush_inbox"]}, headers=riya)
    assert r.status_code == 400 and "Allowed placements" in r.text, r.text      # not open until the admin opens it


def test_hush_ads_only_when_the_placement_switch_is_on(client, admin, riya):
    a, cp = setup(client, admin, riya)
    client.put("/admin/ads/policy", json={"placements": ALL + ["hush_inbox"]}, headers=admin)        # admin opens Hush chat list
    client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "budget", "startAt", "endAt")}, "placements": ["feed", "hush_inbox"]}, headers=riya)
    go_live(client, admin, riya, cp)
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=hush_inbox", headers=v).json()["ad"] is not None
    assert client.get("/ads/slot?place=hush_moods", headers=v).json()["ad"] is None              # a Hush place the admin didn't open
    assert client.get("/ads/slot?place=chat_list", headers=v).json()["ad"] is None              # older builds: never
    client.put("/admin/ads/policy", json={"placements": ALL}, headers=admin)                     # admin closes it again
    assert client.get("/ads/slot?place=hush_inbox", headers=v).json()["ad"] is None
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is not None               # Glow unaffected


def test_no_ads_closes_hush_too(client, admin, riya, monkeypatch):
    a, cp = setup(client, admin, riya)
    client.put("/admin/ads/policy", json={"placements": ALL + ["hush_inbox"]}, headers=admin)
    client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "budget", "startAt", "endAt")}, "placements": ["hush_inbox"]}, headers=riya)
    go_live(client, admin, riya, cp)
    monkeypatch.setenv("NO_ADS", "1")
    r = client.get("/ads/slot?place=hush_inbox", headers=login(client, "u5@demo.vibeloop.app"))
    assert r.status_code == 403 or r.json()["ad"] is None


def test_only_quiet_formats_fit_hush():
    from app.routes_ad_creatives import FORMAT_PLACEMENTS as F
    assert {f for f, ps in F.items() if "hush_inbox" in ps} == {"image", "click_to_chat"}
