"""Every day key the money, ads, promotion, boost, risk and signal counters use is an India day (IST, UTC+05:30), the same as activity.today
(vibeloop5 F-DAY, vibeloop1 1 Dec). Before, these cut days in UTC, so daily caps and budgets turned over at 05:30 IST. Pure: no database."""
import datetime as dt
import pytest
from app import activity, deferral, promotions, pulse, routes_ad_measure, routes_advertisers, spark_boost

def ms(y, mo, d, h, mi, s=0): return int(dt.datetime(y, mo, d, h, mi, s, tzinfo=dt.timezone.utc).timestamp() * 1000)
CASES = [(ms(2026, 11, 30, 19, 0), "2026-12-01"),       # 00:30 IST, 1 Dec
         (ms(2026, 11, 30, 23, 59), "2026-12-01"),      # 05:29 IST, 1 Dec (UTC still says 30 Nov)
         (ms(2026, 11, 30, 18, 29, 59), "2026-11-30"),  # 23:59:59 IST, 30 Nov
         (ms(2026, 12, 31, 18, 30), "2027-01-01")]      # the year turns at 00:00 IST
FNS = {"promotions._day": promotions._day, "routes_ad_measure._day": routes_ad_measure._day, "spark_boost._day": spark_boost._day,
       "deferral._day": deferral._day, "routes_advertisers.day": routes_advertisers.day, "pulse._day": pulse._day}

@pytest.mark.parametrize("name", FNS)
@pytest.mark.parametrize("at,want", CASES)
def test_a_day_is_an_india_day(name, at, want):
    assert FNS[name](at) == want == activity.today(at), name

@pytest.mark.parametrize("at,want", CASES)
def test_today_of_risk_and_signals_is_an_india_day(monkeypatch, at, want):
    from app import routes_risk, routes_signals
    monkeypatch.setattr(activity, "now_ms", lambda: at)
    assert routes_risk.today() == want and routes_signals._today() == want


@pytest.mark.parametrize("at,want", [(ms(2026, 11, 30, 19, 30), 1 / 24),          # 01:00 IST: 1 h of the India day is gone
                                     (ms(2026, 11, 30, 18, 30), 0.0),             # 00:00 IST
                                     (ms(2026, 12, 1, 6, 30), 0.5)])              # 12:00 IST
def test_pacing_counts_the_india_day(at, want):
    """vibeloop3: budget pacing measured the day from UTC midnight (05:30 IST), so a fresh India budget looked ~77-100 % gone after midnight."""
    from app import ads_auction
    assert ads_auction.day_fraction(at) == pytest.approx(want)
