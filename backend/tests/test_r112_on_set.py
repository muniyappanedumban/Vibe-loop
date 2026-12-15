"""R112 (our recommended list; the owner asked for it on 2 Dec 2026 and confirms it before any deploy): exactly this set is ON in the code defaults, staff can still switch each OFF,
the designs can be picked but nobody's look changes, and the money / legal / consent / data-out keys stay OFF."""
from app import config_resolver as CR, designs as DES
from app.main import app  # noqa: F401  (every module's defaults loaded)
from app.user_app import SETTINGS

# amoledTheme left this set on 15 Dec (owner: people get light, dark and glass; Black when the admin turns it on)
ON = {"tabEditor", "emojiSections", "smartFolders", "catchUp", "commentThreads", "mentionSuggest", "shareProfileCard",
      "silentMessages", "creatorHeart", "savedSearches", "topicFollow", "wellbeing", "adworks.ai", "adworks.learn"}
STAY_OFF = {"gameRewards", "rewardBadge", "rewardSkin", "chatExport", "scheduledLive", "rewardCoupon", "rewardGift", "rewardCash", "winnerDetails", "internships", "assessments", "gamingPassport",
            "proPassport", "membersPosts", "competitions", "adsManager"}


def test_r112_on_set_is_pinned():
    f = CR.BASE["features"]
    assert set(CR.R112_ON) == ON
    assert all(f.get(k) is True for k in ON), [k for k in ON if f.get(k) is not True]
    assert all(f.get(k) is not True for k in STAY_OFF), [k for k in STAY_OFF if f.get(k) is True]
    import json, os
    from app import motion_cfg as MC
    want = set(json.load(open(os.path.join(os.path.dirname(MC.__file__), "data", "r112_motion_on.json"))))
    assert len(want) == 199 and want <= set(MC.KEYS)
    assert {k for k, v in CR.BASE["motion"]["places"].items() if v} == want | {k for k, v in MC.DEFAULT["places"].items() if v}
    assert not (want & {k for k, v in MC.DEFAULT["places"].items() if v})   # the catalogue itself is unchanged
    d = CR.BASE["designs"]
    assert all(d[n] is True for n in DES.SIX) and d["default"] == "current" and d["userChoice"] is True   # R112: the six of 2 Dec can be picked
    assert not any(d.get(n) for n in DES.NAMES if n not in DES.SIX)       # the 11 of 3 Dec start OFF: the admin turns each on (owner: admin on/off)
    r78 = {s["path"]: s["default"] for s in SETTINGS if ".r78." in s["path"]}
    for m in ("hush", "glow"):
        for k in ("gameRewards", "rewardBadge", "rewardSkin", "rewardCoupon", "rewardGift", "rewardCash", "winnerDetails", "internships", "assessments", "gamingPassport", "proPassport", "competitions"):
            assert r78[f"defaults.{m}.r78.{k}"] is False


def test_r112_staff_can_still_switch_off(client, admin, riya):
    r = client.put("/admin/config/base", headers=admin, json={"features": {"tabEditor": False}})
    assert r.status_code in (200, 202), r.text
    from app.db import SessionLocal
    from app import models as M
    from app.realtime import feature
    with SessionLocal() as db: assert feature(db, db.get(M.User, "usr_riya"), "tabEditor") is False
