"""L1673: a per-post quality-of-engagement band, only from 50 people reached."""
from app.post_insights import _quality


def test_no_band_under_50_people():
    assert _quality(49, 40, 10, 5) is None


def test_bands():
    assert _quality(100, 2, 1, 0) == "low"        # 0.04
    assert _quality(100, 4, 1, 1) == "medium"     # 0.09
    assert _quality(100, 10, 5, 2) == "high"      # 0.26
