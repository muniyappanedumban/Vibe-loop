"""EM-04: design tokens (colors, gradient, type, sizes, motion, variants, dark, logo, splash) + festival theme campaigns."""
from app import config_resolver as R
from app import models as M


def test_tokens_validate():
    v = lambda t: R.validate_theme({"social": t})  # noqa: E731
    assert v({"border": "#DDDDDD", "button": "#1B2A7A", "buttonInk": "#FFFFFF", "gradient": ["#FF0000", "#0000FF"],
              "type": {"scale": 1.1, "bodySize": 15, "headingWeight": 700}, "sizes": {"icon": 22, "cardRadius": 16, "screenPadding": 16},
              "motion": {"enabled": True, "durationMs": 200, "transition": "fade"}, "variants": {"header": "large", "storyRing": "gradient"},
              "dark": {"bg": "#0B0B10", "ink": "#F5F5F7"}, "logo": "/media/abc.png", "splash": {"text": "Hello", "bg": "#000000"}}) is None
    assert v({"border": "grey"}) and v({"gradient": ["#FF0000"]}) and v({"type": {"scale": 3}}) and v({"sizes": {"icon": 99}})
    assert v({"motion": {"transition": "spin"}}) and v({"variants": {"header": "wild"}}) and v({"logo": "javascript:x"})
    assert v({"splash": {"text": "x" * 61}}) and v({"type": {"lineHeight": 2}})


def test_contrast_for_buttons_and_dark():
    th = R.deep_merge(R.copy.deepcopy(R.BASE["theme"]), {"social": {"button": "#FFFF00", "buttonInk": "#FFFFFF"}})
    assert "button text" in R.check_contrast(th)
    th = R.deep_merge(R.copy.deepcopy(R.BASE["theme"]), {"chat": {"dark": {"bg": "#000000", "ink": "#111111"}}})
    assert "dark" in R.check_contrast(th)


def test_festival_campaign_applies_in_window_only(client, admin):
    now = M.now_ms(); day = 86_400_000
    bad = [{"key": "diwali", "startAt": now - day, "endAt": now + day, "theme": {"social": {"ink": "#FFFFFF", "bg": "#FFFFFF"}}}]
    assert client.put("/admin/theme/campaigns", headers=admin, json=bad).status_code == 422          # unreadable text refused
    assert client.put("/admin/theme/campaigns", headers=admin, json=[{"key": "x", "startAt": now, "endAt": now + 90 * day, "theme": {}}]).status_code == 400
    ok = [{"key": "diwali", "name": "Diwali", "startAt": now - day, "endAt": now + day, "theme": {"social": {"accent": "#FF9933", "gradient": ["#FF9933", "#FFD700"]}}},
          {"key": "pongal", "startAt": now + 10 * day, "endAt": now + 12 * day, "theme": {"social": {"accent": "#2E7D32"}}}]
    assert client.put("/admin/theme/campaigns", headers=admin, json=ok).status_code == 200
    cfg = client.get("/app-config").json()
    assert cfg["themeCampaign"]["key"] == "diwali" and cfg["theme"]["social"]["accent"] == "#FF9933"
    assert R.active_campaign(ok, "IN-SOUTH", now + 11 * day)["key"] == "pongal" and R.active_campaign(ok, "IN-SOUTH", now + 30 * day) is None
    zoned = [{**ok[0], "zones": ["IN-NORTH"]}]
    assert R.active_campaign(zoned, "IN-SOUTH", now) is None and R.active_campaign(zoned, "IN-NORTH", now)["key"] == "diwali"
