"""Search among very many people: who one knows, close spellings and Indian names are found, and people hidden in Hush are not."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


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
    yes = {"social": {"privacy": {"searchEngines": True}}}
    _people(*((f"wb{i}", f"Kaveri {i}", {}) for i in range(80)), ("wb_yes", "Kaveri", yes))
    h = client.get("/_site/search?q=kaveri").text
    assert "/@wb_yes" in h and "/@wb1" not in h
