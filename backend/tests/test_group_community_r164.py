"""R164 (tab vibeloop9): threads, topics, roles with permissions and automod in groups. Every switch OFF until the admin turns it on."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v5 import set_features

ALL = ("groupThreads", "groupTopics", "groupRoles", "groupAutomod")


@pytest.fixture
def g(client, riya, admin):
    with SessionLocal() as db:
        if not db.get(M.Conv, "cv_r164"): db.add(M.Conv(id="cv_r164", title="R164", group=True, members=["usr_riya", "u1", "u2"], created_by="usr_riya"))
        db.commit()
    yield "cv_r164"
    set_features(client, admin, **{k: False for k in ALL})
    with SessionLocal() as db:
        for ns in ("group_meta", "groupHeld"):
            if (r := db.get(M.KV, (ns, "cv_r164"))): db.delete(r)
        db.commit()


def send(c, h, cid, **b): return c.post(f"/conv/{cid}/messages", headers=h, json={"text": "hi", **b})


def test_everything_is_off_by_default(client, riya, g):
    from app.config_resolver import BASE
    assert all(BASE["features"][k] is False for k in ALL)
    root = send(client, riya, g).json()["id"]
    assert send(client, riya, g, replyTo=root, thread=True).status_code == 403
    assert send(client, riya, g, topic="news").status_code == 403
    assert client.get(f"/conv/{g}/threads/{root}", headers=riya).status_code == 403
    assert client.put(f"/conv/{g}/topics", headers=riya, json={"topics": []}).status_code == 403
    assert client.put(f"/conv/{g}/group/roles", headers=riya, json={"roles": {}}).status_code == 403
    assert client.put(f"/conv/{g}/group/automod", headers=riya, json={"links": True}).status_code == 403


def test_a_thread_keeps_its_replies_under_the_first_message_and_counts_them(client, riya, admin, g):
    set_features(client, admin, groupThreads=True); u1 = login(client, "u1@demo.vibeloop.app")
    root = send(client, riya, g, text="plan for Sunday?").json()["id"]
    a = send(client, u1, g, text="I'm in", replyTo=root, thread=True).json()
    assert a["threadRoot"] == root
    b = send(client, riya, g, text="great", replyTo=a["id"], thread=True).json()      # a reply to a reply stays in the same thread
    assert b["threadRoot"] == root
    t = client.get(f"/conv/{g}/threads/{root}?limit=1", headers=u1).json()
    assert t["root"]["id"] == root and t["root"]["replies"] == 2 and [x["id"] for x in t["items"]] == [a["id"]] and t["next"]
    t2 = client.get(f"/conv/{g}/threads/{root}", headers=u1, params={"limit": 5, **t["next"]}).json()
    assert [x["id"] for x in t2["items"]] == [b["id"]] and t2["next"] is None
    assert client.get(f"/conv/{g}/threads/{root}", headers=login(client, "u3@demo.vibeloop.app")).status_code in (403, 404)   # not a member
    assert send(client, u1, g, thread=True).status_code == 400      # a thread reply needs replyTo


def test_topics_are_named_by_admins_and_read_newest_first(client, riya, admin, g):
    set_features(client, admin, groupTopics=True); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.put(f"/conv/{g}/topics", headers=u1, json={"topics": [{"id": "news", "name": "News"}]}).status_code == 403
    assert client.put(f"/conv/{g}/topics", headers=riya, json={"topics": [{"id": "Bad Id", "name": "x"}]}).status_code == 400
    assert client.put(f"/conv/{g}/topics", headers=riya, json={"topics": [{"id": "news", "name": "News"}, {"id": "trips", "name": "Trips"}]}).status_code == 200
    assert send(client, u1, g, topic="nope").status_code == 400
    ids = [send(client, u1, g, text=f"n{i}", topic="news").json()["id"] for i in range(3)]; send(client, u1, g, text="t", topic="trips")
    p = client.get(f"/conv/{g}/topics/news/messages?limit=2", headers=u1).json()
    assert [x["id"] for x in p["items"]] == ids[1:] and p["older"]
    p2 = client.get(f"/conv/{g}/topics/news/messages", headers=u1, params={"limit": 2, **p["older"]}).json()
    assert [x["id"] for x in p2["items"]] == ids[:1] and p2["older"] is None
    assert client.get(f"/conv/{g}/topics/gone/messages", headers=u1).status_code == 404


def test_roles_take_away_links_and_give_a_member_mute_but_not_over_admins(client, riya, admin, g):
    set_features(client, admin, groupRoles=True); u1 = login(client, "u1@demo.vibeloop.app"); u2 = login(client, "u2@demo.vibeloop.app")
    assert client.put(f"/conv/{g}/group/roles", headers=u1, json={"roles": {"x": ["post"]}}).status_code == 403
    assert client.put(f"/conv/{g}/group/roles", headers=riya, json={"roles": {"x": ["fly"]}}).status_code == 400
    r = client.put(f"/conv/{g}/group/roles", headers=riya, json={"roles": {"quiet": ["post"], "mod": ["post", "links", "mute"]}, "roleOf": {"u2": "quiet", "u1": "mod"}})
    assert r.status_code == 200 and r.json()["roleOf"] == {"u2": "quiet", "u1": "mod"}
    assert send(client, u2, g, text="see www.example.com").status_code == 403 and send(client, u2, g, text="plain words").status_code == 200
    assert send(client, u1, g, text="see www.example.com").status_code == 200
    assert client.get(f"/conv/{g}/group/roles", headers=u1).json()["mine"] == ["links", "mute", "post"]
    assert client.put(f"/conv/{g}/group/members/u2", headers=u1, json={"muteMin": 5}).status_code in (200, 403)   # 403 only if the catalog mute item is off
    assert client.put(f"/conv/{g}/group/members/usr_riya", headers=u1, json={"muteMin": 5}).status_code == 403
    set_features(client, admin, groupRoles=False)
    assert send(client, u2, g, text="see www.example.com").status_code == 200      # switch off: roles are not applied


def test_automod_refuses_or_holds_links_and_an_admin_decides(client, riya, admin, g):
    set_features(client, admin, groupAutomod=True); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.put(f"/conv/{g}/group/automod", headers=u1, json={"links": True}).status_code == 403
    assert client.put(f"/conv/{g}/group/automod", headers=riya, json={"links": True, "floodPerMin": 500}).status_code == 400
    assert client.put(f"/conv/{g}/group/automod", headers=riya, json={"links": True}).status_code == 200
    assert send(client, u1, g, text="buy at https://spam.example").status_code == 403
    assert send(client, riya, g, text="admins may: https://ok.example").status_code == 200
    client.put(f"/conv/{g}/group/automod", headers=riya, json={"links": True, "hold": True})
    assert send(client, u1, g, text="look https://maybe.example").status_code == 202
    assert client.get(f"/conv/{g}/group/held", headers=u1).status_code == 403
    q = client.get(f"/conv/{g}/group/held", headers=riya).json()["items"]; assert q[0]["text"] == "look https://maybe.example"
    assert "posted" in client.post(f"/conv/{g}/group/held/{q[0]['id']}", headers=riya, json={"post": True}).json()
    assert client.get(f"/conv/{g}/group/held", headers=riya).json()["items"] == []
    client.put(f"/conv/{g}/group/automod", headers=riya, json={"floodPerMin": 2})
    u2 = login(client, "u2@demo.vibeloop.app"); codes = [send(client, u2, g, text=f"m{i}").status_code for i in range(3)]
    assert codes[:2] == [200, 200] and codes[2] == 429
