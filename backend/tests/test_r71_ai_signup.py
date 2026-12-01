"""R71 sign-up model: OFF = nothing written; ON = above the bar → staff list only (never blocks); learns from staff decisions; gate."""
from app import config, ai, ai_signup as S
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def test_rules_name_their_reasons():
    assert S.rule({"handle": "priya_k", "name": "Priya"})["score"] == 0
    for ok in ({"handle": "karthikshankar", "name": "Elizabeth"}, {"handle": "learning_bettina", "name": "Earnest"}, {"handle": "arun_1995", "name": "Arun"}):
        assert S.rule(ok)["score"] < S.BAR, ok
    r = S.rule({"handle": "free_followers_83920471", "name": "Earn cash www.x.com"})
    assert r["score"] >= S.BAR and len(r["why"]) >= 3


def test_trains_small_scores_on_held_out_and_beats_the_floor():
    import random
    rnd = random.Random(7); names = ["priya", "arun", "kavya", "ravi", "meena", "suresh", "divya", "karthik", "anu", "vijay"]
    good = [{"source": "decision", "x": {"handle": f"{rnd.choice(names)}_{rnd.choice(names)}", "name": rnd.choice(names).title()}, "y": 0} for _ in range(200)]
    bad = [{"source": "decision", "x": {"handle": f"{rnd.choice(S.SPAMMY)}{rnd.randrange(10**6)}", "name": f"{rnd.choice(S.SPAMMY)} deals"}, "y": 1} for _ in range(200)]
    rows = good + bad; rnd.shuffle(rows)
    blob = S.train(rows[:320]); assert len(blob) < ai.MAX_BYTES
    assert S.score(blob, rows[320:]) >= 0.7
    assert S.predict(blob, {"handle": "casino_cash_99", "name": "Bet Offer"})["score"] >= S.BAR


def test_too_few_decisions_refuses_to_train():
    import pytest
    with pytest.raises(ValueError): S.train([{"source": "decision", "x": {"handle": "a", "name": "b"}, "y": 0}] * 50)


def test_off_writes_nothing_on_lists_for_staff_and_never_blocks(client, admin, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); h, n = u.handle, u.name
        u.handle, u.name = "free_cash_88123456", "Earn crypto www.x.com"; db.commit()
        S.assess(db, u); db.commit(); assert db.get(M.KV, (S.NS, u.id)) is None                     # OFF: nothing
        monkeypatch.setitem(BASE["features"], "ai_signup", True); db.info.clear()
        S.assess(db, u); db.commit(); assert db.get(M.KV, (S.NS, u.id)).value["state"] == "open"     # rules answer (no active model)
    assert client.get("/admin/signup/reviews", headers=riya).status_code == 403
    lst = client.get("/admin/signup/reviews", headers=admin).json(); assert lst[0]["userId"] == "usr_riya" and lst[0]["why"]
    assert client.post("/admin/signup/reviews/usr_riya", headers=admin, json={"outcome": "fine"}).status_code == 200
    assert client.get("/admin/signup/reviews", headers=admin).json() == []
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); assert u.suspended is False                                  # never decides
        u.handle, u.name = h, n; db.query(M.KV).filter(M.KV.ns == S.NS).delete(); db.commit()
    from app import erase_extra as E; assert S.NS in E.BY_PERSON


def test_signup_with_the_switch_on_lists_and_survives_a_broken_check(client, admin, monkeypatch):
    from tests.conftest import login  # noqa: F401
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "ai_signup", True)
    r = client.post("/auth/signup", json={"email": "spam1@b.co", "birthDate": "1995-05-05", "password": "Strong1pass", "name": "Free cash t.me/x", "handle": "free_cash_8812345"})
    assert r.status_code == 200, r.text
    assert any(x["handle"].lstrip("@") == "free_cash_8812345" for x in client.get("/admin/signup/reviews", headers=admin).json())
    def boom(*a, **k): raise RuntimeError("model store down")
    monkeypatch.setattr(S.ai, "answer", boom)
    r = client.post("/auth/signup", json={"email": "spam2@b.co", "birthDate": "1995-05-05", "password": "Strong1pass", "name": "Free cash", "handle": "free_cash_8812399"})
    assert r.status_code == 200, r.text                                                             # the sign-up still works
    with SessionLocal() as db:
        db.query(M.KV).filter(M.KV.ns == S.NS).delete(); db.commit()
