"""L281 invite attribution (features.inviteAttribution, OFF): one code each, a new person says once (first 7 days) which code brought them,
the inviter sees only a count, never who; taken back any time; one answer for every refusal; gone with the person on erasure."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u

DAY = 86_400_000


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "inviteAttribution", True); cache.clear(); yield; cache.clear()


def _age(uid: str, days_old: float):
    with SessionLocal() as db: db.get(M.User, uid).created_at = M.now_ms() - int(days_old * DAY); db.commit()


def test_off(client, riya):
    assert client.get("/me/invite", headers=riya).status_code == 404
    assert client.post("/me/invited-by", headers=riya, json={"code": "ABCDEFGH"}).status_code == 404
    gone = client.delete("/me/invited-by", headers=riya); assert gone.status_code == 200      # taking it back always works


def _next_day(uid: str):
    with SessionLocal() as db:
        p = db.get(M.KV, ("invite_of", uid)); p.value = {k: v for k, v in (p.value or {}).items() if k not in ("day", "n")}; db.commit()


def _people(client, n: int) -> list:
    out = []
    for i in range(n):
        from tests.conftest import login
        h = login(client, f"fan{i}@demo.vibeloop.app"); _age(f"m{i}", 1); out.append(h)
    return out


def test_count_says_little(client, riya, on):
    """bg vibeloop4's read: one join must not show as 1, and a take-back must not show the same day."""
    _age("usr_riya", 300)
    mine = client.get("/me/invite", headers=riya).json(); code = mine["code"]
    assert mine == {"code": code, "link": mine["link"], "joined": 0, "fewerThan5": True} and mine["link"].endswith("/signup?i=" + code)
    people = _people(client, 6)
    assert client.post("/me/invited-by", headers=people[0], json={"code": code.lower()}).json() == {"ok": True}
    assert client.post("/me/invited-by", headers=people[0], json={"code": code}).status_code == 409        # once
    assert client.get("/me/invite", headers=riya).json()["fewerThan5"] is True      # today: yesterday's count
    _next_day("usr_riya"); got = client.get("/me/invite", headers=riya).json()
    assert got["joined"] == 0 and got["fewerThan5"] is True and set(got) == {"code", "link", "joined", "fewerThan5"}      # one join is "fewer than 5", no names
    for h in people[1:]: assert client.post("/me/invited-by", headers=h, json={"code": code}).status_code == 200
    _next_day("usr_riya"); assert client.get("/me/invite", headers=riya).json() == {**got, "joined": 5, "fewerThan5": False}
    assert client.get("/me/invited-by", headers=people[0]).json()["said"] is True and "by" not in client.get("/me/invited-by", headers=people[0]).json()
    client.delete("/me/invited-by", headers=people[0])
    assert client.get("/me/invite", headers=riya).json()["joined"] == 5 and client.get("/me/invited-by", headers=people[0]).json()["said"] is False      # not the same day
    _next_day("usr_riya"); assert client.get("/me/invite", headers=riya).json()["joined"] == 5      # 5 left: still "5"
    new = client.post("/me/invite/new", headers=riya).json(); assert new["code"] != code and new["joined"] == 5      # old code stops, the day's count stays
    assert client.post("/me/invited-by", headers=people[0], json={"code": code}).status_code == 404


def test_refusals_look_the_same(client, riya, on):
    a5, a6 = u(client, "u5"), u(client, "u6")
    _age("usr_riya", 300); _age("u5", 10); _age("u6", 400)
    code = client.get("/me/invite", headers=riya).json()["code"]
    assert client.post("/me/invited-by", headers=a5, json={"code": code}).status_code == 409        # after the first 7 days
    _age("u5", 1)
    assert client.post("/me/invited-by", headers=a5, json={"code": "ZZZZZZZZ"}).json()["detail"] == "This invite code isn't valid"
    own = client.get("/me/invite", headers=a5).json()["code"]
    assert client.post("/me/invited-by", headers=a5, json={"code": own}).json()["detail"] == "This invite code isn't valid"      # not oneself
    assert client.post("/me/invited-by", headers=a6, json={"code": code}).status_code == 409        # an older account is past its 7 days
    _age("u6", 1); _age("usr_riya", 0.5)
    assert client.post("/me/invited-by", headers=a6, json={"code": code}).json()["detail"] == "This invite code isn't valid"   # a newer account can't have brought an older one


def test_erasure_and_export(client, riya, on):
    from app import erase_extra as E, export_kv as X
    assert {"invite_of", "invited_by"} <= set(E.BY_PERSON) and E.BY_OWNER["invite_code"] == "owner" and E.BY_OWNER["invited_by"] == "by"
    assert {"invite_of", "invited_by"} <= set(X.GIVEN) and any("invite_code" in v.split() for v in X.LEFT.values())


def test_the_first_week_is_when_one_can_say(client, riya, on):
    _age("usr_riya", 2); assert client.get("/me/invited-by", headers=riya).json()["canSay"] is True
    _age("usr_riya", 30); assert client.get("/me/invited-by", headers=riya).json()["canSay"] is False


def test_rewards_count_only_real_friends(client, riya, on, monkeypatch):
    """inviteRewards (OFF): a ring, never money; only friends who are somebody else and stayed count."""
    from app.activity import ActiveDay, day_add, today
    from app import invite_links as I
    _age("usr_riya", 300); code = client.get("/me/invite", headers=riya).json()["code"]; people = _people(client, 5)
    for h in people: assert client.post("/me/invited-by", headers=h, json={"code": code}).status_code == 200
    def again():
        with SessionLocal() as db:
            p = db.get(M.KV, ("invite_of", "usr_riya")); p.value = {k: v for k, v in p.value.items() if k != "realDay"}; db.commit()
        return client.get("/me/invite", headers=riya).json()
    assert "gift" not in again()      # OFF
    monkeypatch.setitem(BASE["features"], "inviteRewards", True); cache.clear()
    assert again()["gift"] == {"friends": 0, "need": 3, "days": 7, "got": False, "show": False}      # new accounts
    with SessionLocal() as db:
        db.query(ActiveDay).filter(ActiveDay.user_id.in_([f"m{i}" for i in range(5)])).delete()
        db.query(M.AuthSession).filter(M.AuthSession.user_id.in_(["usr_riya", *(f"m{i}" for i in range(5))])).update({"device_id": ""})
        for i in range(5):
            db.get(M.User, f"m{i}").created_at = M.now_ms() - 20 * DAY
            for d in range(7 if i != 1 else 6): db.add(ActiveDay(user_id=f"m{i}", day=day_add(today(), -d)))      # m1 used it on six days only
            db.add(M.AuthSession(user_id=f"m{i}", device_id={2: "riyas-phone", 4: "phone-3"}.get(i, f"phone-{i}")))      # m2 is Riya's own phone; m4 and m3 share one
        db.add(M.AuthSession(user_id="usr_riya", device_id="riyas-phone")); db.commit()
        assert I.real_friends(db, "usr_riya") == 2      # m0 and one of m3/m4
    g = again()["gift"]; assert g["friends"] == 2 and not g["got"]
    assert client.put("/me/invite/frame", headers=riya, json={"show": True}).status_code == 404
    with SessionLocal() as db: db.add(ActiveDay(user_id="m1", day=day_add(today(), -9))); db.commit()
    assert again()["gift"] == {"friends": 3, "need": 3, "days": 7, "got": True, "show": True}
    ring = lambda: client.get("/users/usr_riya/posts", headers=people[0]).json()["user"]["thanksFrame"]
    assert ring() is True
    assert client.put("/me/invite/frame", headers=riya, json={"show": False}).json() == {"show": False} and ring() is False
    client.put("/me/invite/frame", headers=riya, json={"show": True}); monkeypatch.setitem(BASE["features"], "inviteRewards", False); cache.clear(); assert ring() is False


def test_the_page_opened_twice_at_once_makes_one_code(client, riya, on, monkeypatch):
    import time
    from concurrent.futures import ThreadPoolExecutor
    from app import invite_links as I
    real = I._new_code; monkeypatch.setattr(I, "_new_code", lambda db, u: (time.sleep(.5), real(db, u))[1])
    with ThreadPoolExecutor(2) as t: got = list(t.map(lambda _: client.get("/me/invite", headers=riya), range(2)))
    assert [r.status_code for r in got] == [200, 200] and got[0].json()["code"] == got[1].json()["code"]
