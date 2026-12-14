"""R187 section 18: the server applies the per-destination media rules behind features.publishRules (OFF by default)."""
from pathlib import Path
from app.publish_rules import problem
from app.feature_registry import META
from app.config_resolver import BASE

ROOT = Path(__file__).resolve().parents[1]


def test_blink_with_two_photos_is_refused():
    assert problem("story", 2, 0) == "A story takes one photo or one video."
    assert problem("story", 1, 1) == "A story takes one photo or one video."
    assert problem("story", 1, 0) is None and problem("story", 0, 1) is None


def test_drop_takes_a_carousel_or_one_video_never_both():
    assert problem("post", 3, 0) is None and problem("post", 0, 1) is None
    assert "one video" in problem("post", 0, 2)
    assert "not both" in problem("post", 2, 1)
    assert "up to 10" in problem("post", 11, 0)


def test_thought_takes_no_media():
    assert problem("thought", 0, 0) is None
    assert "text only" in problem("thought", 1, 0)


def test_switch_is_off_by_default_and_owned():
    assert BASE["features"]["publishRules"] is False
    assert META["publishRules"][1] == "vibeloop7"


def test_both_publish_endpoints_check_the_rules_only_when_on():
    main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    spark = (ROOT / "app" / "routes_media.py").read_text(encoding="utf-8")
    assert "PR.check_drop(" in main and "PR.on(db)" in main
    assert "PR.check_blink(" in spark and "PR.on(db)" in spark


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_over_http_a_drop_takes_photos_or_one_video_and_the_rule_refuses_a_mix(client, riya, admin):
    from tests.test_v4 import upload
    from tests.test_v5 import set_features
    a, b = (upload(client, riya, f"p{i}.png", PNG)["url"] for i in range(2))
    set_features(client, admin, publishRules=True)
    try:
        ok = client.post("/posts", headers=riya, json={"kind": "photo", "text": "two", "media": [{"url": a}, {"url": b}]})
        assert ok.status_code == 200, ok.text                 # a photo carousel is a Drop: allowed
        assert ok.json()["kind"] == "carousel"
        v = upload(client, riya, "clip.mp4", b"\x00\x00\x00\x18ftypisom" + b"\x00" * 100)["url"]
        mixed = client.post("/posts", headers=riya, json={"kind": "photo", "text": "mix", "media": [{"url": a}, {"url": v}]})
        assert mixed.status_code == 422 and "not both" in mixed.text, mixed.text
    finally:
        set_features(client, admin, publishRules=False)


def test_flick_takes_one_video_and_no_photos():
    assert problem("flick", 0, 1) is None
    assert problem("flick", 1, 0) == "A video post takes one video and no photos."
    assert problem("flick", 1, 1) == "A video post takes one video and no photos."


def test_over_http_a_flick_with_a_photo_is_refused(client, riya, admin):
    from tests.test_v4 import upload
    from tests.test_v5 import set_features
    a = upload(client, riya, "f.png", PNG)["url"]
    set_features(client, admin, publishRules=True)
    try:
        r = client.post("/posts", headers=riya, json={"kind": "flick", "text": "pic", "mediaUrl": a})
        assert r.status_code == 422 and "one video and no photos" in r.text, r.text
    finally:
        set_features(client, admin, publishRules=False)


def test_over_http_a_flick_whose_media_has_no_stored_row_still_passes(client, riya, admin):
    """vibeloop8 LOW: an address without a MediaFile row (older media) isn't refused by the Flick rule."""
    from tests.test_v5 import set_features
    set_features(client, admin, publishRules=True)
    try:
        r = client.post("/posts", headers=riya, json={"kind": "flick", "text": "old clip", "mediaUrl": "/media/notstored123.mp4"})
        assert "one video and no photos" not in r.text, r.text
    finally:
        set_features(client, admin, publishRules=False)
