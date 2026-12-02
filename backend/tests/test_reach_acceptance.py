"""Vibe Reach owner spec §24 acceptance — A04 caps/ledger under concurrency, A05 Hush hard-deny, A08 pause/stop/kill,
A09 dedupe + invalid traffic. Real requests and real row locks (Postgres), sandbox money only."""
import threading
from app.db import SessionLocal
from app import models as M, models_ads as A, ads_auction as AU
from app.routes_advertisers import ad_event, EventIn
from tests.conftest import login
from tests.test_ad_zones import live
from tests.test_adworks import fake_provider  # noqa: F401  (autouse: stub payment links)
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business, ads and hiring are for adults (Mac line); the seed's people have no date of birth


def _users(n):
    with SessionLocal() as db:
        for i in range(n):
            uid = f"acc{i}"
            if not db.get(M.User, uid): db.add(M.User(id=uid, email=f"{uid}@x.in", handle=f"@{uid}", name=uid, password_hash="x", profile={"birthDate": "1990-01-01"}))
        db.commit()
    return [f"acc{i}" for i in range(n)]


def _fire(cid, uids, price, kind="impression"):
    """Every user reports one event at the same moment, each on its own DB session (real concurrent row locks)."""
    out, now = [], M.now_ms(); go = threading.Barrier(len(uids))
    def one(uid):
        db = SessionLocal()
        try:
            go.wait(); u = db.get(M.User, uid)
            out.append(ad_event(cid, EventIn(type=kind, token=AU.seal(cid, uid, "cpm", price, now)), u, db))
        except Exception as e: out.append({"error": type(e).__name__})
        finally: db.close()
    ts = [threading.Thread(target=one, args=(x,)) for x in uids]; [t.start() for t in ts]; [t.join() for t in ts]
    return out


def _money(cid):
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid)
        ev = sum(e.cost for e in db.query(A.AdEvent).filter_by(campaign_id=cid))
        wal = -sum(w.amount for w in db.query(A.AdWalletEntry).filter_by(campaign_id=cid, kind="spend"))
        return c.spent, ev, wal, c.status


def test_a04_budget_and_daily_cap_hold_under_concurrency(client, admin, riya):
    c = live(client, admin, riya)
    with SessionLocal() as db: x = db.get(A.Campaign, c["id"]); x.budget = 100; x.status = "active"; db.commit()   # ₹1 left to spend
    res = _fire(c["id"], _users(12), 30)
    assert not [r for r in res if r.get("error") not in (None, "HTTPException")], res   # 404 once completed is correct
    spent, ev, wal, status = _money(c["id"])
    assert spent == ev == wal == 100, (spent, ev, wal)              # never over budget; ledger = events = campaign
    assert status == "completed" and sum(1 for r in res if r.get("counted")) == 4   # 30+30+30+10
    from tests.test_adworks import campaign, post, fund
    c2 = campaign(client, riya, post(client, riya)); fund(client, riya, 200000)
    client.post(f"/business/campaigns/{c2['id']}/submit", headers=riya); client.post(f"/admin/campaigns/{c2['id']}/review", json={"action": "approve"}, headers=admin)
    with SessionLocal() as db: x = db.get(A.Campaign, c2["id"]); x.daily_cap = 50; x.status = "active"; db.commit()
    _fire(c2["id"], [f"acc{i}" for i in range(12)], 30)
    spent, ev, wal, _ = _money(c2["id"])
    assert spent == ev == wal <= 50, (spent, ev, wal)               # daily cap is a hard ceiling, not a hint


def test_a05_hush_only_behind_its_switches_and_never_on_forbidden_surfaces(client, admin, riya):
    """Owner decision 28 Nov: Hush ads only on hush_* placements when the master + placement switch are on; forbidden
    surfaces always refused; adults only; targeting can't use private content (no such key exists)."""
    c = live(client, admin, riya); fan = login(client, "u4@demo.vibeloop.app")
    with SessionLocal() as db: u = db.get(M.User, "u4"); u.profile = {**(u.profile or {}), "birthDate": "1990-01-01", "teen": False}; db.commit()
    slot = lambda h, pl: client.get(f"/ads/slot?place={pl}", headers=h)  # noqa: E731
    for pl in AU.HUSH_PLACEMENTS: assert slot(fan, pl).json()["ad"] is None, pl            # all switches off by default
    for place in ("chat", "chat_thread", "calls", "call", "vault", "payments", "security", "support", "signin", "status", "inbox"):
        assert slot(fan, place).status_code == 422, place                                  # forbidden surfaces have no key at all
    assert slot(fan, "chat_list").json()["ad"] is None                                     # legacy key stays empty
    r = client.post("/business/campaigns", headers=riya, json={"name": "Hush try", "postId": "x", "budget": 100000, "startAt": M.now_ms(), "endAt": M.now_ms() + 86_400_000, "placements": ["hush_inbox"]})
    assert r.status_code in (400, 404, 422)                                                # can't even book Hush while it's off
    assert client.put("/admin/ads/policy", json={"placements": ["feed", "chat_list"]}, headers=admin).status_code == 400
    assert client.put("/admin/ads/policy", json={"hushPlacements": {"hush_thread": True}, "reason": "bad key"}, headers=admin).status_code == 400
    client.put("/admin/ads/policy", json={"hushPlacements": {"hush_inbox": True}, "reason": "pilot inbox"}, headers=admin)
    with SessionLocal() as db: x = db.get(A.Campaign, c["id"]); x.placements = ["feed", "hush_inbox"]; db.commit()
    assert slot(fan, "hush_inbox").json()["ad"] is None                                    # placement on, master still off
    client.put("/admin/ads/policy", json={"hushAds": True, "reason": "pilot Hush ads"}, headers=admin)
    ad = slot(fan, "hush_inbox").json()["ad"]
    assert ad and ad["campaignId"] == c["id"] and ad["label"] == "Sponsored"              # both on → served, labelled
    assert slot(fan, "hush_moods").json()["ad"] is None                                    # other placement still off
    with SessionLocal() as db: u = db.get(M.User, "u4"); u.profile = {**(u.profile or {}), "teen": True}; db.commit()
    assert slot(fan, "hush_inbox").json()["ad"] is None                                    # never to minors
    for bad in ({"messages": ["chai"]}, {"contacts": ["u5"]}, {"chatPartners": ["u5"]}, {"callHistory": True}):
        r = client.put(f"/business/campaigns/{c['id']}", headers=riya, json={"name": "x", "postId": "x", "budget": 100000, "startAt": M.now_ms(), "endAt": M.now_ms() + 1e8, "targeting": bad})
        assert r.status_code in (400, 404, 409, 422), bad                                  # private signals are not targetable keys


def test_hush_placement_billing_is_separate(client, admin, riya):
    c = live(client, admin, riya); fan = login(client, "u4@demo.vibeloop.app")
    with SessionLocal() as db:
        u = db.get(M.User, "u4"); u.profile = {**(u.profile or {}), "birthDate": "1990-01-01", "teen": False}
        x = db.get(A.Campaign, c["id"]); x.placements = ["feed", "hush_inbox"]; db.commit()
    client.put("/admin/ads/policy", json={"hushAds": True, "hushPlacements": {"hush_inbox": True}, "reason": "pilot inbox"}, headers=admin)
    for pl in ("feed", "hush_inbox"):
        ad = client.get(f"/ads/slot?place={pl}", headers=fan).json()["ad"]
        client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "token": ad["token"]}, headers=fan)
    rep = {r["placement"]: r for r in client.get(f"/business/campaigns/{c['id']}/placements", headers=riya).json()["placements"]}
    assert rep.get("feed", {}).get("impressions") == 1 or rep.get("hush_inbox", {}).get("impressions") == 1
    assert all(r["ctr"] in (None, 0.0) for r in rep.values())


def test_a12_zero_denominator_is_na(client, admin, riya):
    from app import campaign_reports as CR
    c = live(client, admin, riya)
    with SessionLocal() as db: r = CR.extended(db, db.get(A.Campaign, c["id"]))
    assert r["views"] == 0 and r["completionRate"] is None                    # no views → N/A, not 0 %


def test_a08_pause_stop_kill(client, admin, riya):
    c = live(client, admin, riya); fan = login(client, "u4@demo.vibeloop.app")
    slot = lambda: client.get("/ads/slot?place=feed", headers=fan).json().get("ad")  # noqa: E731
    tok = slot()["token"]
    client.post(f"/business/campaigns/{c['id']}/pause", headers=riya)
    assert not slot() or slot().get("campaignId") != c["id"]
    assert client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "token": tok}, headers=fan).status_code == 404   # paused → never charged
    client.post(f"/business/campaigns/{c['id']}/resume", headers=riya)
    assert slot()["campaignId"] == c["id"]
    client.post("/admin/promotions/kill", headers=admin)                       # Promotion Centre kill switch stops all ads
    assert client.get("/ads/slot?place=feed", headers=fan).json()["ad"] is None
    assert _money(c["id"])[0] == 0


def test_a09_dedupe_and_invalid_traffic(client, admin, riya):
    c = live(client, admin, riya); fan = login(client, "u4@demo.vibeloop.app"); other = login(client, "u5@demo.vibeloop.app")
    ad = client.get("/ads/slot?place=feed", headers=fan).json()["ad"]; tok = ad["token"]
    ev = lambda h, t, k="impression", s="": client.post(f"/ads/campaigns/{c['id']}/event", json={"type": k, "token": t, "session": s}, headers=h).json()  # noqa: E731
    assert ev(fan, tok, "click")["reason"] == "no impression"                  # click before any impression
    assert ev(fan, tok)["counted"] and ev(fan, tok)["reason"] == "duplicate"   # same hour → once
    assert ev(other, tok)["counted"] is False                                   # someone else's token
    assert ev(fan, "")["counted"] is False and ev(fan, "forged.token")["counted"] is False
    stale = AU.seal(c["id"], "u4", "cpm", 20, M.now_ms() - 10 * 3_600_000)
    assert ev(fan, stale)["counted"] is False                                   # expired delivery token
    with SessionLocal() as db:
        assert db.query(A.AdEvent).filter_by(campaign_id=c["id"], kind="impression").count() == 1
    with SessionLocal() as db: assert db.query(A.AdEvent).filter(A.AdEvent.campaign_id == c["id"], A.AdEvent.cost > 0).count() <= 1   # only the one valid impression can bill


def test_a13_money_ads_switch_blocks_advertiser_writes(client, admin, riya):
    from tests.test_adworks import campaign, post
    c = live(client, admin, riya)
    client.post(f"/business/campaigns/{c['id']}/pause", headers=riya)
    client.put("/admin/money/settings", json={"ads": False, "reason": "test setup"}, headers=admin)
    now = M.now_ms()
    body = {"name": "Off", "postId": post(client, riya), "budget": 100000, "startAt": now, "endAt": now + 86_400_000}
    assert client.post("/business/campaigns", json=body, headers=riya).status_code == 403
    assert client.post(f"/business/campaigns/{c['id']}/resume", headers=riya).status_code == 403
    assert client.post(f"/business/campaigns/{c['id']}/submit", headers=riya).status_code == 403
    assert client.post(f"/business/campaigns/{c['id']}/cancel", headers=riya).status_code == 200      # stopping spend is always allowed


def test_hush_switch_changes_need_a_reason_and_are_audited(client, admin):
    assert client.put("/admin/ads/policy", json={"hushAds": True}, headers=admin).status_code == 400
    assert client.put("/admin/ads/policy", json={"hushAds": True, "reason": "pilot week"}, headers=admin).status_code == 200
    with SessionLocal() as db:
        a = db.query(M.Audit).filter_by(action="ads.policy").order_by(M.Audit.id.desc()).first()
        assert "pilot week" in a.detail and "hushAds: False → True" in a.detail


def test_ads_master_switch_needs_reason_and_audits_old_new(client, admin):
    assert client.put("/admin/money/settings", json={"ads": True}, headers=admin).status_code == 400
    assert client.put("/admin/money/settings", json={"ads": True, "reason": "launch pilot"}, headers=admin).status_code == 200
    assert client.put("/admin/money/settings", json={"ads": True}, headers=admin).status_code == 200      # no change → no reason needed
    with SessionLocal() as db:
        a = db.query(M.Audit).filter_by(action="money.settings").order_by(M.Audit.id.desc()).offset(1).first()
        assert "launch pilot" in a.detail and "ads: False → True" in a.detail


def test_dismiss_is_a_metric_once_per_person_after_an_impression(client, admin, riya):
    from app import campaign_reports as CR
    c = live(client, admin, riya); fan = login(client, "u4@demo.vibeloop.app")
    client.post(f"/ads/{c['id']}/hide", headers=fan)                                   # no impression yet → not counted
    client.delete(f"/ads/{c['id']}/hide", headers=fan)
    ad = client.get("/ads/slot?place=feed", headers=fan).json()["ad"]
    client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "token": ad["token"]}, headers=fan)
    client.post(f"/ads/{c['id']}/hide", headers=fan); client.delete(f"/ads/{c['id']}/hide", headers=fan); client.post(f"/ads/{c['id']}/hide", headers=fan)
    with SessionLocal() as db: r = CR.extended(db, db.get(A.Campaign, c["id"]))
    assert r["dismisses"] == 1 and r["dismissRate"] == 1.0
    with SessionLocal() as db: assert all(e.cost == 0 for e in db.query(A.AdEvent).filter_by(campaign_id=c["id"], kind="dismiss"))  # never charged
