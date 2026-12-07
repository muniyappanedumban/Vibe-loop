"""Comments that wait for the author: only the author sees and allows them (features.commentFilters, OFF)."""
from app import models as M
from app.db import SessionLocal


def test_the_author_reviews_what_was_held(client, riya, monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    from tests.test_addons_b7 import hdr
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    with SessionLocal() as db: db.merge(M.Post(id="cr_p", author_id="usr_riya", kind="thought", text="my Drop", audience="public")); db.commit()
    u4, u2 = hdr(client, "u4"), hdr(client, "u2")
    client.put("/social-prefs", headers=riya, json={"privacy": {"commentGuard": True, "guardWords": ["zebra"]}})
    ids = []
    for _ in range(2):
        r = client.post("/posts/cr_p/comments", headers=u4, json={"text": "a zebra"}); assert r.json()["held"] is True, r.text
        ids.append(r.json()["comment"]["id"])
    assert client.get("/me/comments/held", headers=riya).status_code == 403 == client.post(f"/comments/{ids[0]}/allow", headers=riya).status_code      # OFF
    assert client.get("/posts/cr_p/comments", headers=riya).json()["waiting"] == 0
    monkeypatch.setitem(BASE["features"], "commentFilters", True); cache.clear()
    mine = [x for x in client.get("/me/comments/held", headers=riya).json()["items"] if x["postId"] == "cr_p"]
    assert {x["id"] for x in mine} == set(ids) and mine[0]["postText"] == "my Drop" and mine[0]["user"]["name"]
    assert client.get("/posts/cr_p/comments", headers=riya).json()["waiting"] == 2 and client.get("/posts/cr_p/comments", headers=u2).json()["waiting"] == 0
    for h in (u4, u2):                                                                    # not the writer, not anybody else
        assert client.post(f"/comments/{ids[0]}/allow", headers=h).status_code == 404
        assert not [x for x in client.get("/me/comments/held", headers=h).json()["items"] if x["id"] in ids]
    from app import comment_review as CR
    monkeypatch.setattr(CR, "PAGE", 1)                                                    # two of the same moment, one page each: none skipped, none twice
    with SessionLocal() as db:
        for i in ids: db.get(M.Comment, i).at = 4_000_000_000_000
        db.commit()
    a = client.get("/me/comments/held", headers=riya).json(); b = client.get("/me/comments/held", params={"before": a["next"]}, headers=riya).json()
    assert [a["items"][0]["id"], b["items"][0]["id"]] == sorted(ids)
    assert client.get("/me/comments/held?before=x", headers=riya).status_code == 422
    seen = lambda: {x["id"] for x in client.get("/posts/cr_p/comments", headers=u2).json()["items"]}
    assert not seen() & set(ids)
    assert client.post(f"/comments/{ids[0]}/allow", headers=riya).status_code == 200 and seen() & set(ids) == {ids[0]}
    assert client.post(f"/comments/{ids[0]}/allow", headers=riya).status_code == 404      # once
    assert client.delete(f"/comments/{ids[1]}", headers=riya).status_code == 200
    assert client.get("/posts/cr_p/comments", headers=riya).json()["waiting"] == 0


def test_an_edited_comment_waits_like_a_new_one(client, riya):
    """Guard words can't be written in afterwards. One's own comment never waits: nobody could let it through."""
    from tests.test_addons_b7 import hdr
    u4 = hdr(client, "u4")
    with SessionLocal() as db: db.merge(M.Post(id="cr_e", author_id="usr_riya", kind="thought", text="my Drop", audience="public")); db.commit()
    client.put("/social-prefs", headers=riya, json={"privacy": {"commentGuard": True, "guardWords": ["zebra"]}})
    r = client.post("/posts/cr_e/comments", headers=u4, json={"text": "a horse"}).json(); assert r["held"] is False
    e = client.patch(f"/comments/{r['comment']['id']}", headers=u4, json={"text": "a zebra"}); assert e.status_code == 200 and e.json()["held"] is True, e.text
    assert client.post("/posts/cr_e/comments", headers=riya, json={"text": "my zebra"}).json()["held"] is False
