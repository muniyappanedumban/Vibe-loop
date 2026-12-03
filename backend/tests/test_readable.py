"""Characters Postgres can't hold never reach it (app/readable.py)."""
import json
from sqlalchemy import text as sql
from app import models as M, readable as R
from app.db import SessionLocal
from tests.test_studio_jobs import fresh, media, on  # noqa: F401  (fresh: no cached config)


def test_what_is_replaced():
    assert R.text("ba\x00d") == "ba\ufffdd" and R.text("\ud83d") == "\ufffd" and R.text("\ud83d\ude00") == "\U0001f600"
    for same in ("", "plain", "é \U0001f600 हिन्दी", "\\u0000 typed"): assert R.text(same) == same and json.loads(R.dumps({"a": [same]})) == {"a": [same]}
    assert json.loads(R.dumps({"k\x00": ["a\x00", {"b": "\ude00"}], "n": 1.5, "t": None})) == {"k\ufffd": ["a\ufffd", {"b": "\ufffd"}], "n": 1.5, "t": None}
    assert json.loads(R.dumps(["\\ud83d\ude00"])) == ["\\ud83d\ufffd"]      # six typed letters, then half an emoji: together they look like a whole one
    assert R._row({"ids": ["a\x00", 1], "n": 2, "b": b"\x00"}) == {"ids": ["a\ufffd", 1], "n": 2, "b": b"\x00"}
    assert R.dumps({"a": "\U0001f600"}) == json.dumps({"a": "\U0001f600"})


def test_rows_joined_into_one_statement():
    """SQLAlchemy says executemany=True for them, with one set of values."""
    assert R.clean_all({"a__0": "x\x00", "a__1": "y"}) == {"a__0": "x\ufffd", "a__1": "y"} and R.clean_all(("x\x00", 1)) == ("x\ufffd", 1)
    assert R.clean_all([{"a": "x\x00"}, {"a": "y"}]) == [{"a": "x\ufffd"}, {"a": "y"}]
    from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine, insert
    e = R.guard(create_engine("sqlite://")); t = Table("t", MetaData(), Column("id", Integer, primary_key=True), Column("s", String)); t.create(e)
    with e.begin() as c: assert c.execute(insert(t).returning(t.c.s), [{"s": "a\x00"}, {"s": "b"}]).scalars().all() == ["a\ufffd", "b"]


def test_a_chat_message_is_saved(client, riya):
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "readable a\x00b"}); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert db.get(M.ChatMsg, r.json()["id"]).text == "readable a\ufffdb"


def test_a_search_for_it_finds_nothing(client, riya): assert client.get("/search/v3", headers=riya, params={"q": "a\x00b"}).status_code == 200


def test_a_studio_job_is_saved(client, riya, monkeypatch):
    on(monkeypatch)
    r = client.post("/studio/jobs", headers=riya, json={"type": "export", "src": media(), "quality": "720p", "format": "mp4", "title": "a\x00b", "text": "\x00"}); assert r.status_code == 200, r.text
    with SessionLocal() as db:
        k = db.get(M.KV, ("studiojob", r.json()["id"])); assert "\\u0000" not in json.dumps(k.value)
        assert db.execute(sql("SELECT value ->> 'owner' FROM kv WHERE ns = 'studiojob' AND key = :k"), {"k": k.key}).scalar() == "usr_riya"


def test_many_rows_at_once(client):
    ks = [f"rd{i}" for i in range(3)]
    try:
        with SessionLocal() as db:
            db.execute(M.KV.__table__.insert(), [{"ns": "rdtest", "key": k, "value": {"a": "x\x00"}} for k in ks]); db.commit()
            assert {r.value["a"] for r in db.query(M.KV).filter(M.KV.ns == "rdtest")} == {"x\ufffd"}
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "rdtest").delete(); db.commit()
