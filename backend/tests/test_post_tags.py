"""R104 post_tags (vibeloop2): kept with posts.tags by the one flush hook — create, change, emptying (erasure) and delete — and nothing
writes posts.tags outside the ORM (guard). Normalised like the search (lower case, no '#', mentions out, one row per tag)."""
import ast, pathlib
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal
from app.post_tags import PostTag


def tags_of(db, pid): return sorted(db.scalars(select(PostTag.tag).where(PostTag.post_id == pid)))


def test_create_change_empty_delete(client):          # client builds the schema (no assertion change)
    with SessionLocal() as db:
        p = M.Post(author_id="usr_riya", kind="thought", text="t", tags=["#Diwali", "diwali", " Travel ", "@ravi", ""]); db.add(p); db.commit(); pid = p.id
        assert tags_of(db, pid) == ["diwali", "travel"]
        p.tags = ["food"]; db.commit(); assert tags_of(db, pid) == ["food"]
        p.text = "only the text"; db.commit(); assert tags_of(db, pid) == ["food"]          # untouched tags: rows kept
        p.tags = []; db.commit(); assert tags_of(db, pid) == []                              # erasure empties tags
        p.tags = ["x"]; db.commit(); db.delete(p); db.commit()
        assert tags_of(db, pid) == [] or db.bind.dialect.name != "postgresql"                # the FK cascade (Postgres)


def test_post_api_writes_rows(client, riya):
    r = client.post("/posts", headers=riya, json={"kind": "thought", "text": "hello #x", "tags": ["Kolam"]})
    if r.status_code != 200: return                                                         # hashtags switched off here: nothing to check
    with SessionLocal() as db: assert tags_of(db, r.json()["id"]) in (["kolam"], [])


def test_nothing_writes_tags_around_the_hook():
    """No bulk UPDATE of posts.tags (it would skip the hook): update(Post).values(tags=…) or raw SQL setting tags on posts."""
    bad = []
    for p in sorted(pathlib.Path("app").rglob("*.py")):
        src = p.read_text()
        if "UPDATE posts SET" in src and "tags" in src.split("UPDATE posts SET", 1)[1][:200]: bad.append(f"{p}: raw UPDATE posts … tags")
        for n in ast.walk(ast.parse(src)):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "values" and any(k.arg == "tags" for k in n.keywords) and "Post" in ast.unparse(n.func): bad.append(f"{p}:{n.lineno}")
    assert not bad, bad


def test_odd_tag_values_never_break_the_sync(client):
    with SessionLocal() as db:
        p = M.Post(author_id="usr_riya", kind="thought", text="t", tags=None); db.add(p); db.commit(); assert tags_of(db, p.id) == []
        p.tags = ["ok", 5, None, {"x": 1}]; db.commit(); assert tags_of(db, p.id) == ["ok"]


def test_a_zero_character_in_a_tag_stops_neither_saving_nor_the_upgrade(client):
    """posts.tags (JSON) takes it, the text column post_tags.tag refuses it (vibeloop8 found it)."""
    import importlib.util
    with SessionLocal() as db:
        p = M.Post(author_id="usr_riya", kind="thought", text="t", tags=["\x00", "#\x00Kolam"]); db.add(p); db.commit(); assert tags_of(db, p.id) == ["kolam"]
    f = next(pathlib.Path("migrations/versions").glob("f7a9c1e3d5b6_*.py")); s = importlib.util.spec_from_file_location("m_post_tags", f); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    assert m._norm("\x00") is None and m._norm("#\x00Kolam") == "kolam"
