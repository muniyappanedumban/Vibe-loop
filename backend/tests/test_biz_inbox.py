"""41 decisions #31: the shared business inbox (features.bizInbox, OFF). The customer agrees first; the team sees only what came after;
nothing is end-to-end encrypted meanwhile; either side stops it."""
import time
import pytest
from app import models as M
from app import models_ads as A
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_live import person


@pytest.fixture()
def shop(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "bizInbox", True); cache.clear()
    n = f"{time.time_ns() % 10**9}"; ids = {k: f"usr_bi{k}{n}" for k in ("own", "cus", "sup", "ana", "adm", "out")}; h = {k: person(v) for k, v in ids.items()}
    with SessionLocal() as db:
        a = A.Advertiser(owner_id=ids["own"], business_name="Chai House", email="a@b.co", category="food", status="active"); db.add(a); db.flush()
        seats = {"sup": "customer_support", "ana": "analyst", "adm": "admin"}
        db.add(M.KV(ns="org", key=a.id, value={"members": {ids[k]: {"role": r} for k, r in seats.items()}}))
        for k in seats: db.add(M.KV(ns="org_seat", key=ids[k], value={"orgId": a.id}))
        c = M.Conv(members=[ids["own"], ids["cus"]], state={ids["own"]: {}, ids["cus"]: {}}, created_by=ids["cus"], pair_key="|".join(sorted((ids["own"], ids["cus"])))); db.add(c); db.commit(); cid = c.id
    yield type("S", (), {"ids": ids, "h": h, "cid": cid}); cache.clear()


def say(client, s, who, text):
    r = client.post(f"/conv/{s.cid}/messages", headers=s.h[who], json={"text": text}); assert r.status_code == 200, r.text; return r.json()["id"]

def share(client, s):
    say(client, s, "cus", "my private question")
    assert client.post(f"/conv/{s.cid}/team-inbox", headers=s.h["own"]).json()["status"] == "asked"
    time.sleep(0.01)
    assert client.post(f"/conv/{s.cid}/team-inbox/answer", headers=s.h["cus"], json={"yes": True}).json()["status"] == "on"


def test_off_by_default(client, riya):
    assert BASE["features"]["bizInbox"] is False
    assert client.get("/biz-inbox", headers=riya).status_code == 404


def test_nothing_is_shared_before_the_customer_agrees(client, shop):
    s = shop
    assert client.post(f"/conv/{s.cid}/team-inbox", headers=s.h["own"]).status_code == 409          # they never wrote
    say(client, s, "cus", "my private question")
    assert client.post(f"/conv/{s.cid}/team-inbox", headers=s.h["cus"]).status_code == 403          # not a business
    assert client.post(f"/conv/{s.cid}/team-inbox", headers=s.h["own"]).status_code == 200
    assert client.post(f"/conv/{s.cid}/team-inbox/answer", headers=s.h["own"], json={"yes": True}).status_code == 409   # can't answer for them
    assert client.get("/biz-inbox", headers=s.h["sup"]).json()["items"] == []
    assert client.get(f"/biz-inbox/{s.cid}", headers=s.h["sup"]).status_code == 404
    assert client.post(f"/conv/{s.cid}/team-inbox/answer", headers=s.h["cus"], json={"yes": False}).json()["status"] == "no"
    assert client.post(f"/conv/{s.cid}/team-inbox", headers=s.h["own"]).status_code == 409          # not again for 30 days


def test_team_sees_only_what_came_after_and_answers_as_the_business(client, shop):
    s = shop; share(client, s); say(client, s, "cus", "are you open today")
    got = client.get(f"/biz-inbox/{s.cid}", headers=s.h["sup"]).json()
    assert [m["text"] for m in got["messages"]] == ["are you open today"]
    lst = client.get("/biz-inbox", headers=s.h["sup"]).json(); assert lst["items"][0]["waiting"] is True and lst["canAssign"] is False
    r = client.post(f"/biz-inbox/{s.cid}/reply", headers=s.h["sup"], json={"text": "yes till 9"}); assert r.status_code == 200 and r.json()["team"] is True
    seen = client.get(f"/conv/{s.cid}/messages", headers=s.h["cus"]).json()[-1]
    assert seen["text"] == "yes till 9" and seen["from"] == s.ids["own"] and seen["ref"] == {"type": "teamReply"} and s.ids["sup"] not in str(seen)
    assert client.get("/biz-inbox?filter=mine", headers=s.h["sup"]).json()["items"][0]["id"] == s.cid    # whoever answers takes it


def test_roles_assign_and_log(client, shop):
    s = shop; share(client, s); say(client, s, "cus", "hello")
    assert client.get("/biz-inbox", headers=s.h["ana"]).status_code == 403 and client.get("/biz-inbox", headers=s.h["out"]).status_code == 404
    url = f"/biz-inbox/{s.cid}/assign"
    assert client.post(url, headers=s.h["sup"], json={"userId": s.ids["adm"]}).status_code == 403       # only owner/admin gives it away
    assert client.post(url, headers=s.h["adm"], json={"userId": s.ids["ana"]}).status_code == 400       # an analyst can't answer
    assert client.post(url, headers=s.h["adm"], json={"userId": s.ids["adm"]}).status_code == 200
    assert client.post(url, headers=s.h["sup"], json={"userId": s.ids["sup"]}).status_code == 403       # not taken from somebody
    assert client.post(f"/biz-inbox/{s.cid}/reply", headers=s.h["sup"], json={"text": "hi"}).status_code == 409
    assert client.post(url, headers=s.h["own"], json={"userId": s.ids["sup"]}).status_code == 200
    assert client.post(f"/biz-inbox/{s.cid}/reply", headers=s.h["sup"], json={"text": "hi"}).status_code == 200
    assert client.get(f"/biz-inbox/{s.cid}/log", headers=s.h["sup"]).status_code == 403
    log = client.get(f"/biz-inbox/{s.cid}/log", headers=s.h["own"]).json()["items"]
    assert [x["act"] for x in log] == ["replied", "assigned", "assigned", "agreed", "asked"] and log[0]["by"]["id"] == s.ids["sup"] and "hi" not in [x.get("text") for x in log]


@pytest.mark.parametrize("who", ["own", "cus"])
def test_either_side_stops_it_also_with_the_switch_off(client, shop, monkeypatch, who):
    s = shop; share(client, s); say(client, s, "cus", "hello")
    monkeypatch.setitem(BASE["features"], "bizInbox", False); cache.clear()
    assert client.get(f"/biz-inbox/{s.cid}", headers=s.h["sup"]).status_code == 404                    # off: the team sees nothing
    gone = client.delete(f"/conv/{s.cid}/team-inbox", headers=s.h[who])
    assert gone.json()["status"] == "off"
    monkeypatch.setitem(BASE["features"], "bizInbox", True); cache.clear()
    assert client.get(f"/biz-inbox/{s.cid}", headers=s.h["sup"]).status_code == 404


def test_block_and_removed_member_end_access(client, shop):
    s = shop; share(client, s); say(client, s, "cus", "hello"); url = f"/biz-inbox/{s.cid}"
    assert client.get(url, headers=s.h["sup"]).status_code == 200
    client.post(f"/edges/block/{s.ids['sup']}", headers=s.h["cus"]); assert client.get(url, headers=s.h["sup"]).status_code == 404      # the customer blocked this member
    assert client.get(url, headers=s.h["adm"]).status_code == 200
    with SessionLocal() as db: db.delete(db.get(M.KV, ("org_seat", s.ids["adm"]))); db.commit()
    assert client.get(url, headers=s.h["adm"]).status_code == 404
    client.post(f"/edges/block/{s.ids['own']}", headers=s.h["cus"]); assert client.get(url, headers=s.h["own"]).status_code == 404


def test_not_encrypted_while_shared_and_encrypted_again_after(client, shop, monkeypatch):
    """Both phones have keys, so the chat is encrypted; sharing it turns that off and refuses a sealed send; stopping brings it back."""
    from app import routes_chat as RC
    s = shop; monkeypatch.setattr(RC, "pair_ready", lambda members, keys: True)
    flag = lambda: (client.get("/conv", headers=s.h["cus"]).json()[0]["e2ee"])
    say(client, s, "cus", "before"); assert flag() is True
    client.post(f"/conv/{s.cid}/team-inbox", headers=s.h["own"]); assert flag() is True                 # asking changes nothing
    client.post(f"/conv/{s.cid}/team-inbox/answer", headers=s.h["cus"], json={"yes": True}); assert flag() is False
    r = client.post(f"/conv/{s.cid}/messages", headers=s.h["cus"], json={"enc": {"v": 1, "nonce": "n" * 32, "box": "b" * 24, "senderKey": "k" * 44}})
    assert r.status_code == 409 and "team" in r.json()["detail"]
    client.delete(f"/conv/{s.cid}/team-inbox", headers=s.h["cus"]); assert flag() is True


def test_an_adult_teammate_never_sees_a_child_customer(client, shop):
    s = shop; share(client, s); say(client, s, "cus", "hello"); url = f"/biz-inbox/{s.cid}"; assert client.get(url, headers=s.h["sup"]).status_code == 200
    person(s.ids["cus"], teen=True)
    assert client.get(url, headers=s.h["sup"]).status_code == 404 and not client.get("/biz-inbox", headers=s.h["adm"]).json()["items"]
    assert client.post(f"{url}/reply", headers=s.h["sup"], json={"text": "hi"}).status_code == 404
    assert client.get(url, headers=s.h["own"]).status_code == 200
    assert client.post(f"{url}/assign", headers=s.h["own"], json={"userId": s.ids["sup"]}).status_code == 400


def test_stop_and_block_need_a_new_yes_after_30_days(client, shop, monkeypatch):
    from app import biz_inbox as B
    s = shop; share(client, s); ti = f"/conv/{s.cid}/team-inbox"
    gone = client.delete(ti, headers=s.h["cus"])
    assert gone.status_code == 200 and client.post(ti, headers=s.h["own"]).status_code == 409
    monkeypatch.setattr(B, "AGAIN_MS", 0); assert client.post(ti, headers=s.h["own"]).json()["status"] == "asked"
    assert client.post(f"{ti}/answer", headers=s.h["cus"], json={"yes": True}).json()["status"] == "on"
    client.post(f"/edges/block/{s.ids['own']}", headers=s.h["cus"], json={"on": True}); client.post(f"/edges/block/{s.ids['own']}", headers=s.h["cus"], json={"on": False})
    assert client.get(f"/biz-inbox/{s.cid}", headers=s.h["own"]).status_code == 404 and client.get(ti, headers=s.h["cus"]).json()["status"] == "off"


def test_a_new_owner_starts_a_new_log(client, shop, monkeypatch):
    from app import biz_tools
    s = shop; share(client, s); ti = f"/conv/{s.cid}/team-inbox"; client.delete(ti, headers=s.h["own"]); say(client, s, "own", "hi")
    monkeypatch.setattr(biz_tools, "is_business", lambda db, uid: True)
    assert client.post(ti, headers=s.h["cus"]).json()["status"] == "asked"
    with SessionLocal() as db: assert [x["act"] for x in db.get(M.KV, ("bizinbox", ":".join(sorted((s.ids["own"], s.ids["cus"]))))).value["log"]] == ["asked"]
