"""Account notices: off says nothing, staff's words and ways count, e-mail only to a proved address, and a group's kind is its admins' word."""
import pytest
import os
from sqlalchemy import select
from app import account_notices as A, models as M, pay_notices as P
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "accountNotices", True)
    yield
    with SessionLocal() as db:
        for r in db.scalars(select(M.KV).where(M.KV.ns == P.NS, M.KV.key.startswith("acc_"))): db.delete(r)
        if r := db.get(M.KV, ("appcfg", A.CFG)): db.delete(r)
        db.commit()


def _last(db): return db.scalar(select(M.Notice).where(M.Notice.user_id == "u1", M.Notice.kind == "account").order_by(M.Notice.at.desc(), M.Notice.id.desc()).limit(1))
def _mails(db): return [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == P.NS, M.KV.key.startswith("acc_")))]


def test_off_says_nothing(client):
    with SessionLocal() as db: assert BASE["features"]["accountNotices"] is False and A.told(db, "u1", "account.back") is False


def test_every_kind_has_words():
    from app.notice_words import WORDS
    assert set(A.KINDS) <= set(WORDS)


def test_words_ways_and_mail(client, admin, riya, on, monkeypatch):
    with SessionLocal() as db:
        monkeypatch.setattr("app.signup_proof.says_proved", lambda db, u: False); assert A.told(db, "u1", "benefit.on", name="Gold", until="Until 3 May"); db.commit(); assert _last(db).title == "Gold is on for your account" and not _mails(db)
    assert client.get("/admin/notice-ways", headers=riya).status_code in (401, 403)
    put = lambda **b: client.put("/admin/notice-ways", headers=admin, json={"push": True, "mail": True, "reason": "a test", **b})
    assert put(key="coupon.on").status_code == 422 and put(key="nothing").status_code == 404 and put(key="benefit.on", push=False).status_code == 200
    with SessionLocal() as db:
        monkeypatch.setattr("app.signup_proof.says_proved", lambda db, u: True); A.told(db, "u1", "benefit.on", name="Gold", until="", once="g1"); assert A.told(db, "u1", "benefit.on", name="Gold", until="", once="g1") is False; db.commit()
        assert _last(db).params.get("noPush") is True and [m["title"] for m in _mails(db)] == ["Gold is on for your account"]
        sent = []; monkeypatch.setattr("app.providers.smtp.config", lambda db: {"host": "x"}); monkeypatch.setattr("app.v2common.real_email", lambda e: "a@b.test")
        n = P.send_due(db, post=lambda cfg, **k: sent.append(k) or {"ok": True})
        assert n == 1 and "Gold" in sent[0]["subject"] and not _mails(db)


def test_a_groups_kind(client, riya, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db: db.merge(M.Conv(id="cv_kind", title="Home", group=True, members=["usr_riya", "u1"], created_by="usr_riya", state={})); db.commit()
    try:
        assert client.patch("/conv/cv_kind/group", headers=riya, json={"kind": "family"}).status_code == 403
        monkeypatch.setitem(BASE["features"], "groupKinds", True); assert client.patch("/conv/cv_kind/group", headers=riya, json={"kind": "family"}).json()["kind"] == "family" and client.patch("/conv/cv_kind/group", headers=riya, json={"kind": "secret"}).status_code == 422
        assert "kind" not in client.patch("/conv/cv_kind/group", headers=riya, json={"kind": ""}).json()
    finally:
        with SessionLocal() as db:
            for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == "cv_kind")): db.delete(m)
            db.flush(); db.delete(db.get(M.Conv, "cv_kind")); db.commit()


def test_who_may_make_groups(client, monkeypatch):
    from fastapi import HTTPException
    from app import group_kinds as G
    with SessionLocal() as db:
        u = db.get(M.User, "u1"); G.may_make(db, u)      # everyone is the start
        monkeypatch.setattr("app.user_app.setting", lambda db, k, u=None: "adults"); monkeypatch.setattr("app.adult.is_known_adult", lambda u: False)
        with pytest.raises(HTTPException): G.may_make(db, u)


def test_group_kinds_switch_is_there_from_the_start():
    """It was registered only when somebody opened a group, so staff could not find it after a start of the server."""
    src = open(os.path.join(os.path.dirname(__file__), "..", "app", "main.py")).read()
    assert "import account_notices, family_people, group_kinds;" in src
