"""R71 abuse fold: whole-word lists in 3 languages, OFF = nothing, ON = folded for others (text kept), never for the writer."""
from app import config, ai_abuse as A
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def test_rules():
    for ok in ("Class video!", "Scunthorpe united", "Kill the lights and dance", "bcom student here", "mental health matters to me"):
        assert A.rule({"text": ok})["score"] < A.BAR, ok
    for ok in ("you idiot", "shut up lol", "bc traffic", "pagal ho kya 😂"):
        assert A.rule({"text": ok})["score"] < A.BAR, ok                     # one everyday rude word: banter, not folded
    for bad in ("you stupid idiot", "chutiya hai tu", "loosu naaye", "kys"):
        assert A.rule({"text": bad})["score"] >= A.BAR, bad


def test_fold_for_others_not_the_writer(client, riya, monkeypatch):
    from tests.conftest import login
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    two = login(client, "u2@demo.vibeloop.app")
    with SessionLocal() as db: db.merge(M.Post(id="p-ab1", author_id="usr_riya", kind="text", text="hi", audience="public")); db.commit()
    assert client.post("/posts/p-ab1/comments", headers=two, json={"text": "you stupid idiot"}).status_code == 200
    c = client.get("/posts/p-ab1/comments", headers=riya).json(); items = c["items"] if isinstance(c, dict) else c
    assert items[0]["folded"] is None                                                         # OFF
    monkeypatch.setitem(BASE["features"], "ai_abuse", True)
    c = client.get("/posts/p-ab1/comments", headers=riya).json(); items = c["items"] if isinstance(c, dict) else c
    assert items[0]["folded"] == {"reason": "May be hurtful"} and items[0]["text"] == "you stupid idiot"   # kept for tap-to-see
    c = client.get("/posts/p-ab1/comments", headers=two).json(); items = c["items"] if isinstance(c, dict) else c
    assert items[0]["folded"] is None                                                         # the writer sees their own
    with SessionLocal() as db:
        db.query(M.Comment).filter(M.Comment.post_id == "p-ab1").delete(); db.query(M.Post).filter(M.Post.id == "p-ab1").delete(); db.commit()


def test_builder_runs(client, riya):
    with SessionLocal() as db: a, b = A.build(db); assert isinstance(a, list) and isinstance(b, list)


def test_kind_nudge_asks_once_and_never_blocks(client, riya, monkeypatch):
    from tests.conftest import login
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); two = login(client, "u2@demo.vibeloop.app")
    with SessionLocal() as db: db.merge(M.Post(id="p-kn1", author_id="usr_riya", kind="text", text="hi", audience="public")); db.commit()
    assert client.post("/posts/p-kn1/comments", headers=two, json={"text": "you stupid idiot"}).status_code == 200       # OFF: as before
    monkeypatch.setitem(BASE["features"], "kindNudge", True)
    r = client.post("/posts/p-kn1/comments", headers=two, json={"text": "you stupid idiot"}); assert r.status_code == 409 and r.json()["code"] == "kind_nudge"
    assert client.post("/posts/p-kn1/comments", headers=two, json={"text": "you stupid idiot", "confirmed": True}).status_code == 200
    assert client.post("/posts/p-kn1/comments", headers=two, json={"text": "lovely photo"}).status_code == 200
    with SessionLocal() as db:
        db.query(M.Comment).filter(M.Comment.post_id == "p-kn1").delete(); db.query(M.Post).filter(M.Post.id == "p-kn1").delete(); db.commit()
