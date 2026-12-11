"""L184: share a Mood into a chat (features.sharedMoods, OFF) and Mood insights (features.moodInsights, OFF)."""
import pytest
from tests.test_v6 import u


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def set_(k, v=True): monkeypatch.setitem(BASE["features"], k, v); cache.clear()
    return set_


def _card(client, h, mid):
    rows = client.get("/conv/cv_u1/messages", headers=h).json()
    rows = rows.get("items", rows) if isinstance(rows, dict) else rows
    return next(m for m in rows if m["id"] == mid)["ref"]


def test_sharing_a_mood_is_off_by_default(client, riya):
    a1 = u(client, "u1"); sid = client.post("/status", headers=a1, json={"kind": "text", "text": "chai time"}).json()["id"]
    assert client.post("/bridge/share", headers=a1, json={"convId": "cv_u1", "type": "mood", "id": sid}).status_code == 403


def test_a_shared_mood_shows_while_it_lives_and_says_ended_after(client, riya, on):
    on("sharedMoods")
    a1 = u(client, "u1"); sid = client.post("/status", headers=a1, json={"kind": "text", "text": "chai time"}).json()["id"]
    r = client.post("/bridge/share", headers=a1, json={"convId": "cv_u1", "type": "mood", "id": sid}); assert r.status_code == 200, r.text
    mid = r.json()["id"]
    card = _card(client, riya, mid); assert card["type"] == "mood" and card["id"] == sid and card["title"] == "chai time" and not card.get("gone")
    assert client.delete(f"/status/{sid}", headers=a1).status_code == 200
    card = _card(client, riya, mid); assert card["title"] == "This Mood has ended" and card["gone"] is True     # asked anew for each reader


def test_a_mood_you_cannot_see_cannot_be_shared(client, riya, on):
    on("sharedMoods")
    assert client.post("/bridge/share", headers=riya, json={"convId": "cv_u1", "type": "mood", "id": "st_nope"}).status_code == 404


def test_insights_count_views_and_reactions_never_names(client, riya, on):
    a1 = u(client, "u1"); sid = client.post("/status", headers=a1, json={"kind": "text", "text": "chai time"}).json()["id"]
    assert client.get("/me/moods/insights", headers=a1).status_code == 403            # OFF
    on("moodInsights")
    assert client.post(f"/status/{sid}/react", headers=riya, json={"moji": 42}).status_code == 200
    j = client.get("/me/moods/insights", headers=a1).json()
    one = next(m for m in j["moods"] if m["id"] == sid)
    assert one["reactions"] == 1 and j["moji"].get("42") == 1 and j["reactions"] >= 1
    assert "riya" not in str(j).lower()                                                   # counts only


def test_switches_registered_off():
    from app.config_resolver import BASE
    from app.feature_registry import META
    for k in ("sharedMoods", "moodInsights"): assert BASE["features"][k] is False and META[k][1] == "vibeloop7"


def test_the_chat_row_keeps_no_words_of_the_mood(client, riya, on):
    """vibeloop8 MED: only {type, id, hue} is stored; the Mood's words are made on each read, so nothing outlives the Mood."""
    on("sharedMoods")
    from app import models as M
    from app.db import SessionLocal
    a1 = u(client, "u1"); sid = client.post("/status", headers=a1, json={"kind": "text", "text": "secret chai"}).json()["id"]
    mid = client.post("/bridge/share", headers=a1, json={"convId": "cv_u1", "type": "mood", "id": sid}).json()["id"]
    with SessionLocal() as db: ref = db.get(M.ChatMsg, mid).ref
    assert ref == {"type": "mood", "id": sid, "hue": 260} and "secret" not in str(ref)


def test_a_reported_hood_is_a_known_target_with_its_owner(client, riya):
    """vibeloop8 LOW (M83): staff see a town: report as here/gone, and it is its owner's to answer for."""
    from app import models as M, report_target as RT
    from app.db import SessionLocal
    with SessionLocal() as db:
        t = db.scalars(__import__("sqlalchemy").select(M.Town).limit(1)).first()
        if t is None: return
        assert RT.state(db, f"town:{t.id}") == "here" and RT.state(db, "town:nope") == "gone"
        assert RT.owner(db, f"town:{t.id}") == t.owner_id
