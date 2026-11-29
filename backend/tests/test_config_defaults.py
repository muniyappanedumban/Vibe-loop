"""#375 settings coverage: the admin lists are built from this, so every server switch has a control."""
from app import config_resolver as R

def test_defaults_list_every_key_with_real_values(client, admin, riya):
    d = client.get("/admin/config/defaults", headers=admin).json()
    assert set(d["features"]) == set(R.BASE["features"]) and set(d["screens"]) == set(R.BASE["screens"]) and set(d["limits"]) == set(R.BASE["limits"])
    assert d["features"]["qrTokens"] is False and d["features"]["calls"] is True   # OFF-by-default keys read OFF
    assert client.get("/admin/config/defaults", headers=riya).status_code == 403
