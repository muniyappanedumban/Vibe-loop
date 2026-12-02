"""R94 evidence (vibeloop8), rows 25 and E2.
25: a real video gives real cover thumbnails (JPEG files, scores 0..1), not only the access rules test_r71_media_helpers covers.
E2: strict ZoneLock fails closed: the ONE rule promotions._zone_ok, used by paid promotions (PAY) and paid ad campaigns (ADV, ad_zones)."""
import os, pytest
from app.promotions import _zone_ok

IN = {"IN"}


def test_e2_strict_unknown_location_is_never_served():
    z = {"strict": True, "states": ["TN"]}
    assert _zone_ok(z, IN, "IN", "", "") is False                 # nothing known: strict never falls back
    assert _zone_ok({"states": ["TN"]}, IN, "IN", "", "") is True  # not strict: unknown location still gets it
    assert _zone_ok(z, IN, "IN", "TN", "") is True and _zone_ok(z, IN, "IN", "KA", "") is False
    assert _zone_ok({"strict": True}, IN, "", "", "") is False      # strict country with no known country: closed


def test_e2_exclusions_always_win():
    z = {"states": ["TN"], "excludePins": ["636701"], "excludeDistricts": ["TN:dharmapuri"]}
    assert _zone_ok(z, IN, "IN", "TN", "636701") is False
    assert _zone_ok(z, IN, "IN", "TN", "", "TN:dharmapuri") is False
    assert _zone_ok({**z, "excludeStates": ["TN"]}, IN, "IN", "TN", "") is False


def test_e2_paid_campaigns_default_to_strict():
    """ADV side: a campaign's zone without a word about strict is stored strict (ad_zones.clean); the advertiser may turn it off."""
    from app import ad_zones as AZ
    assert AZ.clean({"zone": {"states": ["tn"]}})["zone"]["strict"] is True
    assert AZ.clean({"zone": {"states": ["tn"], "strict": False}})["zone"]["strict"] is False


FF = __import__("shutil").which("ffmpeg")

@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_25_real_thumbnails_from_a_real_video(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from tests.test_v4 import upload
    from tests.test_cutroom import clip
    monkeypatch.setitem(BASE["features"], "mediaHelpers", True)
    v = upload(client, riya, "t.mp4", clip(3, False), durationSec=3)
    mid = v["url"].split("/")[-1].split(".")[0]
    r = client.post(f"/media/{mid}/thumbnails", headers=riya); assert r.status_code == 200, r.text
    cands = r.json()["candidates"]; assert 1 <= len(cands) <= 6
    from app.routes_media import MEDIA_DIR
    for c in cands:
        assert 0.0 <= c["score"] <= 1.0 and 0 < c["at"] < 3
        p = os.path.join(MEDIA_DIR, c["url"].split("/")[-1]); assert os.path.exists(p)
        assert open(p, "rb").read(3) == b"\xff\xd8\xff"            # a real JPEG
