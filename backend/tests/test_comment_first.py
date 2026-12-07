"""A notification about a comment opens the comments with that one, and what it answers, at the top."""
from app import models as M
from app.db import SessionLocal


def test_the_comment_and_what_it_answers_lead(client, riya):
    with SessionLocal() as db:
        db.add_all([M.Post(id="p_first", author_id="usr_riya", kind="thought", text="x"), M.Post(id="p_other", author_id="usr_riya", kind="thought", text="y")]); db.flush()
        for i in range(60): db.add(M.Comment(id=f"cf{i}", post_id="p_first", by="u4", text=f"t{i}", at=1000 + i, reply_to="cf50" if i == 55 else None))
        db.add(M.Comment(id="cf_else", post_id="p_other", by="u4", text="z", at=1)); db.commit()
    try:
        ids = lambda q: [c["id"] for c in client.get(f"/posts/p_first/comments?sort=old{q}", headers=riya).json()["items"]]   # noqa: E731
        plain = ids(""); assert plain[0] == "cf0" and "cf55" not in plain
        top = ids("&first=cf55"); assert top[:3] == ["cf50", "cf55", "cf0"]
        r = client.get("/posts/p_first/comments?sort=old&first=cf55", headers=riya).json(); n = r["nextCursor"]
        assert next(c for c in r["items"] if c["id"] == "cf55")["replyTo"] == "cf50"
        rest = client.get(f"/posts/p_first/comments?sort=old&first=cf55&cursor={n}", headers=riya).json()["items"]
        assert not {c["id"] for c in rest} & set(top)                                                     # none twice on the next page
        assert ids("&first=cf_else") == plain and ids("&first=nothing") == plain                          # another post's comment changes nothing
    finally:
        with SessionLocal() as db: db.query(M.Comment).filter(M.Comment.post_id.in_(("p_first", "p_other"))).delete(); db.query(M.Post).filter(M.Post.id.in_(("p_first", "p_other"))).delete(); db.commit()
