"""Post extras (post_extras.py): captions in more languages, before/after, festival frame. OFF by default; only the author writes."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_party_plus import on
from tests.conftest import login

PID = "p_pxtwo"

def _post():
    with SessionLocal() as db:
        if not db.get(M.Post, PID): db.add(M.Post(id=PID, author_id="usr_riya", kind="photo", text="hello", media=[{"url": "/media/a.jpg"}, {"url": "/media/b.jpg"}], audience="public"))
        u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "lang": "ta"}; db.commit()

def test_off_by_default(client, riya):
    _post()
    assert all(BASE["features"][k] is False for k in ("captionLangs", "beforeAfter", "festivalFrame"))
    assert client.put(f"/posts/{PID}/extras", headers=riya, json={"captions": {"ta": "vanakkam"}}).status_code == 404
    assert client.get("/me/festival-frame", headers=riya).status_code == 404

def test_captions_and_before_after(client, riya, monkeypatch):
    _post(); on(monkeypatch, "captionLangs", "beforeAfter", "festivalFrame")
    assert client.put(f"/posts/{PID}/extras", headers=riya, json={"captions": {"xx": "no"}}).status_code == 422
    r = client.put(f"/posts/{PID}/extras", headers=riya, json={"captions": {"ta": "vanakkam", "hi": "namaste"}, "layout": "beforeAfter"}).json()
    assert r["captionShown"] == "vanakkam" and r["captionLangs"] == ["hi", "ta"] and r["layout"] == "beforeAfter"
    u4 = login(client, "u4@demo.vibeloop.app")
    assert client.put(f"/posts/{PID}/extras", headers=u4, json={"layout": None}).status_code == 404      # only the author
    p = client.get(f"/posts/{PID}", headers=riya).json(); assert p.get("layout") == "beforeAfter" and p.get("captionShown") == "vanakkam"
    assert client.put(f"/posts/{PID}/extras", headers=riya, json={"frame": True}).status_code in (200, 409)      # 409 when no festival is live in the state
