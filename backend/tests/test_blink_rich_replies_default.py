"""vlq #372 blinkRichReplies is not in the released app (android-prod-2026120202) and has no owner approval: its base value starts OFF."""
from app.main import app  # noqa: F401  (every module's defaults loaded)
from app import config_resolver as CR


def test_blink_rich_replies_base_is_off():
    assert CR.BASE["features"]["blinkRichReplies"] is False
    assert "blinkRichReplies" not in CR.R112_ON
