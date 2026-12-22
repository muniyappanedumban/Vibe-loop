"""vl9 21 Dec: the ad before a video ("video_pre") is a real placement in the one ads engine, and closed until the admin opens it."""
from app import ads_auction as AU
from app.routes_advertisers import policy


def test_video_pre_is_a_placement_not_a_new_engine():
    assert {"video_pre", "video_post"} <= set(AU.PLACEMENTS) and not {"video_pre", "video_post"} & set(AU.HUSH_PLACEMENTS)


def test_video_pre_closed_by_default(client):
    from app.db import SessionLocal
    with SessionLocal() as db:
        assert not {"video_pre", "video_post"} & set(policy(db)["placements"])
