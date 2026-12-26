"""Outside ad services (ads_outside.py, owner's ads text §30): keys, a true state, an error list. Nothing about a person goes out; nothing at all while the switch is off."""
import json
import httpx, pytest
from app import ads_outside as O, models as M
from app.db import SessionLocal
from tests.test_shop_ads import sw  # noqa: F401
KEYS = {"googleAnalytics": {"measurementId": "G-ABC1234567", "apiSecret": "s3cret-ga"}, "googleAds": {"customerId": "123-456-7890", "clientId": "cid", "developerToken": "dev-tok", "clientSecret": "cl-sec", "refreshToken": "ref-tok"},
        "metaAds": {"pixelId": "123456789012", "testEventCode": "TEST123", "accessToken": "meta-tok"}}

@pytest.fixture()
def net(monkeypatch):
    """The services in their place: every call is written down, `say` answers."""
    calls, say = [], {}
    def request(method, url, **kw): calls.append((method, url, kw)); a = say[httpx.URL(url).host]; return httpx.Response(a[0], json=a[1]) if isinstance(a, tuple) else (_ for _ in ()).throw(a)
    monkeypatch.setattr(O.httpx, "request", request); return calls, say

def state(c, admin): return {x["id"]: x for x in c.get("/admin/ads/outside", headers=admin).json()["services"]}
def test(c, admin, k): r = c.post(f"/admin/integrations/{k}/test", headers=admin); assert r.status_code == 200, r.text; return r.json()
test.__test__ = False


def test_nothing_goes_out_while_it_is_off_or_has_no_key(client, admin, riya, sw, net):
    calls, _ = net; assert client.get("/admin/ads/outside", headers=riya).status_code == 403
    assert {x["state"] for x in state(client, admin).values()} == {"off"} and client.get("/admin/ads/outside", headers=admin).json()["sending"] is False
    assert client.put("/admin/integrations", headers=admin, json=KEYS).status_code == 200; assert "switched off" in test(client, admin, "metaAds")["message"]
    sw("adsManager", "adsOutside"); assert {x["says"] for x in state(client, admin).values()} == {"Key saved, not checked yet"}
    assert client.put("/admin/integrations", headers=admin, json={"googleAds": {"refreshToken": None}}).status_code == 200; x = state(client, admin)["googleAds"]; assert (x["state"], x["says"]) == ("needs_key", "Needs a key") and test(client, admin, "googleAds")["ok"] is False
    assert client.put("/admin/connect/plugs/metaAds", headers=admin, json={"enabled": False, "reason": "outside services test"}).status_code == 200 and "Nothing was sent" in test(client, admin, "metaAds")["message"]; assert calls == []


def test_a_check_says_only_what_the_service_said(client, admin, sw, net):
    calls, say = net; sw("adsManager", "adsOutside"); assert client.put("/admin/integrations", headers=admin, json=KEYS).status_code == 200
    say["www.google-analytics.com"] = (200, {"validationMessages": []}); r = test(client, admin, "googleAnalytics"); assert r["ok"] and "never says whether the key itself is right" in r["message"]
    say["oauth2.googleapis.com"] = (200, {"access_token": "short"}); say["googleads.googleapis.com"] = (200, {"resourceNames": ["customers/1234567890"]}); assert test(client, admin, "googleAds")["ok"]
    say["graph.facebook.com"] = (200, {"events_received": 1}); assert test(client, admin, "metaAds")["ok"]; assert {x["state"] for x in state(client, admin).values()} == {"answered"}
    # no person in any of it: made-up names only, and no key in an address other than Google's own way
    sent = json.dumps([[m, u, {k: v for k, v in kw.items() if k != "timeout"}] for m, u, kw in calls]); assert "usr_" not in sent and "@" not in sent and len(calls) == 4 and all(u.startswith("https://") and not any(k in u for k in ("meta-tok", "dev-tok", "ref-tok", "cl-sec", "s3cret")) for _, u, _ in calls)
    # a key that changed is not a checked one
    assert client.put("/admin/integrations", headers=admin, json={"metaAds": {"accessToken": "new-meta-tok"}}).status_code == 200; assert state(client, admin)["metaAds"]["state"] == "saved"
    say["graph.facebook.com"] = (400, {"error": {"message": "Invalid token new-meta-tok"}}); r = test(client, admin, "metaAds"); assert r["ok"] is False and "new-meta-tok" not in r["message"] and "••••" in r["message"]
    say["googleads.googleapis.com"] = (404, {}); assert "no v26 any more" in test(client, admin, "googleAds")["message"]; say["googleads.googleapis.com"] = (200, {"resourceNames": []}); assert "doesn't open this customer" in test(client, admin, "googleAds")["message"]
    say["www.google-analytics.com"] = httpx.ConnectTimeout("x"); assert "didn't answer" in test(client, admin, "googleAnalytics")["message"]
    x = state(client, admin); assert x["metaAds"]["state"] == "refused" and len(x["googleAds"]["errors"]) == 2 and x["googleAds"]["errors"][0]["words"].endswith("this customer ID")
    with SessionLocal() as db: assert all(k not in json.dumps(db.get(M.KV, (O.NS, n)).value) for n in O.SERVICES for k in ("s3cret-ga", "ref-tok", "new-meta-tok", "dev-tok"))
    keys = {i["id"]: i for i in client.get("/admin/keys", headers=admin).json()["items"]}; assert keys["metaAds"]["section"] == "ads" and keys["metaAds"]["secrets"]["accessToken"].startswith("••••") and keys["metaAds"]["without"].startswith("Nothing changes")


def test_a_wrong_shape_is_said_before_anything_is_sent(client, admin, sw, net):
    calls, _ = net; sw("adsManager", "adsOutside")
    for k, part in (("googleAnalytics", {"measurementId": "UA-1"}), ("googleAds", {"customerId": "12"}), ("googleAds", {"apiVersion": "../x"}), ("metaAds", {"pixelId": "12345/x"}), ("metaAds", {"testEventCode": ""}), ("metaAds", {"apiVersion": "v1.0/x"})):
        assert client.put("/admin/integrations", headers=admin, json={k: {**KEYS[k], **part}}).status_code == 200; assert test(client, admin, k)["ok"] is False, (k, part)
    assert calls == []
