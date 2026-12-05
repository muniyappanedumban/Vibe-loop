"""L1792: the admin's Mystery Drop, Together Timer and Place Drop switches close those chat cards on the server too. ON by default, as released."""
import pytest
from app.config_resolver import BASE
from app.cache import cache


def chat(client, riya):
    from tests.test_addons_b7 import group_conv
    return group_conv(client, riya)[0]


@pytest.mark.parametrize("key,text", [("mysteryDrop", "[[mystery:a secret]]"), ("togetherTimer", "[[timer:1796418903182|Leaving]]"), ("placeDrop", "[[place:12.9716,77.5946|Cafe]]")])
def test_a_card_follows_its_switch(client, riya, monkeypatch, key, text):
    assert BASE["features"][key] is True      # the released app has it
    cid = chat(client, riya)
    assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": text}).status_code == 200
    monkeypatch.setitem(BASE["features"], key, False); cache.clear()
    r = client.post(f"/conv/{cid}/messages", headers=riya, json={"text": text}); assert r.status_code == 403, r.text
    assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "plain words"}).status_code == 200      # only that card
