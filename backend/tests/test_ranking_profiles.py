"""Owner 21 Dec keyword/SEO ranking: keyword/originality/reliability weights (0 by default), per-surface profiles used only with rankingProfiles."""
import pytest
from types import SimpleNamespace as NS
from app import ranking as R


def test_defaults_zero_and_signals_clamped():
    assert all(R.DEFAULTS["weights"][k] == 0 for k in ("keyword", "originality", "reliability"))
    p = NS(canvas={"signals": {"keyword": 3, "originality": "x", "reliability": 0.4}})
    assert R.signals(p) == {"keyword": 1.0, "originality": 0.0, "reliability": 0.4}
    assert R.signals(NS(canvas=None)) == {"keyword": 0.0, "originality": 0.0, "reliability": 0.0}


def test_profiles_validate_and_apply_only_when_on():
    with pytest.raises(ValueError): R.validate({"profiles": {"moon": {"keyword": 1}}})
    with pytest.raises(ValueError): R.validate({"profiles": {"search": {"keyword": 9}}})
    cfg = {**R.DEFAULTS, "profiles": R.validate({"profiles": {"search": {"keyword": 2.0}}})["profiles"]}
    ctx = {"friendsDial": 0.5, "hypeDial": 0.5}; f = {"keyword": 1.0}
    assert R.score(f, cfg, {**ctx, "surface": "search"}) == 0
    assert R.score(f, cfg, R.for_surface({**ctx, "profilesOn": True}, "search")) == 2.0
    assert R.score(f, cfg, R.for_surface({**ctx, "profilesOn": True}, "feed")) == 0
