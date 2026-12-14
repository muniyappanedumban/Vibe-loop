"""Plan step 2: the separate Ads Manager app has its own server switch, OFF by default, admin-controlled through the Switch Desk,
and depends on adsManager (so it is off while the Ads Manager is off)."""
from app.config_resolver import BASE
from app import feature_registry as FR


def test_off_by_default_and_registered_with_its_dependency():
    assert BASE["features"]["adsManagerApp"] is False
    meta = FR.META["adsManagerApp"]
    assert meta[3] == ["adsManager"] and meta[2] == "normal"
    assert "adsManagerApp" in FR._known()
