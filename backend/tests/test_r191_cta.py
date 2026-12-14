"""R191 part 6: with adworks.ctaByGoal on, an ad's button must fit its campaign goal; off (default), any button as before."""
from app.config_resolver import BASE
from tests.test_ad_creatives import fake_provider, pytestmark, setup, upload  # noqa: F401


def test_buttons_follow_the_goal(client, admin, riya, monkeypatch):
    a, cp = setup(client, admin, riya); url = f"/business/campaigns/{cp['id']}/creatives"
    b = lambda cta: {"format": "image", "title": "Dosa", "cta": cta, "url": "https://x.in", "media": [{"mediaId": upload(client, riya)}]}   # noqa: E731
    assert client.post(url, json=b("Shop now"), headers=riya).status_code == 200                                 # OFF: as today
    monkeypatch.setitem(BASE["features"], "adworks.ctaByGoal", True); from app.cache import cache; cache.clear()
    r = client.post(url, json=b("Shop now"), headers=riya); assert r.status_code == 400 and "goal" in r.json()["detail"]   # a reach campaign
    assert client.post(url, json=b("Learn more"), headers=riya).status_code == 200
    assert "Learn more" in client.get(url, headers=riya).json()["ctasByGoal"]["reach"]
