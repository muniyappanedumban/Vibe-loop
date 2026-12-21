"""vl5 profile + posting parts: OFF = 404; guestbook needs the owner's yes; pinned answers need a follow; draft tips."""
from app import profile_post_more as PP
from app.config_resolver import BASE
from app.feature_registry import META


def test_off(client, riya):
    for k in PP.PARTS: assert BASE["features"][k] is False and k in META
    assert client.post("/me/draft-check", headers=riya, json={"text": "x"}).status_code == 404


def test_guestbook_and_tips(client, riya, admin, monkeypatch):
    for k in ("guestbook", "draftCheck"): monkeypatch.setitem(BASE["features"], k, True)
    me = client.get("/me", headers=riya).json()["handle"]
    r = client.post(f"/people/{me}/guestbook", headers=admin, json={"text": "Lovely page"}); assert r.status_code == 200, r.text
    assert client.post(f"/people/{me}/guestbook", headers=admin, json={"text": "again"}).status_code == 429
    assert client.get(f"/people/{me}/more", headers=admin).json()["guestbook"] == []          # not approved yet
    own = client.get(f"/people/{me}/more", headers=riya).json()["guestbook"]; assert len(own) == 1, (me, own)
    assert client.post(f"/me/profile/more/guestbook/{own[0]['id']}", headers=riya, json={"ok": True}).status_code == 200
    assert len(client.get(f"/people/{me}/more", headers=admin).json()["guestbook"]) == 1
    t = client.post("/me/draft-check", headers=riya, json={"text": "HELLO EVERYBODY THIS IS LOUD TEXT", "media": 2, "alts": ["a"]}).json()["tips"]
    assert any("capital" in x for x in t) and any("description" in x for x in t)
