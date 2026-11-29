"""The list of places from public Drops (no Maps key): only labels that several different, visible, public people used; nobody's own place, name of it or position."""
import pytest
from sqlalchemy import select
from app import models as M, routes_places as P

ME, OTHERS = "kp_me", [f"kp_{i}" for i in range(6)]
def setup(S, n=5, place="Kp Lake", at=(12.98123, 77.62123), **post):
    with S() as db:
        for p in db.scalars(select(M.Post).where(M.Post.author_id.in_([ME, *OTHERS]))): db.delete(p)
        for e in db.scalars(select(M.Edge).where(M.Edge.kind == "block", M.Edge.user_id.in_([ME, *OTHERS]))): db.delete(e)
        for i in [ME, *OTHERS]:
            if not db.get(M.User, i): db.add(M.User(id=i, email=f"{i}@example.com", handle="@" + i, name="n", role="creator", hue=1, password_hash="x", verified=True)); db.flush()
            u = db.get(M.User, i); u.suspended, u.settings, u.profile, u.social = False, {}, {}, {}
        for i in OTHERS[:n]: db.add(M.Post(author_id=i, kind="thought", text="t", place=place, lat=at[0], lng=at[1], **post))
        db.commit()
def found(S, q="kp lake", who=ME, limit=10):
    with S() as db: return P._known_places(db, db.get(M.User, who), q, limit)
def several_people_are_a_place(S):
    setup(S, 6); assert found(S) == [{"name": "Kp Lake", "address": "", "lat": None, "lng": None, "placeId": None, "source": "vibeloop"}]
def one_person_many_times_is_not(S):
    setup(S, 1)
    with S() as db: [db.add(M.Post(author_id=OTHERS[0], kind="thought", text="t", place="Kp Lake", lat=12.9, lng=77.6)) for _ in range(40)]; db.commit()
    assert found(S) == []; setup(S, 4); assert found(S) == []
    with S() as db: db.add(M.Post(author_id=ME, kind="thought", text="t", place="Kp Lake", lat=1.0, lng=2.0)); db.commit()
    assert [x["lat"] for x in found(S)] == [1.0]      # my own label for me, with my own position, not theirs
    assert [(x["name"], x["lat"]) for x in found(S, who=OTHERS[5])] == [("Kp Lake", None)]
def asking_twice_tells_nothing_about_one_person(S):
    setup(S, 6)
    with S() as db:
        for n, p in enumerate(db.scalars(select(M.Post).where(M.Post.author_id.in_(OTHERS)).order_by(M.Post.author_id))): p.lat = 12.0 + n / 10
        db.commit()
    before = found(S)
    with S() as db: db.add(M.Edge(user_id=ME, kind="block", target=OTHERS[0])); db.commit()
    assert found(S) == before and before[0]["lat"] is None
def only_so_many_labels(S):
    setup(S); keep, P.LABELS = P.LABELS, 2
    try:
        with S() as db: [db.add(M.Post(author_id=i, kind="thought", text="t", place=f"Kp Lake {n}")) for i in OTHERS for n in range(4)]; db.commit()
        assert len(found(S)) == 2 and len(found(S, who=OTHERS[0])) <= 4
    finally: P.LABELS = keep
def who_does_not_count(S):
    def without(change):
        setup(S); assert found(S)
        with S() as db: change(db, db.get(M.User, OTHERS[0]), db.scalar(select(M.Post).where(M.Post.author_id == OTHERS[0]))); db.commit()
        return found(S)
    for k, change in {"suspended": lambda db, u, p: setattr(u, "suspended", True), "deleted": lambda db, u, p: setattr(u, "settings", {"deletedAt": 1}), "leaving": lambda db, u, p: setattr(u, "settings", {"deleteAt": 1}),
                      "private": lambda db, u, p: setattr(u, "profile", {"social_private": True}), "private in Glow": lambda db, u, p: setattr(u, "social", {"privacy": {"privateAccount": True}}),
                      "private and followed": lambda db, u, p: (setattr(u, "profile", {"social_private": True}), db.merge(M.Edge(user_id=ME, kind="follow", target=u.id))),
                      "I blocked": lambda db, u, p: db.add(M.Edge(user_id=ME, kind="block", target=u.id)), "blocked me": lambda db, u, p: db.add(M.Edge(user_id=u.id, kind="block", target=ME)),
                      "scheduled": lambda db, u, p: setattr(p, "publish_at", 2**45), "hidden": lambda db, u, p: setattr(p, "hidden", True), "circle": lambda db, u, p: setattr(p, "audience", "circle")}.items(): assert without(change) == [], k
def nobodys_position_is_shown(S):
    """Five accounts of one person around a victim: whatever they choose, the answer doesn't move."""
    seen = set()
    for at in (0.0, 45.0, 90.0):
        setup(S, 6)
        with S() as db:
            for p in db.scalars(select(M.Post).where(M.Post.author_id.in_(OTHERS[1:]))): p.lat = p.lng = at
            db.commit()
        seen |= {(x["lat"], x["lng"]) for x in found(S)}
    assert seen == {(None, None)} and [(x["lat"], x["lng"]) for x in found(S, who=OTHERS[0])] == [(12.98, 77.62)]      # one's own label: one's own position
def one_persons_position_is_not_shown(S):
    setup(S)
    with S() as db:
        for p in db.scalars(select(M.Post).where(M.Post.author_id.in_(OTHERS[1:]))): p.lat = p.lng = None
        db.commit()
    assert [(x["lat"], x["lng"]) for x in found(S)] == [(None, None)]
def coordinates_are_no_place(S):
    for label in ("Near 12.91, 77.56", "12.91,77.56", "-12.9 , -77.5", "12.91 77.56"):
        setup(S, place=label); assert found(S, "12.9") == [] and found(S, "12.9", OTHERS[0]) == [], label
def the_question_is_text(S):
    setup(S)
    for q in ("%%", "__", "kp_lake", "%lake"): assert found(S, q) == [], q
    assert found(S, "KP LAKE")
def hidden_ones_do_not_push_the_others_out(S):
    setup(S)
    with S() as db:
        for n in range(60): [db.add(M.Post(author_id=i, kind="thought", text="t", place=f"Kp Lake {n}", lat=1.0, lng=1.0, publish_at=2**45)) for i in OTHERS]
        db.commit()
    assert [x["name"] for x in found(S, limit=1)] == ["Kp Lake"]
CASES = [several_people_are_a_place, one_person_many_times_is_not, who_does_not_count, nobodys_position_is_shown, asking_twice_tells_nothing_about_one_person, only_so_many_labels, coordinates_are_no_place, the_question_is_text, hidden_ones_do_not_push_the_others_out]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
