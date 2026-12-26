"""What stands on the festivals of the calendar (festival_more.py): each part has its own switch, all OFF; a quiet day and the person's own choice always win."""
import datetime as dt, re
import pytest
from sqlalchemy import select
from app import config_resolver as R, festival_looks as F, festival_more as X, models as M, push
from app.config_resolver import BASE
from app.db import SessionLocal
from pathlib import Path
from tests.test_festival_looks import FIX, _at, _clean, _on, _state, v      # noqa: F401
D = dt.date; NINE = "T09:30:00"
def _save(**k):
    with SessionLocal() as db: db.merge(M.KV(ns=F.NS, key="all", value={**v(("pongal", "2027-01-15", [])), **k})); db.commit()
def _riya(db): return db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app"))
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

def test_a_planned_look_starts_and_ends_by_itself(client, riya, admin, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch, "festivalPlans"); t = _at(monkeypatch, "2027-03-03T10:00:00"); H = X.HOUR; put = lambda **k: client.put("/admin/festivals/plans", headers=admin, json={"id": "holi", "startAt": t + H, "endAt": t + 3 * H, **k})      # noqa: E731
    assert put(endAt=t).status_code == 422 and put(id="muharram").status_code == 422 and put(states=["ZZ"]).status_code == 422 and client.put("/admin/festivals/plans", headers=riya, json={"id": "holi", "startAt": t, "endAt": t + H}).status_code == 403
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

def test_a_district_day_shows_only_to_who_chose_it(client, riya, admin, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch, "festivalDistricts"); _at(monkeypatch, "2027-05-10T10:00:00"); day = {"name": "Ooty Flower Show", "like": "pongal", "date": "2027-05-10", "state": "TN", "districts": ["Nilgiris"], "source": "The district's own notice"}
    assert client.post("/admin/festivals/local", headers=admin, json={**day, "districts": []}).status_code == 422 and client.post("/admin/festivals/local", headers=admin, json={**day, "like": "muharram"}).status_code == 422
    r = client.post("/admin/festivals/local", headers=admin, json=day).json()["local"][0]; assert r["by"] == r["by2"] and r["alone"]; assert _now()["now"] is None
    me = client.put("/me/festivals", headers=riya, json={"district": "Nilgiris"}).json(); assert me["now"]["name"] == "Ooty Flower Show" and me["now"]["greet"] == "Ooty Flower Show" and "own" not in me["now"] and me["items"][0]["local"] and client.put("/me/festivals", headers=riya, json={"district": "Salem"}).json()["now"] is None
    assert X.local({"local": [{**r, "by2": None}]}, {"district": "Nilgiris"}, D(2027, 5, 10)) == []      # one person is not enough
    assert client.request("DELETE", "/admin/festivals/local", headers=admin, json={"k": r["k"]}).json()["local"] == []

def test_raji_says_one_line_and_pages_move_only_when_on(client, riya, monkeypatch):
    _state("TN"); _save(); _on(monkeypatch); _at(monkeypatch, "2027-01-15" + NINE); n = _now()["now"]; assert "raji" not in n and "move" not in n
    _on(monkeypatch, "festivalRaji", "festivalMotion"); n = _now()["now"]; assert n["raji"] is True and n["move"] in X.MOVES.values(); assert "raji" not in client.put("/me/festivals", headers=riya, json={"raji": False}).json()["now"]
    assert client.put("/me/festivals", headers=riya, json={"raji": None}).json()["now"]["raji"]

def test_raji_writes_with_the_festival_as_a_fact(client, riya, monkeypatch):
    _state("KL"); _save(dates=[{"id": "onam", "date": "2027-09-12", "states": [], "by": "a", "by2": "b", "at": 1, "source": "x"}]); _on(monkeypatch, "festivalMaker"); _at(monkeypatch, "2027-09-01" + NINE)
    from app import rji_ai, rji_content; seen = []; monkeypatch.setattr(rji_ai, "gate", lambda *a, **k: {"tier": "free"}); monkeypatch.setattr(rji_content, "_lang_for", lambda *a: "en")
    monkeypatch.setattr(rji_content, "draft", lambda db, u, tier, kind, idea, lang, how="": seen.append((kind, idea, how)) or {"text": "x", "source": "rules", "model": None}); do = lambda k, i="onam", **b: client.post("/me/festivals/make", headers=riya, json={"id": i, "kind": k, **b})      # noqa: E731
    assert "Onam" in do("post", about="my shop is open").json()["text"] and "12 September" in seen[0][1] and "Kerala" in seen[0][1] and "my shop is open" in seen[0][1]
    c = do("carousel").json(); assert c["text"].startswith("1. ") and "carousel" in seen[1][2] and "Nothing is posted" in c["note"]; assert "-->" in do("subtitles").json()["text"] and do("hashtags").json()["text"].startswith("#Onam") and do("reel").json()["text"]
    assert do("post", "muharram").status_code == 404 and do("post", "bank-closing").status_code == 404 and do("video").status_code == 422
    with SessionLocal() as db: assert not db.scalar(select(M.Post).where(M.Post.text.like("%Happy Onam%")))

def test_the_website_and_the_admin_have_a_light_touch(client, admin, monkeypatch):
    _save(); _on(monkeypatch, "festivalSite", "festivalAdmin"); _at(monkeypatch, "2027-01-26" + NINE)
    s = client.get("/public/festival").json(); assert s["id"] == "republic-day" and s["pic"].endswith("republic-day.webp") and re.match(r"^#[0-9a-f]{6}$", s["accent"]) and set(s) == {"on", "id", "name", "line", "accent", "ink", "pic", "endAt"} and client.get("/admin/festivals/today", headers=admin).json()["id"] == "republic-day"
    _at(monkeypatch, "2027-01-15" + NINE); assert client.get("/public/festival").json() == {"on": False}; _at(monkeypatch, "2027-01-30" + NINE); assert client.get("/public/festival").json() == {"on": False} and client.get("/admin/festivals/today", headers=admin).json() == {"on": False}

def test_checks_have_the_one_shape(client, admin, monkeypatch):
    _save(); _at(monkeypatch, "2027-01-02" + NINE); c = client.get("/admin/festivals/checks?id=pongal", headers=admin).json()["checks"]; assert all(set(x) == {"key", "ok", "says"} for x in c) and {x["key"] for x in c} >= {"day", "colours", "effect", "words"} and next(x for x in c if x["key"] == "day")["ok"]
    assert not next(x for x in client.get("/admin/festivals/checks?id=eid-al-fitr", headers=admin).json()["checks"] if x["key"] == "day")["ok"]
