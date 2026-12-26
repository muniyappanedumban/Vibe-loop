"""The engines of 26 Dec (engines26.py): all OFF, each closed by its own switch on the server too, and each one a person can put away for themselves."""
import json
import pytest
from app import engines26 as E, rji_chat as C, rji_learn as L
from app.cache import cache
from app.config_resolver import BASE, LOOK_ON
from app.feature_registry import META
from app.routes_chat import CARD_SAYS, CARD_SWITCH, notice_words
from tests.conftest import login

CARDS = [("touchMessages", "[[touch:heart]]", "Sent you a touch message"), ("stickerBounce", "[[bounce:star|7]]", "Sent bouncing stickers"),
         ("beatMaker", "[[beat:96|8c3f00aa]]", "Sent a beat"), ("kolamMaker", "[[kolam:4711|8|o2]]", "Sent a kolam"), ("gameMaker", "[[game:mg_0123456789ab]]", "Sent you a game")]


@pytest.fixture()
def under(client, monkeypatch):
    """The parts these engines stand on, switched on."""
    for k in {n for e in E.ENGINES for n in e[3]}: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()


def chat(client, riya):
    from tests.test_addons_b7 import group_conv
    return group_conv(client, riya)[0]


def switch(client, admin, key, on=True):
    r = client.put(f"/admin/features/center/{key}/switch", headers=admin, json={"on": on, "reason": "a test of one engine"}); assert r.status_code == 200, r.text


def mine(client, h, key): return client.get("/app-config", headers=h).json()["features"].get(key)


# ---------------------------------------------------------------- the list
def test_every_engine_is_off_registered_and_explained():
    from app.feature_center import USER_OFF, switch_lines
    lines = switch_lines(); assert len(set(E.NEW_KEYS)) == len(E.ENGINES) >= 5
    for k in E.NEW_KEYS:
        assert BASE["features"][k] is (k in LOOK_ON), k      # the parts of the new look are ON for everybody (owner 27 Dec)
        assert META[k][1] == "vibeloop9" and all(n in BASE["features"] for n in META[k][3]), k
        assert k in USER_OFF and lines[k] == E.LINES[k], k
        assert not any(w in " ".join(lines[k].values()).lower() for w in ("engine", " ai ", "model", "algorithm")), k      # plain words for the admin and the person


# ---------------------------------------------------------------- the cards in a chat
@pytest.mark.parametrize("key,text,says", CARDS)
def test_a_card_goes_only_while_its_switch_is_on(client, riya, admin, under, key, text, says):
    cid = chat(client, riya); send = lambda t: client.post(f"/conv/{cid}/messages", headers=riya, json={"text": t})
    r = send(text); assert r.status_code == 403 and "turned off" in r.text
    assert send("plain words").status_code == 200
    switch(client, admin, key); assert mine(client, riya, key) is True
    r = send(text); assert r.status_code == 200, r.text
    for other in (t for k, t, _ in CARDS if k != key): assert send(other).status_code == 403      # one switch opens one card
    switch(client, admin, key, False); assert send(text).status_code == 403


@pytest.mark.parametrize("key,text,says", CARDS)
def test_a_notice_never_shows_the_code_of_a_card(key, text, says):
    kind = text[2:].split(":")[0]; assert CARD_SWITCH[kind] == key and CARD_SAYS[kind] == says
    assert notice_words(text) == says and "[[" not in notice_words(f"  {text}\n")
    assert notice_words(f"look {text}") != says      # words around it: the words are shown as they are


def test_a_person_may_put_each_engine_away(client, riya, admin, under):
    u1 = login(client, "u1@demo.vibeloop.app"); assert client.put("/me/extensions/beatMaker", headers=riya, json={"on": False}).status_code == 404      # the page with the own switches is itself a part the admin opens
    for k in ("extensions", "safeSearch", "moodSearch", *E.NEW_KEYS): switch(client, admin, k)
    for k in E.NEW_KEYS:
        r = client.put(f"/me/extensions/{k}", headers=riya, json={"on": False}); assert r.status_code == 200, (k, r.text)
        assert mine(client, riya, k) is False and mine(client, u1, k) is True, k      # only for this person
    cid = chat(client, riya); r = client.post(f"/conv/{cid}/messages", headers=riya, json={"text": CARDS[0][1]}); assert r.status_code == 403
    assert client.put("/me/extensions/touchMessages", headers=riya, json={"on": True}).status_code == 200
    assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": CARDS[0][1]}).status_code == 200


# ---------------------------------------------------------------- RAJI
def test_raji_teaches_and_opens_only_what_is_on():
    rows = {x["id"]: x for x in L.LESSONS}
    for i, route, key in (("kolam", "KolamMaker", "kolamMaker"), ("beat", "BeatMaker", "beatMaker")):
        assert rows[i]["route"] == route and rows[i]["needs"] == key and route in L.ROUTES
        assert "AI" not in json.dumps(rows[i])
    for words, route in (("open the kolam maker", "KolamMaker"), ("open rangoli", "KolamMaker"), ("open beat maker", "BeatMaker")):
        assert C.take_me(words, lambda k: False) is None
        assert (C.take_me(words, lambda k: True) or {}).get("route") == route, words
