"""Admin control of collapsible sections: shape checks, safety sections never hidden, and the app/server lists agree."""
import pathlib, re
from app import sections_cfg as S
from app import config_resolver as R

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_good_shape_passes():
    assert S.validate({"EditProfile": {"state": {"open": True}, "links": {"shown": False}}}) is None
    assert S.validate(None) is None


def test_bad_shapes_refused():
    for bad in ([], {"Edit Profile": {}}, {"X": []}, {"X": {"a b": {}}}, {"X": {"a": {"shown": "no"}}}, {"X": {"a": {"color": True}}}):
        assert S.validate(bad), bad
    assert S.validate({f"S{i}": {} for i in range(S.MAX_SCREENS + 1)})
    assert S.validate({"X": {f"s{i}": {} for i in range(S.MAX_PER_SCREEN + 1)}})


def test_safety_sections_cannot_be_hidden():
    for screen, sid in [("HushSettings", "account"), ("Trust", "report-hub"), ("Anything", "block-list"), ("Anything", "child-safety"), ("Me", "delete-account")]:
        assert S.validate({screen: {sid: {"shown": False}}}), (screen, sid)
        assert S.validate({screen: {sid: {"open": False}}}) is None  # starting closed is fine
        assert S.clean({screen: {sid: {"shown": False, "open": True}}}) == {screen: {sid: {"open": True}}}   # never hidden, still foldable (decision A)


def test_clean_drops_junk_and_keeps_good():
    assert S.clean({"A": {"x": {"shown": False, "open": "yes", "z": 1}}, "bad name": {"x": {"shown": False}}, "B": "nope"}) == {"A": {"x": {"shown": False}}}
    assert S.clean(None) == {}


def test_admin_layer_validation_uses_it():
    assert "sections" in R.TOP_KEYS and R.BASE["sections"] == {}
    assert R.validate_layer("base", {"sections": {"EditProfile": {"state": {"open": True}}}}, {}) is None
    assert "safety" in R.validate_layer("base", {"sections": {"Trust": {"report-hub": {"shown": False}}}}, {})
    assert R.validate_layer("base", {"sections": {"X": {"a": {"shown": 1}}}}, {})


def test_resolve_never_sends_a_hidden_safety_section():
    cfg = R.resolve_with({"base": {"sections": {"HushSettings": {"account": {"shown": False}, "notes": {"shown": False}}}}}, "IN", "south", "A", "en")
    assert cfg["sections"] == {"HushSettings": {"notes": {"shown": False}}}


def test_app_and_server_safety_lists_agree():
    ts = (ROOT / "mobile/src/lib/sectionsOpen.ts").read_text()
    body = re.search(r"SAFETY_SECTIONS: Record<string, string\[\]> = \{(.*?)\};", ts, re.S).group(1)
    app = {k: re.findall(r"'([^']+)'", v) for k, v in re.findall(r"(\w+): \[([^\]]*)\]", body)}
    assert app == S.SAFETY_SECTIONS
    m = re.search(r"SAFETY_WORDS = /([^/]+)/(\w*);", ts)
    assert m.group(1) == S.SAFETY_WORDS.pattern and ("i" in m.group(2)) == bool(S.SAFETY_WORDS.flags & re.I)


def test_privacy_controls_and_case_are_covered():  # vibeloop5 C1 + LOW
    for screen, sid in [("ChatMe", "privacy"), ("EditProfile", "lastseen"), ("ChatInfo", "controls"), ("HushSettings", "more"),
                        ("Settings", "devices"), ("X", "sign-out"), ("X", "Block-list"), ("X", "ReportHub"), ("HushCalls", "who-can-call"), ("HushPrivacy", "who-can-message"), ("Trust", "comment-guard"), ("SettingsHub", "help-safety")]:
        assert S.is_safety(screen, sid), (screen, sid)
        assert S.validate({screen: {sid: {"shown": False}}}), (screen, sid)
    assert not S.is_safety("EditProfile", "state")



# ---- owner R26 "admin mandatory sections" (vibeloop1, 1 Dec): forced = always shown and open, the person can't hide or collapse it
def test_forced_is_accepted_and_sent_open():
    assert S.validate({"Home": {"news": {"forced": True}}}) is None
    assert S.clean({"Home": {"news": {"forced": True, "open": False}}})["Home"]["news"] == {"forced": True, "open": True}
    assert "news" not in S.clean({"Home": {"news": {"forced": False}}}).get("Home", {})   # not forced = nothing to send


def test_forced_and_hidden_contradict():
    assert "contradict" in S.validate({"Home": {"news": {"forced": True, "shown": False}}})
    assert S.validate({"Home": {"news": {"forced": "yes"}}})


def test_safety_is_never_hidden_but_stays_foldable_unless_the_admin_forces_it():
    """vibeloop1 decision (A), 1 Dec: no automatic forcing; an admin's own open default on a safety id is kept."""
    assert S.clean({}) == {}
    assert S.clean({"Trust": {"report-hub": {"open": False}}}) == {"Trust": {"report-hub": {"open": False}}}
    assert S.validate({"Trust": {"report-hub": {"forced": False}}}) is None
    assert S.clean({"Trust": {"report-hub": {"forced": True}}}) == {"Trust": {"report-hub": {"forced": True, "open": True}}}


def test_places_and_own_sections():
    own = {"title": {"en": "Read this", "ta": "படிக்கவும்"}, "text": {"en": "New rules"}, "button": {"en": "Open"}, "page": "house-rules"}
    good = {"EditProfile": {"lastseen": {"pos": 1}, "own-1": {"pos": 2, "own": own}}}
    assert S.validate(good) is None and S.clean(good) == good
    for bad in ({"links": {"pos": 0}}, {"links": {"pos": True}}, {"links": {"pos": "2"}}, {"links": {"own": own}}, {"own-1": {"own": {**own, "title": {}}}}, {"own-1": {"own": {**own, "page": "https://x.in"}}}, {"own-1": {"own": {k: v for k, v in own.items() if k != "page"}}},
                {"own-1": {"own": {**own, "html": "x"}}}, {"own-1": {"own": {**own, "text": {"en": "x" * 601}}}}, {f"own-{i}": {"own": own} for i in range(S.MOST_OWN + 1)}):
        assert S.validate({"EditProfile": bad}), bad
    assert S.clean({"EditProfile": {"links": {"pos": 0, "own": own}, "own-1": {"own": {"title": {}}}}}) == {}
    assert S.validate({"Trust": {"report-hub": {"pos": 3}}}) is None and S.validate({"Trust": {"report-hub": {"pos": 3, "shown": False}}})      # moved yes, hidden never
