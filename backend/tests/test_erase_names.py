"""An erased person's name and @ID don't stay as copies in other people's rows; ids that only look alike, and odd rows, are untouched."""
from app import models as M, routes_trust as T
from app.db import SessionLocal

U, LIKE, OWN = "en_u", "en_u2", "usr_riya"
ODD = ["en_u", 5, ["en_u"], {}, {"partner": {"x": "en_u"}}, {"data": 5}, {"data": {"friends": ["@en_u"]}}, {"data": {"friends": {"newest": "@en_u"}}}]

def test_copies_go(client):
    with SessionLocal() as db:
        for x in (U, LIKE): db.add(M.User(id=x, email=f"{x}@example.com", handle="@" + x, name="N " + x, role="creator", hue=1, password_hash="x"))
        db.flush()
        for i, w in (("en_p1", U), ("en_p2", LIKE), ("en_p3", U)): db.add(M.Post(id=i, author_id=OWN, kind="thought", text="t", hue=1, collab="@" + w))      # en_p3: from before there were requests
        for i, w in (("en_p1", U), ("en_p2", LIKE)): db.add(M.KV(ns="collab", key=i, value={"partner": w, "by": OWN, "status": "accepted"}))
        db.flush(); db.get(M.Post, "en_p2").tags = ["food", "@en_U", "@en_u2", "en_u"]
        db.add(M.KV(ns="creator", key="credits:" + OWN, value={U: "N en_u", LIKE: "N en_u2"}))
        db.add(M.KV(ns="lifereel", key="en_r", value={"owner": OWN, "data": {"friends": {"new": 2, "newest": [{"name": "N", "handle": "@en_U"}, {"name": "O", "handle": "@en_u2"}]}}}))
        for n, o in enumerate(ODD):
            for ns, pre in (("collab", ""), ("creator", "credits:"), ("lifereel", "")): db.add(M.KV(ns=ns, key=f"{pre}en_odd{n}", value=o))
        db.commit()
    odd = lambda db: [db.get(M.KV, (ns, f"{pre}en_odd{n}")).value for n in range(len(ODD)) for ns, pre in (("collab", ""), ("creator", "credits:"), ("lifereel", ""))]  # noqa: E731
    with SessionLocal() as db: before = odd(db); T.purge_user(db, db.get(M.User, U), "system"); db.commit()
    with SessionLocal() as db:
        assert [db.get(M.Post, i).collab for i in ("en_p1", "en_p2", "en_p3")] == [None, "@en_u2", None]
        assert db.get(M.KV, ("collab", "en_p1")) is None and db.get(M.KV, ("collab", "en_p2")).value["partner"] == LIKE
        assert db.get(M.Post, "en_p2").tags == ["food", "@en_u2", "en_u"] and db.get(M.KV, ("creator", "credits:" + OWN)).value == {LIKE: "N en_u2"}
        assert [x["handle"] for x in db.get(M.KV, ("lifereel", "en_r")).value["data"]["friends"]["newest"]] == ["@en_u2"] and odd(db) == before
        left = db.get(M.KV, ("purge_left", U)); assert not left or not {"named by others", "typed @ID"} & set(left.value["left"])
