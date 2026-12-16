"""One week of a business (bizWeek) and the writer's own check of an ad (adPreCheck): both OFF, they only read."""
import datetime as dt, io
import pytest
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import delete
from app import biz_week as W, link_preview as LP, models as M, models_ads as A, routes_ad_creatives as RC
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_biz_plan import do, plan, shop      # noqa: F401

@pytest.fixture
def ad(shop, riya, monkeypatch):      # noqa: F811
    for k in ("bizWeek", "adPreCheck"): monkeypatch.setitem(BASE["features"], k, True)
    from sqlalchemy import select
    now = M.now_ms()
    with SessionLocal() as db:
        a = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == "usr_riya")); c = A.Campaign(advertiser_id=a.id, name="Tea week", budget=10_000, start_at=now, end_at=now + 2 * W.DAY, status="pending", creative={}); db.add(c); db.commit(); cid = c.id
    yield cid
    with SessionLocal() as db: db.execute(delete(RC.AdCreative).where(RC.AdCreative.campaign_id == cid)); db.execute(delete(A.Campaign).where(A.Campaign.id == cid)); db.execute(delete(M.Post).where(M.Post.text == "planned for the week")); db.commit()

def test_off(client, riya):
    assert not BASE["features"]["bizWeek"] and not BASE["features"]["adPreCheck"]
    assert client.get("/business/week", headers=riya).status_code == 404 and client.get("/business/campaigns/cmp_x/check", headers=riya).status_code == 404

def test_a_week_on_one_page(client, riya, ad):
    now = M.now_ms(); start = W.week_start(now); assert dt.datetime.fromtimestamp(start / 1000, W.IST).strftime("%a %H:%M") == "Mon 00:00"; t = min(now + 60_000, start + 7 * W.DAY - 1)
    with SessionLocal() as db: db.add(M.Post(author_id="usr_riya", kind="thought", text="planned for the week", publish_at=t)); db.commit()
    plan(client, riya, at=t); do(client, riya, "ask"); d = client.get("/business/week", headers=riya).json(); by = {x["kind"]: x for x in d["items"]}
    assert by["ad"]["id"] == ad and by["ad"]["waits"] == "LoopVib" and by["message"]["waits"] == "second" and by["post"]["title"] == "planned for the week" and by["post"]["waits"] is None
    assert client.get(f"/business/week?from={start + 21 * W.DAY}", headers=riya).json()["items"] == []
    mate = client.get("/business/week", headers=login(client, "u3@demo.vibeloop.app")).json(); assert {x["kind"] for x in mate["items"]} == {"ad", "message"}      # a planned post is its writer's
    assert client.get("/business/week", headers=login(client, "u1@demo.vibeloop.app")).status_code == 404

def test_the_writers_check(client, riya, ad, monkeypatch):
    say = {"e": None}
    def fetch(db, url, pool=None, **k):
        if say["e"]: raise say["e"]
        return {"url": url}
    monkeypatch.setattr(LP, "fetch", fetch); go = lambda: {x["key"]: x for x in client.get(f"/business/campaigns/{ad}/check", headers=riya).json()["items"]}      # noqa: E731
    f = io.BytesIO(); Image.new("RGB", (300, 900), "red").save(f, "PNG"); url = client.post("/media", files={"file": ("a.png", f.getvalue(), "image/png")}, headers=riya).json()["url"]; mid = url.split("/")[-1].split(".")[0]
    with SessionLocal() as db: p = RC.AdCreative(campaign_id=ad, advertiser_id=db.get(A.Campaign, ad).advertiser_id, format="image", title="Fresh tea", body="From our own garden.", url="https://tea.example/", media=[]); db.add(p); db.commit(); pid = p.id
    assert [x["level"] for x in go().values()] == ["ok", "ok", "ok"]
    with SessionLocal() as db: p = db.get(RC.AdCreative, pid); p.title, p.media = "The best in India!!", [{"mediaId": mid}]; db.commit()
    say["e"] = LP.Gone(422, "gone"); d = go(); assert d["words"]["level"] == "stop" and "best in" in d["words"]["say"][0] and len(d["words"]["say"]) == 2 and d["picture"]["level"] == "look" and len(d["picture"]["say"]) == 2 and d["link"]["level"] == "stop"
    say["e"] = HTTPException(422, "slow"); assert go()["link"]["level"] == "look"
    assert client.get(f"/business/campaigns/{ad}/check", headers=login(client, "u1@demo.vibeloop.app")).status_code == 404
