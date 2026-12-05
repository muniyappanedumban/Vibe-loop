"""R71: the daily bundle comes at the hour this person usually reads, only when they chose it."""
import time
from app import adult, models as M, notif_rules as NR
from app.config_resolver import BASE
from app.db import SessionLocal
H = NR.HOUR


def test_the_hour():
    h = [0] * 24; h[23], h[0], h[9] = 3, 3, 4; assert NR.usual_hour(h) in (23, 0)      # two hours next to each other, also over midnight
    assert NR.usual_hour([1] * 4 + [0] * 20) is None and NR.usual_hour([]) is None
    assert NR.daily_ready(9, 9, 12 * H) and not NR.daily_ready(9, 9, 2 * H) and not NR.daily_ready(9, 10, 30 * H) and NR.daily_ready(9, 10, 36 * H)


def test_counted_only_by_choice_and_deleted_after(client, riya, monkeypatch):
    read = lambda: client.post("/notices/read", headers=riya).status_code == 200      # noqa: E731
    put = lambda v: client.put("/me/notif-rules", headers=riya, json={"digest": {"on": True, "everyMin": 1440, "usual": v}})      # noqa: E731
    uid = client.get("/me", headers=riya).json()["id"]
    def kept():
        with SessionLocal() as db: r = db.get(M.KV, (NR.HOURS, uid)); return r and sum(r.value["h"])
    assert read() and not kept() and put(True).status_code == 403
    from app import config; from app.cache import cache; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()      # the switch is read through the cached config
    monkeypatch.setitem(BASE["features"], "digestHour", True); monkeypatch.setattr(adult, "is_known_adult", lambda u: False); assert put(True).status_code == 403      # never for children
    monkeypatch.setattr(adult, "is_known_adult", lambda u: True); assert read() and not kept()
    r = put(True); assert r.status_code == 200, r.text
    assert r.json()["digest"]["usual"] is True and read() and read() and kept() == 2
    with SessionLocal() as db:
        u = db.get(M.User, uid); d = NR.digest_of(db, u); assert NR._hour_of(db, u, d) is None
        now = time.gmtime().tm_hour; db.get(M.KV, (NR.HOURS, uid)).value = {"h": [9 if i == now else 0 for i in range(24)]}; assert NR._hour_of(db, u, d) == now; db.rollback()
    assert "usual" not in put(False).json()["digest"] and not kept()
