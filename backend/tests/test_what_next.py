"""Audit A/L2: choices at the end of a video: OFF by default, own videos only, and a viewer is never shown one they may not open."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login


def test_what_next(client, admin, riya):
    other = login(client, "u4@demo.vibeloop.app")
    with SessionLocal() as db:
        for i, kind in (("wn_a", "video"), ("wn_b", "video"), ("wn_c", "video"), ("wn_photo", "image")):
            db.add(M.Post(id=i, author_id="usr_riya", kind="motion", text=i, media_url=f"/media/{i}.mp4", media_kind=kind, audience="public", at=M.now_ms(), edit={"trimStart": 1}))
        db.add(M.Post(id="wn_theirs", author_id="usr_u4", kind="motion", text="x", media_url="/media/x.mp4", media_kind="video", audience="public", at=M.now_ms())); db.commit()
    put = lambda items, h=riya, pid="wn_a": client.put(f"/posts/{pid}/next", headers=h, json={"items": [{"label": a, "post": b} for a, b in items]})  # noqa: E731
    get = lambda h: client.get("/posts/wn_a/next", headers=h)  # noqa: E731
    two = [("Open the door", "wn_b"), ("Run", "wn_c")]
    assert put(two).status_code == 404 and get(riya).status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"whatNext": True}}).status_code == 200
    r = put(two); assert r.status_code == 200, r.text
    assert r.json()["mine"] and [c["post"] for c in get(other).json()["items"]] == ["wn_b", "wn_c"] and not get(other).json()["mine"]
    assert put(two, other).status_code == 404 and put(two, pid="wn_photo").status_code == 400
    for bad in ([("x", "wn_a")], [("x", "wn_b"), ("y", "wn_b")], [("x", "wn_theirs")], [("x", "wn_photo")], [("x", "nope")]): assert put(bad).status_code == 400, bad
    assert put([("x", "wn_b")] * 4).status_code == 422 and put([(" ", "wn_b")]).status_code == 422
    e = client.get("/posts/wn_a", headers=other).json()["edit"]; assert e["next"] is True and e["trimStart"] == 1       # a feed says only that there are choices
    with SessionLocal() as db: db.get(M.Post, "wn_b").audience = "quiet"; db.commit()
    assert [c["post"] for c in get(other).json()["items"]] == ["wn_c"] and len(get(riya).json()["items"]) == 2
    assert put([]).json()["items"] == []
    with SessionLocal() as db: assert db.get(M.Post, "wn_a").edit == {"trimStart": 1}
    client.put("/admin/config/base", headers=admin, json={"features": {"whatNext": False}})
