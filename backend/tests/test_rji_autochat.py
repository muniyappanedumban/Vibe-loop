"""R192 gap 2: per-chat auto-send. With approval NOT 'auto', an Auto rule still only queues a draft, unless the person
switched auto-send on for that one chat. Off again → drafts again. Only their own 1:1 chats; reply stays labelled."""
from tests.test_rji_auto import on, no_model, _drain, _msgs, _friend_chat   # noqa: F401  (fixtures + helpers, not copied)


def _setup(client, riya):
    client.put("/rji/rules", headers=riya, json={"kind": "dm", "mode": "auto", "when": "always", "text": "Riya is away, back at 6 pm."})
    client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True}, "approval": "approve"})
    return _friend_chat(client, riya)


def test_off_by_default(client, riya):
    assert client.get("/rji/autochat", headers=riya).status_code == 404
    assert client.put("/rji/autochat/x", headers=riya, json={"on": True}).status_code == 404


def test_one_chat_opt_in_sends_and_opt_out_drafts(client, riya, on, no_model):
    on(); cid, dev = _setup(client, riya); n0 = len(_msgs(client, cid, dev))
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "hello?"}); _drain()
    assert len(_msgs(client, cid, dev)) == n0 + 1 and len(client.get("/rji/inbox", headers=riya).json()["items"]) == 1    # not opted in: a draft
    r = client.put(f"/rji/autochat/{cid}", headers=riya, json={"on": True}); assert r.status_code == 200, r.text
    assert client.get("/rji/autochat", headers=riya).json()["convIds"] == [cid]
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "are you there?"}); _drain()
    msgs = _msgs(client, cid, dev)
    assert len(msgs) == n0 + 3 and "RJI AI" in msgs[-1]["text"] and msgs[-1]["text"].endswith("back at 6 pm.")       # sent by itself, labelled
    assert client.put(f"/rji/autochat/{cid}", headers=riya, json={"on": False}).json()["convIds"] == []


def test_only_my_own_one_to_one_chats(client, riya, on, no_model):
    on(); client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True}})
    assert client.put("/rji/autochat/conv_not_mine", headers=riya, json={"on": True}).status_code == 404
