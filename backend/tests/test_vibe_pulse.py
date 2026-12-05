"""R167-12 VibePulse: one personal dashboard, own eyes only; OFF; counts this week against last week; no other person's name."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000


@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")


def _ids(client, *hs): return [client.get("/me", headers=h).json()["id"] for h in hs]


def test_off_until_the_admin_turns_it_on(client, u1, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.get("/me/vibepulse", headers=u1).status_code == 404
    monkeypatch.setitem(BASE["features"], "vibePulse", False)
    assert client.get("/me/vibepulse", headers=u1).status_code == 404


def test_counts_this_week_and_last_and_names_nobody(client, u1, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setitem(BASE["features"], "vibePulse", True)
    me, other = _ids(client, u1, riya)
    before = client.get("/me/vibepulse", headers=u1).json(); hers = client.get("/me/vibepulse", headers=riya).json()
    now = M.now_ms()
    with SessionLocal() as db:
        new = M.Post(author_id=me, kind="thought", text="pulse new", at=now - DAY)
        old = M.Post(author_id=me, kind="thought", text="pulse old", at=now - 9 * DAY)
        hid = M.Post(author_id=me, kind="thought", text="pulse hidden", hidden=True, at=now - DAY)
        db.add_all([new, old, hid]); db.flush()
        db.add(M.PostReaction(user_id=other, post_id=new.id, key="like", at=now - 1000))
        db.add(M.PostReaction(user_id=me, post_id=new.id, key="like", at=now - 1000))          # one's own reaction is not a reply
        db.add(M.Comment(post_id=new.id, by=other, text="nice", at=now - 1000))
        db.add(M.Comment(post_id=new.id, by=other, text="held one", held=True, at=now - 1000))  # held for review: not counted
        db.commit()
    got = client.get("/me/vibepulse", headers=u1).json()
    m, b = got["making"], before["making"]
    assert m["drops"] == b["drops"] + 1 and got["makingBefore"]["drops"] == before["makingBefore"]["drops"] + 1
    assert m["reactions"] == b["reactions"] + 1 and m["comments"] == b["comments"] + 1
    assert "riya" not in str(got).lower() and other not in str(got)                            # counted, never named
    theirs = client.get("/me/vibepulse", headers=riya).json()
    assert theirs["making"] == hers["making"]                                                  # riya sees her own numbers, not mine
    assert me not in str(theirs)


def test_time_shows_only_while_wellbeing_is_on(client, u1, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setitem(BASE["features"], "vibePulse", True)
    monkeypatch.setitem(BASE["features"], "wellbeing", True)
    client.post("/me/wellbeing/usage", headers=u1, json={"minutes": 12})
    t = client.get("/me/vibepulse", headers=u1).json()["time"]
    assert t and t["minutes"] >= 12 and len(t["days"]) == 7
    monkeypatch.setitem(BASE["features"], "wellbeing", False)
    assert client.get("/me/vibepulse", headers=u1).json()["time"] is None


def test_messages_sent_counts_hush_messages(client, u1, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setitem(BASE["features"], "vibePulse", True)
    before = client.get("/me/vibepulse", headers=riya).json()["talking"]["messagesSent"]
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "pulse hi"}).status_code in (200, 201)
    assert client.get("/me/vibepulse", headers=riya).json()["talking"]["messagesSent"] == before + 1
