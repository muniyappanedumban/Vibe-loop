"""L1268 Mood Bubble (features.moodBubble, OFF): my bubbles in one chat take a mood colour for everyone in it, for a day."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login


@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    return lambda: monkeypatch.setitem(BASE["features"], "moodBubble", True)


def _conv(client, h, cid="cv_u1"): return next((c for c in client.get("/conv", headers=h).json() if c["id"] == cid), None)


def test_off_then_my_mood_shows_to_the_others_in_that_chat_only(client, riya, u1, on):
    assert client.put("/conv/cv_u1/mood-bubble", headers=riya, json={"mood": "happy"}).status_code == 404       # OFF
    assert "moodBubbles" not in (_conv(client, riya) or {})
    on()
    r = client.put("/conv/cv_u1/mood-bubble", headers=riya, json={"mood": "happy"}).json()
    assert r["mood"] == "happy" and r["until"] > M.now_ms()
    assert _conv(client, riya)["moodBubbles"] == {"me": "happy"}
    me = client.get("/me", headers=riya).json()["id"]
    theirs = _conv(client, u1)
    assert theirs and theirs["moodBubbles"] == {me: "happy"}                                                    # the other side sees it
    assert client.put("/conv/cv_u1/mood-bubble", headers=riya, json={"mood": "angry"}).status_code == 422      # only the fixed list
    client.put("/conv/cv_u1/mood-bubble", headers=riya, json={"mood": None})
    assert "moodBubbles" not in _conv(client, riya)                                                             # cleared


def test_a_day_later_it_is_gone_and_only_members_may_set_it(client, riya, admin, on):
    on()
    client.put("/conv/cv_u1/mood-bubble", headers=riya, json={"mood": "calm"})
    with SessionLocal() as db:
        c = db.get(M.Conv, "cv_u1"); me = next(i for i in c.members if (c.state or {}).get(i, {}).get("moodBubble"))
        st = {k: dict(v) for k, v in (c.state or {}).items()}; st[me]["moodBubble"] = {"mood": "calm", "until": M.now_ms() - 1}; c.state = st; db.commit()
    assert "moodBubbles" not in _conv(client, riya)
    assert client.put("/conv/cv_u1/mood-bubble", headers=admin, json={"mood": "calm"}).status_code == 404       # not a member


def test_not_offered_in_a_sealed_chat(client, riya, on, monkeypatch):
    """A mood isn't sealed: a sealed chat refuses one (clearing still works)."""
    on()
    import app.routes_chat as RC
    monkeypatch.setattr(RC, "conv_e2ee", lambda db, c: True)
    assert client.put("/conv/cv_u1/mood-bubble", headers=riya, json={"mood": "low"}).status_code == 409
    assert client.put("/conv/cv_u1/mood-bubble", headers=riya, json={"mood": None}).status_code == 200
