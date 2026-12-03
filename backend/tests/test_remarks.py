"""R114 Remarks (server half, vibeloop2): admin notes per screen / feature, in the normal config layers, served in /app-config only while
features.remarks is ON. Plain English text, known keys only, never in a language layer."""
import pytest
from app import config_resolver as R


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()


def put(client, admin, layer, body):
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get(layer) or {}
    return client.put(f"/admin/config/{layer}", headers=admin, json={**cur, **body})


def test_off_by_default_nothing_is_served(client, admin):
    assert R.BASE["features"]["remarks"] is False
    assert put(client, admin, "base", {"remarks": {"screens": {"Live": "Live opens in January."}}}).status_code == 200
    assert "remarks" not in client.get("/app-config").json()


def test_on_serves_the_layered_notes(client, admin):
    assert put(client, admin, "base", {"features": {"remarks": True}, "remarks": {"screens": {"Live": "Live opens in January."}, "features": {"orbit": "Coming soon."}}}).status_code == 200
    r = client.get("/app-config").json()["remarks"]
    assert r == {"screens": {"Live": "Live opens in January."}, "features": {"orbit": "Coming soon."}}


def test_a_narrower_layer_overrides_or_takes_a_note_away():
    ls = {"base": {"features": {"remarks": True}, "remarks": {"screens": {"Live": "Live opens in January."}, "features": {"orbit": "Coming soon."}}},
          "zone:IN-ALL": {"remarks": {"screens": {"Live": "Live opens in March here."}, "features": {"orbit": None}}}}
    from app import remarks as REM
    r = REM.served(R.resolve_with(ls, "IN", "IN-ALL", "starter", "en"))["remarks"]
    assert r == {"screens": {"Live": "Live opens in March here."}, "features": {}}


@pytest.mark.parametrize("bad", [
    {"screens": {"NoSuchScreen": "x"}}, {"features": {"noSuchFeature": "x"}}, {"pages": {}}, {"screens": {"Live": ""}},
    {"screens": {"Live": "x" * 281}}, {"screens": {"Live": "see https://example.com"}}, {"screens": {"Live": "visit www.example.in"}},
    {"screens": {"Live": "ask @riya"}}, {"screens": {"Live": "<b>bold</b>"}}, {"screens": {"Live": "[here](x)"}}, {"screens": {"Live": "call 9876543210"}},
    {"screens": {"Live": "நேரலை விரைவில்"}}, {"screens": {"Live": 5}}, {"screens": []},
])
def test_refused(client, admin, bad):
    r = put(client, admin, "base", {"remarks": bad}); assert r.status_code == 400, r.text


def test_never_in_a_language_layer(client, admin):
    r = client.put("/admin/config/lang:ta", headers=admin, json={"remarks": {"screens": {"Live": "Soon."}}}); assert r.status_code == 400


def test_only_staff_write(client, riya):
    assert client.put("/admin/config/base", headers=riya, json={"remarks": {"screens": {"Live": "Soon."}}}).status_code in (401, 403)
