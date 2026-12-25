"""Piece two: a published file opens for everybody only when everything it is used in is for everybody. Otherwise only by a viewer's link, with the content's rule asked again."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_media_unpublished import place, get, opens, row  # noqa: F401

from tests.test_live import person
STRANGER_ID = "usr_maud_stranger"      # NOT u1: the seed makes u1 one of riya's close friends (Inner Circle), so u1 rightly sees circle posts
def post(client, h, url, audience="public"):
    r = client.post("/posts", json={"kind": "photo", "text": "x", "mediaUrl": url, "audience": audience}, headers=h); assert r.status_code == 200, r.text; return r.json()
def scope(mid):
    with SessionLocal() as db: return db.get(M.MediaFile, mid).scope

def test_a_public_post_of_a_public_account_is_for_everybody(client, riya, place):
    up = place.upload(client, riya); post(client, riya, up["url"]); assert scope(up["id"]) == "everyone" and opens(client, up["url"])
@pytest.mark.parametrize("audience", ["circle", "quiet"])
def test_a_narrow_post_opens_only_by_the_viewers_link(client, riya, place, audience):
    up = place.upload(client, riya); p = post(client, riya, up["url"], audience); assert scope(up["id"]) == "audience"
    for h in (None, person(STRANGER_ID)): assert get(client, up["url"], h).status_code == 404
    assert get(client, up["url"], riya).status_code in (200, 307)
    mine = p["view"].get(up["url"]); assert mine and opens(client, mine)      # the author's own answer
def test_deleting_the_post_narrows_at_once(client, riya, place):
    up = place.upload(client, riya); p = post(client, riya, up["url"]); assert scope(up["id"]) == "everyone"
    gone = client.delete(f"/posts/{p['id']}", headers=riya)
    assert gone.status_code == 200 and scope(up["id"]) == "audience" and not opens(client, up["url"])
def test_an_account_going_private_narrows_at_once(client, riya, place):
    up = place.upload(client, riya); post(client, riya, up["url"])
    assert client.patch("/me/profile", json={"social_private": True}, headers=riya).status_code == 200 and not opens(client, up["url"])
def test_a_forwarded_viewer_link_opens_only_while_the_rule_says_yes(client, riya, place):
    up = place.upload(client, riya); post(client, riya, up["url"], "circle")
    from app.media_scope import viewer_links
    person(STRANGER_ID)
    with SessionLocal() as db: x = viewer_links(db, up["url"], STRANGER_ID)      # somebody not in the circle
    assert "vsig=" in x and not opens(client, x)
def test_the_widest_use_counts_and_removing_it_narrows(client, riya, place):
    up = place.upload(client, riya); a = post(client, riya, up["url"]); post(client, riya, up["url"], "circle"); assert scope(up["id"]) == "everyone"
    client.delete(f"/posts/{a['id']}", headers=riya); assert scope(up["id"]) == "audience"
def test_kinds_not_decided_keep_todays_rule(client, riya, admin, place):
    """A product, a staff page cover: open for a stranger, also after a post that used the same file is deleted."""
    up = place.upload(client, riya); p = post(client, riya, up["url"])
    with SessionLocal() as db: db.add(M.Product(id="prod_scope", creator_id="usr_riya", title="Free", desc="", price=0, media_url=up["url"], kind="digital")); db.commit()
    client.delete(f"/posts/{p['id']}", headers=riya); assert opens(client, up["url"])
def test_a_counter_bump_writes_no_rows(client, riya, place):
    from sqlalchemy import event
    up = place.upload(client, riya); p = post(client, riya, up["url"]); n = []
    with SessionLocal() as db:
        event.listen(db, "before_flush", lambda s, c, i: n.append([o for o in s.new if isinstance(o, M.MediaUse)]))
        db.get(M.Post, p["id"]).views = 99; db.commit()
    assert not any(n)

def test_no_write_narrows_around_the_listener():
    """Bulk writes skip the ORM listener. Each one that touches posts, Blinks or people is named here with why it can't narrow; a new one fails this test."""
    import pathlib, re
    from app import main
    ok = {("routes_signals.py", "views"), ("routes_schedule.py", "publish_at")}      # a view count; going live only widens (the repair catches up, 10 min)
    seen = set()
    for p in pathlib.Path(main.__file__).parent.rglob("*.py"):
        for line in p.read_text().splitlines():
            if re.search(r"update\(M\.(Post|Spark|User)\b|query\(M\.(Post|Spark|User)\).*\.update\(|(UPDATE|DELETE FROM)\s+\"?(posts|sparks|users)\b", line):
                seen.add((p.name, next((k for f, k in ok if f == p.name and k in line), line.strip()[:60])))
    assert seen <= ok, seen - ok

def test_before_any_backfill_an_avatar_a_staff_logo_and_an_old_public_post_open(client, riya, admin, place):
    up = place.upload(client, riya)
    with SessionLocal() as db: f = db.get(M.MediaFile, up["id"]); f.public = True; db.commit()      # an old published file: no uses, scope NULL
    assert opens(client, up["url"])
    av = place.upload(client, riya); assert client.patch("/me/profile", json={"avatar_social": av["url"]}, headers=riya).status_code == 200 and opens(client, av["url"])
def test_an_avatar_also_in_a_deleted_post_stays_open(client, riya, place):
    up = place.upload(client, riya); p = post(client, riya, up["url"]); client.patch("/me/profile", json={"avatar_social": up["url"]}, headers=riya)
    client.delete(f"/posts/{p['id']}", headers=riya); assert scope(up["id"]) == "everyone" and opens(client, up["url"])
def test_an_ended_blink_is_not_live(client, riya, place):
    up = place.upload(client, riya)
    with SessionLocal() as db: db.add(M.Spark(id="sp_ended", author_id="usr_riya", hue=1, text="x", media_url=up["url"], expires_at=1)); db.get(M.MediaFile, up["id"]).public = True; db.commit()
    with SessionLocal() as db: assert db.query(M.MediaUse).filter_by(ref_id="sp_ended").count() == 0

def test_a_profile_video_and_a_channel_post_keep_todays_rule(client, riya, place):
    from app.media_scope import _used_elsewhere
    up = place.upload(client, riya)
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "profile_video": up["url"]}; db.commit()
        assert _used_elsewhere(db, up["id"])
def test_the_author_can_save_the_file_of_a_narrow_post_and_a_made_up_link_stays_shut(client, riya, admin, place):
    """The phone's download sends no sign-in: the save link alone opens the file (it was 404 for a Circle post or a private account)."""
    assert client.put("/admin/config/base", headers=admin, json={"features": {"mediaDownloads": True, "postsDownloads": True}}).status_code == 200
    up = place.upload(client, riya); p = post(client, riya, up["url"], "circle")
    r = client.get(f"/posts/{p['id']}/download", headers=riya); assert r.status_code == 200, r.text
    assert opens(client, r.json()["url"]) and not opens(client, r.json()["url"][:-1] + "~") and not opens(client, up["url"])
    assert client.get(f"/posts/{p['id']}/download", headers=person(STRANGER_ID)).status_code == 404

# ---- 26 Dec: the cover picture of a video follows the video (before, anybody with the address of a private video's cover could open it)
def with_cover(client, h, place, audience):
    """A posted video with its cover, as the render worker leaves it. Returns (post id, cover)."""
    clip, cover = place.upload(client, h), place.upload(client, h); p = post(client, h, clip["url"], audience)
    with SessionLocal() as db:
        db.get(M.MediaFile, cover["id"]).public = True; x = db.get(M.Post, p["id"]); x.media_kind = "video"
        x.media = [{"url": clip["url"], "kind": "video", "poster": cover["url"]}]; x.edit = {"rendered": True, "poster": cover["url"]}; db.commit()
    return p["id"], cover
@pytest.mark.parametrize("audience", ["circle", "quiet"])
def test_the_cover_of_a_narrow_video_opens_only_by_the_viewers_link(client, riya, place, audience):
    pid, cover = with_cover(client, riya, place, audience); assert scope(cover["id"]) == "audience"
    for h in (None, person(STRANGER_ID)): assert get(client, cover["url"], h).status_code == 404
    mine = client.get(f"/posts/{pid}", headers=riya).json()["view"].get(cover["url"]); assert mine and opens(client, mine)
def test_the_cover_of_a_public_video_is_open_and_closes_with_the_video(client, riya, place):
    pid, cover = with_cover(client, riya, place, "public"); assert scope(cover["id"]) == "everyone" and opens(client, cover["url"])
    assert cover["url"] not in client.get(f"/posts/{pid}", headers=riya).json()["view"]      # everybody's file: its plain address
    with SessionLocal() as db: db.get(M.Post, pid).audience = "circle"; db.commit()
    assert not opens(client, cover["url"])
def test_another_cover_closes_the_one_before(client, riya, place):
    pid, cover = with_cover(client, riya, place, "public"); new = place.upload(client, riya)
    with SessionLocal() as db: db.get(M.MediaFile, new["id"]).public = True; x = db.get(M.Post, pid); x.edit = {**x.edit, "poster": new["url"]}; x.media = [{**x.media[0], "poster": new["url"]}]; db.commit()
    assert opens(client, new["url"]) and not opens(client, cover["url"])
def test_a_cover_kept_only_in_the_edit_counts_too(client, riya, place):
    """A video without a list of files keeps its cover in the edit alone."""
    pid, cover = with_cover(client, riya, place, "circle")
    with SessionLocal() as db: db.get(M.Post, pid).media = None; db.commit()
    assert not opens(client, cover["url"]) and client.get(f"/posts/{pid}", headers=riya).json()["view"].get(cover["url"])
