"""POST /reports: what is reported must be there. A report about nothing looked sent and reached nobody."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select, func
from app import main, models as M
from app.report_target import exists

def things(S):
    from app.models_ads import Campaign
    from app.routes_blink_stickers import BlinkSticker
    with S() as db:
        db.add(M.Post(id="rt_post", author_id="u1", kind="thought", text="t", hue=1, mood="Happy", interest="Food")); db.add(M.Spark(id="rt_spark", author_id="u1", hue=1, text="t")); db.flush()
        db.add(M.Comment(id="rt_cm", post_id="rt_post", by="u2", text="t")); db.add(M.Status(id="rt_st", user_id="u1", kind="text", text="t", audience="public")); db.add(BlinkSticker(id="rt_sk", spark_id="rt_spark", kind="question", config={})); db.commit()
GOOD = ["rt_post", "u1", "rt_spark", "rt_cm", "status:rt_st", "sticker:rt_sk", "post:rt_post", "user:u1", "comment:rt_cm", "spark:rt_spark", "ad:cmp_1", "ad:house-3", " u1 "]
BAD = ["general", "nobody", "status:", "status:nope", "sticker:nope", "post:nope", "user:nope", "campaign:nope", "nope:u1", "ad:", "ad:undefined", "ad:null", ":u1", "rt_post:", "status:rt_post"]
def send(S, target, who="u3"):
    with S() as db:
        try: return main.report({"target": target, "reason": "Harassment"}, db.get(M.User, who), db)["status"]
        except HTTPException as e: return e.status_code
def count(S):
    with S() as db: return db.scalar(select(func.count()).select_from(M.Report))
def what_is_there_is_taken(S):
    things(S)
    for t in GOOD: n = count(S); assert send(S, t) == "open" and count(S) == n + 1, t
def what_is_not_is_refused_and_nothing_is_stored(S):
    things(S)
    for t in BAD: n = count(S); assert send(S, t) == 404 and count(S) == n, t
    for t in ("", "   ", None, 5, ["u1"], {"id": "u1"}): n = count(S); assert send(S, t) in (400, 404, 422) and count(S) == n, t
def an_ad_that_was_reported_counts_for_its_auction(S):
    from types import SimpleNamespace as N
    from app import ads_auction as A
    things(S); c = N(id="cmp_1", targeting={})
    with S() as db: before = A.quality(db, c, db.get(M.User, "u4"), 0.01, {"ctrPrior": 0.01})
    send(S, "ad:cmp_1"); send(S, "ad:other")
    with S() as db: assert round(before - A.quality(db, c, db.get(M.User, "u4"), 0.01, {"ctrPrior": 0.01}), 6) == 0.1
def a_post_is_still_hidden_after_enough_reports(S):
    from app import user_app
    things(S); keep, user_app.setting = user_app.setting, lambda db, k, *a: 2 if k == "limits.autoHideReports" else keep(db, k, *a)
    try: send(S, "rt_post", "u3"); send(S, "rt_post", "u3"); hidden = lambda: S().get(M.Post, "rt_post").hidden; assert not hidden(); send(S, "rt_post", "u4"); assert hidden()
    finally: user_app.setting = keep
CASES = [what_is_there_is_taken, what_is_not_is_refused_and_nothing_is_stored, an_ad_that_was_reported_counts_for_its_auction, a_post_is_still_hidden_after_enough_reports]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
