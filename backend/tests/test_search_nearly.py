"""A word spelt nearly so: the nearest captions first, the newest of equals first, and how near is worked out for the chosen ones only, never for every post (vibeloop2, 26 Dec)."""
import pytest
from app import models as M, routes_search2 as S
from app.db import SessionLocal, engine
from tests.counted import count_on, count_off


def test_nearly_the_same_word(client):
    with SessionLocal() as db:
        if not S.has_trgm(db): pytest.skip("pg_trgm is not here")
        me = db.get(M.User, "usr_riya"); now = M.now_ms()
        add = lambda text, at: (p := M.Post(author_id="u1", kind="text", text=text, audience="public", at=at), db.add(p), p)[2]
        old, new = add("a zebrafinch sings", now - 9), add("the zebrafinch again", now - 5); far = add("zebrafinc", now - 1); other = add("a quiet lake", now); db.commit()
        asked = []; f = lambda c, cu, st, *a: asked.append(st); count_on(engine, f)
        try: got = [p.id for p in S.text_posts(db, me, "zebrafinhc", 10)]
        finally: count_off(engine, f)
        assert set(got) == {old.id, new.id, far.id} and got.index(new.id) < got.index(old.id) and other.id not in got
        near = [q for q in asked if "word_similarity(" in q]; assert len(near) == 1 and "word_similarity" not in near[0].split("ORDER BY")[-1]
