"""Ads reach extras (owner 19 Dec): customer lists, similar people, retargeting, safe places. Each OFF; hashes only, consent, counts never names,
lists delete themselves, retargeting needs personalised ads and never runs in Hush."""
import hashlib
from types import SimpleNamespace
import pytest
from app import ads_reach as R, models as M
from app.db import SessionLocal
from tests.test_adworks import DAY, business, campaign, on, post  # noqa: F401
from tests.test_shop_ads import sw  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
ALL = ("adsCustomerList", "adsSimilar", "adsRetarget", "adsAvoidPlaces")

def h(s: str) -> str: return hashlib.sha256(s.encode()).hexdigest()


def test_off_by_default(client, admin, riya):
    on(client, admin); business(client, admin, riya)
    assert client.post("/business/audience-lists", headers=riya, json={"name": "x", "hashes": [h("a@b.in")], "consent": True}).status_code == 404
    now = M.now_ms(); r = client.post("/business/campaigns", headers=riya, json={"name": "x", "postId": post(client, riya), "budget": 100000, "startAt": now, "endAt": now + 7 * DAY, "targeting": {"safety": {"places": ["feed"]}}})
    assert r.status_code == 404, r.text


def test_customer_list_hashes_consent_count(client, admin, riya, sw):
    on(client, admin); business(client, admin, riya); sw(*ALL)
    L = "/business/audience-lists"
    assert client.post(L, headers=riya, json={"name": "x", "hashes": [h("a@b.in")], "consent": False}).status_code == 400
    assert client.post(L, headers=riya, json={"name": "x", "hashes": ["98765 43210"], "consent": True}).status_code == 400      # never raw numbers
    r = client.post(L, headers=riya, json={"name": "Regulars", "hashes": [h("nobody@x.in")], "consent": True}); assert r.status_code == 200, r.text
    v = r.json(); assert v["matched"] is None and v["fewerThan"] == 100 and v["deletesAt"] > M.now_ms()
    with SessionLocal() as db:
        kept = db.get(M.KV, (R.NS, v["id"])).value; assert "hashes" not in kept and kept["consent"] is True      # hashes dropped at once
        kept = dict(kept); kept["expires"] = M.now_ms() - 1; db.get(M.KV, (R.NS, v["id"])).value = kept; db.commit()
    assert client.get(L, headers=riya).json()["lists"] == []      # deleted after its days


def test_slot_rules():
    from app.ads_auction import HUSH_PLACEMENTS
    with SessionLocal() as db:
        u = SimpleNamespace(id="u1"); now = M.now_ms()
        c = SimpleNamespace(targeting={"safety": {"places": ["feed"], "topics": []}}, advertiser_id="a1")
        assert R.allows(db, u, c, "feed", now) is False
        t = SimpleNamespace(targeting={"safety": {"places": [], "topics": ["food"]}}, advertiser_id="a1")
        db.info["slot_topic"] = "food"; assert R.allows(db, u, t, "explore", now) is False      # never next to a post on that topic
        db.info["slot_topic"] = "travel"; assert R.allows(db, u, t, "explore", now) is True
        db.info.pop("slot_topic")
        if HUSH_PLACEMENTS:
            c2 = SimpleNamespace(targeting={"reach": {"kind": "retarget", "who": ["shop"], "days": 7}}, advertiser_id="a1")
            assert R.allows(db, u, c2, sorted(HUSH_PLACEMENTS)[0], now) is False      # never in Hush
        assert R.allows(db, u, SimpleNamespace(targeting={}, advertiser_id="a1"), "feed", now) is True
