"""Level rewards, milestones and seasons (creator_rewards.py). Needs vibeloop5's income.py. The engine is watched here, so only OUR side is tested: once, the right month, the right person, a second person for money."""
from datetime import date
import pytest
from app import creator_rewards as R, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")
ALL = ("earn", "creatorLevels", "creatorMilestones", "creatorSeasons"); DAY1 = date(2027, 3, 2)
LV = lambda i, views, **k: {"id": i, "name": f"Level {i}", "views": views, "watch": 0, "paise": 0, "budget": "", **k}


@pytest.fixture()
def eng(monkeypatch, client):
    w = {"views": 0, "watch": 0, "asked": [], "counted": [], "out": ""}
    def activity(db, uid, a, b): w["asked"].append((a, b)); return {"views": w["views"], "watch": w["watch"]}
    def count(db, source, rows): w["counted"] += [(source, r["event"], r["paise"], r["campaign"]) for r in rows]; return [{"key": r["event"], "state": "no" if w["out"] else "estimated", "milli": 0, "why": w["out"]} for r in rows]
    monkeypatch.setattr(R.income, "activity", activity); monkeypatch.setattr(R.income, "count", count); return w

@pytest.fixture()
def me(client, riya, monkeypatch):
    for k in ALL: monkeypatch.setitem(BASE["features"], k, True)
    uid = client.get("/me", headers=riya).json()["id"]; yield uid
    with SessionLocal() as db:
        for k in ((R.NS, "plan"), (R.ME, uid)):
            if (r := db.get(M.KV, k)): db.delete(r)
        db.commit()

def _plan(**k):
    with SessionLocal() as db: R.kv_put(db, R.NS, "plan", {**R.EMPTY, **k}); db.commit()
def _yes(uid, **k):
    with SessionLocal() as db: R.kv_put(db, R.ME, uid, {"on": True, "since": "2026-12-01", **k}); db.commit()
def _count(uid, day=DAY1):
    with SessionLocal() as db: v = R.count_for(db, db.get(M.User, uid), day); db.commit(); return v


def test_off_and_nothing_without_the_persons_yes(client, riya, eng):
    assert not any(BASE["features"][k] for k in ALL[1:]) and client.get("/me/creator-rewards", headers=riya).status_code == 404

def test_no_yes_no_count(client, riya, me, eng):
    _plan(milestones=[{"id": "m", "name": "First", "what": "views", "goal": 1, "paise": 500, "budget": "b"}]); eng["views"] = 99; _count(me); assert eng["counted"] == []
    assert client.put("/me/creator-rewards", headers=riya, json={"on": True}).json()["on"]; assert client.put("/me/creator-rewards", headers=riya, json={"on": False}).json()["on"] is False; _count(me); assert eng["counted"] == []

def test_one_level_for_one_month_once(me, eng):
    _plan(levels=[LV("a", 10, paise=100, budget="b"), LV("b", 50, paise=900, budget="b"), LV("c", 999)]); _yes(me); eng["views"] = 60; v = _count(me)
    assert v["level"] == "b" and eng["asked"][0] == ("2027-02-01", "2027-02-28") and eng["counted"] == [("level", f"level:{me}:b:2027-02", 900, "b")]
    eng["views"] = 5000; _plan(levels=[LV("a", 10, paise=100, budget="b")]); assert _count(me)["level"] == "b" and len(eng["counted"]) == 1      # the month is decided
    assert _count(me, date(2027, 4, 1))["level"] == "a" and len(eng["counted"]) == 2

def test_milestone_once_and_a_refusal_shows_its_reason(client, riya, me, eng):
    _plan(milestones=[{"id": "m", "name": "First 100", "what": "views", "goal": 100, "paise": 500, "budget": "b"}]); _yes(me); eng["views"] = 99; _count(me); assert eng["counted"] == []
    eng["views"], eng["out"] = 100, "budget"; _count(me); _count(me); assert {c[1] for c in eng["counted"]} == {f"milestone:{me}:m"}; g = client.get("/me/creator-rewards", headers=riya).json()["got"]; assert len(g) == 1 and g[0]["paise"] == 0 and g[0]["why"] == "budget" and "budget" not in str({k: x for k, x in g[0].items() if k != "why"})
    eng["out"] = ""; assert _count(me)["got"][0]["paise"] == 500; n = len(eng["counted"]); _count(me); assert len(eng["counted"]) == n      # the budget was raised: asked again, then never more

def test_season_needs_joining_and_its_days(client, riya, me, eng):
    s = {"id": "holi", "name": "Holi", "what": "views", "goal": 5, "from": "2027-03-01", "to": "2027-03-10", "states": [], "levels": [], "rules": "", "paise": 0, "budget": ""}; _plan(seasons=[s]); _yes(me); eng["views"] = 9; _count(me); assert not _count(me)["got"]
    assert client.post("/me/creator-rewards/seasons/holi/join", headers=riya).json()["seasons"][0]["joined"]
    assert not _count(me, date(2027, 2, 20))["got"] and not _count(me, date(2027, 3, 14))["got"]; v = _count(me, date(2027, 3, 12)); assert [g["id"] for g in v["got"]] == ["holi"] and eng["asked"][-1] == ("2027-03-01", "2027-03-10") and eng["counted"] == []      # no amount: recognition only
    _plan(seasons=[{**s, "id": "x", "levels": ["top"]}]); assert client.post("/me/creator-rewards/seasons/x/join", headers=riya).status_code == 404 and client.get("/me/creator-rewards", headers=riya).json()["seasons"] == []

def test_money_waits_for_a_second_person(client, admin, riya, me, eng):
    put = lambda **k: client.put("/admin/creator-rewards", headers=admin, json={"levels": [], "milestones": [], "seasons": [], "reason": "test plan", **k}); m = {"id": "m", "name": "First", "what": "views", "goal": 5}
    assert put(milestones=[m]).status_code == 200 and put(milestones=[{**m, "paise": 500}]).status_code == 422
    r = put(milestones=[{**m, "paise": 500, "budget": "b"}]); assert r.status_code == 202, r.text; assert client.get("/admin/creator-rewards", headers=admin).json()["milestones"][0]["paise"] == 0
    assert client.put("/admin/creator-rewards", headers=riya, json={"reason": "not staff"}).status_code == 403
    with SessionLocal() as db:
        ask = {"plan": {**R.EMPTY, "milestones": [{**m, "paise": 500, "budget": "b"}]}, "was": R.plan(db), "reason": "test plan"}
        client.post("/admin/creator-rewards/stop", headers=admin, json={"id": "m", "reason": "stop it"}); db.expire_all()
        with pytest.raises(Exception) as e: R._approved(db, ask, db.get(M.User, me))      # an old request brings nothing back
        assert e.value.status_code == 409

def test_stopping_a_level_never_opens_its_season(client, admin, me, eng):
    _plan(levels=[LV("top", 5)], seasons=[{"id": "s", "name": "S", "what": "views", "goal": 1, "from": "2027-03-01", "to": "2027-03-10", "states": [], "levels": ["top"], "rules": "", "paise": 0, "budget": ""}])
    d = client.post("/admin/creator-rewards/stop", headers=admin, json={"id": "top", "reason": "gone now"}).json(); assert d["levels"] == [] and d["seasons"][0]["stopped"] is True

def test_bad_plans(client, admin, me, eng):
    put = lambda **k: client.put("/admin/creator-rewards", headers=admin, json={"reason": "test plan", **k}).status_code
    assert put(levels=[LV("b", 50), LV("a", 10)]) == 400 and put(levels=[LV("a", 0)]) == 400 and put(levels=[LV("a", 1), LV("a", 2)]) == 400
    assert put(seasons=[{"id": "s1", "name": "Back", "goal": 1, "from": "2027-03-10", "to": "2027-03-01"}]) == 400
