"""Module 38: our brands show each other only after a yes, with an end date (brandCross, OFF). Also the planned budget and the return on ad spend."""
import pytest
from app import brand_cross as B, models as M, promo_plus as PP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_promotions import P, act, brand, live, place, send, sid, staff


@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "brandCross", True)

def _do(client, h, what, a, b, **k): return client.post(f"/admin/brand-cross/{what}", headers=h, json={"from": a, "to": b, **k})
def _state(client, h, a, b): return next(x for x in client.get("/admin/brand-cross", headers=h).json()["pairs"] if (x["from"], x["to"]) == (a, b))["state"]


def test_off_changes_nothing_and_no_other_brand_can_be_chosen(client, admin, riya):
    rev = staff(client, "u5"); place(); a, b = brand(client, admin, "Alpha Brand", website="https://alpha.example.in"), brand(client, admin, "Beta Brand", website="https://beta.example.in")
    assert BASE["features"]["brandCross"] is False and client.post("/admin/promotions", headers=admin, json=P(a, style={"forBrand": b})).status_code == 400 and _do(client, admin, "ask", a, b).status_code == 409
    p = live(client, admin, rev, P(a, priority=90, cta={"label": "Go", "url": "https://beta.example.in/x"})); assert sid(client, riya) == p["id"]      # as before

def test_yes_end_and_taking_it_back(client, admin, riya, on):
    rev, s2 = staff(client, "u5"), staff(client, "u6"); place(); a, b = brand(client, admin, "Gamma Brand"), brand(client, admin, "Delta Brand"); body = P(a, priority=95, style={"forBrand": b})
    assert client.post("/admin/promotions", headers=admin, json=body).status_code == 400 and _do(client, rev, "yes", a, b).status_code == 409      # nobody asked
    assert _do(client, rev, "ask", a, b).status_code == 200 and _do(client, rev, "yes", a, b).status_code == 403 and _do(client, s2, "yes", a, b, days=5).status_code == 200      # not the one who asked
    assert _do(client, rev, "ask", b, a).status_code == 200 and _state(client, admin, b, a) == "asked"      # the other direction is its own question
    p = live(client, admin, rev, body); assert sid(client, riya) == p["id"]; send(client, riya, p["id"], "click")
    rows = client.get("/admin/brand-cross/report", headers=admin).json()["rows"]; x = next(r for r in rows if (r["from"], r["to"]) == (a, b)); assert x["views"] >= 1 and x["people"] == 1 and x["taps"] == 1 and x["own"] is False
    assert "Gamma Brand,Delta Brand" in client.get("/admin/brand-cross/report.csv", headers=admin).text
    with SessionLocal() as db: r = db.get(M.KV, (B.NS, f"{a}:{b}")); r.value = {**r.value, "until": 5}; db.commit()
    assert sid(client, riya) != p["id"] and _state(client, admin, a, b) == "ended"
    assert _do(client, s2, "yes", a, b).status_code == 200 and sid(client, riya) == p["id"]; assert _do(client, s2, "no", a, b).status_code == 200 and sid(client, riya) != p["id"]
    BASE["features"]["brandCross"] = False; assert sid(client, riya) != p["id"]      # switched off: what was made for another brand stays hidden
    assert act(client, admin, p["id"], "stop", reason="test is over").status_code == 200

def test_another_brands_app_or_website_counts_too(client, admin, on):
    a, b = brand(client, admin, "Epsilon Brand", website="https://epsilon.example.in"), brand(client, admin, "Zeta Brand", website="https://zeta.example.in")
    go = lambda **k: client.post("/admin/promotions", headers=admin, json=P(a, **k)).status_code
    assert go(cta={"label": "Go", "url": "https://zeta.example.in/offer"}) == 400 and go(cta={"label": "Go", "url": "https://epsilon.example.in/offer"}) == 200
    app = client.get("/admin/brand-cross", headers=admin).json()["apps"][0]["id"]; assert go(style={"product": app}) == 200
    assert client.put("/admin/brand-cross/apps", headers=admin, json={"apps": {app: b}}).status_code == 200 and go(style={"product": app}) == 400 and client.put("/admin/brand-cross/apps", headers=admin, json={"apps": {"nothere": b}}).status_code == 400

def test_only_the_shown_brands_people_answer(client, admin, on):
    one, two = staff(client, "u5"), staff(client, "u6"); a, b = brand(client, admin, "Eta Brand"), brand(client, admin, "Theta Brand"); assert client.put(f"/admin/brands/{b}/admins", headers=admin, json={"userIds": ["u6"]}).status_code == 200
    assert _do(client, one, "ask", a, b).status_code == 200 and _do(client, one, "yes", a, b).status_code == 403 and _do(client, two, "yes", a, b).status_code == 200

def test_planned_budget_is_a_limit_on_views():
    p = lambda cap=0, **b: type("P", (), {"style": {"billing": b}, "segment": {"totalCap": cap}})()
    assert PP.most_views(p()) == 0 and PP.most_views(p(7)) == 7 and PP.most_views(p(mode="paid", totalPaise=10_000, per1000Paise=5_000)) == 2000 and PP.most_views(p(50, mode="paid", totalPaise=10_000, per1000Paise=5_000)) == 50
    assert PP.most_views(p(mode="free", totalPaise=10_000, per1000Paise=5_000)) == 0 and PP.most_views(p(mode="paid", totalPaise=1, per1000Paise=5_000)) == 1 and PP.most_views(p(mode="paid", totalPaise=10_000)) == 0
