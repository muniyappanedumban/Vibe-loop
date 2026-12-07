"""M23: a person's own description of each picture in a post (features.imageAlt, OFF)."""
import pytest
from app import models as M, erase_extra
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v4 import upload, PNG

@pytest.fixture()
def on(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "imageAlt", True); cache.clear(); yield; cache.clear()

def post(c, h, *alts):
    urls = [upload(c, h, f"a{i}.png", PNG)["url"] for i in range(len(alts))]
    r = c.post("/posts", headers=h, json={"kind": "photo", "text": "hi", "media": [{"url": u, **({"alt": a} if a is not None else {})} for u, a in zip(urls, alts)]}); assert r.status_code == 200, r.text
    return r.json(), urls
def stored(pid):
    with SessionLocal() as db: return [m.get("alt") for m in db.get(M.Post, pid).media]
alts = lambda j: [m.get("alt") for m in j["media"]]
def patch(c, h, pid, *items): r = c.patch(f"/posts/{pid}", headers=h, json={"media": list(items)}); assert r.status_code == 200, r.text; return r.json()

def test_off_takes_and_shows_nothing(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "imageAlt", False); cache.clear()      # ON by default now (the released app has it)
    p, _ = post(client, riya, "a red boat"); assert alts(p) == [None] and stored(p["id"]) == [None]

def test_kept_shown_and_changed(client, riya, on):
    p, (a, b) = post(client, riya, "  a red\n boat ", None); assert alts(p) == ["a red boat", None]
    assert alts(patch(client, riya, p["id"], {"url": b}, {"url": a})) == [None, "a red boat"]      # an older app sends no description: it stays with its picture
    assert alts(patch(client, riya, p["id"], {"url": a, "alt": ""}, {"url": b, "alt": "a pier"})) == [None, "a pier"]
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"media": [{"url": a, "alt": "x" * 421}]}).status_code == 422      # main.PostMediaIn: 420

def test_switched_off_later_it_is_hidden_but_not_lost(client, riya, on, monkeypatch):
    p, (a,) = post(client, riya, "a red boat"); monkeypatch.setitem(BASE["features"], "imageAlt", False); cache.clear()
    assert alts(patch(client, riya, p["id"], {"url": a, "alt": "other"})) == [None] and stored(p["id"]) == ["a red boat"]

def test_checked_like_the_caption(client, riya, on, monkeypatch):
    from app import safety_rules
    seen = []; monkeypatch.setattr(safety_rules, "check", lambda db, u, app, text, *a, **k: seen.append(text))
    p, (a,) = post(client, riya, "a red boat"); patch(client, riya, p["id"], {"url": a, "alt": "a blue boat"})
    client.patch(f"/posts/{p['id']}", headers=riya, json={"text": "new words"})
    assert seen == ["hi a red boat", "a blue boat", "new words"]

def test_words_sent_back_unchanged_are_not_checked_again(client, riya, on, monkeypatch):
    """An app sends the whole post when only the place changes: a caption older than a rule brings no refusal and no warning."""
    from app import safety_rules
    p, (a,) = post(client, riya, "a red boat")
    def refuse(*x, **k): raise safety_rules.HTTPException(403, "a rule matches")
    monkeypatch.setattr(safety_rules, "check", refuse)
    r = client.patch(f"/posts/{p['id']}", headers=riya, json={"text": " hi ", "place": "Chennai", "media": [{"url": a, "alt": "a  red boat"}]}); assert r.status_code == 200 and r.json()["place"] == "Chennai", r.text
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"text": "hi there"}).status_code == 403
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"media": [{"url": a, "alt": "other"}]}).status_code == 403

def test_erased_with_the_post(client, riya, on):
    p, _ = post(client, riya, "a red boat")
    with SessionLocal() as db: x = db.get(M.Post, p["id"]); erase_extra.posts(db, x.author_id); db.commit(); assert not db.get(M.Post, p["id"]).media
