"""The page a shared link opens (owner, 15 and 16 Dec): publicSite.sharePage, OFF = the plain page."""
import os, shutil
import pytest
from app import models as M, share_page as SP
from app.db import SessionLocal
from tests.conftest import login
from tests.test_public_discover import put

pytestmark = pytest.mark.usefixtures("dated")
ANDROID = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile"}


def seed(n=1, **kw):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.verified = True; ids = []
        for i in range(n):
            m = M.MediaFile(id=f"{i:02d}" * 8, owner_id=u.id, kind="video", mime="video/mp4", size=10, public=True, scan_status="clean")
            p = M.Post(author_id=u.id, kind="motion", media_kind="video", media_url=f"/media/{m.id}.mp4", text=f"Clip {i}", **{"audience": "public", **kw}); db.add_all([m, p]); db.flush(); ids.append(p.id)
        db.commit(); return ids


def test_off_is_the_plain_page_and_the_check_says_yes(client):
    pid = seed()[0]; r = client.get(f"/_site/p/{pid}").text
    assert "Open in LoopVib</a>" not in r and "More from" not in r
    circle = seed_one(audience="circle")
    assert client.get(f"/posts/{circle}/link-check", headers=login(client, "riya@vibeloop.app")).json() == {"open": True}


def seed_one(**kw):
    with SessionLocal() as db: p = M.Post(author_id="usr_riya", kind="text", text="Only some", **kw); db.add(p); db.commit(); return p.id


def test_on_opens_the_app_and_shows_more_of_the_same_person(client, admin):
    ids = seed(3); put(client, admin, **{"publicSite.sharePage": True}); shut = seed_one(audience="circle"); r = client.get(f"/_site/p/{ids[0]}", headers=ANDROID).text
    assert f"intent://p/{ids[0]}#Intent;scheme=loopvib" in r and "More from" in r and f"/p/{ids[1]}" in r and f"/p/{shut}" not in r and "<script src" not in r
    assert f"loopvib://p/{ids[0]}" in client.get(f"/_site/p/{ids[0]}").text and "ask RAJI" not in r
    put(client, admin, landingHelpAsk=True); assert "ask RAJI" in client.get(f"/_site/p/{ids[0]}").text


def test_a_closed_removed_or_unknown_post_gets_the_same_words(client, admin):
    put(client, admin, **{"publicSite.sharePage": True}); a, b = seed_one(audience="circle"), seed_one(audience="public", hidden=True)
    pages = [client.get(f"/_site/p/{x}") for x in (a, b, "nothing")]
    assert {p.status_code for p in pages} == {404} and len({p.text.replace(x, "") for p, x in zip(pages, (a, b, "nothing"))}) == 1 and "Only some" not in pages[0].text


def test_link_check_tells_the_author_and_hides_from_others(client, admin):
    put(client, admin, **{"publicSite.sharePage": True}); me = login(client, "riya@vibeloop.app"); a, b = seed_one(audience="circle"), seed()[0]
    assert client.get(f"/posts/{a}/link-check", headers=me).json() == {"open": False} and client.get(f"/posts/{b}/link-check", headers=me).json() == {"open": True}
    assert client.get("/posts/nothing/link-check", headers=me).status_code == 404 and client.get(f"/posts/{b}/link-check").status_code == 401


def test_a_shared_video_gets_its_picture_once(client, admin, monkeypatch):
    from app import render as R
    pid, shut = seed()[0], seed_one(audience="circle"); put(client, admin, **{"publicSite.sharePage": True}); calls = []
    client.get(f"/posts/{pid}/link-check", headers=login(client, "riya@vibeloop.app")); client.get(f"/_site/p/{pid}"); client.get(f"/_site/p/{shut}")
    with SessionLocal() as db: assert [r.key for r in db.query(M.KV).filter(M.KV.ns == SP.NS)] == [pid]
    monkeypatch.setattr(R, "FFMPEG", "ffmpeg"); monkeypatch.setattr(R, "path_of", lambda u: "x.mp4"); monkeypatch.setattr(R, "release", lambda p: None)
    monkeypatch.setattr(R, "run", lambda cmd: (calls.append(cmd), open(cmd[-1], "wb").write(b"jpg")))
    assert SP.run_posters() == 1 and SP.run_posters() == 0 and len(calls) == 1
    with SessionLocal() as db:
        p = db.get(M.Post, pid); pic = SP.poster_of(p); assert pic and p.media_url.endswith(".mp4") and not db.get(M.KV, (SP.NS, pid))
        os.remove(os.path.join(R.media_dir(), pic.split("/")[-1]))
    t = client.get(f"/_site/p/{pid}").text; assert f'og:image" content="http://testserver{pic}"' in t and 'og:video" content="http://testserver/media/' in t      # whole addresses: WhatsApp can't read a short one


def test_a_post_closed_meanwhile_gets_no_picture_and_failures_stop(client, admin, monkeypatch):
    from app import render as R
    a, b = seed(2); put(client, admin, **{"publicSite.sharePage": True}); client.get(f"/_site/p/{a}"); client.get(f"/_site/p/{b}")
    with SessionLocal() as db: db.get(M.Post, a).audience = "circle"; db.commit()
    monkeypatch.setattr(R, "FFMPEG", "ffmpeg"); monkeypatch.setattr(R, "path_of", lambda u: None)
    SP.run_posters(10)
    with SessionLocal() as db:
        assert not db.get(M.KV, (SP.NS, a)) and db.get(M.KV, (SP.NS, b)).value["status"] == "failed" and SP.poster_of(db.get(M.Post, b)) is None
        SP.sweep(db); assert db.get(M.KV, (SP.NS, b)).value["status"] == "failed"
