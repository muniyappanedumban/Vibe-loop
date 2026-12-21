"""Idea 22: RAJI makes a party quiz from a video's captions (no model). Pure part, and the routes are closed while partyJoin is OFF."""
from app.party_plus import quiz_from

CAPS = [{"text": t} for t in ("Welcome to Madurai temple tonight", "The festival lights shine brightly", "Thousands of people gather near tanks",
                               "Musicians play nadaswaram music", "Families share sweet pongal together")]


def test_quiz_from_captions():
    qs = quiz_from(CAPS, 3, seed=1); assert len(qs) == 3
    for q in qs:
        assert "____" in q["q"] and len(q["options"]) == 4 and len(set(o.lower() for o in q["options"])) == 4 and 0 <= q["right"] < 4
    assert quiz_from([{"text": "hi"}], 3) == [] and len(quiz_from(CAPS, 10)) <= 5


def test_quiz_routes_off(client, riya):
    assert client.post("/conv/c_x/party/quiz", json={"postId": "p_x"}, headers=riya).status_code in (403, 404)
    assert client.post("/conv/c_x/party/quiz/answer", json={"q": 0, "option": 1}, headers=riya).status_code in (403, 404)
