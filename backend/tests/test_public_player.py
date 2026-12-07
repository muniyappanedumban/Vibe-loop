"""Owner docs B 58: the public Drop page's full player. OFF = the plain video; captions and quality levels only of what the page itself may show."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_public_discover import put

pytestmark = pytest.mark.usefixtures("dated")


def seed(**kw):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.verified = True
        m = M.MediaFile(id="ab" * 8, owner_id=u.id, kind="video", mime="video/mp4", size=10, public=True, scan_status="clean")
        p = M.Post(author_id=u.id, kind="motion", media_kind="video", media_url=f"/media/{m.id}.mp4", text="Clip", audience="public",
                   edit={"captions": [{"at": 0, "until": 2, "text": "Vanakkam <b>"}]}, **kw)
        db.add_all([m, p, M.KV(ns="hls", key=m.id, value={"status": "done", "renditions": ["240p", "720p"]})]); db.commit(); return p.id


def test_off_is_the_plain_video(client):
    pid = seed(); r = client.get(f"/_site/p/{pid}").text
    assert "<video" in r and "data-player" not in r and "player.js" not in r
    assert client.get("/_site/player.js").status_code == 404 and client.get(f"/_site/p/{pid}/captions.vtt").status_code == 404


def test_on_offers_quality_captions_and_the_script(client, admin):
    pid = seed(); put(client, admin, **{"publicSite.player": True}); r = client.get(f"/_site/p/{pid}").text
    assert "/240.m3u8" in r and "/720.m3u8" in r and f"/p/{pid}/captions.vtt" in r and "/player.js" in r
    v = client.get(f"/_site/p/{pid}/captions.vtt"); assert v.status_code == 200 and v.text.startswith("WEBVTT") and "Vanakkam &lt;b&gt;" in v.text
    s = client.get("/_site/player.js"); assert s.status_code == 200 and "javascript" in s.headers["content-type"] and "requestPictureInPicture" in s.text


def test_captions_follow_the_drop(client, admin):
    pid = seed(); put(client, admin, **{"publicSite.player": True}); url = f"/_site/p/{pid}/captions.vtt"
    with SessionLocal() as db: db.get(M.Post, pid).audience = "circle"; db.commit()
    assert client.get(url).status_code == 404
    with SessionLocal() as db: db.get(M.Post, pid).audience = "public"; u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "social_private": True}; db.commit()
    assert client.get(url).status_code == 404 and client.get("/_site/p/nothing/captions.vtt").status_code == 404


def test_a_video_that_is_no_longer_open_has_no_levels(client, admin):
    pid = seed(); put(client, admin, **{"publicSite.player": True})
    with SessionLocal() as db: db.get(M.MediaFile, "ab" * 8).scan_status = "blocked"; db.commit()
    assert ".m3u8" not in client.get(f"/_site/p/{pid}").text


def test_react_and_subscribe_open_the_web_app_only_when_it_is_published(client, admin):
    """R44 on the website: the web app has likes, comments and subscriptions; a public page only leads there."""
    pid = seed(); url = f"/_site/p/{pid}"; put(client, admin, **{"publicSite.webApp": True}); assert "?s=PostDetail" not in client.get(url).text      # no address yet
    with SessionLocal() as db: db.merge(M.KV(ns="appcfg", key="webProperties", value={"webapp": {"enabled": True, "url": "https://example.in/app/"}})); h = db.get(M.User, "usr_riya").handle.lstrip("@"); db.commit()
    assert f"https://example.in/app/?s=PostDetail&amp;id={pid}" in client.get(url).text and "https://example.in/app/?s=CreatorProfile&amp;id=usr_riya" in client.get(f"/_site/@{h}").text
    put(client, admin, **{"publicSite.webApp": False}); assert "?s=PostDetail" not in client.get(url).text
