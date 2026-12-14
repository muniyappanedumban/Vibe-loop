from types import SimpleNamespace as P
from app.ranking import own_first

H = 3_600_000


def test_the_newest_own_post_of_the_last_hour_leads_and_nothing_is_lost():
    now = 100 * H
    feed = [P(id="a", author_id="x", at=now - 4 * H), P(id="old", author_id="me", at=now - 2 * H), P(id="m1", author_id="me", at=now - H // 2), P(id="b", author_id="y", at=now), P(id="m2", author_id="me", at=now - 5)]
    assert [p.id for p in own_first(feed, "me", now)] == ["m2", "a", "old", "m1", "b"]
    assert own_first(feed, "x", now) is feed            # older than an hour: the normal order
    assert own_first([], "me", now) == []


def test_home_shows_the_post_just_made_first(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "just made, own first"}).json()["id"]
    for mode in ("foryou", "circle"):
        items = client.get(f"/feed/v2?mode={mode}", headers=riya).json()["items"]
        assert items[0]["id"] == pid, mode
