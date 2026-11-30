"""A boost changes a Blink's place in the tray, never who sees it."""
import pytest
from app import models as M, spark_boost as SB
from app.db import SessionLocal
from tests.conftest import login
from tests.test_spark_boost import creator_wallet, fake_provider, on  # noqa: F401  (fake_provider is autouse: no real Razorpay call)

H = 3_600_000
@pytest.fixture()
def tray(client, admin, riya):
    on(client, admin); return lambda: [(x["id"], bool(x.get("boosted"))) for x in client.get("/bootstrap", headers=riya).json()["social"]["sparks"]]
def blink(boost=True, author="u5", close=False, **kw):
    """Boosted straight in the database, as one bought before the rule would be."""
    with SessionLocal() as db:
        s = M.Spark(author_id=author, hue=1, text="x", at=M.now_ms() - H, close=close, **kw); db.add(s); db.flush()
        if boost: db.add(SB.SparkBoost(target_kind="blink", target_id=s.id, author_id=author, kind="awarded", max_impressions=100, by="t", ends_at=M.now_ms() + 24 * H))
        db.commit(); return s.id
def pref(db, kind, tt, target):
    from app.content_prefs import ContentPref
    db.add(ContentPref(user_id="usr_riya", module="glow", kind=kind, target_type=tt, target=target))
SWITCHES = ["hush", "glow"]   # the two "private account" switches: both count
def go_private(which="hush", on=True, uid="u5"):
    with SessionLocal() as db:
        u = db.get(M.User, uid)
        if which == "hush": u.profile = {**(u.profile or {}), "social_private": on}
        else: u.social = {**(u.social or {}), "privacy": {**((u.social or {}).get("privacy") or {}), "privateAccount": on}}
        db.commit()
def charged():
    with SessionLocal() as db: return db.query(SB.BoostImpression).count()

def test_a_boosted_blink_the_viewer_may_see_leads_the_tray(tray): i = blink(); t = tray(); assert t[0] == (i, True) and charged() == 1
def test_one_for_close_friends_stays_with_them(tray): i = blink(close=True); assert i not in {x for x, _ in tray()} and charged() == 0
def test_a_close_friend_sees_it_but_not_as_boosted(tray):
    with SessionLocal() as db: db.merge(M.Friend(user_id="u5", friend_id="usr_riya", close=True)); db.commit()
    i = blink(close=True); assert (i, False) in tray() and charged() == 0
@pytest.mark.parametrize("how,seen", [("nothing", True), ("muted", False), ("hidden", False), ("not interested", False), ("blocked", False), ("gone", False)])
def test_boosted_or_not_the_same_people_see_it(tray, how, seen):
    kw = {"expires_at": 1} if how == "gone" else {}; a, b = blink(True, **kw), blink(False, **kw); ids = {"hidden": "hide", "not interested": "ni"}
    with SessionLocal() as db:
        if how == "muted": pref(db, "mute", "author", "u5")
        elif how in ids: [pref(db, ids[how], "story", x) for x in (a, b)]
        elif how == "blocked": db.add(M.Edge(kind="block", user_id="usr_riya", target="u5"))
        db.commit()
    got = {x for x, _ in tray()}; assert (a in got, b in got) == (seen, seen) and charged() == int(seen)
@pytest.mark.usefixtures("dated")   # u5 opens a business account: a known adult
def test_buying_a_boost_for_close_friends_is_refused(client, admin):
    on(client, admin); h, _ = creator_wallet(client, admin); a, b = blink(False, close=True), blink(False)
    r = lambda i: client.post("/boosts", json={"targetKind": "blink", "targetId": i, "budget": 10000}, headers=h).status_code  # noqa: E731
    assert r(a) == 400 and r(b) == 200
def test_awarding_one_for_close_friends_is_refused(client, admin):
    on(client, admin); a, b = blink(False, close=True), blink(False)
    r = lambda i: client.post("/admin/boosts/award", json={"targetKind": "blink", "targetId": i, "impressions": 10, "reason": "community pick"}, headers=admin).status_code  # noqa: E731
    assert r(a) == 400 and r(b) == 200

@pytest.mark.parametrize("which", SWITCHES)
@pytest.mark.parametrize("follows", [True, False])
def test_a_private_accounts_blink_is_never_boosted(tray, follows, which):
    i = blink(); go_private(which)
    with SessionLocal() as db:
        db.query(M.Edge).filter_by(kind="follow", user_id="usr_riya", target="u5").delete()
        if follows: db.add(M.Edge(kind="follow", user_id="usr_riya", target="u5"))
        db.commit()
    t = tray(); assert ((i, False) in t) is follows and (i, True) not in t and charged() == 0
@pytest.mark.usefixtures("dated")   # u5 opens a business account: a known adult
@pytest.mark.parametrize("kind", ["post", "blink"])
@pytest.mark.parametrize("which", SWITCHES)
@pytest.mark.parametrize("is_private,code", [(True, 400), (False, 200)])
def test_a_private_account_cannot_buy_or_be_given_one(client, admin, kind, is_private, code, which):
    """The allowed case has the switch stored as off, not missing."""
    from tests.test_spark_boost import post
    on(client, admin); h, _ = creator_wallet(client, admin); a, b = (post("u5"), post("u5")) if kind == "post" else (blink(False), blink(False))
    go_private(which, is_private)
    assert client.post("/boosts", json={"targetKind": kind, "targetId": a, "budget": 10000}, headers=h).status_code == code
    assert client.post("/admin/boosts/award", json={"targetKind": kind, "targetId": b, "impressions": 10, "reason": "community pick"}, headers=admin).status_code == code
@pytest.mark.parametrize("how,boosted,seen", [("nothing", True, True), ("private", False, True), ("private glow", False, True), ("muted", False, False), ("not interested", False, False), ("hidden", False, False), ("circle", False, None)])
def test_boosted_posts_the_same(client, admin, riya, how, boosted, seen):
    """The feed only boosts candidates that passed the filters; a private account's post (here: followed) is not boosted."""
    from tests.test_spark_boost import item, post
    on(client, admin); pid = post("u5", audience="circle" if how == "circle" else "public")
    with SessionLocal() as db:
        db.add(SB.SparkBoost(target_kind="post", target_id=pid, author_id="u5", kind="awarded", max_impressions=100, by="t", ends_at=M.now_ms() + 24 * H))
        if not db.query(M.Edge).filter_by(kind="follow", user_id="usr_riya", target="u5").count(): db.add(M.Edge(kind="follow", user_id="usr_riya", target="u5"))
        if how == "muted": pref(db, "mute", "author", "u5")
        elif how in ("not interested", "hidden"): pref(db, "ni" if how == "not interested" else "hide", "post", pid)
        db.commit()
    if how.startswith("private"): go_private("glow" if how.endswith("glow") else "hush")
    it = item(client, riya, pid); assert bool(it and it.get("boosted")) is boosted and charged() == int(boosted) and (seen is None or bool(it) is seen)
def test_without_a_birth_date_there_is_no_account_and_no_boost(client, admin):
    """The seed's people have no date of birth: nobody knows that they are adults."""
    on(client, admin); h = login(client, "u5@demo.vibeloop.app"); i = blink(False)
    for r in (client.post("/business/account", json={"businessName": "Creator Biz", "email": "c@b.co", "category": "other"}, headers=h), client.post("/boosts", json={"targetKind": "blink", "targetId": i, "budget": 10000}, headers=h)):
        assert r.status_code == 403 and "date of birth" in r.text, r.text      # for that reason, not because something is switched off
    with SessionLocal() as db: assert db.query(SB.SparkBoost).count() == 0
