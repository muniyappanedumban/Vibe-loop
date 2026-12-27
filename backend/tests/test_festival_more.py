"""What stands on the festivals of the calendar (festival_more.py): each part has its own switch, all OFF; a quiet day and the person's own choice always win."""
import datetime as dt, re
import pytest
from sqlalchemy import select
from app import config_resolver as R, festival_looks as F, festival_more as X, models as M, push
from app.config_resolver import BASE
from app.db import SessionLocal
from pathlib import Path
from tests.test_festival_looks import FIX, _at, _clean, _on, _seen, _state, v      # noqa: F401
D = dt.date; NINE = "T09:30:00"
def _save(**k):
    with SessionLocal() as db: db.merge(M.KV(ns=F.NS, key="all", value={**v(("pongal", "2027-01-15", [])), **k})); db.commit()
def _riya(db): return db.get(M.User, "usr_riya")
def _now():
    with SessionLocal() as db: return R.resolve(db, _riya(db)).get("festival")
@pytest.fixture(autouse=True)
def _mine(_clean):      # noqa: F811
    yield
    with SessionLocal() as db: u = _riya(db); u.settings = {k: x for k, x in (u.settings or {}).items() if k not in ("activity", "quietHours")}; db.query(M.Notice).filter(M.Notice.kind == "festival").delete(); db.query(M.Notice).filter(M.Notice.title.like("%festival day%")).delete(); db.query(M.PushToken).filter(M.PushToken.token.like("ExponentPushToken[fest%")).delete(); db.commit()


def test_every_part_is_off_and_says_nothing(client, riya, admin):
    assert all(BASE["features"][k] is False for k in X.PARTS); _save()
    assert client.get("/public/festival").json() == {"on": False} and client.get("/admin/festivals/today", headers=admin).json() == {"on": False} and client.get("/admin/festivals/today", headers=riya).status_code == 403
    assert client.post("/me/festivals/make", headers=riya, json={"id": "pongal", "kind": "post"}).status_code == 404 and client.get("/admin/festivals/more", headers=riya).status_code == 403
    with SessionLocal() as db: X.turn(db); assert not db.scalar(select(M.Notice).where(M.Notice.kind == "festival"))

def test_mails_stay_plain():
    """There is no mail of another kind than codes, security, bills and accounts, so none is dressed."""
    root = Path(X.__file__).parent
    for n in ("providers/smtp.py", "providers/msg91.py", "own_email.py", "security_push.py", "money_bills.py", "pay_notices.py", "account_notices.py", "routes_recovery.py", "auth_otp.py"): assert "festival" not in (root / n).read_text("utf-8").lower(), n

def test_one_greeting_on_the_day_and_never_on_a_quiet_one(client, riya, monkeypatch):
    uid = _state("TN"); _on(monkeypatch, "festivalNotice", "push"); _save(); d = D(2027, 1, 15); _at(monkeypatch, "2027-01-15" + NINE)
    with SessionLocal() as db:
        db.add(M.PushToken(token="ExponentPushToken[fest1]", user_id=uid, platform="android", provider="expo")); db.commit(); u = _riya(db); p = F.pack(db); g = lambda q=None, d=d: X.greeting(p, q or {}, u, d)      # noqa: E731
        assert g()["title"] == F.book()["by"]["pongal"]["greet"]["en"] and g({"noFestivals": True}) is None and g({"hide": ["pongal"]}) is None and g({"mode": "original"}) is None and g(d=D(2027, 1, 14)) is None and g(d=D(2027, 1, 30)) is None      # only its own day; Martyrs' Day: nothing
        soft = {**p, "h": "", "dates": [{"id": "muharram", "date": "2027-01-15", "states": [], "by": "a", "by2": "b"}, *p["dates"]], "clash": {"muharram|2027-01-15": {"to": "festival"}}}; assert F.person(soft, {}, "TN", d) and X.greeting(soft, {}, u, d) is None      # also not when the look itself may show
        u.settings = {**(u.settings or {}), "activity": {"festival": False}}; assert g() is None; u.settings = {**u.settings, "activity": {}, "quietHours": {"on": True, "from": 0, "to": 23}}; assert g() is None; db.rollback()
        _at(monkeypatch, "2027-01-15T07:00:00"); X.turn(db); assert not db.scalar(select(M.Notice).where(M.Notice.kind == "festival"))
        _at(monkeypatch, "2027-01-15" + NINE); X.turn(db); X.turn(db); got = db.scalars(select(M.Notice).where(M.Notice.kind == "festival", M.Notice.user_id == uid)).all(); assert len(got) == 1 and got[0].route == "FestivalDays" and push.CATEGORY["festival"] == "social"
        assert F.mine(db, uid)["told"]["id"] == "pongal"
    assert "told" not in client.get("/me/festivals", headers=riya).json()["mine"]

def test_staff_hear_of_days_nobody_checked(client, admin, monkeypatch):
    _on(monkeypatch, "festivalRemind"); _save(dates=[{"id": "pongal", "date": "2027-01-15", "states": [], "by": "a", "at": 1, "source": "x"}], fixed={}); _at(monkeypatch, "2027-01-07T10:30:00")
    m = client.get("/admin/festivals/more", headers=admin).json(); k = {r["key"]: r["why"] for r in m["near"]}; assert k["pongal|2027-01-15"] == "one" and "republic-day|2027-01-26" not in k and all(r["date"] <= "2027-01-17" for r in m["near"])
    with SessionLocal() as db:
        X.turn(db); X.turn(db); n = db.scalars(select(M.Notice).where(M.Notice.title.like("%festival day%"))).all(); assert len({x.user_id for x in n}) == len(n) >= 1 and "Until then nothing shows" in n[0].body
        _at(monkeypatch, "2027-01-13T10:30:00"); assert X.remind(db) >= 1 and X.remind(db) == 0      # once more two days before, not every day
    assert "clash:muharram|2027-06-16" in {r["key"] for r in X.near(v(("raja-parba", "2027-06-15", ["OD"])), D(2027, 6, 10))}

def _put(client, admin, **k):
    _seen(k["id"])
    r = client.put("/admin/festivals/plans", headers=admin, json=k); assert r.status_code == 200, r.text; return r.json()["plans"]
def _ids(f): return [(x["id"], x["startAt"], x["endAt"]) if x else None for x in (f["now"], f["next"])]

def test_no_stretch_runs_over_a_quiet_day(client, riya, admin, monkeypatch):
    """The phone keeps `now` and `next` and changes by itself, so neither may last into a day that is quiet."""
    _state("TN"); _save(); _on(monkeypatch, "festivalPlans"); day = F.ms(D(2027, 1, 29)); _at(monkeypatch, "2027-01-29T08:00:00"); _put(client, admin, id="holi", startAt=day, endAt=F.ms(D(2027, 2, 2)))
    f = _now(); assert _ids(f) == [("holi", day, day + F.DAY), None]; _at(monkeypatch, "2027-01-28T22:00:00"); assert _ids(_now())[1] == ("holi", day, day + F.DAY)      # 30 January: Martyrs' Day
    _at(monkeypatch, "2027-01-30T10:00:00"); f = _now(); assert f["now"] is None and f["next"]["startAt"] == day + 2 * F.DAY; _at(monkeypatch, "2027-01-31T10:00:00"); assert _now()["now"]["id"] == "holi"
    with SessionLocal() as db:
        camp = {"key": "ours", "name": "Our day", "startAt": 0, "endAt": 4e12, "theme": {"social": {"accent": "#C2185B", "gradient": ["#C2185B", "#FF9800"]}}}; _at(monkeypatch, "2027-01-29T08:00:00"); f = F.for_config(db, F.pack(db), _riya(db), camp); assert f["now"]["hand"] and f["now"]["endAt"] == day + F.DAY and f["next"] is None      # a theme made by hand neither

def test_a_plan_needs_the_same_checks_as_a_day(client, riya, admin, monkeypatch):
    uid = _state("TN"); _save(); _on(monkeypatch, "festivalPlans", "festivalRaji", "festivalNotice", "push"); t = _at(monkeypatch, "2027-03-03" + NINE); H = X.HOUR
    with SessionLocal() as db: a = db.scalar(select(M.User).where(M.User.email == "admin@vibeloop.app")) or db.scalar(select(M.User).where(M.User.role == "owner")); aid, was = a.id, a.role; r = _riya(db); wr = r.role; a.role = r.role = "super_admin"; db.commit()
    try:
        w = _put(client, admin, id="holi", startAt=t - H, endAt=t + 9 * H)[0]; assert w["by"] and "by2" not in w and w["ready"] is False and _now()["now"] is None; assert client.post("/admin/festivals/plans", headers=admin, json={"k": w["k"]}).status_code == 422
        assert "plan:" + w["k"] in {n["key"] for n in client.get("/admin/festivals/more", headers=admin).json()["near"]}
        two = client.post("/admin/festivals/plans", headers=riya, json={"k": w["k"]}).json()["plans"][0]; assert two["ready"] and two["by2"] != two["by"]; n = _now()["now"]; assert n["id"] == "holi" and n["main"] is False and "raji" not in n      # a look on another day: RAJI greets nobody
        _state("TN")
        c = _put(client, admin, id="christmas", startAt=t - H, endAt=t + 9 * H, states=["TN"]); assert next(x for x in c if x["id"] == "christmas")["ready"] and _now()["now"]["id"] == "christmas"      # a fixed day nobody doubts: one person
    finally:
        with SessionLocal() as db: db.get(M.User, aid).role = was; _riya(db).role = wr; db.commit()
    with SessionLocal() as db:
        v_ = F.pack(db); assert X.planned({**v_, "h": "", "off": ["christmas", "holi"]}, {}, "TN", None, t) is None      # stopped by staff: a plan does not bring it back
        hand = {**v_, "h": "", "looked": ["onam"], "hand": {"id": "onam", "date": "2027-03-03"}}; u = _riya(db); assert X.greeting(hand, {}, u, D(2027, 3, 3)) is None and not X.kept_today(hand, D(2027, 3, 3)) and F.person(hand, {}, "KL", D(2027, 3, 3))["main"] is False
        own = {**v_, "h": "", "looked": ["pongal"], "hand": {"id": "pongal", "date": "2027-01-15"}}; assert X.greeting(own, {}, u, D(2027, 1, 15))["id"] == "pongal"; db.add(M.PushToken(token="ExponentPushToken[fest2]", user_id=uid, platform="android", provider="expo")); db.commit(); assert X.tell(db) == 0      # no festival today: nobody is looked at
    _at(monkeypatch, "2028-03-03" + NINE); t = F.ms(D(2028, 12, 25)); _put(client, admin, id="christmas", startAt=t - H, endAt=t + H); _at(monkeypatch, "2028-12-25T00:30:00"); assert _now()["now"]["main"] and _now()["now"]["raji"]      # on its own day it is the festival

def test_two_plans_at_one_time_have_one_rule(client, riya, admin, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch, "festivalPlans"); t = _at(monkeypatch, "2027-03-03T10:00:00"); H = X.HOUR; go = lambda i, a, z, **k: _put(client, admin, id=i, startAt=t + a * H, endAt=t + z * H, **k)      # noqa: E731
    go("christmas", -1, 8); go("holi", 2, 4, states=["TN"]); go("onam", 3, 10); f = _now(); assert _ids(f) == [("christmas", t - H, t + 2 * H), ("holi", t + 2 * H, t + 4 * H)]      # what the phone was told ...
    for h, i in ((2.5, "holi"), (3.5, "holi"), (4.5, "onam"), (9, "onam")): _at(monkeypatch, "2027-03-03T10:00:00"); monkeypatch.setattr(M, "now_ms", lambda h=h: t + int(h * H)); assert _now()["now"]["id"] == i, h      # ... is what the server says then: the narrower, then the later; afterwards the other is back
    monkeypatch.setattr(M, "now_ms", lambda: t + int(2.5 * H)); n = _now(); assert n["next"]["id"] == "onam" and n["next"]["startAt"] == n["now"]["endAt"] == t + 4 * H

def test_a_planned_look_starts_and_ends_by_itself(client, riya, admin, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch, "festivalPlans"); t = _at(monkeypatch, "2027-03-03T10:00:00"); H = X.HOUR; put = lambda **k: client.put("/admin/festivals/plans", headers=admin, json={"id": "holi", "startAt": t + H, "endAt": t + 3 * H, **k})      # noqa: E731
    assert put().status_code == 409; _seen("holi"); assert put(endAt=t).status_code == 422 and put(id="muharram").status_code == 422 and put(states=["ZZ"]).status_code == 422 and client.put("/admin/festivals/plans", headers=riya, json={"id": "holi", "startAt": t, "endAt": t + H}).status_code == 403
    k = put().json()["plans"][0]["k"]; f = _now(); assert f["now"] is None and f["next"]["id"] == "holi" and f["next"]["startAt"] == t + H and f["next"]["endAt"] == t + 3 * H
    _at(monkeypatch, "2027-03-03T11:30:00"); f = _now(); assert f["now"]["id"] == "holi" and f["now"]["endAt"] == t + 3 * H; _at(monkeypatch, "2027-03-03T13:00:00"); assert _now()["now"] is None
    _at(monkeypatch, "2027-03-03T11:30:00"); put(k=k, states=["KL"]); assert _now()["now"] is None; put(k=k, states=["TN"], langs=["ta"]); assert _now()["now"] is None; put(k=k, langs=["en"]); assert _now()["now"]["id"] == "holi"; put(k=k, newDays=7)
    with SessionLocal() as db: u = _riya(db); was = u.created_at; u.created_at = M.now_ms() - 30 * F.DAY; db.commit()
    assert _now()["now"] is None
    with SessionLocal() as db: _riya(db).created_at = M.now_ms() - F.DAY; db.commit()
    assert _now()["now"]["id"] == "holi"
    with SessionLocal() as db: _riya(db).created_at = was; db.commit()
    t = _at(monkeypatch, "2028-01-30T10:00:00"); assert put(k=k, startAt=t - H, endAt=t + H).status_code == 200 and _now()["now"] is None      # Martyrs' Day
    assert client.request("DELETE", "/admin/festivals/plans", headers=admin, json={"k": k}).json()["plans"] == []; assert "newDays" in X.Plan.model_fields and not {"community", "gender", "age", "religion"} & set(X.Plan.model_fields)

def test_a_changed_look_waits_until_somebody_looked_again(client, riya, admin, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch, "festivalPlans"); t = _at(monkeypatch, "2027-03-03T10:00:00"); p = _put(client, admin, id="holi", startAt=t - X.HOUR, endAt=t + X.HOUR)[0]; assert p["looked"] and _now()["now"]["id"] == "holi"
    assert client.put("/admin/festivals", headers=admin, json={"over": {"holi": {"fall": ""}}}).status_code == 200; m = client.get("/admin/festivals/more", headers=admin).json(); assert m["plans"][0]["looked"] is False and ("plan:" + p["k"], "look") in {(n["key"], n["why"]) for n in m["near"]} and _now()["now"] is None
    _seen("holi"); assert _now()["now"]["fall"] == ""; assert client.put("/admin/festivals", headers=admin, json={"stop": True}).status_code == 200 and _now()["now"] is None

def test_a_district_day_shows_only_to_who_chose_it(client, riya, admin, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch, "festivalDistricts"); _at(monkeypatch, "2027-05-10T10:00:00"); day = {"name": "Ooty Flower Show", "like": "pongal", "date": "2027-05-10", "state": "TN", "districts": ["Nilgiris"], "source": "The district's own notice"}
    assert client.post("/admin/festivals/local", headers=admin, json={**day, "districts": []}).status_code == 422 and client.post("/admin/festivals/local", headers=admin, json={**day, "like": "muharram"}).status_code == 422
    r = client.post("/admin/festivals/local", headers=admin, json=day).json()["local"][0]; assert r["by"] == r["by2"] and r["alone"]; assert _now()["now"] is None
    me = client.put("/me/festivals", headers=riya, json={"district": "Nilgiris"}).json(); assert me["now"]["name"] == "Ooty Flower Show" and me["now"]["greet"] == "Ooty Flower Show" and "own" not in me["now"] and me["items"][0]["local"] and client.put("/me/festivals", headers=riya, json={"district": "Salem"}).json()["now"] is None
    assert X.local({"local": [{**r, "by2": None}]}, {"district": "Nilgiris"}, D(2027, 5, 10), "TN") == []      # one person is not enough
    assert client.request("DELETE", "/admin/festivals/local", headers=admin, json={"k": r["k"]}).json()["local"] == []

def _local(**k): return {"k": "ab12", "name": "River Fair", "like": "pongal", "date": "2027-01-15", "state": "UP", "districts": ["Pratapgarh"], "source": "x", "by": "a", "by2": "b", **k}
def test_a_district_adds_and_takes_nothing_away(client, riya, monkeypatch):
    """Pratapgarh is in Uttar Pradesh and in Rajasthan; the day of one is not the day of the other."""
    _state("UP"); _save(local=[_local()], dates=[*v(("pongal", "2027-01-15", []), ("diwali", "2027-10-29", []))["dates"]]); _on(monkeypatch); _at(monkeypatch, "2027-01-15" + NINE); put = lambda **k: client.put("/me/festivals", headers=riya, json=k).json()      # noqa: E731
    me = put(district="Pratapgarh"); assert me["now"] is None and not any(x.get("local") for x in me["items"]); _on(monkeypatch, "festivalDistricts")      # OFF: what was chosen counts for nothing
    me = put(district="Pratapgarh", districtState="RJ"); assert me["now"] is None and me["mine"]["districtState"] == "RJ" and not any(x.get("local") for x in me["items"])
    me = put(district="Pratapgarh"); n = me["now"]; assert me["mine"]["districtState"] == "UP" and n["id"] == "local:ab12" and n["local"] and n["name"] == "River Fair" and n["pic"].endswith("pongal.webp"); assert client.put("/me/festivals", headers=riya, json={"district": "X", "districtState": "ZZ"}).status_code == 422
    assert client.post("/me/festivals/used", headers=riya, json={"id": "local:ab12", "what": "poster"}).status_code == 200 and client.get("/me/festivals/words?id=local:ab12", headers=riya).status_code == 404
    me = put(hide=["local:ab12"]); assert me["now"] is None and next(x for x in me["items"] if x.get("local"))["hidden"]; assert client.put("/me/festivals", headers=riya, json={"hide": ["local:../x"]}).status_code == 422
    assert "districtState" not in put(district=None, hide=[])["mine"]
    p = {**v(("pongal", "2027-01-15", []), ("diwali", "2027-01-15", [])), "local": [_local(state="TN", districts=["Salem"])]}; d = D(2027, 1, 15); c = {"district": "Salem", "districtState": "TN"}; f = F.person(p, c, "TN", d, X.local(p, c, d, "TN")); assert f["id"] == "pongal" and {"Diwali", "River Fair"} <= set(f["also"])      # same look, both there: the state's festival leads
    assert F.person(p, {**c, "hide": ["pongal", "diwali"]}, "TN", d, X.local(p, c, d, "TN"))["id"] == "local:ab12"

def test_only_days_that_are_over_make_room(client, admin, monkeypatch):
    _at(monkeypatch, "2027-05-10T10:00:00"); day = {"name": "Ooty Flower Show", "like": "pongal", "date": "2028-05-10", "state": "TN", "districts": ["Nilgiris"], "source": "The district's own notice"}; go = lambda: client.post("/admin/festivals/local", headers=admin, json=day)      # noqa: E731
    _save(local=[_local(k=f"{i:x}", date="2027-05-01" if i < 5 else "2027-06-01") for i in range(300)]); r = go(); assert r.status_code == 200 and len(r.json()["local"]) == 300 and sum(x["date"] == "2027-06-01" for x in r.json()["local"]) == 295
    _save(local=[_local(k=f"{i:x}", date="2027-06-01") for i in range(300)]); assert go().status_code == 409

def test_the_clock_tries_again_until_the_evening(client, riya, monkeypatch):
    uid = _state("TN"); _on(monkeypatch, "festivalNotice", "push"); _save(dates=[]); _at(monkeypatch, "2027-01-15" + NINE); got = lambda db: db.scalars(select(M.Notice).where(M.Notice.kind == "festival", M.Notice.user_id == uid)).all()      # noqa: E731
    with SessionLocal() as db:
        db.add(M.PushToken(token="ExponentPushToken[fest3]", user_id=uid, platform="android", provider="expo")); u = _riya(db); u.settings = {**(u.settings or {}), "quietHours": {"on": True, "from": 0, "to": 11}}; db.commit(); X.turn(db); assert not got(db)
    _save()      # the day is confirmed at half past nine; this person sleeps until eleven
    with SessionLocal() as db:
        from app import realtime; asked = []; real = realtime.feature; monkeypatch.setattr(realtime, "feature", lambda db, u, k, side=None: asked.append(k) or real(db, u, k, side))      # that one counts a use
        _at(monkeypatch, "2027-01-15T10:00:00"); X.turn(db); assert not got(db); _at(monkeypatch, "2027-01-15T10:10:00"); X.turn(db); assert not got(db)
        for h in ("11:30", "12:30", "19:00"): _at(monkeypatch, f"2027-01-15T{h}:00"); X.turn(db); assert len(got(db)) == 1, h
        assert not {"festivalNotice", "festivalLooks"} & set(asked)

def test_the_clock_reads_nobody_while_it_is_on_for_nobody(client, admin, monkeypatch):
    from app.access import AccessGrant as G
    with SessionLocal() as db:
        k = "festivalNotice"; meta = {}; monkeypatch.setattr(R, "meta_cached", lambda *a: meta); assert not X._somewhere(db, k)
        for m, on in (({"layers": {"base": {"features": {k: False}}}}, False), ({"layers": {"state:tn": {"features": {k: True}}}}, True), ({"schedules": [{"feature": k, "on": True}]}, True), ({"schedules": [{"feature": k, "on": False}]}, False), ({"rollouts": {k: {"pct": 5}}}, True)): meta.clear(); meta.update(m); assert X._somewhere(db, k) is on, m
        meta.clear(); g = G(subject="user", subject_id="u1", feature=k, model="free", start_at=0, reason="test", by_admin="t"); db.add(g); db.flush(); assert X._somewhere(db, k); g.model = "denied"; db.flush(); assert not X._somewhere(db, k); db.rollback()

def test_reminders_wait_for_somebody_with_the_switch(client, admin, monkeypatch):
    _on(monkeypatch); _save(dates=[], fixed={}); _at(monkeypatch, "2027-01-07T10:30:00")
    with SessionLocal() as db:
        assert X.remind(db) == -1 and not db.get(M.KV, (F.NS, "remind")); monkeypatch.setattr(X, "_somewhere", lambda db, k: k == "festivalRemind"); X.turn(db); assert not db.get(M.KV, (F.NS, "reminded"))
        db.info.clear(); _on(monkeypatch, "festivalRemind"); X.turn(db); assert db.get(M.KV, (F.NS, "reminded")) and db.scalar(select(M.Notice.id).where(M.Notice.title.like("%festival day%")))

def test_raji_says_one_line_and_pages_move_only_when_on(client, riya, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch); _at(monkeypatch, "2027-01-15" + NINE); n = _now()["now"]; assert "raji" not in n and "move" not in n
    _on(monkeypatch, "festivalRaji", "festivalMotion"); n = _now()["now"]; assert n["raji"] is True and n["move"] in X.MOVES.values(); assert "raji" not in client.put("/me/festivals", headers=riya, json={"raji": False}).json()["now"]
    assert client.put("/me/festivals", headers=riya, json={"raji": None}).json()["now"]["raji"]

def test_raji_writes_with_the_festival_as_a_fact(client, riya, monkeypatch):
    _state("KL"); _save(dates=[{"id": "onam", "date": "2027-09-12", "states": [], "by": "a", "by2": "b", "at": 1, "source": "x"}]); _on(monkeypatch, "festivalMaker", "rji", "rjiChat"); _at(monkeypatch, "2027-09-01" + NINE)
    from app import rji_ai, rji_content; seen = []; monkeypatch.setattr(rji_ai, "gate", lambda *a, **k: {"tier": "free"}); monkeypatch.setattr(rji_content, "_lang_for", lambda *a: "en")
    monkeypatch.setattr(rji_content, "draft", lambda db, u, tier, kind, idea, lang, how="": seen.append((kind, idea, how)) or {"text": "x", "source": "rules", "model": None}); do = lambda k, i="onam", **b: client.post("/me/festivals/make", headers=riya, json={"id": i, "kind": k, **b})      # noqa: E731
    assert "Onam" in do("post", about="my shop is open").json()["text"] and "12 September" in seen[0][1] and "Kerala" in seen[0][1] and "my shop is open" in seen[0][1]
    c = do("carousel").json(); assert c["text"].startswith("1. ") and "carousel" in seen[1][2] and "Nothing is posted" in c["note"]; assert "-->" in do("subtitles").json()["text"] and do("hashtags").json()["text"].startswith("#Onam") and do("reel").json()["text"]
    r = do("carousel").json(); assert r["aiMade"] and r["lang"] == "en" and r["left"] == ""
    assert do("post", "muharram").status_code == 404 and do("post", "bank-closing").status_code == 404 and do("video").status_code == 422
    with SessionLocal() as db: assert not db.scalar(select(M.Post).where(M.Post.text.like("%Happy Onam%")))

def test_drafts_in_another_language_use_only_an_approved_greeting(client, riya, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch, "festivalMaker", "rji", "rjiChat"); _at(monkeypatch, "2027-01-10" + NINE); from app import rji_ai, rji_content; ideas = []; said = {"source": "model", "text": "Vanakkam"}; ta = F.book()["by"]["pongal"]["greet"]["ta"]; en = F.book()["by"]["pongal"]["greet"]["en"]
    monkeypatch.setattr(rji_ai, "gate", lambda *a, **k: {"tier": "free"}); monkeypatch.setattr(rji_content, "draft", lambda db, u, tier, kind, idea, lang, how="": ideas.append(idea) or {"model": None, **said}); do = lambda k="post": client.post("/me/festivals/make", headers=riya, json={"id": "pongal", "kind": k, "lang": "ta"}).json()      # noqa: E731
    r = do(); assert r["lang"] == "ta" and r["left"] == "greeting" and r["aiMade"] and ta not in ideas[-1] and en not in ideas[-1] and "no greeting" in ideas[-1] and "nobody has approved" in r["note"]
    said["source"] = "rules"; r = do("carousel"); assert r["lang"] == "en" and r["left"] == "lang" and en in r["text"] and "this is English" in r["note"]
    _save(okay={"pongal|ta": {"by": "a"}, "text:creator|ta": {"by": "a"}}); said["source"] = "model"; r = do(); assert ta in ideas[-1] and en not in ideas[-1] and r["text"].startswith(ta) and r["left"] == ""; said["source"] = "rules"; r = do(); assert r["lang"] == "ta" and ta in r["text"] and r["left"] == ""

def test_the_website_and_the_admin_have_a_light_touch(client, admin, monkeypatch):
    _save(); _on(monkeypatch, "festivalSite", "festivalAdmin"); _at(monkeypatch, "2027-01-26" + NINE)
    c = client.get("/public/festival"); assert "max-age=60" in c.headers["cache-control"]; from app.ratelimit import IP_LIMITS; assert IP_LIMITS["public_festival"]; s = c.json(); assert s["id"] == "republic-day" and s["pic"].endswith("republic-day.webp") and re.match(r"^#[0-9a-f]{6}$", s["accent"]) and set(s) == {"on", "id", "name", "line", "accent", "ink", "pic", "endAt"} and client.get("/admin/festivals/today", headers=admin).json()["id"] == "republic-day"
    _at(monkeypatch, "2027-01-15" + NINE); assert client.get("/public/festival").json() == {"on": False}; _at(monkeypatch, "2027-01-30" + NINE); assert client.get("/public/festival").json() == {"on": False} and client.get("/admin/festivals/today", headers=admin).json() == {"on": False}

def test_checks_have_the_one_shape(client, admin, monkeypatch):
    _save(); _at(monkeypatch, "2027-01-02" + NINE); c = client.get("/admin/festivals/checks?id=pongal", headers=admin).json()["checks"]; assert all(set(x) == {"key", "ok", "says"} for x in c) and {x["key"] for x in c} >= {"day", "colours", "effect", "words"} and next(x for x in c if x["key"] == "day")["ok"]
    assert not next(x for x in client.get("/admin/festivals/checks?id=eid-al-fitr", headers=admin).json()["checks"] if x["key"] == "day")["ok"]

def test_a_long_talk_comes_in_parts_and_makes_nothing_up(client, riya, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch, "festivalMaker", "rji", "rjiChat"); _at(monkeypatch, "2027-01-10" + NINE); from app import rji_ai, rji_content; how_ = []; ideas = []; said = {"source": "rules", "text": "x"}
    monkeypatch.setattr(rji_ai, "gate", lambda *a, **k: {"tier": "free"}); monkeypatch.setattr(rji_content, "_lang_for", lambda db, u, t, lang: lang or "en"); monkeypatch.setattr(rji_content, "draft", lambda db, u, tier, kind, idea, lang, how="": (how_.append(how), ideas.append(idea)) and {"model": None, **said})
    do = lambda **b: client.post("/me/festivals/make", headers=riya, json={"id": "pongal", "kind": "long", **b})      # noqa: E731
    r = [do(seconds=600, part=n).json() for n in range(1, 6)]; assert all(x["parts"] == 5 and x["part"] == i + 1 and x["seconds"] == 120 for i, x in enumerate(r)) and F.book()["by"]["pongal"]["greet"]["en"] in r[0]["text"] and r[4]["text"].endswith("below.") and all("[" in x["text"] for x in r) and "greet, say" in how_[0] and "Do not greet again" in how_[2] and "friendly question" in how_[4]
    assert F.book()["by"]["pongal"]["greet"]["en"] in ideas[0] and F.book()["by"]["pongal"]["greet"]["en"] not in ideas[1]
    assert do(seconds=601).status_code == 422 and do(seconds=180, part=3).status_code == 422 and do(kind="reel", seconds=300).status_code == 422 and do(kind="post", part=2).status_code == 422 and do(kind="reel", seconds=180).status_code == 200 and "parts" not in do(kind="post").json()
    said.update(source="model", text=("Welcome! " + "One warm sentence. " * 100)[:1500]); t = do(seconds=300).json()["text"]; assert t.endswith("sentence.") and len(t) < 1500
    ta = [do(seconds=300, part=n, lang="ta").json()["left"] for n in (1, 2)]; assert ta == ["greeting", ""]
