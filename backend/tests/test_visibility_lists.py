"""Lists of people and their things leave out anyone blocked, in both directions; by id they look missing."""
from app import models as M
from app.addons import routes_addons_b3 as B3, routes_addons_b4 as B4
from app.db import SessionLocal
from tests.test_v5 import set_features
from tests.test_visibility_by_id import ME, OTHER, block, both, me, post, put  # noqa: F401


def befriend():
    with SessionLocal() as db:
        for a, b in ((ME, OTHER), (OTHER, ME)):
            if not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
        db.commit()


@both
def test_kudos_books_and_collections(client, me, a, b):
    befriend(); post("p_col")
    put(M.Kudos(id="kd_to", from_id="u3", to_id=OTHER, kind="kind", note=""), M.Kudos(id="kd_from", from_id=OTHER, to_id=ME, kind="kind", note="n"),
        B4.B4Book(id="bk_v", user_id=OTHER, title="A Book", author="x", status="reading"), M.Collection(id="col_v", owner_id="u3", name="shared", items=["p_col"]),
        M.KV(ns="col_members", key="col_v", value={"members": [ME]}), M.KV(ns="col_shared", key=ME, value={"cols": ["col_v"]}))
    def seen():
        k = client.get("/addons/kudos", headers=me).json(); books = client.get("/addons/b4/books/feed", headers=me).json()
        col = next(c for c in client.get("/collections", headers=me).json() if c["id"] == "col_v")
        return [any(x["user"]["id"] == OTHER for x in k["board"]), any(x["id"] == "kd_from" for x in k["received"]), "bk_v" in str(books), col["items"] == ["p_col"] and col["count"] == 1]
    assert seen() == [True] * 4
    block(a, b); assert seen() == [False] * 4


@both
def test_wish_shelf(client, me, a, b):
    befriend(); put(B3.Wish(id="w_v", owner_id=OTHER, title="lamp"))
    assert client.get(f"/addons/b3/wishes/of/{OTHER}", headers=me).status_code == 200
    block(a, b)
    for r, missing in ((client.get(f"/addons/b3/wishes/of/{OTHER}", headers=me), client.get("/addons/b3/wishes/of/usr_nope", headers=me)),
                       (client.post("/addons/b3/wishes/w_v/claim", headers=me), client.post("/addons/b3/wishes/w_nope/claim", headers=me))):
        assert missing.status_code == 404 and (r.status_code, r.text) == (404, missing.text)


@both
def test_first100_and_vouches(client, admin, me, a, b):
    set_features(client, admin, socOriginals=True, reviews=True, vouches=True)
    with SessionLocal() as db:
        if not db.get(M.Edge, (OTHER, "follow", "u3")): db.add(M.Edge(user_id=OTHER, kind="follow", target="u3"))
        name = db.get(M.User, OTHER).handle; db.commit()
    club = lambda: [x["handle"] for x in client.get("/users/u3/first100", headers=me).json()["members"]]  # noqa: E731
    paths = ("first100", "vouches")
    before = {p: client.get(f"/users/{OTHER}/{p}", headers=me).status_code for p in paths}; was = name in club()
    assert before == {p: 200 for p in paths} and was
    block(a, b)
    for p in paths:
        r, missing = client.get(f"/users/{OTHER}/{p}", headers=me), client.get(f"/users/usr_nope/{p}", headers=me)
        assert missing.status_code == 404 and (r.status_code, r.text) == (404, missing.text), p
    assert name not in club()
