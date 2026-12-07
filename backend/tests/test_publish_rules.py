"""R187 section 18: the server applies the per-destination media rules behind features.publishRules (OFF by default)."""
from pathlib import Path
from app.publish_rules import problem
from app.feature_registry import META
from app.config_resolver import BASE

ROOT = Path(__file__).resolve().parents[1]


def test_blink_with_two_photos_is_refused():
    assert problem("story", 2, 0) == "A Blink takes one photo or one video."
    assert problem("story", 1, 1) == "A Blink takes one photo or one video."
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
