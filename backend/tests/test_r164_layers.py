"""Owner: every new switch also on/off per user, place, account (mode) and plan. Checked for tab vibeloop6's R72/R164 switches through the
one rule the server and the app both follow (feature_center.why, applied by resolve()). No database."""
import pytest
from app import feature_center as F
from tests.test_feature_center import viewer

MINE = ["mentionJump", "chatMultiSelect", "tonePreview", "avatarMaker", "spotlight", "stitch", "friendMap", "snapScore"]


@pytest.mark.parametrize("k", MINE)
def test_each_is_a_feature_with_every_kind_of_rule(k):
    assert k in F.ids() and not F.essential(k)
    v = lambda **w: viewer(**w)
    assert F.why(k, {}, v()) is None                                                   # no rule: as the switch says
    assert F.why(k, {"notRegions": ["south"]}, v()) == "region"                         # place
    assert F.why(k, {"notCities": ["salem"]}, v()) == "region"
    assert F.why(k, {"plans": {"pro": False}}, v(plan="pro")) == "plan"                # plan
    assert F.why(k, {"audience": {"creators": False}}, v(kinds=["creators"])) == "audience"   # kind of account
    s = F.side(k) or "glow"
    assert F.why(k, {"modes": {s: False}}, v(client={"mode": s})) == "mode"              # Hush / Glow (its own side)
    assert F.why(k, {"userOff": True}, v(prefs={k: {"glow": False, "hush": False}})) == "pref_off"   # the person's own off
    assert F.may_switch_off(k, {"userOff": True})
