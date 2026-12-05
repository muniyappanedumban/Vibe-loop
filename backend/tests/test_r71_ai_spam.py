"""R71 spam/scam on Glow comments: rules name reasons; ordinary Indian comments pass; model learns from reports; ON → the author's hold."""
from app import config, ai, ai_spam as S
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def test_rules():
    for ok in ("Super video anna! 🔥", "Where is this place? Looks like Ooty", "Happy birthday Kavya", "Learning a lot from this, thanks"):
        assert S.rule({"text": ok})["score"] < S.BAR, ok
    r = S.rule({"text": "Earn 5000 daily! Investment plan guaranteed returns, join t.me/xyz or call 9876543210"})
    assert r["score"] >= S.BAR and "a chat or short link" in r["why"]


def test_model_learns_and_passes_gate():
    import random
    rnd = random.Random(3)
    good_t = ["nice video", "super anna", "beautiful place", "love this song", "congrats", "well done", "so cute", "amazing work"]
    bad_t = ["win cash prize click", "crypto signal group join", "cheap followers buy now", "loan approved instantly apply", "betting tips paid group"]
    rows = [{"source": "glow_comment", "x": S._x(rnd.choice(good_t) + " " + rnd.choice(good_t)), "y": 0} for _ in range(200)] + \
           [{"source": "glow_comment", "x": S._x(rnd.choice(bad_t) + " " + rnd.choice(bad_t)), "y": 1} for _ in range(200)]
    rnd.shuffle(rows); blob = S.NB.train(rows[:320])
    assert S.score(blob, rows[320:]) >= 0.7 and S.predict(blob, {"text": "crypto signal group join"})["score"] >= S.BAR


def test_hush_rows_never_train():
    import pytest
    with pytest.raises(ai.HushLeak): ai.no_hush([{"source": "chat", "x": {}, "y": 1}])


def test_off_nothing_on_held_for_author_and_a_broken_check_never_blocks(client, riya, monkeypatch):
    from tests.conftest import login
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    other = login(client, "u2@demo.vibeloop.app")
    with SessionLocal() as db:
        db.merge(M.Post(id="p-spam1", author_id="usr_riya", kind="text", text="hello")); db.commit()
    scam = "Earn 5000 daily, investment plan, join t.me/abc"
    r = client.post("/posts/p-spam1/comments", headers=other, json={"text": scam}); assert r.status_code == 200 and r.json()["held"] is False   # OFF
    monkeypatch.setitem(BASE["features"], "ai_spam", True)
    r = client.post("/posts/p-spam1/comments", headers=other, json={"text": scam}).json()
    assert r["held"] is False      # "the writer isn't told" (module docstring)
    with SessionLocal() as db: assert db.get(M.Comment, r["comment"]["id"]).held is True      # but it waits for the author
    assert client.post("/posts/p-spam1/comments", headers=other, json={"text": "Super video!"}).json()["held"] is False
    def boom(*a, **k): raise RuntimeError("down")
    monkeypatch.setattr(S.ai, "answer", boom)
    assert client.post("/posts/p-spam1/comments", headers=other, json={"text": scam}).status_code == 200
    with SessionLocal() as db:
        db.query(M.Comment).filter(M.Comment.post_id == "p-spam1").delete(); db.query(M.Post).filter(M.Post.id == "p-spam1").delete(); db.commit()


def test_builder_runs_and_takes_reported_comments(client, riya):
    with SessionLocal() as db:
        db.merge(M.Post(id="p-spam2", author_id="usr_riya", kind="text", text="x", audience="public"))
        db.merge(M.Post(id="p-spam3", author_id="usr_riya", kind="text", text="x", audience="circle"))
        db.flush()   # both posts are in before any comment (Postgres FK; p-spam3's comment came first before)
        db.merge(M.Comment(id="cm-circle", post_id="p-spam3", by="usr_riya", text="circle only words", at=1))
        db.add(M.Report(reporter_id="usr_riya", target="comment:cm-okx", reason="spam", reason_code="spam", status="resolved"))
        db.merge(M.Comment(id="cm-spamx", post_id="p-spam2", by="usr_riya", text="buy followers t.me/x", at=1))
        db.merge(M.Comment(id="cm-okx", post_id="p-spam2", by="usr_riya", text="nice one", at=1))
        db.add(M.Report(reporter_id="usr_riya", target="comment:cm-spamx", reason="spam", reason_code="spam", status="removed")); db.commit()
        tr, held = S.build(db); rows = tr + held
        got = {r["x"]["name"]: r["y"] for r in rows}
        assert got.get("buy followers t.me/x") == 1 and "circle only words" not in got and got.get("nice one") != 1   # "resolved" isn't upheld
        db.query(M.Report).filter(M.Report.target.in_(["comment:cm-spamx", "comment:cm-okx"])).delete(synchronize_session=False); db.query(M.Comment).filter(M.Comment.post_id == "p-spam2").delete()
        db.query(M.Comment).filter(M.Comment.post_id == "p-spam3").delete(); db.query(M.Post).filter(M.Post.id.in_(["p-spam2", "p-spam3"])).delete(synchronize_session=False); db.commit()
