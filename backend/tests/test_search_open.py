"""What a search shows of what people made: one answer for posts, tags and Loops, in v2 and v3. Nothing of somebody suspended, erased, blocked (either way) or private and not followed; oneself always."""
import pytest
from sqlalchemy import event
from app import models as M, routes_search2 as S2, search_v3 as S3

A, F, X = "so_author", "so_follower", "so_other"
W = "zorkmaker"
def world(S, private=False, block=None, **kw):
    with S() as db:
        for i in (A, F, X):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=f"{W} {i}", email=i + "@t.test", password_hash="x"))
        db.flush()
        for i in (A, F, X): u = db.get(M.User, i); u.suspended, u.settings, u.social = False, {}, {}
        a = db.get(M.User, A); a.social = {"privacy": {"privateAccount": private}}
        for k, v in kw.items(): setattr(a, k, v)
        for x, y in ((A, X), (X, A)):
            if e := db.get(M.Edge, (x, "block", y)): db.delete(e)
        if not db.get(M.Edge, (F, "follow", A)): db.add(M.Edge(user_id=F, kind="follow", target=A))
        for i, st in (("so_rel", "released"), ("so_test", "testing"), ("so_lock", "locked")):
            if not db.get(M.Loop, i): db.add(M.Loop(id=i, owner_id=A, title=f"{W} {i}", template="T", status=st, drafts=[], members=[], notes=[]))
        if not db.get(M.Post, "so_p"): db.add(M.Post(id="so_p", author_id=A, kind="thought", text=f"{W} words", tags=[f"#{W}"]))
        db.flush()
        if block: db.add(M.Edge(user_id=block[0], kind="block", target=block[1]))
        db.commit()
class plain:
    """Without the parts only Postgres has: who is found is the question."""
    def __enter__(self): self.keep = S2.has_trgm, S2.tags; S2.has_trgm = lambda db: False
    def __exit__(self, *a): S2.has_trgm, S2.tags = self.keep
def found(S, who):
    with plain(), S() as db:
        u = db.get(M.User, who); pg = db.get_bind().dialect.name == "postgresql"
        out = {"loops": {l.id for l in S2.loops(db, u, W, 10)}, "v3": {r[0] for r in S3._loops(db, u, W, 10)}, "text": {p.id for p in S2.text_posts(db, u, W, 10)}, "people": {x.id for x in S2.people(db, u, W, 10)} & {A}}
        if pg: out["tags"] = {t["tag"] for t in S2.tags(db, u, W, 10)}; out["tagged"] = {p.id for p in S2.tag_posts(db, u, "#" + W, 10)}
        return out
def all_or_nothing(S, who, yes, people=None):
    f = found(S, who); want = {"loops": {"so_rel"}, "v3": {"so_rel"}, "text": {"so_p"}, "people": {A}, "tags": {"#" + W}, "tagged": {"so_p"}}
    people = yes if people is None else people
    for k, got in f.items(): assert got == (want[k] if (people if k == "people" else yes) else set()), (who, k, got)
def an_ordinary_account(S): world(S); all_or_nothing(S, X, True); all_or_nothing(S, F, True); all_or_nothing(S, A, True, people=False)
def a_private_account(S):      # the account itself is found (one can ask to follow), what it made isn't
    for kw in ({"private": True}, {"profile": {"social_private": True}}, {"social": {"privacy": {"privateAccount": "x"}}}, {"social": {"privacy": "broken"}}):
        world(S, **kw); all_or_nothing(S, X, False, people=True); all_or_nothing(S, F, True); all_or_nothing(S, A, True, people=False)
        with S() as db: db.get(M.User, A).profile = {}; db.commit()
def somebody_gone(S):
    for kw in ({"suspended": True}, {"settings": {"deletedAt": 1}}): world(S, **kw); all_or_nothing(S, X, False); all_or_nothing(S, F, False)
def a_block_either_way(S):
    for b in ((A, X), (X, A)): world(S, block=b); all_or_nothing(S, X, False); all_or_nothing(S, F, True)
def only_released_ones(S):
    world(S)
    for who in (A, X):
        with plain(), S() as db: assert {l.id for l in S2.loops(db, db.get(M.User, who), W, 10)} == {"so_rel"}
def it_is_one_query_and_a_full_page(S):
    """Asked inside the query: hidden ones don't eat the places of the page, and there is no question per result."""
    world(S, private=True)
    with S() as db:
        for i in range(12):
            if not db.get(M.Loop, f"so_x{i}"): db.add(M.Loop(id=f"so_x{i}", owner_id=X, title=f"{W} x{i}", template="T", status="released", drafts=[], members=[], notes=[], opened_at=1))
        db.commit()
    with plain(), S() as db:
        u = db.get(M.User, X); asked = []; e = db.get_bind(); f = lambda *a: asked.append(1); event.listen(e, "before_cursor_execute", f)
        try: got = S2.loops(db, u, W, 10)
        finally: event.remove(e, "before_cursor_execute", f)
        assert len(got) == 10 and len(asked) == 1
    with S() as db:
        for i in range(12): db.delete(db.get(M.Loop, f"so_x{i}"))
        db.commit()
CASES = [an_ordinary_account, a_private_account, somebody_gone, a_block_either_way, only_released_ones, it_is_one_query_and_a_full_page]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
