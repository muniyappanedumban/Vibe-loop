"""A stranger reads nothing of a person who switched "Private account" on, whichever of the two switches it was; and an app that only repeats its settings
never makes anybody public. CASES call the routes' own functions on any session factory; the last part goes through the app."""
import pytest
from sqlalchemy import select, text
from app import main, models as M, routes_identity as I

DEMO = {"privateAccount": False, "teenSpace": False, "hideLikes": False, "commentGuard": True, "guardWords": ["spam", "fake followers"], "msgRequests": True}      # written out: what today's app sends before it has heard from the server
MOOD, PACK, BIO = 118, [7, 42, 118, 203, 77, 311], "Comedy shorts about office chai life · testing everything in Loops first"
BLOCK = {"privacy": DEMO, "reactionPack": PACK, "lessons": [], "profileMood": MOOD, "bio": BIO}
O, STRANGER, FOLLOWER = "pa_owner", "pa_stranger", "pa_follower"
PEOPLE = (O, STRANGER, FOLLOWER); ALL = set(PEOPLE); MINE = {O, FOLLOWER}
GLOW, HUSH, BOTH = ({}, {"privacy": {"privateAccount": True}}), ({"social_private": True}, {}), ({"social_private": True}, {"privacy": {"privateAccount": True}})
PRIVATE = [GLOW, HUSH, BOTH, ({"social_private": True}, {"privacy": DEMO}), ({"social_private": False}, {"privacy": {"privateAccount": True}}), ({"social_private": None}, {"privacy": {"privateAccount": True, "guardWords": []}})]
OPEN = [({}, {}), ({"social_private": False}, {}), ({}, {"privacy": {"privateAccount": False}}), ({}, {"privacy": {}}), ({}, {"privacy": None}), ({}, {"privacy": DEMO}), ({"social_private": None}, {"lessons": []}), (None, None)]
ROWS = PRIVATE + OPEN


def people(S, n=0, profile=None, social=None):
    """Three people and one post of the first. The stranger follows nobody."""
    with S() as db:
        if not db.get(M.User, O):
            from app import seed
            from app.security import hash_password
            pw = hash_password(seed.DEMO_PASSWORD)
            for i in PEOPLE: db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash=pw, verified=True))
            db.flush(); db.add(M.Edge(user_id=FOLLOWER, kind="follow", target=O)); db.add(M.Post(id="pa_post", author_id=O, kind="thought", text="pa only for followers", hue=1, mood="Happy", interest="Food")); db.commit()
        u = db.get(M.User, O); u.profile = profile; u.social = social; u.bio = "mine"; db.commit()
def row(S): 
    with S() as db: u = db.get(M.User, O); return dict(u.profile or {}), dict(u.social or {}), u.bio
def readers(S):
    """Who sees it, asked of every reading function by each of the three; they must all say the same."""
    from app import public_site, routes_feed as F, routes_v6, routes_insights  # noqa: F401
    from app.addons import routes_addons_b10 as T, routes_addons_b11 as E
    from app.v2common import prof
    out = []
    for how in ("bootstrap", "feed", "one post", "profile posts", "public site", "addons 10", "addons 10 rows", "addons 11", "hidden ids", "what the profile says"):
        seen = set()
        for i in PEOPLE:
            with S() as db:
                me, o = db.get(M.User, i), db.get(M.User, O)
                def ok(f):
                    from fastapi import HTTPException
                    try: f(); return True
                    except HTTPException as e: assert e.status_code in (403, 404), e.status_code; return False
                if how == "bootstrap": yes = any(p["id"] == "pa_post" for p in main.bootstrap(me, db)["social"]["posts"])
                elif how == "feed": yes = any(p["id"] == "pa_post" for p in F.feed("fresh", 0, None, me, db)["items"])
                elif how == "one post": yes = ok(lambda: F.viewable_post(db, "pa_post", me))
                elif how == "profile posts": yes = F.can_see(db, db.get(M.Post, "pa_post"), me)
                elif how == "public site": yes = public_site._visible_user(o) or i != STRANGER
                elif how == "addons 10": yes = ok(lambda: T.profile_owner(db, O, me))
                elif how == "addons 10 rows": yes = T.can_view(db, O, me, set(), set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == i, M.Edge.kind == "follow"))))
                elif how == "addons 11": yes = not E.hidden_from(db, me, O, set())
                elif how == "hidden ids": yes = O not in routes_v6.hidden_private(db, me)
                else: yes = not prof(o)["social_private"] or i != STRANGER
            if yes: seen.add(i)
        out.append((how, seen))
    assert len({frozenset(s) for _, s in out}) == 1, out
    return out[0][1]
def put(S, body):
    with S() as db: return main.put_social(dict(body), db.get(M.User, O), db)
def patch(S, **b):
    with S() as db: return I.patch_profile(I.ProfilePatch(**b), db.get(M.User, O), db)
def preset(S, name):
    from app import routes_onboarding as N
    with S() as db:
        u = db.get(M.User, O); p = N.PRESETS[name]; keep = N._need; N._need = lambda *a: None
        try: N.privacy_preset(N.PresetIn(preset=name), u, db)
        finally: N._need = keep
        return p


def either_switch_hides_from_a_stranger(S):
    for p, s in PRIVATE: people(S, 0, p, s); assert readers(S) == MINE, (p, s)
def an_open_account_is_read_by_everybody(S):
    for p, s in OPEN: people(S, 0, p, s); assert readers(S) == ALL, (p, s)
def the_list_for_sql_says_the_same_person_by_person(S):
    from app.private_account import is_private, private_ids
    for p, s in ROWS:
        people(S, 0, p, s)
        with S() as db: assert (O in private_ids(db)) is is_private(db.get(M.User, O)) is ((p, s) in PRIVATE), (p, s)
def what_cannot_be_read_counts_as_private(S):
    for raw, want in (('{"privacy": []}', True), ('{"privacy": "x"}', True), ('{"privacy": 5}', True), ('{"privacy": {"privateAccount": "yes"}}', True), ('{"privacy": {"privateAccount": 1}}', True), ('{"privacy": {"privateAccount": "false"}}', True),
                      ('{"privacy": {"privateAccount": null}}', False), ('{"privacy": {"guardWords": 5}}', False), ('{"lessons": 5}', False)):
        people(S, 0, {}, {})
        with S() as db: db.execute(text("update users set social = :s where id = :i"), {"s": raw, "i": O}); db.commit()
        assert readers(S) == (MINE if want else ALL), raw
def the_glow_switch_sets_the_one_truth(S):
    for pv in ({"privateAccount": True}, {**DEMO, "privateAccount": True}): people(S); put(S, {"privacy": pv}); assert row(S)[0]["social_private"] is True and readers(S) == MINE, pv
def an_echo_never_loosens(S):
    for p, s in PRIVATE:
        for b in (BLOCK, {"privacy": DEMO}, {"privacy": {**DEMO, "hideLikes": True}}, {"privacy": {"privateAccount": False}}, {"privacy": {"privateAccount": None}}, {"privacy": None}, {"privacy": {}}, {"lessons": []}, {**BLOCK, "profileMood": 5}):
            people(S, 0, p, s); put(S, b); assert readers(S) == MINE, (p, s, b)
def an_echo_leaves_an_open_account_open(S):
    for b in (BLOCK, {"privacy": {**DEMO, "hideLikes": True}}, {"privacy": {"privateAccount": False}}, {"privacy": None}, {"lessons": ["x"]}): people(S); put(S, b); assert readers(S) == ALL, b
def only_the_person_turns_it_off(S):
    for p, s in PRIVATE:
        people(S, 0, p, s); patch(S, social_private=False); assert readers(S) == ALL, (p, s)
        kept = {k: v for k, v in ((s.get("privacy") or {}).items()) if k != "privateAccount"}; now = row(S)[1].get("privacy") or {}
        assert all(now.get(k) == v for k, v in kept.items()), (now, kept)
        put(S, BLOCK); put(S, {"privacy": {**DEMO, "hideLikes": True}}); assert readers(S) == ALL      # and it stays off under an echo
def on_again_in_the_profile(S): people(S); patch(S, social_private=True); assert readers(S) == MINE
def the_profile_route_told_nothing_changes_nothing(S):
    for p, s in PRIVATE:
        for b in ({"social_private": None}, {"mood": 5}, {}): people(S, 0, p, s); patch(S, **b); assert readers(S) == MINE, (p, s, b)
    people(S); patch(S, social_private=None); assert readers(S) == ALL
def a_preset_is_the_persons_own_word(S):
    for name, want in (("open", ALL), ("balanced", ALL), ("ghost", MINE)):
        for p, s in (GLOW, HUSH, BOTH, ({}, {})): people(S, 0, p, s); assert preset(S, name)["profile"]["social_private"] is (want == MINE); assert readers(S) == want, (name, p, s)
def the_demo_takes_nothing_away(S):
    mine = {"hideLikes": True, "teenSpace": True, "commentGuard": False, "guardWords": ["a"], "msgRequests": False}
    people(S, 0, {}, {"privacy": mine, "profileMood": 5, "reactionPack": [1], "lessons": ["x"]}); put(S, BLOCK); _, s, bio = row(S)
    assert s == {"privacy": {**mine, "commentGuard": True}, "profileMood": 5, "reactionPack": [1], "lessons": ["x"]} and bio == "mine"
def what_was_chosen_beside_the_demo_is_kept(S):
    people(S, 0, {}, {"privacy": {"guardWords": ["a"]}, "profileMood": 5}); put(S, {**BLOCK, "profileMood": 9, "bio": "new"}); _, s, bio = row(S)
    assert s["profileMood"] == 9 and bio == "new" and s["privacy"]["guardWords"] == ["a"] and "reactionPack" not in s
def a_real_choice_is_kept(S):
    people(S, 0, {}, {"privacy": {"guardWords": ["a"], "hideLikes": True, "commentGuard": True}}); put(S, {"privacy": {"hideLikes": False, "commentGuard": False, "guardWords": []}, "profileMood": MOOD, "bio": "hello"}); _, s, bio = row(S)
    assert s["privacy"] == {"hideLikes": False, "commentGuard": False, "guardWords": []} and s["profileMood"] == MOOD and bio == "hello"
    put(S, {"bio": ""}); assert row(S)[2] == ""
def teen_space_and_demo_words_and_bio_in_a_partial_echo(S):
    people(S, 0, {}, {"privacy": {"teenSpace": True, "guardWords": ["a"]}}); put(S, {"privacy": {**DEMO, "hideLikes": True}, "bio": BIO}); _, s, bio = row(S)
    assert s["privacy"]["teenSpace"] is True and s["privacy"]["guardWords"] == ["a"] and s["privacy"]["hideLikes"] is True and bio == "mine"
    people(S); put(S, {"privacy": {"teenSpace": True}}); assert row(S)[1]["privacy"] == {"teenSpace": True}
def the_app_always_gets_a_whole_block(S):
    for p, s in ROWS:
        people(S, 0, p, s)
        with S() as db: b = main.bootstrap(db.get(M.User, O), db)["social"]["privacy"]
        if b is None: assert (p, s) not in PRIVATE; continue
        assert set(DEMO) <= set(b) and isinstance(b["guardWords"], list) and b["privateAccount"] is ((p, s) in PRIVATE), (p, s, b)
def a_private_null_word_list_does_not_break(S):
    people(S, 0, {}, {"privacy": {"guardWords": None, "commentGuard": None, "privateAccount": True}})
    with S() as db: b = main.bootstrap(db.get(M.User, O), db)["social"]["privacy"]
    assert b == {**DEMO, "privateAccount": True}
def a_request_to_follow_waits(S):
    from app.routes_v6 import follow_toggle
    for p, s in (GLOW, HUSH):
        people(S, 0, p, s)
        with S() as db: assert follow_toggle(db, db.get(M.User, STRANGER), O)["state"] == "requested"; follow_toggle(db, db.get(M.User, STRANGER), O)
    people(S)
    with S() as db: assert follow_toggle(db, db.get(M.User, STRANGER), O) is None

class requests_switch:
    """The admin switch followRequests, wherever a route's module asks for it."""
    def __init__(self, on): self.on = on
    def __enter__(self):
        from app import realtime, routes_v6
        self.keep = [(m, m.feature) for m in (realtime, routes_v6)]
        for m, f in self.keep: m.feature = lambda db, u, name, f=f: self.on if name == "followRequests" else f(db, u, name)
    def __exit__(self, *a):
        for m, f in self.keep: m.feature = f

def no_switch_opens_a_private_account(S):
    for on in (False, True):
        with requests_switch(on):
            for p, s in PRIVATE: people(S, 0, p, s); assert readers(S) == MINE, (on, p, s)
            for p, s in OPEN: people(S, 0, p, s); assert readers(S) == ALL, (on, p, s)
def follow(S, who=STRANGER):
    from fastapi import HTTPException
    with S() as db:
        try: return main.toggle_edge("follow", O, db.get(M.User, who), db)["state"]
        except HTTPException as e: return e.status_code
def edge(S, who=STRANGER):
    with S() as db: return db.get(M.Edge, (who, "follow", O)) is not None
def pending(S):
    with S() as db: return len(list(db.scalars(select(M.FollowRequest).where(M.FollowRequest.to_id == O, M.FollowRequest.status == "pending"))))
def nobody_follows_a_private_account_without_being_accepted(S):
    from app import routes_onboarding as N
    for p, s in (GLOW, HUSH):
        people(S, 0, p, s)
        with requests_switch(False):
            assert follow(S) == 403 and not edge(S) and pending(S) == 0
            keep, N._need = N._need, lambda *a: None
            try:
                with S() as db: r = N.follow_many(N.FollowIn(ids=[O, FOLLOWER]), db.get(M.User, STRANGER), db)["results"]
            finally: N._need = keep
            assert r == {O: "skipped", FOLLOWER: "following"} and not edge(S) and pending(S) == 0      # the open one beside it goes on
            assert readers(S) == MINE
def an_open_account_is_followed_either_way(S):
    for on in (True, False):
        people(S)
        with requests_switch(on): assert follow(S) == "following" and edge(S) and follow(S) == "none" and not edge(S)
def a_waiting_request_stays_and_can_be_removed_content(S):
    people(S, 0, *HUSH)
    with requests_switch(True): assert follow(S) == "requested" and pending(S) == 1
    with requests_switch(False):
        assert pending(S) == 1 and not edge(S) and readers(S) == MINE
        assert follow(S) == "none" and pending(S) == 0 and not edge(S)
        assert follow(S) == 403
    with requests_switch(True): assert follow(S) == "requested" and pending(S) == 1
def a_follower_goes_and_does_not_come_back_unasked(S):
    people(S, 0, *GLOW)
    with requests_switch(False): assert follow(S, FOLLOWER) == "none" and not edge(S, FOLLOWER) and follow(S, FOLLOWER) == 403 and not edge(S, FOLLOWER)
    from app.routes_v6 import hidden_private
    with S() as db: assert O in hidden_private(db, db.get(M.User, FOLLOWER)) and O not in hidden_private(db, db.get(M.User, O))
def _gate_open(f):
    from app import routes_soc_originals as R
    keep, R._gate = R._gate, lambda *a: None
    try: return f(R)
    finally: R._gate = keep
def color_day_and_fame_and_trends_name_nobody_private(S):
    from app import regional_trends as T
    from app.models_signals import PostView
    import datetime as dt
    people(S)
    with S() as db:
        p = db.get(M.Post, "pa_post"); p.tags = ["colorday", "patag"]; p.sound = "pasound"; p.audience = "public"; p.at = M.now_ms()
        for i, v in enumerate(PEOPLE): db.get(M.User, v).state = "ZQ"; db.add(PostView(id=9000 + i, post_id="pa_post", viewer_id=v, day=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"), last_at=M.now_ms()))
        db.commit()
    def colour(i):
        with S() as db: return "pa_post" in _gate_open(lambda R: R.colorday(db.get(M.User, i), db))["posts"]
    def famous(i):
        out = set(); keep = None
        def ask(R):
            nonlocal keep
            t0, keep = R.time.time(), R.time
            class Clock: pass
            try:
                for k in range(12): c = Clock(); c.time = lambda k=k: t0 + 60 * k; R.time = c; out.add((R.fame(db.get(M.User, i), db)["creator"] or {}).get("id"))
            finally: R.time = keep
        with S() as db: _gate_open(ask)
        return O in out
    def trend():
        with S() as db: r = T.compute(db, 24, "ZQ", None)
        return [x["key"] for x in r["tags"] if x["key"] == "patag"], [x["key"] for x in r["sounds"] if x["key"] == "pasound"], [x["postId"] for x in r["posts"] if x["postId"] == "pa_post"]
    for p, s in OPEN: people(S, 0, p, s); assert all(colour(i) and famous(i) for i in PEOPLE) and trend() == (["patag"], ["pasound"], ["pa_post"]), (p, s)
    for p, s in PRIVATE: people(S, 0, p, s); assert {i for i in PEOPLE if colour(i)} == MINE and not any(famous(i) for i in PEOPLE) and trend() == ([], [], []), (p, s)
def color_day_shows_nobody_blocked(S):
    people(S)
    with S() as db: p = db.get(M.Post, "pa_post"); p.tags = ["colorday"]; p.audience = "public"; p.at = M.now_ms(); db.add(M.Edge(user_id=O, kind="block", target=STRANGER)); db.commit()
    with S() as db: assert "pa_post" not in _gate_open(lambda R: R.colorday(db.get(M.User, STRANGER), db))["posts"] and "pa_post" in _gate_open(lambda R: R.colorday(db.get(M.User, FOLLOWER), db))["posts"]

def club(S, viewer):
    from fastapi import HTTPException
    with S() as db:
        try: r = _gate_open(lambda R: R.first100(O, db.get(M.User, viewer), db)); return r["count"], sorted(m["handle"] for m in r["members"]), r["youreIn"]
        except HTTPException as e: return e.status_code
def set_user(S, uid, **kw):
    with S() as db:
        x = db.get(M.User, uid)
        for k, v in kw.items(): setattr(x, k, v)
        db.commit()
def the_first_hundred_are_named_only_to_those_who_may_see_them(S):
    F = "@" + FOLLOWER
    for p, s in OPEN: people(S, 0, p, s); assert club(S, STRANGER) == (1, [F], False) and club(S, FOLLOWER) == (1, [F], True) and club(S, O) == (1, [F], False), (p, s)
    for p, s in PRIVATE: people(S, 0, p, s); assert club(S, STRANGER) == (1, [], False) and club(S, FOLLOWER) == (1, [F], True) and club(S, O) == (1, [F], False), (p, s)
    people(S)
    for p, s in (GLOW, HUSH):      # the member is private: only for himself and those who follow him
        set_user(S, FOLLOWER, profile=p, social=s); assert club(S, STRANGER) == (1, [], False) and club(S, O) == (1, [], False) and club(S, FOLLOWER) == (1, [F], True)
    set_user(S, FOLLOWER, profile={}, social={}); assert club(S, STRANGER) == (1, [F], False)
    set_user(S, FOLLOWER, suspended=True); assert club(S, STRANGER) == (1, [], False)
    set_user(S, FOLLOWER, suspended=False, settings={"deletedAt": 1}); assert club(S, STRANGER) == (1, [], False)
    set_user(S, FOLLOWER, settings={}); set_user(S, O, suspended=True); assert club(S, STRANGER) == 404
    set_user(S, O, suspended=False, settings={"deletedAt": 1}); assert club(S, STRANGER) == 404
    set_user(S, O, settings={})
    for a, b in ((FOLLOWER, STRANGER), (STRANGER, FOLLOWER)):
        with S() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
        assert club(S, STRANGER) == (1, [], False) and club(S, O) == (1, [F], False)
        with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
    for a, b in ((O, STRANGER), (STRANGER, O)):
        with S() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
        assert club(S, STRANGER) == 404 and club(S, FOLLOWER) == (1, [F], True)
        with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()

def the_words_of_an_echo(S):
    for pv, stored, want in ((DEMO, {}, DEMO["guardWords"]), (DEMO, {"guardWords": None}, DEMO["guardWords"]), (DEMO, {"guardWords": ["a"]}, ["a"]), (DEMO, {"guardWords": []}, []), ({**DEMO, "hideLikes": True}, {}, DEMO["guardWords"]), ({**DEMO, "hideLikes": True}, {"guardWords": ["a"]}, ["a"]), ({**DEMO, "guardWords": ["b"]}, {"guardWords": ["a"]}, ["b"])):
        people(S, 0, {}, {"privacy": stored}); put(S, {"privacy": pv}); assert row(S)[1]["privacy"]["guardWords"] == want, (pv, stored)      # what was held before this branch is held after it

CASES = [the_words_of_an_echo, no_switch_opens_a_private_account, nobody_follows_a_private_account_without_being_accepted, an_open_account_is_followed_either_way, a_waiting_request_stays_and_can_be_removed_content,
         a_follower_goes_and_does_not_come_back_unasked, color_day_and_fame_and_trends_name_nobody_private, color_day_shows_nobody_blocked, the_first_hundred_are_named_only_to_those_who_may_see_them,
         either_switch_hides_from_a_stranger, an_open_account_is_read_by_everybody, the_list_for_sql_says_the_same_person_by_person, what_cannot_be_read_counts_as_private, the_glow_switch_sets_the_one_truth,
         an_echo_never_loosens, an_echo_leaves_an_open_account_open, only_the_person_turns_it_off, on_again_in_the_profile, the_profile_route_told_nothing_changes_nothing, a_preset_is_the_persons_own_word,
         the_demo_takes_nothing_away, what_was_chosen_beside_the_demo_is_kept, a_real_choice_is_kept, teen_space_and_demo_words_and_bio_in_a_partial_echo, the_app_always_gets_a_whole_block,
         a_private_null_word_list_does_not_break, a_request_to_follow_waits]

@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)


def test_through_the_app(client):
    from app.db import SessionLocal
    from tests.conftest import login
    people(SessionLocal); who = {i: login(client, f"{i}@example.com") for i in PEOPLE}
    def seen(): return {i for i in PEOPLE if any(p["id"] == "pa_post" for p in client.get("/bootstrap", headers=who[i]).json()["social"]["posts"])}
    assert seen() == ALL
    assert client.put("/social-prefs", headers=who[O], json={"privacy": {**DEMO, "privateAccount": True}}).status_code == 200 and seen() == MINE
    assert client.get("/me/profile", headers=who[O]).json()["social_private"] is True
    assert client.put("/social-prefs", headers=who[O], json=BLOCK).status_code == 200 and seen() == MINE
    assert client.patch("/me/profile", headers=who[O], json={"social_private": False}).status_code == 200 and seen() == ALL

@pytest.mark.parametrize("social,word,held", [({}, "buy fake followers here", True), ({}, "spam", True), ({}, "lovely", False), ({"privacy": {"guardWords": None}}, "spam", True), ({"privacy": {"guardWords": ["x"]}}, "spam", False), ({"privacy": {"guardWords": []}}, "spam", False), ({"privacy": DEMO}, "buy fake followers here", True)])
def test_the_words_the_screen_shows_hold_a_comment(client, social, word, held):
    from app.db import SessionLocal
    from tests.conftest import login
    people(SessionLocal, 0, {}, social); r = client.post("/posts/pa_post/comments", headers=login(client, f"{STRANGER}@example.com"), json={"text": word}); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert db.scalar(select(M.Comment).where(M.Comment.post_id == "pa_post").order_by(M.Comment.at.desc())).held is held
