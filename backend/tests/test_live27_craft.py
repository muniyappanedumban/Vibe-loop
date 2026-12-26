"""The photo wall reads the feed as a plain page: most of what it gets never hangs there, so nobody pays for it and nothing counts as shown.
The wallet of the test is made through /business/account and /business/wallet/topup (conftest opens the Ads Manager for a file that names them)."""
from sqlalchemy import text
from app import models as M, spark_boost as SB
from app.db import SessionLocal
from app.cache import cache
from app.config_resolver import BASE
from tests.test_spark_boost import creator_wallet, fake_provider, item, on, post, pytestmark  # noqa: F401


def shown():
    with SessionLocal() as db: return db.execute(text("SELECT COALESCE(SUM((value->>'n')::bigint), 0) FROM kv WHERE ns = 'feedImpressions'")).scalar()


def test_a_plain_page_charges_and_counts_nothing(client, admin, riya, monkeypatch):
    on(client, admin); h, _ = creator_wallet(client, admin); pid = post("u5")
    with SessionLocal() as db: p = db.get(M.Post, pid); p.kind = "photo"; db.commit()
    b = client.post("/boosts", json={"targetKind": "post", "targetId": pid, "budget": 10000}, headers=h); assert b.status_code == 200, b.text
    def spent():
        with SessionLocal() as db: x = db.get(SB.SparkBoost, b.json()["id"]); return x.spent, x.impressions
    n = shown(); client.get("/feed/v2?mode=foryou&kind=photo&plain=true", headers=admin); assert shown() > n      # the wall is off: an ordinary page, counted like one
    monkeypatch.setitem(BASE["features"], "photoWall", True); cache.clear()
    n, s = shown(), spent(); r = client.get("/feed/v2?mode=foryou&kind=photo&plain=true", headers=riya); assert r.status_code == 200
    got = r.json()["items"]; assert got and all(x["kind"] in ("photo", "carousel") and not x.get("boosted") for x in got); assert spent() == s and shown() == n
    assert item(client, riya, pid)["boosted"] is True and spent()[1] == s[1] + 1 and shown() > n      # the feed itself works as before
