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
    assert client.put(f"/admin/games/tuning/{GID}", json={"timeBudgetMs": 100, "reason": "too short"}, headers=admin).status_code == 422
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


def test_a_game_on_the_phone_gets_one_number_and_only_while_it_is_on(client, admin, riya, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True); ask = lambda g="badminton": client.get(f"/games/{g}/computer", headers=riya)   # noqa: E731
    monkeypatch.setitem(BASE["features"], "game_badminton", False); assert ask().status_code == 403
    monkeypatch.setitem(BASE["features"], "game_badminton", True); assert ask().json() == {"ease": 0} and ask("chess").status_code == 404
    assert client.put("/admin/games/tuning/badminton", json={"strength": 2, "reason": "too hard for beginners"}, headers=admin).status_code == 200 and ask().json() == {"ease": 3}
    used = client.get("/admin/games/tuning", headers=admin).json()["used"]; assert used["badminton"] == ["strength"] and "football" not in used
    client.post("/admin/games/tuning/badminton/reset", json={"reason": "back to default"}, headers=admin); assert ask().json() == {"ease": 0}
