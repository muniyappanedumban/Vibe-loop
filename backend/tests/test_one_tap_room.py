"""One Tap Room (features.oneTapRoom OFF, needs qrTokens): an invite-only group with only me, and a request link at once."""
import pytest
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "oneTapRoom", True); monkeypatch.setitem(BASE["features"], "qrTokens", True)
    cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.post("/rooms/one-tap", headers=riya, json={}).status_code == 404


def test_room_and_link(client, riya, on):
    r = client.post("/rooms/one-tap", headers=riya, json={"title": "Trip  plan"}); assert r.status_code == 200, r.text
    j = r.json(); assert j["conv"]["title"] == "Trip plan" and j["conv"]["group"] and j["invite"]["link"].startswith("vibeloop://qr/")
    a5 = u(client, "u5")
    p = client.get(f"/qr/scan/{j['invite']['token']}", headers=a5); assert p.status_code == 200, p.text
    s = client.post(f"/qr/scan/{j['invite']['token']}", headers=a5, json={}); assert s.status_code == 200, s.text
    assert "u5" not in client.get(f"/conv/{j['conv']['id']}", headers=riya).json().get("members", [])      # "request": the owner lets them in


def test_banned_person_cannot_come_back_by_link(client, riya, on):
    from app import models as M
    from app.db import SessionLocal
    j = client.post("/rooms/one-tap", headers=riya, json={"join": "join"}).json()
    with SessionLocal() as db: db.add(M.GroupBan(conv_id=j["conv"]["id"], user_id="u5", by="riya")); db.commit()
    a5 = u(client, "u5")
    assert client.post(f"/qr/scan/{j['invite']['token']}", headers=a5, json={}).status_code == 403


def test_the_invite_page_opens_the_app_and_says_nothing_about_the_room(client, riya, on):
    tok = client.post("/rooms/one-tap", headers=riya, json={"title": "Secret plan"}).json()["invite"]["token"]
    r = client.get(f"/_site/qr/{tok}"); assert r.status_code == 200 and f'href="loopvib://qr/{tok}"' in r.text and "Secret plan" not in r.text
    assert "noindex" in r.text and r.headers["cache-control"] == "no-store" and r.headers["referrer-policy"] == "no-referrer"
    assert client.get("/_site/qr/%22onclick").status_code == 404 and client.get("/_site/qr/short").status_code == 404
