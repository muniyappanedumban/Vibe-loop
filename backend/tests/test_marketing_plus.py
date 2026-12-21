"""Performance marketing (marketing_plus.py): OFF hides every part; on, each answers from stored numbers only."""
from app import models as M
from app import models_ads as A
from app import next_ads as NA
from app.db import SessionLocal
from app.marketing_plus import KEYS, in_holdout
from tests.test_next_ads import _setup
from tests.test_trust_safety import cfg


def test_marketing_plus(client, admin, riya):
    _setup()
    assert client.get("/business/ads/metrics", headers=riya).status_code == 404
    assert client.get("/seo/llms.txt").status_code == 404
    cfg(client, admin, {"features": {k: True for k in KEYS}})
    m = client.get("/business/ads/metrics", headers=riya).json(); assert m["spend"] == 0 and m["roas"] is None
    o = client.post("/business/campaigns/na_c/optimise/set", headers=riya, json={"targetPaise": 4000, "apply": True}).json(); assert o.get("factor") == 1.0, o
    assert [s["step"] for s in client.get("/business/campaigns/na_c/funnel", headers=riya).json()["steps"]][-1] == "Bought"
    assert client.get("/business/campaigns/na_c/fatigue", headers=riya).json()["tired"] is False
    assert client.get("/business/campaigns/na_c/auto-places", headers=riya).json()["keep"] == ["feed"]
    assert client.put("/business/measure/events", headers=riya, json={"items": [{"name": "purchase"}]}).status_code == 400
    assert client.put("/business/measure/events", headers=riya, json={"items": [{"name": "booked_table", "value": 50000}]}).json()["items"][0]["name"] == "booked_table"
    for mdl in ("first", "last", "linear", "decay"): assert client.get(f"/business/measure/attribution?model={mdl}", headers=riya).status_code == 200
    assert "utm_source=loopvib" in client.get("/business/campaigns/na_c/utm?url=https://shop.example.in/x", headers=riya).json()["url"]
    assert client.get("/business/ads/advice", headers=riya).json()["from"] == "RAJI"
    assert client.put("/business/campaigns/na_c/landing-page", headers=riya, json={"title": "Diwali box", "body": "Sweets"}).status_code == 200
    assert client.get("/landing/na_c").json()["label"] == "Sponsored"
    assert client.get("/business/ads/repeat", headers=riya).json()["repeatBuyers"] == 0
    assert client.get("/seo/llms.txt").status_code == 200
    r = client.put("/business/campaigns/na_c/next", headers=riya, json={"holdoutPct": 50}); assert r.status_code == 200 and r.json().get("holdoutPct") == 50, r.text
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); c = db.get(A.Campaign, "na_c")
        assert (NA.keep(db, u, c, M.now_ms()) == "holdout") == in_holdout("na_c", "usr_riya", 50)
    r = client.put("/admin/marketing", headers=admin, json={"matrix": {"mkMetrics": {"plans": ["gold"]}}, "reason": "test"}); assert r.status_code == 200
    assert client.get("/business/ads/metrics", headers=riya).status_code == 404            # riya is not on the gold plan
    assert client.put("/admin/marketing", headers=admin, json={"matrix": {"nope": {}}, "reason": "test"}).status_code == 400
    assert client.put("/admin/marketing", headers=admin, json={"fees": {"mkAttribution": 500}, "reason": "test"}).status_code == 200
    f = client.get("/business/campaigns/na_c/fees", headers=riya).json(); assert f["mode"] == "test" and f["charged"] is False
    assert client.get("/admin/marketing/fees", headers=admin).json()["charged"] is False
