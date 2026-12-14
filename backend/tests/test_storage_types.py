"""R72 storage bar (tab vibeloop6): /me/storage says how much space each type of file takes, from one grouped query on the owner's files."""
from app.routes_hush_settings import by_type


def test_types_in_order_with_empty_ones_and_unknown_as_other():
    r = by_type([("image", 2, 100), ("video", 1, 500), ("weird", 1, 7), ("audio", None, None)])
    assert [x["type"] for x in r] == ["photos", "videos", "voice", "files", "other"]
    assert r[0] == {"type": "photos", "files": 2, "bytes": 100} and r[2] == {"type": "voice", "files": 0, "bytes": 0} and r[4] == {"type": "other", "files": 1, "bytes": 7}


def test_the_answer_has_it(client, riya):
    r = client.get("/me/storage", headers=riya)
    assert r.status_code == 200 and [x["type"] for x in r.json()["byType"]] == ["photos", "videos", "voice", "files", "other"]
