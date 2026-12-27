"""Search among very many people: who one knows, close spellings and Indian names are found, and people hidden in Hush are not."""
import pytest
from app import indic_search as I, models as M
from app.db import SessionLocal, engine
from tests.conftest import login
from tests.turns import blocked


@pytest.fixture(autouse=True)
def _trigrams(client):
    """Close spellings need pg_trgm (migration b2d6f0a4c8e1 makes it; a test database from create_all may not have it). It was made by
    another test file earlier in the run, so this file failed when run alone or first."""
    from sqlalchemy import text
    from app import routes_search2
    with SessionLocal() as db:
        if db.get_bind().dialect.name == "postgresql" and not db.execute(text("select 1 from pg_extension where extname = 'pg_trgm'")).first():
            db.execute(text("create extension if not exists pg_trgm")); db.commit(); routes_search2._trgm.clear()
    yield


def _people(*rows):
    with SessionLocal() as db:
        for uid, name, k in rows: db.add(M.User(id=uid, email=f"{uid}@t.example", handle="@" + uid, name=name, role="user", password_hash="!x", **k))
        db.commit()


def test_the_friend_comes_first_among_many_of_the_same_name(client, riya):
    _people(*((f"pk{i}", "Prakash", {}) for i in range(150)), ("zz_friend", "Prakash Raman", {}))
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="follow", target="zz_friend")); db.commit()
    for path, k in (("/search/v2?q=prakash&type=people&limit=5", "people"), ("/search?q=prakash", "people")):
        assert "zz_friend" in [p["id"] for p in client.get(path, headers=riya).json()[k]], path
    assert client.get("/search/v2?q=zz_friend&type=people", headers=riya).json()["people"][0]["id"] == "zz_friend"


def test_spelling_joiners_and_keyboards(client, riya):
    joined = "അവന്‍"      # as Malayalam phones write it
    _people(("sp1", "Venkatesh", {}), ("sp2", joined, {}), ("sp3", "José Fern", {}))
    ids = lambda path, k="people": [p["id"] for p in client.get(path, headers=riya).json()[k]]   # noqa: E731
    assert "sp1" in ids("/search/v2?q=venkatesj&type=people") and "sp3" in ids("/search/v2?q=jose%CC%81&type=people")
    from urllib.parse import quote
    assert "sp2" in ids(f"/search/v3?q={quote(joined)}&type=people", "results")
    r = client.get("/search?q=%20", headers=riya).json(); assert r["people"] == [] == r["posts"]


def test_hidden_in_hush_is_for_friends(client, riya):
    _people(("hd1", "Quiet Person", {"profile": {"hidden": True}}))
    got = lambda h: [x["id"] for x in client.get("/search/v3?q=quiet&type=people&module=hush", headers=h).json()["results"]]   # noqa: E731
    assert "hd1" not in got(riya)
    with SessionLocal() as db: db.add(M.Friend(user_id="usr_riya", friend_id="hd1")); db.commit()
    assert "hd1" in got(riya) and "hd1" not in got(login(client, "u1@demo.vibeloop.app"))


def test_the_website_finds_the_exact_name_among_many_who_did_not_choose_it(client):
    yes = {"social": {"privacy": {"searchEngines": True}}, "verified": True}      # the website shows only verified public profiles (public_site._visible_user)
    _people(*((f"wb{i}", f"Kaveri {i}", {}) for i in range(80)), ("wb_yes", "Kaveri", yes))
    h = client.get("/_site/search?q=kaveri").text
    assert "/@wb_yes" in h and "/@wb1" not in h


def test_letters_stored_as_one_sign_are_found(client, riya):
    from urllib.parse import quote
    _people(("nk1", "\u0915\u095c\u0915", {}), ("nk2", "\u0915\u0921\u093c\u0915", {}))      # the same name: as one sign, and as letter + dot
    for q in ("\u0915\u095c\u0915", "\u0915\u0921\u093c\u0915"):
        got = [p["id"] for p in client.get(f"/search/v2?type=people&q={quote(q)}", headers=riya).json()["people"]]
        assert {"nk1", "nk2"} <= set(got), got


@pytest.mark.parametrize("name,typed", [("प्रिया", "priya"), ("पूजा", "pooja"), ("பிரகாஷ்", "prakash"), ("செந்தில்", "senthil"), ("కృష్ణ", "krishna"), ("ಲಕ್ಷ್ಮಿ", "lakshmi"), ("ലക്ഷ്മി", "laxmi"), ("অমিত", "amit")])
def test_how_a_name_sounds(name, typed):
    assert I.heard(typed, name) and I.heard(typed[:3], name) and not I.heard("zubin", name) and not I.heard(typed, typed)


def test_latin_letters_find_a_name_in_an_indian_script(client, riya, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    _people(("sc1", "செந்தில்", {}), ("sc2", "செந்தில்", {"suspended": True}))
    got = lambda q="senthil": [x["id"] for x in client.get(f"/search/v3?q={q}&type=people", headers=riya).json()["results"]]   # noqa: E731
    assert "sc1" not in got()      # OFF
    monkeypatch.setitem(I.BASE["features"], "indicSearch", True); cache.clear()
    assert "sc1" in got() and "sc2" not in got()
    with SessionLocal() as db: db.get(M.User, "sc1").name = "ரவி"; db.commit()      # a new name: the old one is forgotten
    assert "sc1" not in got() and "sc1" in got("ravi")
    with SessionLocal() as db: db.query(I.SearchName).delete(); db.commit()
    assert "sc1" not in got("ravi")
    I.fill(); n = I.fill(1); assert n and "sc1" in got("ravi")
    cache.clear()


def test_loops_and_hoods_by_a_nearly_right_title(client, riya):
    with SessionLocal() as db:
        db.add(M.Town(id="tw_s", name="Kaveri Walkers", about="Evening rounds by the lake", owner_id="usr_riya")); db.commit()
    got = lambda q: [x["id"] for x in client.get(f"/search/v2?q={q}&type=hoods", headers=riya).json()["hoods"]]   # noqa: E731
    assert all("tw_s" in got(q) for q in ("kaveri", "kaveri%20walkrs", "lake", "wa"))


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="row locks")
def test_one_name_changed_twice_at_the_same_moment(client):
    import threading
    _people(("tw1", "ரவி", {})); went = []
    def second():
        with SessionLocal() as db: db.get(M.User, "tw1").name = "ரவி முரளி"; db.commit(); went.append(1)
    with SessionLocal() as db:
        db.get(M.User, "tw1").name = "ரவி குமார்"; db.flush()
        t = threading.Thread(target=second); t.start(); assert blocked(t) and not went; db.commit()
    t.join(20); assert went
    with SessionLocal() as db: assert {r.word for r in db.query(I.SearchName).filter_by(user_id="tw1")} == I.keys("ரவி முரளி")
