"""POST /reports: no report is lost. Kept and marked for staff when the target is gone or of an unknown kind; refused only when it is about nothing at all."""
import pytest
from types import SimpleNamespace as N
from fastapi import HTTPException
from sqlalchemy import select, func
from app import main, models as M, report_target as RT, ads_auction as A

def fetch(S, m, k):
    with S() as db: return db.get(m, k)
def ask_db(S, f):
    with S() as db: return f(db)
def things(S):
    from app.models_ads import Campaign
    from app.routes_blink_stickers import BlinkSticker
    with S() as db:
        db.add(M.Post(id="rt_post", author_id="u1", kind="thought", text="t", hue=1, mood="Happy", interest="Food")); db.add(M.Spark(id="rt_spark", author_id="u1", hue=1, text="t")); db.flush()
        db.add(M.Comment(id="rt_cm", post_id="rt_post", by="u2", text="t")); db.add(M.Status(id="rt_st", user_id="u1", kind="text", text="t", audience="public")); db.add(BlinkSticker(id="rt_sk", spark_id="rt_spark", kind="question", config={})); db.commit()
HERE = ["rt_post", "u1", "rt_spark", "rt_cm", "status:rt_st", "sticker:rt_sk", "post:rt_post", "user:u1", "comment:rt_cm", "spark:rt_spark", "ad:cmp_1", "ad:house-3"]
GONE = ["nobody", "deleted_post", "status:nope", "sticker:nope", "post:nope", "user:nope", "campaign:nope", "status:rt_post", "job:j1"]; ODD = ["thing:t1", "meeting:m", "nope:u1", "a:b:c", "x" * 80]
def send(S, target, who="u3", reason="Harassment", full=False):
    with S() as db:
        try: r = main.report({"target": target, "reason": reason}, db.get(M.User, who), db); return r if full else r["status"]
        except HTTPException as e: db.rollback(); return e.status_code
def count(S, m=M.Report):
    with S() as db: return db.scalar(select(func.count()).select_from(m))
def desk(S):
    with S() as db: return {r["target"]: r["targetState"] for r in main.admin_reports(200, 0, db.get(M.User, "usr_admin"), db)}
def nothing_is_lost(S):
    things(S)
    for t in HERE + GONE + ODD: n = count(S); assert send(S, t) == "open" and count(S) == n + 1, t
    d = desk(S); assert {t: d[t] for t in HERE} == dict.fromkeys(HERE, "here") and {t: d[t] for t in GONE} == dict.fromkeys(GONE, "gone") and {t: d[t] for t in ODD[:4]} == dict.fromkeys(ODD[:4], "unknown kind")
def deleted_after_it_was_seen(S):
    things(S); assert send(S, "status:rt_st") == "open" and desk(S)["status:rt_st"] == "here"
    with S() as db: db.delete(db.get(M.Status, "rt_st")); db.commit()
    assert desk(S)["status:rt_st"] == "gone" and send(S, "status:rt_st", "u4") == "open"
def about_nothing_is_refused(S):
    for t in ("", "   ", None, 5, ["u1"], {"id": "u1"}, True, "undefined", "null", "NULL", "ad:", "ad:undefined", "ad:null", ":u1", "status: ", "[object Object]", "x" * 81): n = count(S); assert send(S, t) == 400 and count(S) == n, t
def what_app_206_sends_from_privacy_and_safety(S):
    """Its body, word for word: {"target": "general", "reason": "Harassment"}. It stays a report, and a ticket where the person can be asked back."""
    for reason, cat, pr in (("Harassment", "harassment", "high"), ("Impersonation", "impersonation", "urgent"), ("Spam", "violation", "normal"), ("Misinformation", "violation", "normal"), ("Copyright", "violation", "normal"), ("", "complaint", "normal"), ("Something", "complaint", "normal")):
        a, b = count(S), count(S, M.Ticket); r = send(S, "general", reason=reason, full=True); assert r["status"] == "open" and count(S) == a + 1 and count(S, M.Ticket) == b + 1 - (reason in ("Misinformation", "Copyright", "Something"))      # the same kind again: the same ticket
        with S() as db: t = db.scalar(select(M.Ticket).where(M.Ticket.code == r["ticket"])); assert (t.category, t.priority, t.reporter_id, t.target_type, t.target_id, t.status) == (cat, pr, "u3", "none", None, "open") and any((reason or "no reason given") in x for x in (t.details, t.history[-1]["public"])) and t.history[0]["public"]
    assert desk(S)["general"] == "no target" and "ticket" not in send(S, "u1", full=True)
def tapped_again_is_one_ticket(S):
    a, b = count(S), count(S, M.Ticket); x = [send(S, "general", reason="Harassment", full=True)["ticket"] for _ in range(4)]; assert len(set(x)) == 1 and count(S) == a + 4 and count(S, M.Ticket) == b + 1      # every report is kept
    with S() as db: t = db.scalar(select(M.Ticket).where(M.Ticket.code == x[0])); assert len(t.history) == 4 and t.priority == "high"; t.status = "closed"; db.commit()
    assert send(S, "general", reason="Harassment", full=True)["ticket"] != x[0] and send(S, "general", "u4", full=True)["ticket"] != x[0] and send(S, "general", reason="Spam", full=True)["ticket"] != x[0]
def the_staffs_list_asks_few_questions(S):
    from sqlalchemy import event as ev
    things(S)
    for i in range(40): send(S, f"nobody{i}"); send(S, "status:rt_st"); send(S, "u1")
    with S() as db:
        a = db.get(M.User, "usr_admin"); n = []; hook = lambda *x: n.append(1); ev.listen(db.get_bind(), "before_cursor_execute", hook)
        try: rows = main.admin_reports(100, 0, a, db)
        finally: ev.remove(db.get_bind(), "before_cursor_execute", hook)
        assert len(rows) == 100 and len(n) <= 8, len(n)
def what_app_206_sends_elsewhere(S):
    things(S)
    for body in ({"target": "rt_post", "reason": "Reported from the feed"}, {"target": "status:rt_st", "reason": "Reported Mood"}, {"target": "ad:cmp_1", "reason": "Reported from a sponsored post"}, {"target": "u1", "reason": "Spam message request"}):
        with S() as db: assert main.report(body, db.get(M.User, "u3"), db)["status"] == "open", body
def who_counts_against_an_ad(S):
    with S() as db:
        from app.models_ads import Advertiser
        db.add(Advertiser(**{k: v for k, v in (("id", "adv1"), ("owner_id", "u6"), ("business_name", "Shop"), ("legal_name", "Shop"), ("email", "s@e.com"), ("category", "shop"), ("status", "approved")) if hasattr(Advertiser, k)})); db.add(M.KV(ns="org", key="adv1", value={"members": {"u5": {"role": "admin"}}})); db.commit()
    c = N(id="cmp_1", advertiser_id="adv1", targeting={}); n = lambda: ask_db(S, lambda db: A.reporters(db, c)); q = lambda k=None: ask_db(S, lambda db: A.quality(db, c, db.get(M.User, "u1"), 0.01, {"ctrPrior": 0.01, **({"reportMinPeople": k} if k is not None else {})}))
    clean = q()
    for _ in range(3): send(S, "ad:cmp_1", "u1")
    send(S, "campaign:cmp_1", "u1"); assert n() == 1      # one person is one
    for w in ("u5", "u6"): send(S, "ad:cmp_1", w)      # the advertiser's own people
    assert n() == 1; send(S, "ad:other", "u2"); assert n() == 1
    for w in ("u2", "u3", "u4"): send(S, "ad:cmp_1", w)
    assert n() == 4 and q() == clean      # fewer than five: nothing
    send(S, "campaign:cmp_1", "m1"); assert n() == 5 and round(clean - q(), 6) == 0.5 and round(clean - q(2), 6) == 0.5 and q(6) == clean
    with S() as db: db.get(M.User, "m1").suspended = True; db.commit()
    assert n() == 4 and q() == clean
    with S() as db: u = db.get(M.User, "m1"); u.suspended = False; u.settings = {"deletedAt": 1}; db.commit()
    assert n() == 4
    for odd in (0, None, -3, 1, "x", "5", [], {}, 2.5, True, 10**9): assert A.report_min({"reportMinPeople": odd}) == 5 and q(odd) == clean, odd      # never an error in an ad slot
    assert A.report_min({}) == 5 and A.report_min({"reportMinPeople": 2}) == 2 and A.report_min({"reportMinPeople": 100_000}) == 100_000
    from sqlalchemy import event as ev
    with S() as db:      # the questions don't grow with the reporters
        n = []; hook = lambda *x: n.append(1); ev.listen(db.get_bind(), "before_cursor_execute", hook)
        try: A.reporters(db, c); one = len(n); [db.add(M.Report(reporter_id=w, target="ad:cmp_1", reason="x")) for w in ("u1", "u2", "u3", "u4", "m1") * 5]; db.flush(); n.clear(); A.reporters(db, c); assert 0 < len(n) <= one + 1, (len(n), one)
        finally: ev.remove(db.get_bind(), "before_cursor_execute", hook); db.rollback()
    assert A.AUCTION_DEFAULTS["reportMinPeople"] == 5 and ask_db(S, lambda db: A.reporters(db, N(id="nope", targeting={}))) == 0
def a_post_is_still_hidden_after_enough_reports(S):
    from app import user_app
    things(S); keep, user_app.setting = user_app.setting, lambda db, k, *a: 2 if k == "limits.autoHideReports" else keep(db, k, *a)
    try: send(S, "rt_post", "u3"); send(S, "rt_post", "u3"); hidden = lambda: fetch(S, M.Post, "rt_post").hidden; assert not hidden(); send(S, "rt_post", "u4"); assert hidden()
    finally: user_app.setting = keep
CASES = [tapped_again_is_one_ticket, the_staffs_list_asks_few_questions, nothing_is_lost, deleted_after_it_was_seen, about_nothing_is_refused, what_app_206_sends_from_privacy_and_safety, what_app_206_sends_elsewhere, who_counts_against_an_ad, a_post_is_still_hidden_after_enough_reports]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

def test_a_reported_comment_is_taken_away(client, admin, riya):
    from app.db import SessionLocal
    from tests.conftest import login
    with SessionLocal() as db: db.add(M.Post(id="rc_p", author_id="u1", kind="thought", text="t", hue=1, mood="Happy", interest="Food")); db.flush(); db.add(M.Comment(id="rc_c", post_id="rc_p", by="u2", text="mean words")); db.commit()
    h = login(client, "u3@demo.vibeloop.app"); seen = lambda: "mean words" in client.get("/posts/rc_p/comments", headers=h).text  # noqa: E731
    r = client.post("/reports", headers=h, json={"target": "comment:rc_c", "reason": "Reported comment"}).json()["id"]; assert seen()
    assert client.patch(f"/admin/reports/{r}", headers=admin, json={"status": "removed", "reasonCode": "R-HARASS"}).status_code == 200 and not seen()
