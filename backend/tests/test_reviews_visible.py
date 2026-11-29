"""Who may read vouches and Real Talk: as the profile, and as the product. Each refusal beside an allowed case."""
import pytest
from types import SimpleNamespace as N
from fastapi import HTTPException
from sqlalchemy import select
from app import models as M, routes_reviews as R, report_target as RT

O, A, B, V = "rv_owner", "rv_auth", "rv_auth2", "rv_view"
def people(S):
    with S() as db:
        for i in (O, A, B, V): db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash="x", verified=True))
        db.flush(); db.add(M.Product(id="rv_p", creator_id=O, title="P", desc="d", kind="preset", price=0, active=True)); db.flush()
        for i, a, n in (("v1", A, 5), ("v2", B, 2)): db.add(M.Review(id="vo" + i, type="vouch", author_id=a, target_id=O, rating=n, text="t")); db.add(M.Review(id="pr" + i, type="product", author_id=a, target_id="rv_p", rating=n, text="t"))
        db.commit()
def call(S, f, who=V):
    keep = R.gate, R.may_write
    R.gate = lambda *a: None
    try:
        with S() as db:
            try: return f(db.get(M.User, who), db)
            except HTTPException as e: db.rollback(); return e.status_code
    finally: R.gate = keep[0]
vouches = lambda S, who=V: call(S, lambda u, db: R.user_vouches(O, u, db), who)
talk = lambda S, who=V: call(S, lambda u, db: R.product_reviews("rv_p", u, db), who)
names = lambda d: d if isinstance(d, int) else sorted(x["author"]["id"] for x in d["items"])
def put(S, *rows):
    with S() as db: [db.add(r) for r in rows]; db.commit()
def drop(S, *keys):
    with S() as db: [db.delete(db.get(M.Edge, k)) for k in keys]; db.commit()
def set_(S, i, m=M.User, **kw):
    with S() as db: [setattr(db.get(m, i), k, v) for k, v in kw.items()]; db.commit()
def the_ordinary_way(S):
    people(S)
    for f in (vouches, talk): d = f(S); assert names(d) == [A, B] and d["count"] == 2 and d["avg"] == 3.5 and set(d) == {"avg", "count", "items"} and {"id", "type", "targetId", "rating", "text", "author", "at"} <= set(d["items"][0])
    assert call(S, lambda u, db: R.user_vouches("nobody", u, db)) == 404 and call(S, lambda u, db: R.product_reviews("nothing", u, db)) == 404
def a_block_with_the_owner(S):
    people(S)
    for k in ((V, "block", O), (O, "block", V)):
        put(S, M.Edge(user_id=k[0], kind="block", target=k[2])); assert vouches(S) == 404 and talk(S) == 404 and names(vouches(S, B)) == [A, B] and names(talk(S, B)) == [A, B]
        drop(S, k); assert names(vouches(S)) == [A, B] and names(talk(S)) == [A, B]
def a_block_with_an_author(S):
    people(S)
    for k in ((V, "block", A), (A, "block", V)):
        put(S, M.Edge(user_id=k[0], kind="block", target=k[2]))
        for f in (vouches, talk): d = f(S); assert names(d) == [B] and d["avg"] == 2 and d["count"] == 1 and names(f(S, O)) == [A, B] and f(S, O)["avg"] == 3.5
        drop(S, k)
def a_private_owner(S):
    people(S)
    for how in ({"profile": {"social_private": True}}, {"profile": {}, "social": {"privacy": {"privateAccount": True}}}):
        set_(S, O, **how); assert vouches(S) == {"avg": None, "count": 0, "items": []} and names(vouches(S, O)) == [A, B] and names(talk(S)) == [A, B]
        put(S, M.Edge(user_id=V, kind="follow", target=O)); assert names(vouches(S)) == [A, B]; drop(S, (V, "follow", O))
def whoever_is_gone(S):
    people(S); set_(S, A, suspended=True)
    for how in ({"suspended": True}, {"suspended": False, "settings": {"deletedAt": 1}}):
        set_(S, A, **how)
        for f in (vouches, talk): assert names(f(S)) == [B] and f(S)["count"] == 1 and f(S)["avg"] == 2
    for st in ({}, {"x": 1}): set_(S, A, settings=st); assert names(vouches(S)) == [A, B] and vouches(S)["count"] == 2
    set_(S, A, settings={"deleteAt": 9}); assert all(names(f(S)) == [B] and f(S)["count"] == 1 and f(S)["avg"] == 2 for f in (vouches, talk)); set_(S, A, settings={})      # leaving: hidden at once (39)
    for how in ({"suspended": True}, {"suspended": False, "settings": {"deletedAt": 1}}): set_(S, O, **how); assert vouches(S) == 404 and talk(S) == 404
    set_(S, O, settings={}); assert names(vouches(S)) == [A, B]
def a_product_that_is_switched_off(S):
    people(S); set_(S, "rv_p", M.Product, active=False); assert talk(S) == 404 and names(talk(S, O)) == [A, B] and names(vouches(S)) == [A, B]
def writing(S):
    people(S); put(S, M.StoreClaim(user_id=V, product_id="rv_p", creator_id=O), M.Friend(user_id=V, friend_id=O, close=False, bestie=False))
    product = lambda: call(S, lambda u, db: R.product_review("rv_p", R.ProductReviewIn(rating=4, text="good"), u, db))
    vouch = lambda: call(S, lambda u, db: R.vouch(R.VouchIn(userId=O, rating=4, text="good"), u, db))
    assert product()["rating"] == 4 and vouch()["rating"] == 4
    put(S, M.Edge(user_id=O, kind="block", target=V)); assert product() == 404 and vouch() == 403; drop(S, (O, "block", V))
    set_(S, "rv_p", M.Product, active=False); assert product() == 404; set_(S, "rv_p", M.Product, active=True)
    keep = R.may_write
    def no(db, u): raise HTTPException(403, "x")
    R.may_write = no
    try: assert product() == 403 and vouch() == 403 and names(talk(S)) == sorted([A, B, V])
    finally: R.may_write = keep
    assert product()["rating"] == 4
def tapped_twice(S):
    """Between the look and the write the other tap has written."""
    people(S)
    with S() as db:
        u, real = db.get(M.User, V), db.scalar; first = []
        def late(q, *a, **k):
            if not first: first.append(1); return None
            return real(q, *a, **k)
        db.add(M.Review(id="vofirst", type="vouch", author_id=V, target_id=O, rating=1, text="old")); db.flush(); db.scalar = late
        r, new = R.upsert(db, u, "vouch", O, 4, " new ", context="collab"); db.commit(); assert (r.id, new, r.rating, r.text, r.context) == ("vofirst", False, 4, "new", "collab")
        db.scalar = real; r, new = R.upsert(db, u, "product", "rv_p", 3, "x"); assert new
        db.commit()
def ones_own(S):
    people(S); kill = lambda i, who=A: call(S, lambda u, db: R.delete_mine(i, u, db), who)
    assert kill("vov1", V) == 404 and kill("nothing") == 404 and kill("vov1") == {"ok": True} and names(vouches(S)) == [B]
    set_(S, "prv1", M.Review, status="hidden"); assert kill("prv1") == {"ok": True}
    with S() as db: r = db.get(M.Review, "prv1"); assert r.status == "hidden" and r.text == ""
def staff(S):
    import inspect
    need = lambda f: next(c.cell_contents for c in inspect.signature(f).parameters["a"].default.dependency.__closure__ if isinstance(c.cell_contents, str))
    assert need(R.admin_reviews) == need(R.admin_patch_review) == "moderation" and need(R.admin_delete_review) == "moderation.delete"
def a_report(S):
    people(S)
    with S() as db: assert RT.state(db, "review:vov1") == "here" and RT.state(db, "review:nope") == "gone" and RT.well_formed("review:vov1") == "review:vov1"
CASES = [tapped_twice, the_ordinary_way, a_block_with_the_owner, a_block_with_an_author, a_private_owner, whoever_is_gone, a_product_that_is_switched_off, writing, ones_own, staff, a_report]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

def test_two_taps_at_once(client):
    import threading
    from app.db import SessionLocal as S
    people(S); err, gate = [], threading.Barrier(2)
    def go(n):
        try:
            with S() as db: u = db.get(M.User, V); gate.wait(10); R.upsert(db, u, "vouch", O, n, "t"); db.commit()
        except Exception as e: err.append(repr(e))
    ts = [threading.Thread(target=go, args=(n,)) for n in (3, 4)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    with S() as db: assert err == [] and len(db.scalars(select(M.Review).where(M.Review.author_id == V)).all()) == 1
