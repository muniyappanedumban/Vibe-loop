"""The name in saved system text (owner, 13 Dec 2026): dry run first, only our own text, never a person's; undo puts it back."""
import importlib.util, pathlib
from sqlalchemy import create_engine, text

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("rename_brand_db", ROOT / "scripts" / "rename_brand_db.py"); D = importlib.util.module_from_spec(spec); spec.loader.exec_module(D)


def _db():
    e = create_engine("sqlite://"); c = e.connect()
    for q in ("CREATE TABLE pages (slug TEXT PRIMARY KEY, title TEXT, summary TEXT, body TEXT, items TEXT)", "CREATE TABLE kv (ns TEXT, key TEXT, value TEXT)", "CREATE TABLE posts (id TEXT, text TEXT)",
              """INSERT INTO pages VALUES ('story', 'Our Story', 'Why we built VibeLoop.', 'VibeLoop started. Mail help@vibeloop.app', '[{"label": "VibeLoop on the web", "url": "https://app.vibeloop.dendoadd.in"}]')""",
              """INSERT INTO kv VALUES ('settings', 'company', '{"brandName": "VibeLoop", "VibeLoopKey": 1}')""", """INSERT INTO kv VALUES ('config_user', 'u1', '{"note": "VibeLoop"}')""",
              "INSERT INTO posts VALUES ('p1', 'I love VibeLoop')"): c.execute(text(q))
    return c


def test_dry_run_lists_only_system_text_and_changes_nothing():
    c = _db(); got = {(x["table"], x["column"]) for x in D.plan(c, text)}
    assert got == {("pages", "summary"), ("pages", "body"), ("pages", "items"), ("kv", "value")}
    assert c.execute(text("SELECT summary FROM pages")).scalar() == "Why we built VibeLoop."


def test_apply_then_undo():
    c = _db(); ch = D.plan(c, text); done = D.write(c, text, ch, "old", "new"); assert done == 4
    assert c.execute(text("SELECT body FROM pages")).scalar() == "LoopVib started. Mail help@vibeloop.app"                 # the address stays
    assert '"LoopVib on the web"' in c.execute(text("SELECT items FROM pages")).scalar() and "app.vibeloop.dendoadd.in" in c.execute(text("SELECT items FROM pages")).scalar()
    assert c.execute(text("SELECT value FROM kv WHERE ns = 'settings'")).scalar() == '{"brandName": "LoopVib", "VibeLoopKey": 1}'   # a key is a code name
    assert c.execute(text("SELECT value FROM kv WHERE ns = 'config_user'")).scalar() == '{"note": "VibeLoop"}'               # a person's own layer
    assert c.execute(text("SELECT text FROM posts")).scalar() == "I love VibeLoop"                                            # what a person wrote
    assert D.plan(c, text) == []                                                                                              # a second run finds nothing
    c.execute(text("UPDATE pages SET summary = 'Edited by an admin' WHERE slug = 'story'"))
    back = D.write(c, text, ch, "new", "old"); assert back == 3                                                                            # the edited one is left alone
    assert c.execute(text("SELECT body FROM pages")).scalar().startswith("VibeLoop started") and c.execute(text("SELECT summary FROM pages")).scalar() == "Edited by an admin"
