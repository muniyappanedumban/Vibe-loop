"""Owner 17 Dec: brand banners on the websites. Every one that is on is sent, in the order staff gave; a dead link is told to staff and can't be tapped; the line beside the logo is set in admin."""
import pytest
from fastapi import HTTPException
from app import models as M, promo_link_check as LC
from app.db import SessionLocal
from app.site_look import EMPTY
from tests.test_promotions import staff, brand, P, live


@pytest.fixture
def site(client, admin, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "campaignMirror", True)
    client.put("/admin/promotions/settings", json={"places": {"landing": True}}, headers=admin); LC.cache.delete(LC.CACHE); cache.clear()
    yield lambda: client.get("/public/promos/web?place=landing").json()
    client.put("/admin/promotions/settings", json={"places": {"landing": False}}, headers=admin)

CTA = lambda n: {"label": "See more", "url": f"https://{n}.example.com/"}      # noqa: E731


def test_every_banner_in_the_order_given(client, admin, site):
    rev = staff(client, "u5"); bid = brand(client, admin)
    a, b, c = (live(client, admin, rev, P(bid, surfaces=["landing"], priority=n, cta=CTA(f"shop{n}")))["id"] for n in (901, 903, 902))
    d = site(); assert [x["id"] for x in d["items"]][:3] == [b, c, a] and d["item"]["id"] == b and d["items"][0]["cta"]["url"] == "https://shop903.example.com/"
    assert client.post(f"/admin/promotions/{b}/pause", json={"reason": "over for now"}, headers=admin).status_code == 200
    assert [x["id"] for x in site()["items"]][:2] == [c, a]


def test_a_dead_link_is_told_once_and_cant_be_tapped(client, admin, riya, site, monkeypatch):
    from app import link_preview as LP
    rev = staff(client, "u5"); bid = brand(client, admin); says = {}
    def fetch(db, url, **k):
        if e := says.get(url): raise e
        return {"title": "ok"}
    monkeypatch.setattr(LP, "fetch", fetch)
    pid = live(client, admin, rev, P(bid, surfaces=["landing"], priority=950, cta=CTA("gone")))["id"]; url = CTA("gone")["url"]
    mine = lambda: next(x for x in site()["items"] if x["id"] == pid); row = lambda: next(x for x in client.get("/admin/promotions", headers=admin).json() if x["id"] == pid)      # noqa: E731
    def run():
        with SessionLocal() as db: return LC.check_all(db)
    def told():
        with SessionLocal() as db: return db.query(M.Notice).filter(M.Notice.title == "A banner's link does not open").count()
    run(); assert mine()["cta"] and "linkProblem" not in row(); n = told()
    says[url] = HTTPException(422, "That page took too long"); run(); run(); assert mine()["cta"] and told() == n      # twice no answer: not yet
    assert run() == 1 and mine()["cta"] is None and mine()["title"] and told() > n and "too long" in row()["linkProblem"]
    n = told(); assert run() == 0 and told() == n                                                                 # told once
    says.clear(); run(); assert mine()["cta"] and "linkProblem" not in row()                                        # it is back
    says[url] = LP.Gone(422, "gone"); assert run() == 1 and mine()["cta"] is None                                  # gone: at once
    e = LP.Answered(422, "no"); e.status = 403; says[url] = e; run(); assert mine()["cta"]                        # it is there, only not for robots
    chk = lambda h: client.post(f"/admin/promotions/{pid}/check-link", headers=h)      # noqa: E731
    assert chk(riya).status_code == 403 and chk(admin).json() == {"ok": True, "why": ""}; says[url] = LP.Gone(422, "gone"); assert chk(admin).json()["ok"] is False and mine()["cta"] is None


def test_views_of_the_website_are_one_plain_number(client, admin, site):
    rev = staff(client, "u5"); pid = live(client, admin, rev, P(brand(client, admin), surfaces=["landing"], priority=960))["id"]
    view = lambda: client.post("/public/promos/count", json={"id": pid, "what": "view"}).status_code; seen = lambda: client.get(f"/admin/promotions/{pid}/seen", headers=admin).json()["siteViews"]      # noqa: E731
    assert view() == 204 and seen() == 0      # its switch is off
    client.put("/admin/promotions/settings", json={"tapResults": True}, headers=admin)
    try: assert view() == view() == 204 and seen() == 2
    finally: client.put("/admin/promotions/settings", json={"tapResults": False}, headers=admin)


def test_the_line_beside_the_logo(client, admin):
    put = lambda site, was, **t: client.put(f"/admin/site-look/{site}", headers=admin, json={**EMPTY, "texts": t, "was": was, "reason": "our brand line"})      # noqa: E731
    r = put("adsPortal", EMPTY, **{"brand.maker": " A Product  of Us ", "brand.tagline": "-"}); assert r.status_code == 200 and r.json()["texts"] == {"brand.maker": "A Product of Us", "brand.tagline": "-"}
    assert put("adsPortal", r.json()).status_code == 200
    assert put("adsPortal", EMPTY, **{"home.heroLead": "x"}).status_code == 422 and put("pages", EMPTY, **{"brand.maker": "x"}).status_code == 422 and put("landing", EMPTY, **{"brand.maker": "x" * 81}).status_code == 422
