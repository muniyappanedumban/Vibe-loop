"""R169 §2.17: the existing audience estimate (ad_zones.estimate, no second one) also follows the form's city, language and interest choices,
and says it is an estimate."""
import pytest
from app.db import SessionLocal
from app import models as M, ad_zones as AZ
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def _people(n, city, lang="ta", interests=("Food",)):
    with SessionLocal() as db:
        for i in range(n):
            db.add(M.User(id=f"usr_ae{city}{lang}{i}", handle=f"@ae{city.lower()}{lang}{i}", name="A", email=f"ae{city}{lang}{i}@x.in", password_hash="x", city=city,
                          profile={"lang": lang, "birthDate": "1990-01-01", "country": "IN"}, social={"interests": list(interests)}))
        db.commit()


def test_estimate_follows_city_language_interests(client, admin, riya, monkeypatch):
    from app.cache import cache
    setup(client, admin, riya)
    monkeypatch.setattr(AZ, "audience", lambda n: {"low": n, "high": n})      # read the raw count in the test (the real one is bucketed, floor 1,000)
    _people(7, "Kovai"); _people(5, "Kovai", lang="hi"); _people(4, "Salem", interests=("Travel",))
    est = lambda t: (cache.clear(), client.post("/business/campaigns/estimate", json={"targeting": t}, headers=riya).json())[1]
    r = est({"cities": ["Kovai"]}); assert r["estimate"] == 12 and r["kind"] == "estimated"
    assert est({"cities": ["Kovai"], "langs": ["ta"]})["estimate"] == 7
    assert est({"interests": ["Travel"]})["estimate"] == 4
