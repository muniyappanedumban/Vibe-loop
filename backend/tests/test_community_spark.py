"""Community Spark (features.communitySpark OFF): a question a day or week in a local group; others' answers only after one's own."""
import pytest
from app import community_spark as S, erase_extra as E, export_kv as X, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.town_kit import people, heads, hood, block, OWNER, MEM, MEM2, OUT


@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "communitySpark", True)

@pytest.fixture()
def kit(client):
    ids = people("spk"); h = heads(client, ids); return ids, h, hood(client, ids, h)


def test_off(client, kit):
    ids, h, tid = kit
    assert BASE["features"]["communitySpark"] is False
    assert client.get(f"/towns/{tid}/spark", headers=h[MEM]).status_code == 403
    assert client.put(f"/towns/{tid}/spark/answer", headers=h[MEM], json={"text": "x"}).status_code == 403
    assert client.put(f"/towns/{tid}/spark/settings", headers=h[OWNER], json={"every": "day"}).status_code == 403


def test_slots():
    mon = 1_765_737_000_000      # Monday 15 Dec 2025, 00:00 in India
    assert S.slot_of("day", mon - 1)[1] == mon and S.slot_of("day", mon)[0] != S.slot_of("day", mon - 1)[0]
    assert S.slot_of("week", mon - 1)[1] == mon and S.slot_of("week", mon)[1] == mon + 7 * S.DAY


def test_answer_then_see(client, kit, on):
    ids, h, tid = kit; u = f"/towns/{tid}/spark"
    assert client.get(u, headers=h[MEM]).json()["question"] is None                                   # the group's owner starts it
    assert client.put(u + "/answer", headers=h[MEM], json={"text": "x"}).status_code == 409
    assert client.put(u + "/settings", headers=h[MEM], json={"every": "day"}).status_code == 403
    assert client.get(u, headers=h[OUT]).status_code == 403
    r = client.put(u + "/settings", headers=h[OWNER], json={"every": "week", "question": "Best tea near us?"}).json()
    assert r["question"] == "Best tea near us?" and r["saidFor"] == "now"
    assert client.put(u + "/answer", headers=h[MEM], json={"text": "The corner stall"}).json()["mine"]["text"] == "The corner stall"
    seen = client.get(u, headers=h[MEM2]).json(); assert seen["count"] == 1 and seen["answers"] == []      # not before one's own
    seen = client.put(u + "/answer", headers=h[MEM2], json={"text": "Mine at home"}).json(); assert [a["text"] for a in seen["answers"]] == ["The corner stall"]
    r = client.put(u + "/settings", headers=h[OWNER], json={"every": "week", "question": "Another one?"}).json()
    assert r["question"] == "Best tea near us?" and r["saidFor"] == "next"
    assert client.put(u + "/answer", headers=h[MEM], json={"text": "call 9876543210 now"}).status_code == 422
    with SessionLocal() as db:
        assert X.export(db, ids[MEM])[0]["townspark"][0]["text"] == "The corner stall"
    gone = client.delete(f"{u}/answers/{ids[MEM]}", headers=h[MEM2])
    assert gone.status_code == 403
    gone = client.delete(f"{u}/answers/{ids[MEM]}", headers=h[OWNER])
    assert gone.json()["count"] == 1
    block(ids[MEM], ids[MEM2]); seen = client.put(u + "/answer", headers=h[MEM], json={"text": "Back again"}).json(); assert seen["count"] == 1 and seen["answers"] == []


def test_meet_is_for_adults(client, kit, on, monkeypatch):
    from app import adult
    ids, h, tid = kit; u = f"/towns/{tid}/spark"; client.put(u + "/settings", headers=h[OWNER], json={"every": "day"})
    monkeypatch.setattr(adult, "is_known_adult", lambda x: False)
    assert client.put(u + "/answer", headers=h[MEM], json={"text": "ok", "meet": True}).status_code == 403
    monkeypatch.setattr(adult, "is_known_adult", lambda x: True)
    assert client.put(u + "/answer", headers=h[MEM], json={"text": "ok", "meet": True}).json()["meet"] == 1


def test_erased_with_the_person(client, kit, on):
    assert E.BY_OWNER["townspark"] == "by" and "townspark" in X.GIVEN
