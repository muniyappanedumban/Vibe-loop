"""The owner's last checks of ads before release (ADS_SPEC_26DEC.md): section 17 (24 checks) and section 35 (22 checks), each with what proves it.

Section 17, checks 1 to 24: test_ads_walk26.PROVEN names the test of each. It is not written a second time; test_every_check_has_its_proof below reads it.

Section 35 (the same list, S35 below, is what the last test checks):
  1 every button works           admin/scripts/press-buttons.mjs (in a browser on GitHub), test_ads_e2e (what the Ads Manager's buttons ask the server)
  2 every form saves             test_ads_same, test_campaign_wizard
  3 a valid life                 test_ads_walk26 (the paid and the free walk), test_ad_review
  4 free never charges           test_ads_free, test_ads_walk26 (the free walk)
  5 the one payment system       test_ads_walk26 (the paid walk), test_ad_topup_back
  6 who among staff may          test_ad_review, test_ad_kinds
  7 every kind of account        test_ads_free::test_who_may, test_ads_walk26
  8 links                        test_ads_free::test_links_and_buttons, test_ad_link_recheck
  9 buttons of an ad             test_ads_free::test_links_and_buttons, test_ads_walk26
 10 starts on its day            test_ads_walk26, test_ads_dates
 11 ends on its day              test_ads_walk26, test_ad_more_bids
 12 how often                    test_ads_auction, test_ad_caps_concurrent
 13 numbers are right            test_ads_walk26, test_ads_delivery, HERE: the file says what the page says
 14 outside tools                test_ads_outside, test_ad_measure (no real service is called in a test: "works" with a real key is seen only when staff put one in)
 15 the creator's pay            HERE: the agreed amount, once, to that creator
 16 a brand and a creator        test_brand_campaigns, HERE
 17 reports as files             test_campaign_reports, test_r193_ad_invoice_pdf, HERE
 18 phone and desktop            landing/tests/e2e/sizes.mjs, admin/scripts/phone-check.mjs (in a browser on GitHub)
 19 website and app in step      HERE: one campaign, both places, every change
 20 what staff change is seen    test_ads_walk26 (a closed place, a stopped advertiser), test_ad_kinds
 21 safe and looked at           test_ads_serve_gates, test_ad_creatives
 22 nothing twice                test_shop_ads (the same try), test_ads_walk26 (paid told twice), test_ad_caps_concurrent

Not proved by any test: the Ads Manager's own pages (web/) are not opened in a browser on GitHub, so a dead button (1) or a cut-off page (18) there is
seen only by a person or by the scripts web/test/*.e2e.mjs run by hand; and a real phone is always a person's check.
"""
import csv, io, pathlib
import pytest
from app import ledger as L, models as M
from app.db import SessionLocal
from app.routes_money import mark_paid
from tests.conftest import login
from tests.test_adworks import DAY, business, campaign, fake_provider, fund, on, post  # noqa: F401  (fixture reused)
from tests.test_brand_campaigns import agree, applied, deal, offer, ok, opened, see  # noqa: F401  (fixture reused)
from tests.test_shop_ads import sw  # noqa: F401  (fixture reused)
pytestmark = pytest.mark.usefixtures("dated")


def test_one_campaign_is_the_same_on_the_website_and_in_the_app(client, admin, riya, sw):
    """19: the same words, link and button in both; every change (stopped, run again, new words, staff, its last day) is seen in both."""
    c = client; on(c, admin, cpmRate=20000, maxPerUserDay=20, maxPerSession=20); sw("webAds"); business(c, admin, riya); fund(c, riya, 200000)
    cid = campaign(c, riya, post(c, riya), placements=["feed"])["id"]; v = login(c, "u4@demo.vibeloop.app")
    ok(c.put("/admin/ads/web", headers=admin, json={"slots": {"web_watch": True}, "reason": "the walk"})); ok(c.put(f"/business/campaigns/{cid}/next", headers=riya, json={"webSlots": ["web_watch"]}))
    words = {"format": "text", "title": "Masala chai", "body": "Fresh chai, made the way you like it.", "cta": "Shop now", "url": "https://chaicorner.example/menu"}
    cr = ok(c.post(f"/business/campaigns/{cid}/creatives", headers=riya, json=words))["id"]
    pick = lambda x: tuple(x[k] for k in ("title", "body", "cta", "url"))      # noqa: E731
    def both():
        a = ok(c.get("/ads/slot?place=feed", headers=v))["ad"]; w = ok(c.get("/ads/web/web_watch"))["ad"]
        a = a if a and a["campaignId"] == cid else None; w = w if w and w["id"] == cid else None
        assert bool(a) == bool(w), (a, w)      # never in one and not in the other
        if not a: return None
        assert a["label"] == w["label"] == "Sponsored" and pick(a["creative"]) == pick(w); return pick(w)
    def approve_words(): ok(c.post(f"/business/creatives/{cr}/submit", headers=riya)); ok(c.post(f"/admin/ads/creatives/{cr}/review", headers=admin, json={"action": "approve"}))
    staff = lambda what, note="": ok(c.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": what, "note": note}))      # noqa: E731
    mine = lambda what: ok(c.post(f"/business/campaigns/{cid}/{what}", headers=riya))      # noqa: E731
    assert both() is None; mine("submit"); approve_words(); assert both() is None      # not looked at yet
    staff("approve"); assert both() == pick(words)
    mine("pause"); assert both() is None; mine("resume"); assert both() == pick(words)
    new = {**words, "title": "Ginger chai", "url": "https://chaicorner.example/ginger"}; ok(c.put(f"/business/creatives/{cr}", headers=riya, json=new)); assert both() is None      # new words wait for staff in both
    approve_words(); assert both() == pick(new)
    staff("pause", "The shop is closed"); assert both() is None; staff("resume"); assert both() == pick(new)
    from app import models_ads as A
    with SessionLocal() as db: db.get(A.Campaign, cid).end_at = M.now_ms() - 1; db.commit()
    assert both() is None


def test_a_creator_is_paid_what_was_agreed_and_once(deal, admin):
    """15 and 16: not the brief's fee but the agreed amount, to that creator, in one line of the books; the brand and the creator read the same record."""
    x = deal; ok(x.c.put("/admin/money/settings", headers=admin, json={"money": True, "platformFees": True, "feePercent": 10, "holdDays": 0, "reason": "test setup"}))
    aid = applied(x, opened(x)); offer(x, aid, x.b, 60000); offer(x, aid, x.u, 73300); agree(x, aid, x.b, 2)      # the brief says 50000
    p = ok(x.c.post("/posts", headers=x.u, json={"kind": "thought", "text": "Loving this chai #ad"}))["id"]; pay = lambda code=200: ok(x.c.post(f"/applications/{aid}/pay", headers=x.b, json={}), code)      # noqa: E731
    ok(x.c.post(f"/applications/{aid}/deliver", headers=x.u, json={"postId": p})); pay(409)      # the work isn't approved yet
    ok(x.c.post(f"/applications/{aid}/verify", headers=x.b, json={})); oid = pay()["orderId"]; pay(409)
    with SessionLocal() as db: assert db.get(M.Order, oid).amount == 73300 and not db.query(L.LedgerEntry).filter_by(order_id=oid).count()      # asked for, not paid
    for _ in range(2):      # the provider says it twice
        with SessionLocal() as db: mark_paid(db, oid, "razorpay"); db.commit()
    with SessionLocal() as db:
        e = db.query(L.LedgerEntry).filter_by(order_id=oid, account="creator").one(); assert (e.creator_id, e.kind, e.gross, e.commission, e.net) == ("u4", "partnership", 73300, 7330, 65970)
    a, b = see(x, aid, x.b), see(x, aid, x.u); assert a["status"] == b["status"] == "paid" and a["agreement"] == b["agreement"] and a["agreement"]["amount"] == 73300; pay(409)


def test_the_file_says_what_the_page_says(client, admin, riya):
    """13 and 17: the report as a file has the page's own numbers, and its days add up to them."""
    c = client; on(c, admin, cpmRate=20000, maxPerUserDay=20, maxPerSession=20); business(c, admin, riya); cid = campaign(c, riya, post(c, riya))["id"]; fund(c, riya, 200000)
    ok(c.post(f"/business/campaigns/{cid}/submit", headers=riya)); ok(c.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": "approve"}))
    for n in ("u4", "u5"):
        h = login(c, f"{n}@demo.vibeloop.app"); ad = ok(c.get("/ads/slot?place=feed", headers=h))["ad"]; assert ad["campaignId"] == cid
        for t in ("impression", "impression", *(["click"] if n == "u4" else [])): ok(c.post(f"/ads/campaigns/{cid}/event", headers=h, json={"type": t, "token": ad["token"], "session": n}))
    page = ok(c.get(f"/business/campaigns/{cid}/report", headers=riya)); assert (page["impressions"], page["clicks"]) == (2, 1) and page["spent"] > 0
    rows = list(csv.reader(io.StringIO(c.get(f"/business/campaigns/{cid}/report.csv", headers=riya).text))); one = {r[0]: r[1] for r in rows if len(r) == 2}
    assert (int(one["impressions"]), int(one["clicks"])) == (2, 1)
    at = rows.index(["day", "impressions", "clicks", "views", "completions", "spend_paise"]); days = rows[at + 1:rows.index([], at)]
    assert days and [sum(int(d[i]) for d in days) for i in (1, 2, 5)] == [page["impressions"], page["clicks"], page["spent"]]


HERE, WALK, STRICT = "test_ads_acceptance_26dec.py::", "test_ads_walk26.py::", "test_ads_free.py::"
PAID, FREE, CLOSE = WALK + "test_every_kind_of_account_walks_a_paid_ad", WALK + "test_every_kind_of_account_walks_a_free_ad", WALK + "test_staff_close_a_place_and_an_advertiser"
BOTH, PAY, FILE = HERE + "test_one_campaign_is_the_same_on_the_website_and_in_the_app", HERE + "test_a_creator_is_paid_what_was_agreed_and_once", HERE + "test_the_file_says_what_the_page_says"
SAME_VIEW = "test_ad_caps_concurrent.py::test_one_person_sending_the_same_view_many_times_pays_once"
S35 = {
    1: ("test_ads_e2e.py::test_ads_manager_end_to_end", "admin/scripts/press-buttons.mjs"), 2: ("test_ads_same.py::test_edit_and_copy_keep_the_rest", "test_campaign_wizard.py::test_versions_library_copy_and_appeal"),
    3: (PAID, FREE, "test_ad_review.py::test_edited_while_running_or_paused_it_is_reviewed_again"), 4: (FREE, STRICT + "test_a_free_ad_lives_its_whole_life_without_touching_money"),
    5: (PAID, "test_ad_topup_back.py::test_a_refunded_top_up_leaves_the_ad_wallet"), 6: ("test_ad_review.py::test_assigned_only_to_who_may_review", "test_ad_review.py::test_nobody_decides_their_own_ad", "test_ad_kinds.py::test_only_finance_staff_and_only_known_kinds"),
    7: (STRICT + "test_who_may", PAID, FREE), 8: (STRICT + "test_links_and_buttons", "test_ad_link_recheck.py::test_off_by_default_then_a_link_that_turned_bad_goes_back_to_review"), 9: (STRICT + "test_links_and_buttons", PAID),
    10: (PAID, "test_ads_dates.py::test_the_versions_change_by_themselves"), 11: (PAID, "test_ad_more_bids.py::test_the_last_paid_day_runs_to_its_end_and_not_one_day_more"),
    12: ("test_ads_auction.py::test_frequency_cap_and_placements", "test_ad_caps_concurrent.py::test_the_daily_cap_holds_when_views_arrive_together"), 13: (PAID, "test_ads_delivery.py::test_counts_add_up_survive_a_failed_write_and_old_days_go", FILE),
    14: ("test_ads_outside.py::test_nothing_goes_out_while_it_is_off_or_has_no_key", "test_ads_outside.py::test_a_check_says_only_what_the_service_said", "test_ad_measure.py::test_api_conversions_click_view_attribution_and_report"),
    15: PAY, 16: ("test_brand_campaigns.py::test_offers_have_numbers_and_the_agreement_never_changes", PAY), 17: ("test_campaign_reports.py::test_csv_export_owner_and_admin_only", "test_r193_ad_invoice_pdf.py::test_ad_invoice_pdf", FILE),
    18: ("landing/tests/e2e/sizes.mjs", "admin/scripts/phone-check.mjs"), 19: BOTH, 20: (CLOSE, "test_ad_kinds.py::test_a_closed_kind_stops_at_once_and_goes_on_later"),
    21: ("test_ads_serve_gates.py::test_every_gate_stops_the_ad", "test_ad_creatives.py::test_only_approved_creative_serves_and_edit_resets"), 22: ("test_shop_ads.py::test_the_same_try_sent_again_is_one_draft", PAID, SAME_VIEW),
}


def test_every_check_has_its_proof():
    """A proof that was renamed or thrown away is said here. A script counts only while a GitHub workflow runs it."""
    from tests.test_ads_walk26 import PROVEN, WAITS
    assert sorted([*PROVEN, *WAITS]) == list(range(1, 25)) and sorted(S35) == list(range(1, 23))
    here = pathlib.Path(__file__).parent; top = here.parents[1]; flows = "".join(p.read_text(encoding="utf-8") for p in (top / ".github/workflows").glob("*.yml"))
    for n, places in S35.items():
        for where in (places,) if isinstance(places, str) else places:
            file, _, name = where.partition("::")
            if name: assert f"def {name}(" in (here / file).read_text(encoding="utf-8"), (n, where)
            else: assert (top / file).exists() and file.split("/", 1)[1] in flows, (n, where)
