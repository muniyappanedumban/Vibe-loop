"""R164 Spotlight (tab vibeloop6): strict OFF; only short videos; ranked by watching and what people did after; never what the viewer can't see."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.spotlight import clamp, score


def test_off_by_default(client, riya):
    assert BASE["features"]["spotlight"] is False
    assert client.get("/spotlight", headers=riya).status_code == 404


def test_score_and_limits():
    assert score(100, {"reactions": 0}) < score(10, {"reactions": 10, "comments": 1, "saves": 1})
    assert clamp("x", 1, 30, 7) == 7 and clamp(99, 1, 30, 7) == 30 and clamp(0, 5, 50, 20) == 5


def _post(id, author, views, kind="motion", media_kind=None, audience="public"):
    with SessionLocal() as db:
        db.add(M.Post(id=id, author_id=author, kind=kind, media_kind=media_kind, text=id, hue=1, mood="Funny", interest="Life", views=views, audience=audience, at=M.now_ms()))
        db.commit()


def test_on_only_videos_best_first_and_not_private_ones(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "spotlight", True)
    _post("sp_low", "u2", 5); _post("sp_high", "u3", 500); _post("sp_photo", "u3", 9999, kind="photo"); _post("sp_quiet", "u2", 9000, audience="quiet")
    ids = [p["id"] for p in client.get("/spotlight", headers=riya).json()["items"]]
    assert "sp_photo" not in ids and "sp_quiet" not in ids
    assert ids.index("sp_high") < ids.index("sp_low")
