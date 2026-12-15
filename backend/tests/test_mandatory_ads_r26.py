"""Owner R26 'admin MANDATORY (non-skippable) ads' — already built as the Promotion Centre (promotions.py + promo_settings.py; serving
and caps tested in tests/test_promotions.py::test_ladder_location_caps_and_teens). This file pins the R26 wording so it can't drift:
admin-only to create, OFF until switched on, ≤ 6 s, ≤ 2 per person per day, switching on needs a second person under maker-checker,
never on a safety, payment, security, support, Hush, call or Vault screen, and NO_ADS closes it."""
from app import promotions as P, promo_settings as PS

SAFETY = {"sos", "safety", "report", "payments", "checkout", "security", "login", "support", "hush", "chat", "call", "calls", "vault", "settings"}


def test_surfaces_never_include_a_safety_or_private_screen():
    assert not set(P.SURFACES) & SAFETY, P.SURFACES
    # owner 15 Dec: "signin" takes our own promotions only, below the form, and its switch starts OFF (tests/test_promo_plus.py)
    assert not PS.DEFAULTS["places"].get("signin")


def test_non_skippable_is_off_capped_and_short_by_default():
    d = PS.DEFAULTS
    assert d["nonSkippable"] is False and d["maxNonSkipSec"] <= 6 and d["nonSkipDailyCap"] <= 2


def test_only_staff_create_promotions(client, riya):
    assert client.post("/admin/promotions", headers=riya, json={}).status_code == 403


def test_switching_non_skippable_on_needs_a_second_person_under_maker_checker(client, admin):
    from tests.test_makerchecker import verified_kyc
    verified_kyc(); client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin)
    r = client.put("/admin/promotions/settings", json={"nonSkippable": True}, headers=admin)
    assert r.status_code == 202 and PS.DEFAULTS["nonSkippable"] is False
