"""Security (vibeloop1, before the cut-off): a search for % or _ is a search for that character, not a wildcard that lists everybody."""
from app.db import SessionLocal
from app import models as M
from app.routes_search2 import esc, lk


def test_helper():
    assert lk("50%") == "%50\\%%" and esc("a_b") == "a\\_b" and esc("x\\y") == "x\\\\y"


def _person(uid, name):
    """The handle has no % or _ of its own (the id does): otherwise a literal match on the handle would be right, and the test would prove nothing."""
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle="@" + uid.replace("_", ""), name=name, role="user", password_hash="!x")); db.commit()


def test_percent_and_underscore_are_literal(client, riya):
    _person("usr_lk1", "%Off Fifty Shop"); _person("usr_lk2", "Plain Name")      # one letter is looked for at the start of the name or handle only (routes_search2.people: an index can be read)
    for path in ("/search/v2?q=%25&type=people", "/search/v2?q=_&type=people"):
        ids = {p["id"] for p in client.get(path, headers=riya).json()["people"]}
        assert "usr_lk2" not in ids, f"{path}: a wildcard matched everybody"
    assert "usr_lk1" in {p["id"] for p in client.get("/search/v2?q=%25&type=people", headers=riya).json()["people"]}


def test_glow_seek_too(client, riya):
    _person("usr_lk3", "Another Plain")
    r = client.get("/search?q=%25", headers=riya)
    if r.status_code == 404: return
    assert "usr_lk3" not in r.text
