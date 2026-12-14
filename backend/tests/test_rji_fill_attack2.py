"""vibeloop6: second round on step E and the gender rule (vl4-shop-f)."""
import pytest
from app import models_ads as A
from app.db import SessionLocal
from app.rji_content import said_days, said_money, said_times
from tests.test_adworks import fake_provider  # noqa: F401
from tests.test_rji_ads_fill import fill, ready  # noqa: F401
from tests.test_rji_content import no_model, on  # noqa: F401
from tests.test_rji_fill_attack import creative, women  # noqa: F401
from tests.test_shop_ads import CIRCLE, sw  # noqa: F401
from tests.test_shop_people import ALL
pytestmark = pytest.mark.usefixtures("dated")

@pytest.mark.parametrize("words", ["Kurtis from ₹599", "Kurtis at ₹599", "Kurtis starting ₹599", "₹600 off on every kurti", "Spend Rs 1,000-2,000 on my tea shop", "Spend 1000 to 2000 rupees", "Thali ₹599/-person", "₹600 daily"])
def test_a_price_an_offer_or_a_range_is_not_the_budget(words): assert said_money(words)[0] is None, said_money(words)

@pytest.mark.parametrize("words,paise", [("Tea shop, spend ₹800 in all", 80000), ("Tea shop 800 rupees for 5 days", 80000), ("budget of Rs. 1,500", 150000), ("2 lakh rupees", 20000000), ("₹3k for my shop", 300000), ("₹800 for a week", 80000)])
def test_plain_totals_still_work(words, paise): assert said_money(words)[0] == paise, said_money(words)

@pytest.mark.parametrize("low,days", [("open 7 days a week, 800 rupees", None), ("for 5 days", 5), ("for a month", 30), ("in 2 weeks", None), ("delivery in 2 days, 800 rupees", None)])
def test_days_are_about_the_ad(low, days): assert said_days(low) == days

def test_times(): assert said_times("only in the evening") == ["evening"] and said_times("night dresses for women") == [] and said_times("not at night") == [] and said_times("in the morning and evening") == ["evening", "morning"]

@pytest.mark.parametrize("url", ["https://WA.me./919812345678", "https://wa.me:443/91981", "https://x@wa.me/91981", "https://chat.whatsapp.com/abc", "https://wa.link/abc12", "https://www.facebook.com/messages/t/salon", "https://forms.office.com/r/x"])
def test_more_chat_and_form_addresses(client, riya, women, url):
    r = creative(client, riya, women(type="profile_promotion", postId=None), url=url); assert r.status_code in (400, 422), r.status_code

def test_the_easy_form_with_a_gender_never_opens_a_chat_and_leaves_nothing(client, riya, women):
    women(); n = lambda: SessionLocal().query(A.Campaign).count(); sw_ = n()
    from app.config_resolver import BASE; from app.cache import cache; BASE["features"]["adsEasy"] = True; cache.clear()
    try: r = client.post("/business/ads/easy", headers=riya, json={"line": "Fresh salon offer", "photo": "/media/ppic1.jpg", "place": {"pins": ["600001"]}, "budget": 80000, "days": 5, "targeting": {"gender": "women", "category": "beauty"}})
    finally: BASE["features"]["adsEasy"] = False; cache.clear()
    assert r.status_code == 400 and "gender" in r.text and n() == sw_, r.text
