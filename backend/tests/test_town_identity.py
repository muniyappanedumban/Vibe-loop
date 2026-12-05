"""L1250 Town identity: OFF = nothing set and {} back (today's look); ON = the Hood's owner or admins set a logo and accent (the cover is town_media's)
from their OWN scanned uploads (made public through the one door); members can't; null takes a part away."""
from app import models as M
from app.config_resolver import BASE
from tests.test_hardening import PNG


def _up(client, h): return client.post("/media", headers=h, files={"file": ("a.png", PNG, "image/png")}).json()["url"]


def test_identity(client, riya, dated, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "hoodFind", True); cache.clear()       # the Hood routes this lives in need their own switch
    from app.db import SessionLocal
    from tests.conftest import login
    tid = client.post("/towns", headers=riya, json={"name": "Dharmapuri Makers"}).json()["id"]
    logo = _up(client, riya)
    assert client.put(f"/towns/{tid}/identity", headers=riya, json={"logo": logo}).status_code == 404          # OFF
    assert client.get(f"/towns/{tid}/identity", headers=riya).json() == {}
    monkeypatch.setitem(BASE["features"], "townIdentity", True); cache.clear()
    r = client.put(f"/towns/{tid}/identity", headers=riya, json={"logo": logo, "accent": "#1F5A50"}); assert r.status_code == 200, r.text
    assert client.get(f"/towns/{tid}/identity", headers=riya).json() == {"logo": logo, "accent": "#1F5A50"}
    with SessionLocal() as db: assert db.get(M.MediaFile, logo.split("/")[-1].split(".")[0]).public
    db = SessionLocal(); email = db.get(M.User, "u1").email; db.add(M.TownMember(town_id=tid, user_id="u1", role="member")); db.commit(); db.close()
    u1 = login(client, email)
    assert client.put(f"/towns/{tid}/identity", headers=u1, json={"accent": "#000000"}).status_code == 403    # a member can't
    assert client.put(f"/towns/{tid}/identity", headers=riya, json={"logo": _up(client, u1)}).status_code == 400    # not riya's upload
    assert client.put(f"/towns/{tid}/identity", headers=riya, json={"logo": None}).json() == {"accent": "#1F5A50"}
    assert client.put(f"/towns/{tid}/identity", headers=riya, json={"cover": logo}).status_code == 200 and "cover" not in client.get(f"/towns/{tid}/identity", headers=riya).json()   # one cover: town_media
    assert client.put(f"/towns/{tid}/identity", headers=riya, json={"accent": "red"}).status_code == 422
