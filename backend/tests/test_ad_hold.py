"""Who paused a campaign decides who lets it run; one never reviewed stays so; nothing starts under the emergency stop; looking at an auction starts and charges nothing."""
import pytest
from app import ad_hold as H, models as M, models_ads as A, routes_advertisers as RA
from app.db import SessionLocal
from tests.conftest import login
from tests.test_adworks import business, campaign, fake_provider, fund, on, post  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def run(client, admin, riya):
    on(client, admin); business(client, admin, riya); fund(client, riya, 300000); pid = post(client, riya)
    def make(approve=True, **kw):
        c = campaign(client, riya, pid, **kw); assert client.post(f"/business/campaigns/{c['id']}/submit", headers=riya).status_code == 200
        if approve: assert staff(client, admin, c["id"], "approve").status_code == 200
        return c
    return make

def st(cid):
    with SessionLocal() as db: return db.get(A.Campaign, cid).status
def put(cid, status):
    with SessionLocal() as db: db.get(A.Campaign, cid).status = status; db.commit()
def biz(client, h, cid, act): return client.post(f"/business/campaigns/{cid}/{act}", headers=h)
def staff(client, admin, cid, act): return client.post(f"/admin/campaigns/{cid}/review", json={"action": act, "note": "look"}, headers=admin)
def verify(client, admin, cid, status):
    with SessionLocal() as db: aid = db.get(A.Campaign, cid).advertiser_id
    assert client.post(f"/admin/advertisers/{aid}/verify", json={"status": status}, headers=admin).status_code == 200
def slot(client): return (client.get("/ads/slot?place=feed", headers=login(client, "u4@demo.vibeloop.app")).json()["ad"] or {}).get("campaignId")

def test_its_own_pause_is_its_own_to_end(client, riya, run):
    c = run()["id"]; assert biz(client, riya, c, "pause").status_code == 200 and biz(client, riya, c, "resume").json()["status"] == "approved"

def test_staffs_pause_is_staffs_to_end(client, admin, riya, run):
    c = run()["id"]; biz(client, riya, c, "pause"); assert staff(client, admin, c, "pause").status_code == 200      # taken over
    assert biz(client, riya, c, "resume").status_code == 403 and st(c) == "paused" and staff(client, admin, c, "pause").status_code == 409
    assert staff(client, admin, c, "resume").json()["status"] == "approved"

def test_never_reviewed_stays_never_reviewed(client, admin, riya, run):
    """The bug: suspended while waiting for its review, then resumed by the business, it ran without one."""
    c = run(approve=False)["id"]; verify(client, admin, c, "suspended"); assert st(c) == "paused" and biz(client, riya, c, "resume").status_code == 403
    verify(client, admin, c, "verified"); assert biz(client, riya, c, "resume").json()["status"] == "pending" and slot(client) is None

@pytest.mark.parametrize("off", ["suspended", "rejected"])
def test_a_business_that_may_not_advertise(client, admin, riya, run, off):
    c = run()["id"]; assert slot(client) == c; verify(client, admin, c, off); assert st(c) == "paused" and slot(client) is None
    put(c, "approved"); assert slot(client) is None and st(c) == "approved"; put(c, "active"); assert slot(client) is None      # running by mistake: not shown

@pytest.mark.parametrize("whose,code", [("business", 200), ("staff", 403)])
def test_paused_before_it_was_kept_the_audit_says_whose(client, admin, riya, run, whose, code):
    c = run()["id"]; biz(client, riya, c, "pause") if whose == "business" else staff(client, admin, c, "pause")
    with SessionLocal() as db: db.delete(db.get(M.KV, (H.NS, c))); db.commit()
    assert biz(client, riya, c, "resume").status_code == code

def test_emergency_stop(client, admin, riya, run):
    c, d = run()["id"], run()["id"]; slot(client); put(c, "active"); put(d, "active"); client.post("/admin/reach/stop", json={"reason": "look"}, headers=admin)
    assert (st(c), st(d)) == ("paused", "paused") and biz(client, riya, c, "resume").status_code == 403 and staff(client, admin, c, "resume").status_code == 409
    e = run(pricing="fixed", budget=80000)["id"]; assert slot(client) is None and st(e) == "approved"      # what is due doesn't start, and nothing is charged
    put(e, "active"); assert slot(client) is None; put(e, "approved")                                      # started in the same moment as the stop: not shown
    staff(client, admin, d, "pause"); client.post("/admin/reach/resume", headers=admin); assert (st(c), st(d)) == ("active", "paused")

def test_looking_charges_nothing(client, admin, riya, run):
    c = run(pricing="fixed", budget=80000)["id"]; wallet = lambda: client.get("/business/account", headers=riya).json()["wallet"]; w = wallet()
    r = client.get("/admin/ads/auction/preview?userId=u4", headers=admin).json(); assert [x["campaignId"] for x in r["candidates"]] == [c] and st(c) == "approved" and wallet() == w

def test_a_fixed_price_is_paid_once(client, riya, run):
    c = run(pricing="fixed", budget=200000)["id"]; assert slot(client) == c and st(c) == "active"
    biz(client, riya, c, "pause"); biz(client, riya, c, "resume"); assert slot(client) == c and st(c) == "active"      # 100000 left, never asked for it again
    assert client.get("/business/account", headers=riya).json()["wallet"] == 100000

def test_a_pause_made_meanwhile_is_not_overwritten(run):
    c = run()["id"]
    with SessionLocal() as mine:
        had = mine.get(A.Campaign, c); assert had.status == "approved"
        with SessionLocal() as other: H.pause(other, H.locked(other, c), "staff"); other.commit()
        RA.start_if_due(mine, had, M.now_ms()); mine.commit()
    assert st(c) == "paused"

def test_a_post_changed_after_the_review_is_reviewed_again(client, admin, riya, run):
    """The ad is approved with one text; the author writes another one: not shown, told once, and shown again after a new approval."""
    from app import ad_seen as S
    c = run()["id"]; assert slot(client) == c
    with SessionLocal() as db: pid = db.get(A.Campaign, c).post_id; p = db.get(M.Post, pid); p.views += 5; p.shares += 1; db.commit()
    assert slot(client) == c                                                     # counters aren't the post
    with SessionLocal() as db: db.get(M.Post, pid).text = "Something else entirely"; db.commit()
    assert slot(client) is None and st(c) == "pending" and slot(client) is None
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.body == S.WHY).count() == 1
    assert staff(client, admin, c, "approve").status_code == 200 and slot(client) == c

def test_approved_before_it_was_kept(client, run):
    from app import ad_seen as S
    c = run()["id"]
    with SessionLocal() as db: db.delete(db.get(M.KV, (S.NS, c))); db.commit()
    assert slot(client) == c
    with SessionLocal() as db: assert db.get(M.KV, (S.NS, c)); db.get(M.Post, db.get(A.Campaign, c).post_id).text = "Other"; db.commit()
    assert slot(client) is None and st(c) == "pending"

def test_a_prepared_video_is_no_change_and_the_next_ad_takes_the_place(client, admin, riya, run):
    from app import ad_seen as S
    c, d = run()["id"], run()["id"]
    with SessionLocal() as db:      # as render.py does when a video is ready
        x = db.get(A.Campaign, c); p = db.get(M.Post, x.post_id); seen = S.of_post(db, p.id); assert {y.id for y in seen} == {c, d}
        p.edit = {"rendered": True, "poster": "/media/x.jpg"}; [S.keep(db, y) for y in seen]; db.commit()
    assert slot(client) in (c, d) and (st(c), st(d)) == ("active", "active")
    with SessionLocal() as db: first = db.get(M.KV, (S.NS, c)); first.value = {"hash": "another"}; db.commit()
    for _ in range(3): assert slot(client) == d
    assert st(d) == "active" and st(c) in ("pending", "active")
