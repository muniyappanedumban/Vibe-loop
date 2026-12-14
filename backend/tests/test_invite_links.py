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
