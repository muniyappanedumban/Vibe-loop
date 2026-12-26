"""UX 10 / S5.10: filters of the one search page (searchFilters, OFF)."""
from app import models as M
from app.db import SessionLocal
from tests.test_more_parts import sw      # noqa: F401  (fixture)

DAY = 86_400_000


def test_filters_keep_only_what_fits(client, riya, sw):      # noqa: F811
    now = M.now_ms()
    with SessionLocal() as db:
        for i, ok, st in (("sfl_a", True, "TN"), ("sfl_b", False, "TN"), ("sfl_c", True, "KA")):
            db.merge(M.User(id=i, email=f"{i}@t.example", handle="@" + i.replace("_", ""), name="Zqfilter " + i, role="creator", verified=ok, state=st, birth="1990-01-01", password_hash="!x") if hasattr(M.User, "birth") else
                     M.User(id=i, email=f"{i}@t.example", handle="@" + i.replace("_", ""), name="Zqfilter " + i, role="creator", verified=ok, state=st, profile={"birthday": "1990-01-01"}, password_hash="!x"))
        db.flush(); me = db.get(M.User, "usr_riya"); had = me.state; me.state = "TN"
        for i, by, at in (("sflp_1", "sfl_a", now - DAY), ("sflp_2", "sfl_b", now - DAY), ("sflp_3", "sfl_a", now - 30 * DAY)): db.merge(M.Post(id=i, author_id=by, kind="thought", text="zqfilter words", at=at))
        db.merge(M.Edge(user_id="usr_riya", kind="follow", target="sfl_b")); db.commit()
    def find(cat, **k):
        r = client.get("/search/all", headers=riya, params={"q": "zqfilter", "cats": cat, "limit": 10, **k}); assert r.status_code == 200, r.text
        assert not r.json()["failed"], r.json(); return {x["id"] for x in r.json()["results"].get(cat, [])}
    try:
        sw("unifiedSearch", True)
        assert client.get("/search/all", headers=riya, params={"q": "zqfilter", "checked": 1}).status_code == 404      # OFF: refused, not quietly ignored
        assert find("people") == {"sfl_a", "sfl_b", "sfl_c"}
        sw("searchFilters", True)
        assert find("people", checked=1) == {"sfl_a", "sfl_c"} and find("people", following=1) == {"sfl_b"} and find("people", checked=1, following=1) == set()
        assert find("creators", mystate=1) == {"sfl_a", "sfl_b"} and find("creators", mystate=1, checked=1) == {"sfl_a"}
        assert find("posts") == {"sflp_1", "sflp_2", "sflp_3"} and find("posts", since=7) == {"sflp_1", "sflp_2"}
        assert find("posts", since=7, checked=1) == {"sflp_1"} and find("posts", following=1) == {"sflp_2"}
        d = client.get("/search/all", headers=riya, params={"q": "zqfilter", "since": 7}).json()["results"]; assert set(d) <= {"posts", "flicks", "audio"}      # a kind that can't answer is left out
        assert find("people") == {"sfl_a", "sfl_b", "sfl_c"}      # the next search has no filter left over
    finally:
        with SessionLocal() as db:
            db.query(M.Post).filter(M.Post.id.like("sflp_%")).delete(); db.query(M.Edge).filter(M.Edge.target == "sfl_b").delete(); db.query(M.User).filter(M.User.id.like("sfl\\_%")).delete(); db.get(M.User, "usr_riya").state = had; db.commit()
