from app import user_app as UA

def test_under_18_refused_without_consent():
    assert "parentalConsent" in (UA.validate({"safety": {"teenSignupAge": 16}}) or "")
    assert "minAgeGlow" in (UA.validate({"safety": {"minAgeGlow": 17}}) or "")

def test_under_18_allowed_with_consent():
    assert UA.validate({"safety": {"teenSignupAge": 16, "minAgeHush": 16, "parentalConsent": True}}) is None

def test_18_plus_always_fine():
    assert UA.validate({"safety": {"teenSignupAge": 18, "minAgeDrift": 18}}) is None
