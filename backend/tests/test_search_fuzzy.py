from app.db import SessionLocal
from sqlalchemy import text


def _post(client, h, txt, tags):
    r = client.post("/posts", headers=h, json={"kind": "thought", "text": txt, "tags": tags}); assert r.status_code == 200, r.text
    return r.json()["id"]


def _trgm():
    db = SessionLocal()
    try: return bool(db.execute(text("select 1 from pg_extension where extname='pg_trgm'")).first())
    finally: db.close()


def test_caption_search_finds_plain_words(client, riya):
    pid = _post(client, riya, "Monsoon street food walk in Bengaluru", [])
    r = client.get("/search/v2?q=street%20food&type=posts", headers=riya).json()
    assert pid in [p["id"] for p in r["posts"]]


def test_typo_tolerant_tags_and_captions(client, riya):
    if not _trgm():
        db = SessionLocal(); db.execute(text("create extension if not exists pg_trgm")); db.commit(); db.close()
        from app import routes_search2; routes_search2._trgm.clear()
    pid = _post(client, riya, "Weekend photography meetup by the lake", ["photography"])
    tags = client.get("/search/v2?q=photgraphy&type=tags", headers=riya).json()["tags"]
    assert any(t["tag"] == "#photography" for t in tags)
    posts = client.get("/search/v2?q=photgraphy&type=posts", headers=riya).json()["posts"]
    assert pid in [p["id"] for p in posts]


def test_hash_query_stays_tag_only(client, riya):
    pid = _post(client, riya, "nothing tagged here about chai", [])
    posts = client.get("/search/v2?q=%23chai&type=posts", headers=riya).json()["posts"]
    assert pid not in [p["id"] for p in posts]
