"""R184 item 1 (vibeloop1): register the Flicks and Stories download keys now, default OFF (new surfaces), each with a META row.
The routes themselves are R187 section 20, bg vibeloop4's; they check these keys and mediaDownloads."""
from app.config_resolver import BASE
from app.feature_registry import META


def test_flicks_and_stories_download_keys_are_new_and_off():
    assert BASE["features"]["flicksDownloads"] is False
    assert BASE["features"]["storiesDownloads"] is False


def test_each_has_a_meta_row_with_an_owner():
    for k in ("flicksDownloads", "storiesDownloads"):
        assert k in META and META[k][1], k
