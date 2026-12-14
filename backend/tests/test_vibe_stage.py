"""R167-16 VibeStage (features.vibeStage, OFF): a host's running order on a live; viewers see the scene that is on, vote, and choose what's next."""
import pytest
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models import now_ms
from tests.test_live import person

SHOW = {"id": "s1", "title": "Chai night", "scenes": [
    {"id": "a", "kind": "talk", "title": "Welcome everyone", "note": "smile first"}, {"id": "b", "kind": "vote", "title": "Which chai?", "options": ["Masala", "Ginger"]},
    {"id": "c", "kind": "choose", "title": "What shall we do next?", "options": ["d", "e"]}, {"id": "d", "kind": "ask", "title": "Ask me anything"}, {"id": "e", "kind": "talk", "title": "A short song"}]}


@pytest.fixture()
def st(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "vibeStage", True); monkeypatch.setitem(BASE["screens"], "Live", True); cache.clear()
    n = now_ms() % 10**8; h = {k: person(f"usr_vs{k}{n}") for k in ("host", "a", "b", "c")}; lid = f"lv_vs{n}"
    with SessionLocal() as db:
        db.add(M.LiveEvent(id=lid, author_id=f"usr_vshost{n}", title="Chai live", at=now_ms(), hue=10, room=f"live_{n}", status="live", started_at=now_ms())); db.commit()
    yield type("S", (), {"h": h, "lid": lid, "host": f"usr_vshost{n}"}); cache.clear()


def opened(client, s):
    assert client.put("/me/vibe-stage", headers=s.h["host"], json={"shows": [SHOW]}).status_code == 200
    r = client.post(f"/live/{s.lid}/stage", headers=s.h["host"], json={"showId": "s1"}); assert r.status_code == 200, r.text; return r.json()

def go(client, s, **b): return client.post(f"/live/{s.lid}/stage/next", headers=s.h["host"], json=b)
def see(client, s, who="a"): return client.get(f"/live/{s.lid}/stage", headers=s.h[who]).json()


def test_off_by_default(client, riya):
    assert BASE["features"]["vibeStage"] is False and client.get("/me/vibe-stage", headers=riya).status_code == 404


def test_bad_orders_are_refused(client, st):
    put = lambda scenes: client.put("/me/vibe-stage", headers=st.h["host"], json={"shows": [{**SHOW, "scenes": scenes}]}).status_code
    assert put([]) == 422 and put([{"id": "a", "kind": "vote", "title": "One option", "options": ["x"]}]) == 422
    assert put([SHOW["scenes"][0], {"id": "c", "kind": "choose", "title": "Go back?", "options": ["a", "a"]}]) == 422
    assert put([SHOW["scenes"][0], SHOW["scenes"][0]]) == 422


def test_a_whole_show(client, st):
    s = st; assert see(client, s) == {"on": False}
    me = opened(client, s); assert me["note"] == "smile first" and len(me["order"]) == 5
    v = see(client, s); assert v["scene"]["title"] == "Welcome everyone" and "note" not in v and "order" not in v      # viewers don't see notes or what's coming
    assert go(client, s).json()["scene"]["id"] == "b"
    vote = client.get(f"/live/{s.lid}/vote", headers=s.h["a"]).json()["vote"]; assert vote["question"] == "Which chai?" and vote["id"] == see(client, s)["voteId"]
    assert client.post(f"/live/{s.lid}/vote/{vote['id']}", headers=s.h["a"], json={"option": 1}).status_code == 200
    go(client, s); vote = client.get(f"/live/{s.lid}/vote", headers=s.h["a"]).json()["vote"]
    assert [o["text"] for o in vote["options"]] == ["Ask me anything", "A short song"]
    for who, o in (("a", 1), ("b", 1), ("c", 0)): assert client.post(f"/live/{s.lid}/vote/{vote['id']}", headers=s.h[who], json={"option": o}).status_code == 200
    assert go(client, s).json()["scene"]["id"] == "e"                                                                  # the viewers chose the song
    assert client.get(f"/live/{s.lid}/vote", headers=s.h["a"]).json()["vote"]["open"] is False
    assert go(client, s).status_code == 409 and go(client, s, sceneId="d").json()["scene"]["kind"] == "ask"             # last one; the host may still go to any scene
    assert client.post(f"/live/{s.lid}/stage/end", headers=s.h["host"]).json() == {"on": False} and see(client, s) == {"on": False}


def test_a_double_tap_moves_once_and_an_edit_does_not_change_a_running_show(client, st):
    s = st; opened(client, s)
    assert go(client, s, was="a").json()["scene"]["id"] == "b" and go(client, s, was="a").json()["scene"]["id"] == "b"
    client.put("/me/vibe-stage", headers=s.h["host"], json={"shows": []}); assert see(client, s)["scene"]["id"] == "b"


def test_only_the_host_only_while_live_and_the_lives_own_rules(client, st):
    s = st; opened(client, s)
    assert client.post(f"/live/{s.lid}/stage/next", headers=s.h["a"], json={}).status_code == 403 and client.post(f"/live/{s.lid}/stage/end", headers=s.h["a"]).status_code == 403
    client.post(f"/edges/block/{s.host}", headers=s.h["b"]); assert client.get(f"/live/{s.lid}/stage", headers=s.h["b"]).status_code == 404
    with SessionLocal() as db: db.get(M.LiveEvent, s.lid).status = "ended"; db.commit()
    assert see(client, s) == {"on": False} and go(client, s).status_code == 410


def test_a_vote_the_host_started_by_hand_is_left_alone(client, st):
    s = st; opened(client, s); go(client, s)
    mine = client.post(f"/live/{s.lid}/vote", headers=s.h["host"], json={"question": "Louder?", "options": ["Yes", "No"]}).json()
    assert go(client, s, sceneId="d").json()["scene"]["id"] == "d"
    assert client.get(f"/live/{s.lid}/vote", headers=s.h["a"]).json()["vote"] == {**mine, "myChoice": None, "open": True}
