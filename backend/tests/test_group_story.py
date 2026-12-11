"""L1567 group stories (features.groupStories, OFF): a Blink for one Hush group that its members can add frames to.
A Blink Chain whose first Blink is for chosen people (the members); a frame shows to the same people and keeps its file private."""
import pytest
from tests.test_v6 import u


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def set_(k, v=True): monkeypatch.setitem(BASE["features"], k, v); cache.clear()
    return set_


def test_group_story_for_members_only_and_frames_follow_it(client, riya, on):
    assert client.post("/conv/cv_weekend/group-story", headers=riya, json={"text": "weekend!"}).status_code == 403    # OFF
    on("groupStories"); on("blinkChains"); on("blinkChoose")
    r = client.post("/conv/cv_weekend/group-story", headers=riya, json={"text": "weekend!"}); assert r.status_code == 200, r.text
    root = r.json()["id"]; assert r.json()["audience"] == "custom"
    a1 = u(client, "u1")                                                    # a member: may add a frame
    f = client.post("/sparks", headers=a1, json={"hue": 10, "text": "my part", "hours": 24, "chainOf": root}); assert f.status_code == 200, f.text
    assert f.json()["audience"] == "custom"                                  # the frame shows to the same people as its first Blink
    a2 = u(client, "u2")                                                    # not in the group: can't see the chain or add to it
    assert client.get(f"/chains/{root}", headers=a2).status_code == 404
    assert client.post("/sparks", headers=a2, json={"hue": 10, "text": "x", "hours": 24, "chainOf": root}).status_code in (403, 404)
    assert client.get(f"/chains/{root}", headers=a1).status_code == 200
    assert client.post("/conv/cv_u1/group-story", headers=riya, json={"text": "x"}).status_code == 400            # a one-to-one chat isn't a group


def test_older_frames_of_a_chosen_people_chain_are_mended(client, riya):
    """vibeloop8 follow-up: a frame made before the fix (no audience, public file) gets the chain's people and a private file."""
    from app import models as M
    from app.db import SessionLocal
    from app.routes_media import revault_chain_frames
    with SessionLocal() as db:
        db.add(M.Spark(id="s_root_old", author_id="usr_riya", hue=1, text="r", include_ids=["u1", "u4"], chain_open=True, expires_at=M.now_ms() + 3_600_000))
        db.add(M.MediaFile(id="mfoldframe", owner_id="u1", mime="image/png", size=1, kind="image", public=True))
        db.add(M.Spark(id="s_frame_old", author_id="u1", hue=1, text="f", chain_id="s_root_old", media_url="/media/mfoldframe.png", expires_at=M.now_ms() + 3_600_000)); db.commit()
        assert revault_chain_frames(db) >= 1
        f = db.get(M.Spark, "s_frame_old"); mf = db.get(M.MediaFile, "mfoldframe")
        assert sorted(f.include_ids) == ["u4", "usr_riya"] and mf.public is False
        assert revault_chain_frames(db) == 0                      # nothing left to mend
