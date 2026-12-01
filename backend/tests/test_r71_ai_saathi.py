"""R71 Saathi: the Hinglish/Tanglish map, help-vocabulary-only learning, held-out gate, OFF = as before."""
from app import config, ai, ai_saathi as S
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def test_word_map():
    assert "refund" in S.expand("paisa wapas nahi aaya") and "forgot" in S.expand("password marandhuten")
    assert S.expand("hello") == "hello"


def test_learns_and_gate():
    rows = [{"source": "saathi_feedback", "w": ["refund", "payment"], "s": "refunds"} for _ in range(15)] + \
           [{"source": "saathi_feedback", "w": ["password", "forgot"], "s": "sign-in"} for _ in range(15)]
    blob = S.train(rows)
    p = S.predict(blob, {"w": ["refund"]}); assert max(p, key=p.get) == "refunds"
    assert S.score(blob, [{"w": ["forgot"], "s": "sign-in"}, {"w": ["payment"], "s": "refunds"}]) == 1.0
    import pytest
    with pytest.raises(ValueError): S.train(rows[:5])


def test_only_help_words_are_kept_and_only_while_on(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setattr(S, "vocab", lambda db: {"refund", "payment", "account"})
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        assert S.words_of(db, "Ravi Kumar 9876543210 paisa wapas") == ["payment", "refund"]      # no name, no number
        S.record(db, u, "c1", ["refund"], ["refunds"], True); db.commit(); assert db.get(M.KV, (S.NS, "learn")) is None   # OFF
        monkeypatch.setitem(BASE["features"], "ai_saathi", True); db.info.clear()
        S.record(db, u, "c1", ["refund"], ["refunds"], True); S.record(db, u, "c2", ["refund"], ["refunds"], False); db.commit()
        got = [r for side in ("learn", "test") if (k := db.get(M.KV, (S.NS, side))) for r in k.value["rows"]]
        assert [{k: r[k] for k in ("w", "s")} for r in got] == [{"w": ["refund"], "s": "refunds"}] and "usr_riya" not in str(got)   # unhelpful isn't learned
        for i in range(10): S.record(db, u, f"c{i + 10}", ["payment"], [f"s{i}"], True)
        db.commit()
        got = [r for side in ("learn", "test") if (k := db.get(M.KV, (S.NS, side))) for r in k.value["rows"]]
        assert len(got) <= S.PER_DAY and sum(1 for side in ("learn", "test") if (k := db.get(M.KV, (S.NS, side))) for _ in k.value["rows"]) <= 2 * S.PER_PERSON_KEEP
        db.query(M.KV).filter(M.KV.ns == S.NS).delete(); db.commit()
