"""R71 platform: candidate → gate (floor, ≥ live, <10 ms, <5 MB) → activate (one active per name+mode, audited) → rollback; OFF or broken →
rule path; a Hush row stops a build. Uses a toy model registered only in this test."""
import json
import pytest
from fastapi import HTTPException
from app import ai, config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M

ROWS = [{"x": "free money click", "y": 1, "source": "post"}, {"x": "hello friend", "y": 0, "source": "post"}]


def toy(name="toy", score=0.9, rows=None):
    ai.register(ai.Spec(name=name, modes=("glow",), floor=0.5, rule=lambda x: "rule",
                        build=lambda db: (rows or ROWS, rows or ROWS), train=lambda rows: json.dumps({"s": score}).encode(),
                        predict=lambda b, x: "model" if json.loads(b)["s"] else "model", score=lambda b, held: json.loads(b)["s"]))


@pytest.fixture(autouse=True)
def fresh(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); ai._cache.clear()


def test_off_answers_with_the_rule_and_a_broken_blob_falls_back(client):
    toy()
    with SessionLocal() as db:
        assert ai.answer(db, "toy", "glow", "x") == "rule"                         # OFF by default
        assert ai.answer(db, "toy", "glow", "x", blob=b"not json") == "rule"       # broken → rule, no 500


def test_gate_activate_one_active_and_rollback(client, admin, monkeypatch):
    toy(score=0.9)
    with SessionLocal() as db: v1 = ai.train_candidate(db, "toy", "glow")
    assert client.post("/admin/ai/models/toy/versions/1/activate", headers=admin, json={"reason": "first one"}).json()["status"] == "active"
    toy(score=0.7)
    with SessionLocal() as db: ai.train_candidate(db, "toy", "glow")
    r = client.post("/admin/ai/models/toy/versions/2/activate", headers=admin, json={"reason": "worse one"}); assert r.status_code == 409   # under the live score
    toy(score=0.95)
    with SessionLocal() as db: ai.train_candidate(db, "toy", "glow")
    assert client.post("/admin/ai/models/toy/versions/3/activate", headers=admin, json={"reason": "better one"}).status_code == 200
    with SessionLocal() as db:
        from sqlalchemy import select
        assert [m.version for m in db.scalars(select(M.AiModel).where(M.AiModel.name == "toy", M.AiModel.status == "active"))] == [3]
    monkeypatch.setitem(BASE["features"], "ai_toy", True)
    with SessionLocal() as db: assert ai.answer(db, "toy", "glow", "x") == "model"
    assert client.post("/admin/ai/models/toy/rollback?mode=glow", headers=admin, json={"reason": "undo please"}).json()["version"] == 1   # v3 was trained while v1 was live


def test_a_hush_row_stops_the_build(client, admin):
    toy(name="toyleak", rows=[*ROWS, {"x": "secret hush message", "y": 0, "source": "chat", "module": "hush"}])
    r = client.post("/admin/ai/models/toyleak/train", headers=admin, json={"mode": "glow"})
    assert r.status_code == 409
    with SessionLocal() as db:
        from sqlalchemy import select
        assert not db.scalars(select(M.AiModel).where(M.AiModel.name == "toyleak")).all()


def test_too_big_is_refused(client):
    ai.register(ai.Spec(name="toybig", modes=("glow",), floor=0.0, rule=lambda x: 0, build=lambda db: (ROWS, ROWS),
                        train=lambda rows: b"x" * (5 * 1024 * 1024 + 1), predict=lambda b, x: 0, score=lambda b, h: 1.0))
    with SessionLocal() as db, pytest.raises(HTTPException): ai.train_candidate(db, "toybig", "glow")


def test_staff_only(client, riya):
    assert client.get("/admin/ai/models", headers=riya).status_code == 403


def test_both_and_one_mode_never_live_together(client):
    ai.register(ai.Spec(name="toymix", modes=("glow", "hush", "both"), floor=0.0, rule=lambda x: 0, build=lambda db: (ROWS, ROWS),
                        train=lambda rows: b"{}", predict=lambda b, x: 1, score=lambda b, h: 1.0))
    from sqlalchemy import select
    with SessionLocal() as db:
        g = ai.train_candidate(db, "toymix", "glow"); ai.activate(db, g, "t", "glow first")
        b = ai.train_candidate(db, "toymix", "both"); ai.activate(db, b, "t", "both now")
        live = {(m.mode, m.version) for m in db.scalars(select(M.AiModel).where(M.AiModel.name == "toymix", M.AiModel.status == "active"))}
        assert live == {("both", b.version)}
        h = ai.train_candidate(db, "toymix", "hush"); ai.activate(db, h, "t", "hush only")
        live = {m.mode for m in db.scalars(select(M.AiModel).where(M.AiModel.name == "toymix", M.AiModel.status == "active"))}
        assert live == {"hush"}                                                     # "both" retired
