"""R78 knowledge/logic rounds inside games: OFF twice over, the answer never sent, one answer per round, late = not counted, staff-made bank."""
from app import models as M
from app.db import SessionLocal
from tests.test_trust_safety import cfg

Q = {"items": [{"kind": "maths", "level": 1, "question": "7 + 5 = ?", "options": ["11", "12", "13"], "answer": 1, "active": True},
               {"kind": "knowledge", "level": 3, "question": "Capital of Tamil Nadu?", "options": ["Chennai", "Madurai"], "answer": 0, "active": True},
               {"kind": "logic", "level": 1, "question": "Not used", "options": ["a", "b"], "answer": 0, "active": False}], "reason": "first questions"}


def test_off_and_staff_bank(client, admin, riya):
    assert client.post("/games/rounds/draw", headers=riya, json={"game": "chess", "level": 3}).status_code == 404
    assert client.put("/admin/games/rounds", headers=riya, json=Q).status_code == 403
    assert client.put("/admin/games/rounds", headers=admin, json={**Q, "items": [{**Q["items"][0], "answer": 5}]}).status_code == 400
    assert client.put("/admin/games/rounds", headers=admin, json=Q).json() == {"items": 3, "active": 2}
    assert all("answer" not in x for x in client.get("/admin/games/rounds", headers=admin).json()["items"])


def test_a_round(client, admin, riya):
    client.put("/admin/games/rounds", headers=admin, json=Q)
    cfg(client, admin, {"features": {"chatGames": True, "gameRounds": True}})
    r = client.post("/games/rounds/draw", headers=riya, json={"game": "chess", "level": 1}).json()
    assert r["question"] == "7 + 5 = ?" and "answer" not in r and r["seconds"] == 20
    assert client.post(f"/games/rounds/{r['roundId']}/answer", headers=riya, json={"pick": 1}).json() == {"correct": True, "right": 1, "late": False, "bonus": 1}
    assert client.post(f"/games/rounds/{r['roundId']}/answer", headers=riya, json={"pick": 1}).status_code == 404       # once
    r = client.post("/games/rounds/draw", headers=riya, json={"game": "chess", "level": 6}).json()
    assert r["question"] == "Capital of Tamil Nadu?"                                                                  # higher level, harder question
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: k = db.get(M.KV, ("gameRounds", f"open:{uid}")); k.value = {**k.value, "until": 1}; db.commit()
    assert client.post(f"/games/rounds/{r['roundId']}/answer", headers=riya, json={"pick": 0}).json()["late"] is True    # late: not counted
