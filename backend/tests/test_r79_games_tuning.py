"""R79: admin-only difficulty tuning per game, audited, never sent to the app."""
import json
from app.db import SessionLocal
from app import models as M
from app.chat_games import REGISTRY

GID = REGISTRY[0]["id"]


def test_tuning_is_admin_only_audited_and_bounded(client, admin, riya):
    assert client.get("/admin/games/tuning", headers=riya).status_code == 403
    assert client.put(f"/admin/games/tuning/{GID}", json={"strength": 3, "reason": "harder"}, headers=riya).status_code == 403
    assert client.put(f"/admin/games/tuning/{GID}", json={"strength": 9, "reason": "too strong"}, headers=admin).status_code == 422
    assert client.put(f"/admin/games/tuning/{GID}", json={"timeBudgetMs": 60000, "reason": "too long"}, headers=admin).status_code == 422
    assert client.put(f"/admin/games/tuning/{GID}", json={"strength": 3}, headers=admin).status_code == 422          # reason required
    assert client.put("/admin/games/tuning/nogame", json={"strength": 3, "reason": "unknown game"}, headers=admin).status_code == 404
    r = client.put(f"/admin/games/tuning/{GID}", json={"strength": 4, "timeBudgetMs": 300, "reason": "owner R79 test"}, headers=admin)
    assert r.status_code == 200 and r.json()["strength"] == 4
    from app.games_tuning import tuning
    with SessionLocal() as db:
        assert tuning(db, GID) == {"strength": 4, "timeBudgetMs": 300}
        assert db.query(M.Audit).filter(M.Audit.action == "games.tuning").count() == 1
    assert client.post(f"/admin/games/tuning/{GID}/reset", json={"reason": "back to default"}, headers=admin).json() == {"reset": True}
    with SessionLocal() as db: assert tuning(db, GID) is None


def test_users_never_see_it(client, admin, riya):
    client.put(f"/admin/games/tuning/{GID}", json={"strength": 5, "timeBudgetMs": 777, "reason": "owner R79 test"}, headers=admin)
    for path in ("/app-config", "/games/registry"):
        body = client.get(path, headers=riya).text
        assert "777" not in body and "timeBudgetMs" not in body
