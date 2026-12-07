"""Owner order (7 Dec): the redesigned login and account screens are behind features.newAuthUI, OFF by default and listed for the admin."""
from app.config_resolver import BASE
from app.feature_registry import META


def test_new_auth_ui_is_off_by_default_and_listed():
    assert BASE["features"]["newAuthUI"] is False
    assert META["newAuthUI"][1] == "vibeloop7"
