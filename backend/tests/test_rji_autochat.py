"""R192 gap 2: picked chats. A pick never widens: with approval "approve" it still drafts. It counts in the person's mode "chat"
(only chats I pick) and under the admin's per-plan limit autoSend = basic. Admin off beats the person's Auto. Own 1:1 chats only."""
from tests.test_rji_auto import on, no_model, _drain, _msgs, _friend_chat   # noqa: F401  (fixtures + helpers, not copied)


def _setup(client, riya):
    client.put("/rji/rules", headers=riya, json={"kind": "dm", "mode": "auto", "when": "always", "text": "Riya is away, back at 6 pm."})
    client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True}, "approval": "approve"})
    return _friend_chat(client, riya)


def test_off_by_default(client, riya):
    assert client.get("/rji/autochat", headers=riya).status_code == 404
    assert client.put("/rji/autochat/x", headers=riya, json={"on": True}).status_code == 404


def _age(client, riya, cid):
    """Move RAJI's own replies in the chat back two hours, past the once-an-hour limit."""
    from sqlalchemy import select
    from app import models as M
    from app.db import SessionLocal
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == cid, M.ChatMsg.sender == me)): m.at -= 7_200_000
        db.commit()

def _say(client, cid, dev, text): client.post(f"/conv/{cid}/messages", headers=dev, json={"text": text}); _drain()
def _waiting(client, riya): return len(client.get("/rji/inbox", headers=riya).json()["items"])


def test_a_pick_alone_never_sends_it_only_narrows(client, riya, on, no_model):
    on(); cid, dev = _setup(client, riya); n0 = len(_msgs(client, cid, dev))          # approval "approve"
    assert client.put(f"/rji/autochat/{cid}", headers=riya, json={"on": True}).status_code == 200
    _say(client, cid, dev, "hello?")
    assert len(_msgs(client, cid, dev)) == n0 + 1 and _waiting(client, riya) == 1                                     # "approve" + a picked chat: still a draft
    client.put("/rji/settings", headers=riya, json={"approval": "chat"}); _say(client, cid, dev, "are you there?")
    msgs = _msgs(client, cid, dev)
    assert len(msgs) == n0 + 3 and "RAJI" in msgs[-1]["text"] and msgs[-1]["text"].endswith("back at 6 pm.")        # "only chats I pick" + picked: sent, labelled
    assert client.put(f"/rji/autochat/{cid}", headers=riya, json={"on": False}).json()["convIds"] == []
    _age(client, riya, cid); _say(client, cid, dev, "still there?")
    assert len(_msgs(client, cid, dev)) == n0 + 4 and _waiting(client, riya) == 2                                     # mode "chat", chat not picked: a draft


def test_the_admins_plan_limit_wins_over_the_persons_mode(client, riya, admin, on, no_model):
    on(); cid, dev = _setup(client, riya); n0 = len(_msgs(client, cid, dev))
    client.put("/rji/settings", headers=riya, json={"approval": "auto"})
    tiers = client.get("/admin/rji/entitlements", headers=admin).json()["tiers"]
    assert client.put("/admin/rji/entitlements", headers=admin, json={"autoSend": {t: "off" for t in tiers}}).status_code == 200
    _say(client, cid, dev, "hello?"); assert len(_msgs(client, cid, dev)) == n0 + 1 and _waiting(client, riya) == 1   # admin off: the person's Auto still only drafts
    client.put(f"/rji/autochat/{cid}", headers=riya, json={"on": True}); _say(client, cid, dev, "hello??")
    assert len(_msgs(client, cid, dev)) == n0 + 2                                                                     # a pick cannot open what the admin closed
    client.put("/admin/rji/entitlements", headers=admin, json={"autoSend": {t: "basic" for t in tiers}}); _say(client, cid, dev, "anyone?")
    assert len(_msgs(client, cid, dev)) == n0 + 4                                                                     # admin "picked chats only" + Auto + picked: sent
    client.put(f"/rji/autochat/{cid}", headers=riya, json={"on": False}); _age(client, riya, cid); _say(client, cid, dev, "anyone??")
    assert len(_msgs(client, cid, dev)) == n0 + 5                                                                     # admin "picked chats only", not picked: Auto does not send


def test_only_my_own_one_to_one_chats(client, riya, on, no_model):
    on(); client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True}})
    assert client.put("/rji/autochat/conv_not_mine", headers=riya, json={"on": True}).status_code == 404


def test_the_list_says_names_and_stopping_always_works(client, riya, on, no_model):
    """The page showed ids nobody can read, and a chat couldn't be taken off the list once the switch was off or the chat was gone."""
    from app import models as M
    from app.db import SessionLocal
    from app.rji_auto import NS
    from app.kvutil import kv_put
    on(); cid, dev = _setup(client, riya); me = client.get("/me", headers=riya).json()["id"]; other = client.get("/me", headers=dev).json()
    client.put(f"/rji/autochat/{cid}", headers=riya, json={"on": True})
    assert client.get("/rji/autochat", headers=riya).json()["chats"] == [{"id": cid, "name": other["name"], "state": "open"}]
    with SessionLocal() as db: c = db.get(M.Conv, cid); c.state = {**(c.state or {}), me: {**((c.state or {}).get(me) or {}), "locked": True}}; db.commit()
    assert client.get("/rji/autochat", headers=riya).json()["chats"] == [{"id": cid, "name": None, "state": "hidden"}]      # a locked chat doesn't tell whose it is
    with SessionLocal() as db: kv_put(db, NS, f"autochat:{me}", {"convIds": [cid, "conv_gone"]}); db.commit()
    client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": False}})
    assert client.put(f"/rji/autochat/{cid}", headers=riya, json={"on": True}).status_code == 403
    assert client.put("/rji/autochat/conv_gone", headers=riya, json={"on": False}).json()["convIds"] == [cid] and client.put(f"/rji/autochat/{cid}", headers=riya, json={"on": False}).json()["convIds"] == []
