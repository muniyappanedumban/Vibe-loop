"""RAJI own computer: admin settings only, never ready; RAJI invite bonus: 0 while OFF, capped by admin numbers."""
from app.cache import cache
from app.config_resolver import BASE


def test_own_computer_admin_only(client, admin, riya):
    r = client.get("/admin/rji/own-computer", headers=admin).json(); assert r["ready"] is False and r["minutesPerTask"] == 10
    r = client.put("/admin/rji/own-computer", json={"tasksPerDay": 5}, headers=admin).json(); assert r["tasksPerDay"] == 5 and r["ready"] is False
    assert client.put("/admin/rji/own-computer", json={"tasksPerDay": 5}, headers=riya).status_code in (401, 403)


def test_invite_bonus(client, riya, monkeypatch):
    from app import invite_links, models as M
    from app.db import SessionLocal
    from app.rji_ai import invite_bonus
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        u = db.get(M.User, uid); assert invite_bonus(db, u) == 0                      # OFF
        [monkeypatch.setitem(BASE["features"], k, True) for k in ("rajiInviteBonus", "rji", "inviteAttribution")]; cache.clear(); db.info.clear()
        monkeypatch.setattr(invite_links, "real_friends", lambda db, uid: 9)
        assert invite_bonus(db, u) == 10                                               # 9 friends x 2, capped at 10
