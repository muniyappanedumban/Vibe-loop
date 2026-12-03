"""R67: POST /business/campaigns/quote: the same numbers the server charges with, nothing stored or charged, problems named."""
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000; T = DAY - 19_800_000      # midnight in India: the days counted are India dates


def test_cpm_quote_uses_the_admin_rate_and_names_problems(client, admin, riya):
    setup(client, admin, riya)
    pol = client.get("/business/account", headers=riya).json()["policy"]
    q = client.post("/business/campaigns/quote", json={"pricing": "cpm", "budget": 100_000, "startAt": T, "endAt": T + 5 * DAY}, headers=riya).json()
    assert q["ok"] and q["days"] == 5 and q["rate"]["cpm"] == pol["cpmRate"] and q["estImpressions"]["max"] == 100_000 * 1000 // pol["cpmRate"]
    assert q["slab"] is None and q["fees"] == [] and q["perDay"] == 20_000 and any("approve" in n for n in q["notes"])
    capped = client.post("/business/campaigns/quote", json={"pricing": "cpm", "budget": 100_000, "dailyCap": 10_000, "startAt": T, "endAt": T + 5 * DAY}, headers=riya).json()
    assert not capped["ok"] and capped["estImpressions"]["max"] == 50_000 * 1000 // pol["cpmRate"]
    assert client.post("/business/campaigns/quote", json={"pricing": "cpm", "budget": 100_000, "startAt": T + DAY * 3 // 4, "endAt": T + DAY * 7 // 4}, headers=riya).json()["days"] == 2      # 6 pm to 6 pm: two daily caps
    bad = client.post("/business/campaigns/quote", json={"pricing": "fixed", "budget": 100, "startAt": 5, "endAt": 1, "placements": ["vault"]}, headers=riya).json()
    assert not bad["ok"] and len(bad["problems"]) == 3 and bad["rate"] is None


def test_quote_stores_nothing(client, admin, riya):
    setup(client, admin, riya)
    before = client.get("/business/campaigns", headers=riya).json()
    client.post("/business/campaigns/quote", json={"pricing": "fixed", "budget": 100_000, "startAt": 0, "endAt": DAY}, headers=riya)
    assert client.get("/business/campaigns", headers=riya).json() == before
