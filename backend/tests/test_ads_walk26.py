"""The owner's 24 checks for ads (text of 26 Dec 2026, section 17), walked by every kind of account. One walk, no second copy: what another test
proves already is named in PROVEN, and the last test sees that it is still there. A check that waits for a part names the part's switch in WAITS:
the day the switch exists the last test goes red until the check is walked."""
import hashlib, hmac, json, pathlib
import pytest
from sqlalchemy import func, select, update
from app.db import SessionLocal
from app import models as M, models_ads as A
from app.routes_money import mark_paid
from tests.conftest import login
from tests.test_adworks import BIZ, DAY, business, campaign, fake_provider, fund, on, post  # noqa: F401  (fixture reused)
from tests.test_shop_ads import sw  # noqa: F401  (fixture reused)
pytestmark = pytest.mark.usefixtures("dated")

APP = "https://play.google.com/store/apps/details?id=app.vibeloop.mobile"
# the kind of account, and the link its ad has: every kind of link is walked once
KINDS = {"no plan": ("https://chaicorner.example/menu", "Learn more"), "paid plan": ("https://loopvib.com/@riya", "Learn more"), "verified creator": ("https://wa.me/919876543210", "Contact us"),
         "professional": (APP, "Install"), "organisation": ("", "Learn more")}      # the last one has no link at all: a link is never a must


def become(kind: str) -> None:
    with SessionLocal() as db:
        if kind == "paid plan": db.add(M.Subscription(user_id="usr_riya", plan_id="pro_walk", status="active", renews_at=M.now_ms() + 30 * DAY, order_id="t_walk"))
        elif kind == "verified creator": db.get(M.User, "usr_riya").verified = True
        elif kind in ("professional", "organisation"): db.merge(M.KV(ns="acct_mode", key="usr_riya", value={"mode": kind}))
        db.commit()

def webhook(c, body: dict, secret: bytes = b"w"):
    raw = json.dumps(body).encode()
    return c.post("/webhooks/razorpay", content=raw, headers={"X-Razorpay-Signature": hmac.new(secret, raw, hashlib.sha256).hexdigest()})

def orders() -> int:
    with SessionLocal() as db: return db.scalar(select(func.count()).select_from(M.Order))

def when(cid: str, start: int, end: int) -> None:
    with SessionLocal() as db: db.execute(update(A.Campaign).where(A.Campaign.id == cid).values(start_at=start, end_at=end)); db.commit()


@pytest.mark.parametrize("kind", KINDS)
def test_every_kind_of_account_walks_a_paid_ad(client, admin, riya, kind):
    c, (url, cta) = client, KINDS[kind]; on(c, admin, cpmRate=20000, maxPerUserDay=20, maxPerSession=20); become(kind)
    a = c.post("/business/account", json=BIZ, headers=riya).json()
    assert c.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin).status_code == 200
    now = M.now_ms(); pid = post(c, riya); body = {"name": "Chai week", "postId": pid, "budget": 100000, "startAt": now - 1000, "endAt": now + 7 * DAY, "placements": ["feed"]}
    r = c.post("/business/campaigns", json=body, headers=riya); assert r.status_code == 200, r.text; cid = r.json()["id"]
    r = c.post(f"/business/campaigns/{cid}/creatives", json={"format": "text", "title": "Masala chai", "body": "Fresh chai, made the way you like it.", "cta": cta, "url": url}, headers=riya)
    assert r.status_code == 200, r.text; crid = r.json()["id"]
    go = lambda what: c.post(f"/business/campaigns/{cid}/{what}", headers=riya)      # noqa: E731
    say = lambda what, note="": c.post(f"/admin/campaigns/{cid}/review", json={"action": what, "note": note}, headers=admin)      # noqa: E731
    viewer = login(c, "u4@demo.vibeloop.app")
    def shown():
        ad = c.get("/ads/slot?place=feed", headers=viewer).json()["ad"]; return ad if ad and ad.get("campaignId") == cid else None

    # 18 a payment that never came, came forged or failed starts nothing: whatever the plan or the badge, a paid ad needs money
    assert go("submit").status_code == 402
    o = c.post("/business/wallet/topup", json={"amount": 200000}, headers=riya).json()["orderId"]
    paid = {"event": "payment_link.paid", "payload": {"payment_link": {"entity": {"reference_id": o, "status": "paid"}}}}
    assert webhook(c, paid, b"forged").status_code == 401 and webhook(c, {**paid, "event": "payment.failed"}).status_code == 200
    assert go("submit").status_code == 402 and c.get("/business/account", headers=riya).json()["wallet"] == 0 and shown() is None
    with SessionLocal() as db: mark_paid(db, o, "razorpay"); mark_paid(db, o, "razorpay"); db.commit()      # told twice: money in once
    assert c.get("/business/account", headers=riya).json()["wallet"] == 200000

    # 14, 15, 13 refused with a reason, repaired, sent again, approved
    assert go("submit").json()["status"] == "pending" and go("submit").status_code == 409      # a second tap sends nothing twice
    assert say("reject").status_code == 400 and say("reject", "Say what the offer is").json()["status"] == "rejected"
    assert c.get("/business/campaigns", headers=riya).json()[0]["reviewNote"] == "Say what the offer is" and shown() is None
    assert c.put(f"/business/campaigns/{cid}", json={**body, "name": "Chai week 2"}, headers=riya).json()["status"] == "draft"
    assert go("submit").json()["status"] == "pending"
    assert c.post(f"/business/creatives/{crid}/submit", headers=riya).json()["status"] == "pending"
    assert c.post(f"/admin/ads/creatives/{crid}/review", json={"action": "approve"}, headers=admin).json()["status"] == "approved"
    assert shown() is None and say("approve").json()["status"] == "approved"      # its words are approved, the campaign was not: nothing before both

    # 20, 23 shown with its own link and button, marked as an ad, counted once each
    ad = shown(); assert ad and ad["label"] == "Sponsored" and (ad["creative"]["url"], ad["creative"]["cta"], ad["creative"]["title"]) == (url, cta, "Masala chai"), ad
    ev = lambda t: c.post(f"/ads/campaigns/{cid}/event", json={"type": t, "session": "w", "token": ad["token"]}, headers=viewer).json()      # noqa: E731
    one = ev("impression"); assert one["counted"] and one["cost"] > 0 and not ev("impression")["counted"] and ev("click")["counted"]
    rep = c.get(f"/business/campaigns/{cid}/report", headers=riya).json()
    assert (rep["impressions"], rep["clicks"], rep["reach"], rep["spent"]) == (1, 1, 1, one["cost"]) and c.get("/business/account", headers=riya).json()["wallet"] == 200000 - one["cost"]

    # 17 paused: not shown, nothing charged; resumed: shown again
    assert go("pause").json()["status"] == "paused" and shown() is None and go("resume").json()["status"] in ("approved", "active") and shown()
    # 16 not before its day, not after its end
    when(cid, M.now_ms() + DAY, M.now_ms() + 2 * DAY); assert shown() is None
    when(cid, M.now_ms() - DAY, M.now_ms() - 1000); assert shown() is None
    assert c.get("/business/campaigns", headers=riya).json()[0]["status"] == "completed" and go("resume").status_code == 409
    assert orders() == 1      # one top-up, no order made by itself


def test_staff_close_a_place_and_an_advertiser(client, admin, riya):
    """21 and 22: a place closed by staff shows no ad at once; an advertiser staff stop can't send, and their ads stop."""
    c = client; on(c, admin, cpmRate=20000, maxPerUserDay=20, maxPerSession=20); a = business(c, admin, riya); fund(c, riya, 200000)
    cp = campaign(c, riya, post(c, riya), placements=["feed", "explore"]); cid = cp["id"]
    assert c.post(f"/business/campaigns/{cid}/submit", headers=riya).status_code == 200 and c.post(f"/admin/campaigns/{cid}/review", json={"action": "approve"}, headers=admin).status_code == 200
    v = login(c, "u4@demo.vibeloop.app")
    def shown(place):
        ad = c.get(f"/ads/slot?place={place}", headers=v).json()["ad"]; return bool(ad and ad.get("campaignId") == cid)
    assert shown("feed") and shown("explore")
    assert c.put("/admin/ads/policy", json={"placements": ["explore"]}, headers=admin).status_code == 200 and not shown("feed") and shown("explore")
    assert c.put("/admin/ads/policy", json={"placements": ["feed", "explore"]}, headers=admin).status_code == 200 and shown("feed")
    assert c.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "suspended", "note": "Papers asked for"}, headers=admin).status_code == 200
    assert not shown("feed") and not shown("explore")
    cp2 = c.post("/business/campaigns", json={"name": "Second", "postId": cp["postId"], "budget": 50000, "startAt": M.now_ms(), "endAt": M.now_ms() + DAY}, headers=riya)
    assert cp2.status_code >= 400 or c.post(f"/business/campaigns/{cp2.json()['id']}/submit", headers=riya).status_code == 403


LINE = {"no plan": "free_plan", "paid plan": "paid_plan", "verified creator": "verified", "professional": "creator", "organisation": "business"}      # its line in "Who may make which ad"


@pytest.mark.parametrize("kind", KINDS)
def test_every_kind_of_account_walks_a_free_ad(client, admin, riya, sw, kind):
    """1, 19 and 22: free ads as staff open them for this kind of account, with its own link and button; nothing is taken anywhere; closed for this kind again: no next one."""
    from tests.test_ads_free import do, make, money, yes
    c, (url, cta) = client, KINDS[kind]; on(c, admin, maxPerUserDay=20, maxPerSession=20); become(kind); business(c, admin, riya); sw("adsFree", "adsByAccount"); before = money(); viewer = login(c, "u4@demo.vibeloop.app")
    who = lambda v, says: c.put("/admin/ads/who", headers=admin, json={"kinds": {LINE[kind]: {"free": says}}, "reason": "the walk", "version": v})      # noqa: E731
    pid = post(c, riya); assert "kind of account" in make(c, riya, pid, want=403)["detail"]      # nobody opened it yet
    assert who(0, "yes").status_code == 200; a = c.get("/ads/allowed", headers=riya).json(); assert LINE[kind] in a["kinds"] and a["free"]["ok"] is True and a["free"]["leftThisMonth"] == 1, a
    cid = make(c, riya, pid)["id"]; r = c.post(f"/business/campaigns/{cid}/creatives", json={"format": "text", "title": "Masala chai", "body": "Fresh chai, made the way you like it.", "cta": cta, "url": url}, headers=riya); assert r.status_code == 200, r.text
    crid = r.json()["id"]; assert do(c, riya, cid, "submit").json()["status"] == "pending" and c.post(f"/business/creatives/{crid}/submit", headers=riya).status_code == 200      # no wallet, no price, no order
    assert c.post(f"/admin/ads/creatives/{crid}/review", json={"action": "approve"}, headers=admin).status_code == 200; yes(c, admin, cid)
    ad = c.get("/ads/slot?place=feed", headers=viewer).json()["ad"]; assert ad and ad["campaignId"] == cid and ad["label"] == "Sponsored" and (ad["creative"]["url"], ad["creative"]["cta"]) == (url, cta), ad
    for t in ("impression", "click"): e = c.post(f"/ads/campaigns/{cid}/event", json={"type": t, "session": "w", "token": ad["token"]}, headers=viewer).json(); assert e["counted"] is True and e["cost"] == 0, e
    rep = c.get(f"/business/campaigns/{cid}/report", headers=riya).json(); assert (rep["impressions"], rep["clicks"], rep["spent"], rep["label"]) == (1, 1, 0, "Free ad")
    assert who(1, "no").status_code == 200 and c.get("/ads/allowed", headers=riya).json()["free"]["ok"] is False and make(c, riya, pid, want=403)
    assert money() == before


HERE = "test_ads_walk26.py::"; WALK, CLOSE = HERE + "test_every_kind_of_account_walks_a_paid_ad", HERE + "test_staff_close_a_place_and_an_advertiser"
FREE, STRICT = HERE + "test_every_kind_of_account_walks_a_free_ad", "test_ads_free.py::"
PROVEN = {
    1: FREE, 22: (FREE, STRICT + "test_who_may", STRICT + "test_a_paid_plan_alone_never_makes_an_ad_free"),
    8: STRICT + "test_a_gift_needs_two_people_and_is_never_income", 19: (FREE, STRICT + "test_no_step_of_a_free_ad_is_on_a_money_page", STRICT + "test_the_limits_hold_at_the_same_moment"),
    2: WALK, 3: WALK, 4: WALK, 6: WALK, 9: WALK, 10: WALK, 11: WALK, 12: WALK, 13: WALK, 14: WALK, 15: WALK, 16: WALK, 17: WALK, 18: WALK, 20: WALK, 23: WALK, 21: CLOSE,
    5: "test_brand_campaigns.py::test_many_people_apply_at_the_same_moment_and_one_person_once",      # a brand's campaign with creators
    7: "test_advertiser_types.py::test_house_ads_are_labelled",      # an ad made by staff
    24: ("test_next_ads.py::test_website_slots", "../../mobile/test/adSizes.test.ts", "../../web/test/adPictures.test.ts"),      # website, phone, desktop
}
WAITS: dict[int, str] = {}      # a check whose part isn't built yet: {number: its switch}


def test_every_check_is_walked_or_waits_for_a_part_that_is_not_built():
    from app.config_resolver import BASE
    assert sorted([*PROVEN, *WAITS]) == list(range(1, 25))
    built = [f"{n}: {k}" for n, k in WAITS.items() if k in BASE["features"]]; assert not built, f"Built now, so walk it here: {built}"
    here = pathlib.Path(__file__).parent
    for n, places in PROVEN.items():
        for where in (places,) if isinstance(places, str) else places:
            file, _, name = where.partition("::"); src = (here / file).read_text(encoding="utf-8")
            assert f"def {name}(" in src if name else "test(" in src, (n, where)
