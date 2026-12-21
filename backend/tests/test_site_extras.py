"""vl9 21 Dec: the 11 website ideas. Each is OFF by default and works only with publicSite.discover on."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_public_discover import put, seed

pytestmark = pytest.mark.usefixtures("dated")
KEYS = ("siteChapters", "siteLive", "siteLangFilter", "siteStateShelf", "sitePlaylists", "siteTranscript", "siteClipShare", "siteFestivals", "siteTheatre", "siteCalm", "siteReport")


def test_all_off_by_default(client, admin):
    from app.config_resolver import BASE
    assert not any(BASE["features"][k] for k in KEYS)
    pid = seed(); put(client, admin, **{"publicSite.discover": True})
    with SessionLocal() as db:      # tests share one database: another test may have switched them on
        r = db.get(M.KV, ("config", "base")); v = dict(r.value); v["features"] = {k: x for k, x in (v.get("features") or {}).items() if k not in KEYS}; r.value = v; db.commit()
    from app.config_resolver import invalidate
    invalidate()
    v = client.get(f"/_site/p/{pid}").text
    assert "Theatre mode" not in v and "Share from here" not in v and 'class="vs-chap"' not in v
    for path in ("/_site/calm", "/_site/festival/pongal"): assert client.get(path).status_code == 404
    assert client.post(f"/_site/report/{pid}", json={"reason": "spam here"}).status_code == 404


def test_parts_when_on(client, admin):
    pid = seed()
    with SessionLocal() as db:
        p = db.get(M.Post, pid); p.edit = {"chapters": [{"at": 65, "title": "Start"}], "captions": [{"at": 3, "text": "Hello words"}]}; p.tags = ["pongal"]; p.lang = "ta"; db.commit()
        col = M.Collection(owner_id="usr_riya", name="My picks", items=[pid]); db.add(col); db.commit(); cid = col.id
    put(client, admin, **{"publicSite.discover": True, **{k: True for k in KEYS}})
    v = client.get(f"/_site/p/{pid}").text
    assert "1:05</b> Start" in v and "Hello words" in v and "Theatre mode" in v and "Share from here" in v
    w = client.get("/_site/watch?lang=ta").text
    assert "தமிழ்" in w and "Public Flick for Watch" in w
    assert "Public Flick for Watch" not in client.get("/_site/watch?lang=hi").text
    assert "Public Flick for Watch" in client.get("/_site/festival/pongal").text
    assert client.get(f"/_site/l/{cid}").status_code == 404      # not public yet
    from tests.conftest import login
    with SessionLocal() as db: em = db.get(M.User, "usr_riya").email
    h = login(client, em)
    assert client.put(f"/me/collections/{cid}/public", json={"on": True}, headers=h).status_code == 200
    assert "My picks" in client.get(f"/_site/l/{cid}").text
    assert client.post(f"/_site/report/{pid}", json={"reason": "spam here"}).status_code == 200
    assert client.post(f"/_site/report/{pid}", json={"reason": "again"}).status_code == 429
    assert any(r["post"] == pid for r in client.get("/admin/site-reports", headers=admin).json()["reports"])
