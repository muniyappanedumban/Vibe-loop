"""vibeloop6: privacy attacks on small-shop ads, steps C and D (age, women or men, areas)."""
import pytest
from sqlalchemy import insert
from app import ad_people as PP, models as M, routes_advertisers as RA
from app.db import SessionLocal
from tests.test_ad_hold import run, staff  # noqa: F401
from tests.test_ads_radius_audio_text import place_gate_open, viewer  # noqa: F401
from tests.test_adworks import business, fake_provider, fund, on  # noqa: F401
from tests.test_shop_ads import change, sw  # noqa: F401
from tests.test_shop_people import ALL, crowd, make, person, shown  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

def submit(client, h, cid): return client.post(f"/business/campaigns/{cid}/submit", headers=h)

def many(n, start=0, gender="woman", birth="1995-01-01", agreed=True, **kw):
    with SessionLocal() as db:
        u = db.get(M.User, "u4"); base = {c.key: getattr(u, c.key) for c in M.User.__mapper__.column_attrs}; rows = []
        for i in range(start, start + n):
            k = f"pp{i}"; rows.append({**base, "id": k, "handle": f"@{k}", "email": f"{k}@x.test", "phone": None, "profile": {"country": "IN", "birthDate": birth, "teen": False}, "social": {"adPrefs": {"personalized": agreed}}, "role": "user", "suspended": False, **kw})
        db.execute(insert(M.User), rows); db.execute(insert(M.KV), [{"ns": PP.NS, "key": r["id"], "value": {"gender": gender}} for r in rows]); db.commit()

def test_a_thousand_means_a_thousand_who_may_really_see_it(client, admin, riya, sw):
    on(client, admin, personalization=True); business(client, admin, riya); fund(client, riya, 300000); sw(*ALL)
    many(999); many(5, 2000, birth="2012-01-01"); many(5, 2100, agreed=False); many(5, 2200, suspended=True); many(5, 2300, gender="unsaid"); many(5, 2400, gender="man")
    c = make(client, riya, {"gender": "women", "category": "beauty"}).json()["id"]; r = submit(client, riya, c); assert r.status_code == 400 and "1,000" in r.text
    many(1, 3000); assert submit(client, riya, c).status_code == 200
    e = client.post("/business/campaigns/estimate", headers=riya, json={"targeting": {"gender": "women", "category": "beauty"}}).text; assert "1,000" in e and "999" not in e

@pytest.mark.parametrize("cat", ["finance_risky", None], ids=["risky-finance", "no-category"])
def test_a_loan_or_job_ad_cannot_hide_behind_another_category(client, admin, riya, sw, monkeypatch, cat):
    """"finance_risky" is where loans and the like go today; with no category nobody was asked what the ad is for."""
    on(client, admin); business(client, admin, riya); fund(client, riya, 300000); sw(*ALL)
    monkeypatch.setattr(PP, "count", lambda db, t, n: n)
    r = make(client, riya, {"gender": "men", **({"category": cat} if cat else {})}); assert r.status_code == 400 or submit(client, riya, r.json()["id"]).status_code == 400

@pytest.mark.parametrize("fmt", ["click_to_chat", "lead_form"])
def test_a_business_never_learns_the_gender_of_the_person_who_writes_to_it(client, admin, riya, sw, fmt):
    """An ad shown only to women + a chat or a form from a named person = the business knows she told us she is a woman."""
    from app.config_resolver import BASE
    on(client, admin); business(client, admin, riya); sw(*ALL); c = make(client, riya, {"gender": "women", "category": "beauty"}).json()["id"]
    with SessionLocal() as db: uid = client.get("/me", headers=riya).json()["id"]; db.add(M.MediaFile(id="ppic1", owner_id=uid, mime="image/jpeg", size=9, kind="image", scan_status="clean", name="a.jpg")); db.commit()
    body = {"format": fmt, "title": "Salon offer", "body": "Come and see us", "media": [{"mediaId": "ppic1"}], "cta": "Message us" if fmt == "click_to_chat" else "Sign up",
            **({"leadForm": {"fields": ["name", "phone"], "privacyUrl": "https://example.com/p", "thankYou": "Thanks"}} if fmt == "lead_form" else {})}
    r = client.post(f"/business/campaigns/{c}/creatives", headers=riya, json=body); assert r.status_code == 400 and "gender" in r.text.lower(), r.text[:300]

def test_the_answer_can_be_taken_back_after_the_age_changed(client, admin, sw):
    sw(*ALL); v = viewer(client, admin); uid = person(client, v, birthDate="1995-01-01"); client.put("/me/ads-about", headers=v, json={"gender": "woman"}); person(client, v, birthDate="2012-01-01")
    assert client.put("/me/ads-about", headers=v, json={"gender": "unsaid"}).status_code == 200
    with SessionLocal() as db: r = db.get(M.KV, (PP.NS, uid)); assert r is None or r.value.get("gender") == "unsaid"

def test_staffs_preview_does_not_tell_a_persons_gender(client, admin, run, sw, crowd):
    sw(*ALL); v = viewer(client, admin); uid = person(client, v, birthDate="1995-01-01"); client.put("/me/ads-about", headers=v, json={"gender": "woman"}); c = run(targeting={"gender": "women", "category": "beauty"})["id"]
    seen = lambda: c in client.get(f"/admin/ads/auction/preview?userId={uid}", headers=admin).text
    a = seen(); client.put("/me/ads-about", headers=v, json={"gender": "man"}); assert a == seen()

def test_a_broken_age_on_one_campaign_does_not_stop_every_ad(client, admin, run, sw):
    sw(*ALL); v = viewer(client, admin); person(client, v, birthDate="1995-01-01"); c = run()["id"]; assert shown(client, v)
    for bad in ({"age": {"min": 30}}, {"gender": "ladies"}, {"areas": [{}]}): change(c, targeting=bad); assert client.get("/ads/slot?place=feed&lat=13&lng=80", headers=v).status_code == 200, bad
