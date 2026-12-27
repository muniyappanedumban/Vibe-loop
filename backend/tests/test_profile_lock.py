"""users.profile and users.social are one JSON each and are written whole. A save that read them before another one wrote must not put the old values back:
"private" stays on when a mood, a bio or a privacy preset's neighbour is saved at the same moment."""
import ast
import pathlib
import pytest
from app import main, models as M, private_account, geo_india, public_site, routes_advertisers as AD, routes_identity as I, routes_onboarding as N, routes_profile as P, routes_signature as G, routes_social2 as S2

U = "pl_u"
def person(S):
    from app import seed
    from app.security import hash_password
    with S() as db:
        if not db.get(M.User, U): db.add(M.User(id=U, email="pl_u@example.com", handle="@pl_u", name="n", role="creator", hue=1, password_hash=hash_password(seed.DEMO_PASSWORD), verified=True))
        db.flush(); u = db.get(M.User, U); u.profile = {"chat_bio": "old", "moodDrop": {"moji": 1, "text": "", "at": 1}}; u.social = {"lessons": ["old"]}; u.settings = {}; db.commit()
from app import interests as IN
from tests.turns import blocked
def _first_interest(db):
    IN.ensure(db); return IN.catalog(db, "glow", "en", None)[0]["id"]
def region(u, db):
    return geo_india.set_region(geo_india.RegionIn(state="TN"), u, db)
ROUTES = {   # every route of a person that writes one of the two; the last test finds one that isn't here
    "mood": lambda u, db: P.put_mood(P.MoodIn(moji=5), u, db), "no mood": lambda u, db: P.clear_mood(u, db), "profile": lambda u, db: I.patch_profile(I.ProfilePatch(chat_bio="new"), u, db),
    "profile, null": lambda u, db: I.patch_profile(I.ProfilePatch(social_private=None, mood=3), u, db), "prefs": lambda u, db: main.put_social({"lessons": ["new"]}, u, db), "prefs, echo": lambda u, db: main.put_social({"privacy": dict(private_account.DEMO)}, u, db),
    "quiz": lambda u, db: N.quiz(N.QuizIn(answers={q["id"]: q["options"][0]["id"] for q in N.QUIZ}), u, db), "interests": lambda u, db: IN.put_mine(IN.MineIn(interests=[_first_interest(db)]), u, db), "progress": lambda u, db: N.progress(N.ProgressIn(step="welcome"), u, db),
    "personas": lambda u, db: G.put_personas(G.PersonasIn(), u, db), "hide ad": lambda u, db: AD.hide_ad("pl_ad", u, db), "unhide ad": lambda u, db: AD.unhide_ad("pl_ad", u, db), "ad prefs": lambda u, db: AD.put_ad_prefs(AD.AdPrefsIn(personalized=False), u, db),
    "dial": lambda u, db: S2.put_dial(S2.DialIn(friends=0.2, hype=0.2), u, db), "search engines": lambda u, db: public_site.put_seo(public_site.SeoIn(indexProfile=False), u, db), "region": region,
}
class open_doors:
    """The features' switches, and an ad to hide: not what is proved here."""
    def __enter__(self):
        self.keep = [(N, "_need", N._need), (G, "need", G.need), (S2, "_on", S2._on)]
        for m, n, _ in self.keep: setattr(m, n, lambda *a, **k: None)
    def __exit__(self, *a):
        for m, n, f in self.keep: setattr(m, n, f)
def stale(S, name, change):
    """The route's session has read the person; then somebody else's save is committed; then the route goes on."""
    person(S)
    db = S(); u = db.get(M.User, U); _ = (u.profile, u.social)
    if name == "hide ad":
        get = db.get; db.get = lambda m, k, *a, **kw: object() if m is AD.A.Campaign else get(m, k, *a, **kw)
    db.commit()      # the request's read is over (expire_on_commit is off: u keeps what it read)
    with S() as other: change(other.get(M.User, U)); other.commit()
    with open_doors(): ROUTES[name](u, db)
    db.close()
    with S() as d: x = d.get(M.User, U); return dict(x.profile or {}), dict(x.social or {})

def nothing_puts_the_old_values_back(S):
    for name in ROUTES:
        p, s = stale(S, name, lambda x: (setattr(x, "profile", {**x.profile, "social_private": True, "other": 1}), setattr(x, "social", {**x.social, "privacy": {"privateAccount": True, "searchEngines": False}, "other": 2})))
        assert p.get("social_private") is True and p.get("other") == 1 and s.get("other") == 2 and s["privacy"]["privateAccount"] is True, (name, p, s)
def what_the_route_writes_is_there(S):
    def after(name): return stale(S, name, lambda x: setattr(x, "profile", {**x.profile, "other": 1}))
    assert after("mood")[0]["moodDrop"]["moji"] == 5 and after("profile")[0]["chat_bio"] == "new" and after("prefs")[1]["lessons"] == ["new"] and after("interests")[1]["interests"] and after("dial")[1]["feedDial"]["friends"] == 0.2
    assert after("ad prefs")[1]["adPrefs"]["personalized"] is False and after("hide ad")[1]["adPrefs"]["hidden"] == ["pl_ad"] and "personas" in after("personas")[0] and after("search engines")[1]["privacy"]["searchEngines"] is False and after("progress")[1]["onboarding"]["step"] == "welcome"
def a_preset_is_the_persons_own_word_also_then(S):
    for name, want in (("open", False), ("ghost", True)):
        person(S); db = S(); u = db.get(M.User, U); db.commit()
        with S() as other: x = other.get(M.User, U); x.profile = {**x.profile, "social_private": not want, "other": 1}; other.commit()
        with open_doors(): N.privacy_preset(N.PresetIn(preset=name), u, db)
        db.close()
        with S() as d: p = d.get(M.User, U).profile; assert p["social_private"] is want and p["other"] == 1
def a_name_and_a_bio_in_the_same_save(S):
    """fresh() comes first: what the same route sets on the person isn't lost."""
    person(S)
    with S() as db: I.patch_profile(I.ProfilePatch(name="New", social_bio="b", chat_bio="c", last_seen_visible=False), db.get(M.User, U), db)
    with S() as db: u = db.get(M.User, U); assert (u.name, u.bio, u.profile["chat_bio"], u.last_seen_visible) == ("New", "b", "c", False)
    with S() as db: main.put_social({"bio": "x", "lessons": ["l"]}, db.get(M.User, U), db)
    with S() as db: u = db.get(M.User, U); assert u.bio == "x" and u.social["lessons"] == ["l"]
def duets_as_the_server_acts(S):
    from app.routes_duet import author_allows, duets_allowed
    from app.routes_duet import OFF
    person(S)
    for profile, settings, want in (({}, {}, True), ({}, {"allowDuets": True}, True), ({}, {"allowDuets": False}, False), ({"teen": True}, {}, False), ({"teen": True}, {"allowDuets": True}, False), ({"teen": False}, {}, True), (None, None, True)):
        with S() as db: u = db.get(M.User, U); u.profile, u.settings = profile, settings; db.commit()
        with S() as db:
            u = db.get(M.User, U); b = main.bootstrap(u, db); assert duets_allowed(u) is want and b["duetsAllowed"] is want and author_allows(db, u, M.Post(id="none")) is want, (profile, settings)
            assert b["settings"].get("allowDuets") == (settings or {}).get("allowDuets")      # what was chosen is left alone

def an_erased_account_is_not_written_into(S):
    """Let in before, waited for the erasure: refused, and the row stays as the erasure left it."""
    from fastapi import HTTPException
    for name in ROUTES:
        person(S); db = S(); u = db.get(M.User, U); _ = (u.profile, u.social, u.settings)
        if name == "hide ad": get = db.get; db.get = lambda m, k, *a, **kw: object() if m is AD.A.Campaign else get(m, k, *a, **kw)
        db.commit()
        with S() as o: x = o.get(M.User, U); x.name, x.bio, x.profile, x.social, x.settings = "Deleted account", "", {}, {}, {"deletedAt": 5, "deletedBy": "self"}; o.commit()
        with open_doors():
            try: ROUTES[name](u, db); code = 200
            except HTTPException as e: code = e.status_code
        db.close()
        with S() as d: x = d.get(M.User, U); assert code == 401 and (x.name, x.bio, x.profile, x.social) == ("Deleted account", "", {}, {}), (name, code, x.name, x.profile, x.social); x.settings = {}; d.commit()
CASES = [an_erased_account_is_not_written_into, nothing_puts_the_old_values_back, what_the_route_writes_is_there, a_preset_is_the_persons_own_word_also_then, a_name_and_a_bio_in_the_same_save, duets_as_the_server_acts]

@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

@pytest.mark.parametrize("name", ["mood", "profile", "prefs", "interests", "dial"])
def test_two_connections_at_once(client, name):
    """"Private on" is in the middle of its transaction: the other save waits for it, and then keeps it."""
    import threading
    from app.db import SessionLocal as S
    person(S); done = threading.Event()
    def other():
        with S() as db:
            with open_doors(): ROUTES[name](db.get(M.User, U), db)
        done.set()
    with S() as db:
        u = db.get(M.User, U); private_account.fresh(db, u); private_account.set_private(u, True); db.flush()
        t = threading.Thread(target=other); t.start(); assert blocked(t) and not done.is_set(), "it didn't wait"
        db.commit()
    t.join(20); assert done.is_set()
    with S() as db: assert db.get(M.User, U).profile["social_private"] is True

# Who writes u.profile / u.social without fresh(), and why that is right.
WITHOUT = {"interests.py": {"_mirror": "called after fresh() by put_mine and admin_merge"}, "routes_profile.py": {"apply_v4_profile": "called after fresh() by routes_identity.patch_profile, its only caller"}, "new_accounts.py": {"apply_defaults": "a new account, not committed yet"}, "routes_trust.py": {"apply_age": "a new account, not committed yet"}, "private_account.py": {"set_private": "called after fresh()"}, "moving_face.py": {"put": "called after fresh() by routes_identity.patch_profile, its only caller"}, "routes_onboarding.py": {"_social": "called after fresh()"}, "signup_id.py": {"mark_new": "a new account, not committed yet, or called after fresh() by signup_proof.done"}, "seed.py": None}
def writers(tree):
    for f in ast.walk(tree):
        if not isinstance(f, ast.FunctionDef): continue
        w = [n for n in ast.walk(f) if isinstance(n, (ast.Assign, ast.AugAssign)) for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Attribute) and e.attr in ("profile", "social")]
        calls = [n for n in ast.walk(f) if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) in ("_social", "set_private")]
        if w or calls: yield f, min(n.lineno for n in w + calls)
def unlocked():
    root = pathlib.Path(main.__file__).parent; out = []
    for p in sorted(root.rglob("*.py")):
        known = WITHOUT.get(p.name, {})
        if known is None: continue
        for f, line in writers(ast.parse(p.read_text())):
            if f.name in known: continue
            locks = [n.lineno for n in ast.walk(f) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "fresh"]
            if not locks or min(locks) >= line: out.append(f"{p.name}:{f.name}")
    return out
def test_every_writer_locks_first(): assert unlocked() == []
