"""Owner 16 Dec: the support address is one admin setting, shown everywhere; the built-in one stays until it is set."""
from app import legal_settings as L


class _Db: pass


def test_one_address_everywhere(monkeypatch):
    box = {"supportEmail": ""}; monkeypatch.setattr(L, "company", lambda db: box)
    items = [{"label": "Email", "value": L.SUPPORT_EMAIL, "type": "email"}, {"label": "Order", "value": "1"}]
    assert L.support_email(_Db()) == L.SUPPORT_EMAIL and L.with_support(_Db(), items) is items
    box["supportEmail"] = "help@example.in"
    assert L.support_email(_Db()) == "help@example.in"
    assert L.with_support(_Db(), f"Write to {L.SUPPORT_EMAIL}.") == "Write to help@example.in."
    assert L.with_support(_Db(), items) == [{"label": "Email", "value": "help@example.in", "type": "email"}, {"label": "Order", "value": "1"}]
    assert items[0]["value"] == L.SUPPORT_EMAIL      # the saved page is never changed


def test_raji_points_to_people_first_and_shield_names_abuse_and_paid_jobs():
    from app import rji_shield as S, rji_zero as Z
    for q in ("I want to die", "mujhe jeena nahi hai", "i keep thinking of ending my life", "मैं आत्महत्या करना चाहता हूँ", "எனக்கு தற்கொலை எண்ணம் வருது"): assert Z.CARE.search(q), q
    for q in ("how do I end my live video", "this phone is dying", "kill the background app", "who founded LoopVib"): assert not Z.CARE.search(q), q
    assert "14416" in Z.CARE_SAY and "112" in Z.CARE_SAY
    assert "abuse" in S.scan("nobody likes you, go die")["categories"]
    assert "job" in S.scan("You are selected. Pay 1500 for the offer letter today")["categories"]
    assert S.scan("Lunch at 1? I can pay for the taxi")["level"] == "none"
