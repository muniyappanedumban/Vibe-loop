"""Switches: a key nobody registered is OFF, a value nobody can read is OFF, a section's own switch only narrows. Beside each refusal the allowed case."""
import ast, glob, logging, pathlib, re
import pytest
from app import feature_registry as FR, models as M
from app.config_resolver import BASE
from app.db import SessionLocal

F = BASE["features"]
def app(features=None, **k): return FR.apply({**F, **(features or {})}, k.get("rolls") or {}, k.get("holds") or {}, "u1", k.get("modes"), k.get("modules"))[0]

def test_every_key_the_code_asks_is_registered():
    """Wrappers pass a name on: their own literal arguments count too."""
    wrap = {"app/engine_friends.py": "need", "app/engine_chat.py": "need", "app/biz_kit.py": "_org", "app/biz_growth.py": "_org", "app/raji_crew.py": "_on", "app/raji_plans.py": "_on", "app/raji_crew2.py": "_on", "app/studio_chapters.py": "_on", "app/studio_angles.py": "_on", "app/version_pairs.py": "_on", "app/festival_more.py": "_on", "app/ads_reach.py": "_need", "app/biz_extra.py": "_org", "app/biz_week.py": "_seat", "app/own_raji.py": "need", "app/hush_touch.py": "_on", "app/transactions.py": "_on", "app/pet_care.py": "_feature", "app/rji_party.py": "_on", "app/creator_cards.py": "_on", "app/routes_post_kinds.py": "_on", "app/business_notify.py": "_on", "app/glow_admin.py": "_on", "app/glow_lists.py": "_on", "app/glow_creator.py": "_feature", "app/glow_profile.py": "_feature", "app/search_all.py": "_on", "app/voice_bits.py": "_on", "app/biz_tools.py": "_on", "app/group_boost.py": "_on", "app/group_roles.py": "_on", "app/group_stage.py": "_on", "app/group_threads.py": "_on", "app/follow_alerts.py": "_on", "app/routes_v6.py": "need", "app/routes_signature.py": "need", "app/routes_sounds.py": "_on", "app/routes_social2.py": "_on", "app/colour_search.py": "_on", "app/local_ai.py": "_on", "app/game_history.py": "_on", "app/town_board.py": "on", "app/town_polls.py": "on", "app/town_media.py": "on", "app/town_files.py": "on", "app/chat_story_extras.py": "need"}
    known, n, loose = FR._known(), 0, []
    for p in sorted(glob.glob("app/**/*.py", recursive=True)):
        for c in ast.walk(ast.parse(open(p).read())):
            if not isinstance(c, ast.Call): continue
            name = getattr(c.func, "id", getattr(c.func, "attr", ""))
            if name == "section_on" and len(c.args) > 2:      # realtime.section_on passes its name on: a literal is checked, anything else is loose
                if isinstance(c.args[2], ast.Constant): n += 1; assert c.args[2].value in known, (p, c.lineno, c.args[2].value)
                else: loose.append(p)
            if name == "feature" and len(c.args) > 2 or name == wrap.get(p) and len(c.args) > 2:
                if isinstance(c.args[2], ast.Constant): n += 1; assert c.args[2].value in known, (p, c.lineno, c.args[2].value)
                elif p == "app/realtime.py" and isinstance(c.args[2], ast.Name) and c.args[2].id == "flag" and any(isinstance(f, ast.FunctionDef) and f.name == "section_on" and f.lineno <= c.lineno <= f.end_lineno for f in ast.walk(ast.parse(open(p).read()))): pass   # only section_on's own pass-through; its callers' literals are checked above
                else: loose.append(p)
    assert n > 60 and set(loose) == {"app/models_engines.py", "app/chat_things.py", "app/city_base.py", "app/staff_fields.py", "app/my_places.py", "app/trip_route.py", "app/chat_games.py", "app/plan_terms.py", "app/city_live.py", "app/raji_plans.py", "app/raji_topics.py", "app/rji_texts.py", "app/photo_tools.py", "app/media_checks.py", "app/studio_smart.py", "app/festival_looks.py", "app/festival_more.py", "app/search_categories.py", "app/handy.py", "app/picture_words.py", "app/edited_signs.py", "app/photo_colours.py", "app/raji_ads.py", "app/engine_friends.py", "app/engine_chat.py", "app/fair_draw.py", "app/ads_dates.py", "app/ads_free.py", "app/ads_help.py", "app/ads_links.py", "app/ads_order.py", "app/ads_outside.py", "app/ad_place_rules.py", "app/lead_list.py", "app/own_places.py", "app/ads_taglines.py", "app/ads_who.py", "app/ads_words.py", "app/post_extras.py", "app/money_next.py", "app/profile_post_more.py", "app/videos_more.py", "app/utr_statement.py", "app/pay_help.py", "app/pay_direct.py", "app/raji_life.py", "app/content_keywords.py", "app/marketing_plus.py", "app/map_notes.py", "app/state_season.py", "app/studio_chapters.py", "app/ads_reach.py", "app/next_ads.py", "app/ads_plus.py", "app/leads_next.py", "app/places_next.py", "app/mobility.py", "app/biz_extra.py", "app/money_pauses.py", "app/join_fee.py", "app/money_book.py", "app/raji_trust.py", "app/rji_pictures.py", "app/income.py", "app/creator_income.py", "app/biz_week.py", "app/own_plans.py", "app/driver_day.py", "app/help_now.py", "app/own_people.py", "app/ring.py", "app/shop_ask.py", "app/own_raji.py", "app/own_bills.py", "app/transactions.py", "app/reads.py", "app/own_apps.py", "app/shop_me.py", "app/studio_jobs.py", "app/raji_parts.py", "app/more_chat.py", "app/raji_save.py", "app/live_location.py", "app/chat_story_extras.py", "app/pay_notices.py", "app/plan_now.py", "app/trial_videos.py", "app/rji_limits.py", "app/family_shield.py", "app/rji_chat.py", "app/profile_parts.py", "app/ads_money.py", "app/social_more.py", "app/safety_more.py", "app/glow_more.py", "app/map_marks.py", "app/studio_more.py", "app/film_songs.py", "app/hush_touch.py", "app/call_extras.py", "app/call_summary.py", "app/biz_api.py", "app/shop_vehicles.py", "app/call_parts.py", "app/pet_care.py", "app/rji_call.py", "app/rji_party.py", "app/party_plus.py", "app/onetap_requests.py", "app/group_perms.py", "app/shop_ads.py", "app/rji_zero.py", "app/loopvib_business.py", "app/staff_google.py", "app/clear_sound.py", "app/my_day.py", "app/enterprise.py", "app/magic_edit.py", "app/creator_cards.py", "app/vibequest.py", "app/business_notify.py", "app/glow_admin.py", "app/glow_lists.py", "app/glow_creator.py", "app/glow_profile.py", "app/push.py", "app/search_all.py", "app/voice_bits.py", "app/biz_tools.py", "app/biz_tools.py", "app/group_boost.py", "app/group_roles.py", "app/group_stage.py", "app/group_threads.py", "app/follow_alerts.py", "app/public_help_ask.py", "app/routes_post_kinds.py", "app/routes_v6.py", "app/routes_signature.py", "app/routes_chat.py", "app/routes_sounds.py", "app/routes_social2.py", "app/colour_search.py", "app/local_ai.py", "app/loop_sessions.py", "app/game_history.py", "app/routes_creator_money.py", "app/travel.py", "app/town_common.py", "app/web_properties.py", "app/rji_ai.py", "app/rji_editor.py", "app/rji_insights.py", "app/my_algorithm.py", "app/rji_tools.py", "app/raji_crew.py", "app/pulse_score.py", "app/statements.py", "app/media_costs.py"}, loose
    from app import models_engines as _me; assert {r["switch"] for r in _me.INVENTORY if r.get("switch")} <= known      # the Models and engines page reads each row's own switch
    from app import chat_things as _ct; assert _ct.KEY in known      # the cards in a chat ask one key of their own
    from app import my_places as _mp, staff_fields as _sf, trip_route as _tr; assert {_mp.NAME, _mp.PIN, _mp.WAY, _sf.FLAG, _tr.STOPS} <= known
    from app import ads_dates, ads_free, ads_help, ads_links, ads_order, ads_outside, ads_taglines, ads_who; assert {ads_free.KEY, ads_free.GIFT, "adsTagline", "adsAccess", *(m.KEY for m in (ads_dates, ads_help, ads_links, ads_order, ads_outside, ads_taglines, ads_who))} <= known      # free ads and the rules around them: each asks its own key
    from app import raji_topics as RT; assert {"rajiTopicLines", "rajiPlan", "rajiConductor", "rajiTextVersions", "rajiFairTests", *(k for v in RT.STEPS.values() for k in v[4])} <= known      # the steps of a plan ask their own table
    from app import ad_place_rules, lead_list, own_places; assert {ad_place_rules.KEY, lead_list.KEY, ads_outside.DRAFT, *(x[0] for x in own_places.PLACES.values())} <= known      # free ads and the rules around them: each asks its own key
    from app import join_fee as JF, money_pauses as MP; assert {MP.MAIN, *(f"pay_{k}" for k in MP.KINDS), *(c[0] for c in MP.CASH.values()), *JF.SWITCH.values()} <= known      # these two ask only their own tables
    with open("app/reads.py") as f: assert {"reads", "readsPage", "boardParts", "knownAboutMe"} == set(re.findall(r'_need\(db, u, "(\w+)"\)', f.read())) <= known      # reads asks only these four
    text = pathlib.Path("app/festival_looks.py").read_text(encoding="utf-8") + pathlib.Path("app/festival_more.py").read_text(encoding="utf-8"); assert len(asks := set(re.findall(r'\bon\("(\w+)"\)|_(?:on|is)\(db, \w+, "(\w+)"\)', text))) > 7 and {"festivalLooks", *(a or b for a, b in asks)} <= known      # the festival looks ask only their own named switches
    from app import live_games; assert set(live_games.KINDS) <= known      # chat_games asks the switch with the light game's own name; city_live only its own named ones
    assert set(re.findall(r'_(?:on|need)\(db, \w+, "(\w+)"\)', pathlib.Path("app/city_live.py").read_text(encoding="utf-8"))) == {"callWindow", "fanRiver", "streetStage"} <= known
    from app import media_checks, photo_tools; assert {*photo_tools.KEYS, *media_checks.KEYS} <= known      # the photo tools and the checks before posting ask only their own lists
    assert set(re.findall(r'_one\(db, u, "(\w+)"', pathlib.Path("app/studio_smart.py").read_text(encoding="utf-8"))) == {"openingGuess", "voiceTurns"} <= known      # studio_smart._one asks one of two
    from app import fair_draw; assert fair_draw.KEY in known      # the draw under a post asks its own switch
    from app import driver_day, help_now, own_people, shop_ask; assert {driver_day.NAME, help_now.NAME, shop_ask.KEY, *own_people.PARTS.values()} <= known      # each asks one named switch, own_people its four
    from app import own_plans; asks = set(re.findall(r'\b(?:on|need)\(db, u, (\w+)\)', pathlib.Path("app/own_plans.py").read_text(encoding="utf-8"))); assert asks and asks - {"part"} <= {"DISH", "EVENT", "TRIP"} and {own_plans.DISH, own_plans.EVENT, own_plans.TRIP} <= known      # own_plans asks only its three
    with open("app/ring.py") as f: assert (pairs := re.findall(r'\("(\w+)", "(\w+)"\)', re.search(r"    a, b = (.*?);", f.read()).group(1))) and {x for q in pairs for x in q} <= known      # ring asks one of two pairs
    from app import raji_trust; assert {"rji", "rjiChat", *raji_trust.PARTS} <= known      # raji_trust asks its three parts and what they stand on
    from app import own_bills; assert {"ownBills", *own_bills.PARTS.values()} <= known      # own_bills.can asks only these
    from app import raji_ads; assert {raji_ads.SWITCH, *re.findall(r'_on\(db, u, "(\w+)"\)', pathlib.Path("app/raji_ads.py").read_text(encoding="utf-8"))} <= known      # RAJI for ads asks its own switch and three named ones
    assert (asks := set(re.findall(r'_on\(db, \w+, "(\w+)"\)', pathlib.Path("app/transactions.py").read_text(encoding="utf-8")))) and asks <= known, asks - known      # transactions asks only these
    from app import live_location, plan_now, rji_limits, trial_videos      # release 23: each asks one named switch; pay_notices asks these two
    got = pathlib.Path("app/pay_notices.py").read_text(encoding="utf-8"); assert {live_location.NAME, plan_now.SWITCH, rji_limits.SWITCH, trial_videos.NAME} | set(re.findall(r'_on\(db, "(\w+)"\)', got)) <= known
    from app import rji_pictures as RP; assert {"rjiStudio", *RP.PARTS} <= known      # a picture asks only these
    from app import creator_income, income; text = open(creator_income.__file__).read()
    assert {v[1] for v in income.SOURCES.values()} - {"referralIncome", "creatorLevels", "creatorMilestones", "creatorSeasons"} <= known and set(re.findall(r'_(?:on|need)\(db, u, "(\w+)"\)', text)) == {"memberTerms", "memberGifts"} <= known      # each way to earn asks its own switch
    from app import plan_terms; assert set(plan_terms.SWITCHES) | set(re.findall(r'\bon\(db, "(\w+)"\)', pathlib.Path("app/plan_terms.py").read_text(encoding="utf-8"))) <= known      # plan_terms asks only its own three
    from app.rji_chat import NAV
    assert {h[2] for h in NAV.values() if len(h) > 2} | {"rji", "rjiShield", "familyShield"} <= known      # rji_chat asks only its own page list, family_shield these three
    asked = set(re.findall(r'\b(?:on|need)\(db, \w+, "(\w+)"\)', open("app/profile_parts.py").read()))
    assert asked and asked <= known, asked - known
    from app.rji_ai import CATALOGUE
    from app.rji_tools import TOOLS
    passed = {c[1] for c in CATALOGUE.values()} | {t[2] for t in TOOLS} | set(re.findall(r'_gate\(db, u, "(\w+)"\)', open("app/rji_tools.py").read()))
    passed |= {"pulseScore"} | set(re.findall(r'_admin_on\(db, \w+, "(\w+)"\)', open("app/pulse_score.py").read()))
    assert passed <= known, passed - known      # the names these three pass on
    from app.clear_sound import MAIN as SOUND, PARTS as SOUND_PARTS
    from app.my_day import PARTS as DAY_PARTS
    assert {SOUND, "myDay", *SOUND_PARTS.values()} | {sw for sw, _ in DAY_PARTS.values()} <= known      # clear_sound and my_day pass only these on
    from app import shop_ads, rji_zero, loopvib_business as LB
    assert {*shop_ads.SWITCHES.values(), *rji_zero.MAKER_SWITCH.values(), LB.MASTER, *(x[2] for x in LB.PARTS.values())} <= known      # these three ask only their own tables
    with open("app/group_perms.py") as f: group_names = set(re.findall(r'_on\(db, \w+, "(\w+)"\)', f.read()))
    assert {"groupPermissions", "hoodPermissions", "groupAddChoice"} | group_names <= known      # group_perms passes these on
    from app.onetap_requests import KINDS as ONETAP
    assert set(ONETAP.values()) <= known      # onetap_requests asks only its own kinds
    from app.enterprise import PARTS
    assert set(PARTS) | {"entSlabs", "entRequestForm", "entHelp", "entSso"} <= known      # enterprise.on() is asked only these
    from app.loop_sessions import SESSION_MODULES
    assert set(SESSION_MODULES) <= known      # the names loop_sessions passes on
    from app.public_help_ask import NAME as HELP_ASK
    from app.push import BIZ_SWITCH
    from app.vibequest import KEY as QUEST
    assert QUEST in known      # vibequest passes its one name on
    from app.staff_google import NAME as STAFF_GOOGLE
    assert STAFF_GOOGLE in known      # staff_google passes its one name on
    from app.web_properties import LANDING_PARTS
    assert set(LANDING_PARTS.values()) <= known      # web_properties.landing_off passes these on
    assert {x for v in BIZ_SWITCH.values() for x in ((v,) if isinstance(v, str) else v)} <= known      # push passes the R169 notice switches on
    assert HELP_ASK in known      # public_help_ask passes its one name on
    from app.travel import ALONE, KEYS
    assert set(KEYS) | ALONE <= known      # travel.closed_by passes these on
    for m in re.findall(r'_needs\("([\w.]+)"\)', open("app/routes_creator_money.py").read()): n += 1; assert m in known, m      # routes_creator_money._needs
    from app.flags_enforce import RULES
    assert {f for _, _, f in RULES} <= known
    from app.middleware import SCREEN_AREAS
    from app.routes_pages import KIND_FEATURE
    assert {k[1] for k in SCREEN_AREAS.values()} <= known and set(KIND_FEATURE.values()) <= known and {"voiceNotes", "snaps", "polls"} <= known

def test_nobody_reads_a_missing_switch_as_on():
    for p in glob.glob("app/**/*.py", recursive=True):
        src = open(p).read(); assert not re.search(r'(\["features"\]|\bfeats|\bf)\.get\([^()]+, True\)(?! is True$)', src) or p == "app/feature_registry.py", p

def test_every_key_the_app_asks_is_registered():
    n, known = 0, FR._known()
    for p in glob.glob("../mobile/src/**/*.ts*", recursive=True) + ["../mobile/App.tsx"]:
        for k in re.findall(r"(?:useFeature|useFlag|useMoney)\(\s*'([\w.]+)'", open(p).read()): n += 1; assert k in known, (p, k)
    assert n > 60

def test_an_unknown_key_is_off_and_told_once(client, caplog):
    FR._told.clear(); caplog.set_level(logging.ERROR, "vibeloop.features")
    with SessionLocal() as db:
        from app.realtime import feature
        u = db.get(M.User, "usr_riya")
        assert feature(db, u, "echoes") is True and feature(db, u, "echos") is False and feature(db, u, "echos") is False
    assert [r.getMessage() for r in caplog.records if "echos" in r.getMessage()] == ["feature switch asked but not registered: echos"] and "riya" not in caplog.text

def test_a_layer_cannot_invent_a_key():
    assert FR.asked({**F, "madeUp": True}, "madeUp") is False and FR.asked({**F, "echoes": True}, "echoes") is True

@pytest.mark.parametrize("odd", ["true", 1, None, [], {"on": True}])
def test_an_unreadable_value_is_off(odd):
    for k in ("ads", "money", "orbit", "echoes", "worthit"):
        assert app({k: odd})[k] is False and FR.asked(app({k: odd}), k) is False
        assert FR.asked(app({k: True, "places": True, "money": True}), k) is True
    assert app({"speakUp": odd})["speakUp"] is True and app({"speakUp": False})["speakUp"] is False      # reporting stays; an admin's own OFF counts

@pytest.mark.parametrize("odd", ["x", 5, None, []])
def test_an_unreadable_hold_mode_or_rollout_closes_its_key_only(odd):
    for what in ("holds", "modes", "rolls"):
        f = app(**{what: {"echoes": odd, "speakUp": odd}}); assert f["echoes"] is False and f["speakUp"] is True and f["moodRing"] is True, what
    for bad in ({}, {"pct": "100", "salt": "s"}, {"pct": True, "salt": "s"}, {"pct": 100}):
        assert app(rolls={"echoes": {"state": "published", **bad}})["echoes"] is False, bad
    assert app(rolls={"echoes": {"state": "published", "pct": 100, "salt": "s"}})["echoes"] is True

def test_a_missing_key_takes_the_registrys_default():
    f, _ = FR.apply({}, {}, {}, "u1", {}); assert {k: f[k] for k in F if k not in FR.META} == {k: bool(F[k]) for k in F if k not in FR.META}
    assert f["noticeGrouping"] is True and f["outbox"] is True      # on as before, now with a switch

def test_the_new_sections_are_off_and_need_their_parent():
    f = app()
    from app.config_resolver import R112_ON
    for k in FR.NEW_OFF:
        if k in R112_ON: assert F[k] is True and f[k] is True, k; continue   # R112 (owner, 4 Dec): switched ON in the code defaults
        assert F[k] is False and f[k] is False, k
    assert app({"worthitBest": True})["worthitBest"] is False and app({"worthitBest": True, "worthit": True})["worthitBest"] is True
    assert app({"worthit": True, "worthitReviews": True, "reviews": False})["worthitReviews"] is False
    assert set(FR.APP_ONLY_ON) <= {k for k in F if F[k] is True}

def test_a_section_switch_only_narrows():
    on = {"worthit": True}
    both = lambda **k: tuple(FR.asked(app(**k), "worthit", s) for s in ("glow", "hush"))
    assert both(features=on) == (True, True) and both() == (False, False)                       # inherits
    assert both(features={**on, "hush.worthit": False}) == (True, False) and both(features={**on, "glow.worthit": False}) == (False, True)
    assert both(features={"glow.worthit": True, "hush.worthit": True}) == (False, False)        # never wider than the key
    assert both(features={**on, "glow.worthit": "x"}) == (False, True)                          # unreadable
    assert both(features=on, modules={"chat": False}) == (True, False) and both(features=on, holds={"worthit": {"kind": "legal"}}) == (False, False)
    assert both(features=on, holds={"hush.worthit": {"kind": "legal"}})[0] is True
    assert FR.asked(app(on), "worthit", "admin") is False and FR.asked(app(on), "worthit") is True
    assert FR.asked(app(), "echoes", "hush") is False and FR.asked(app(), "echoes") is True     # not a pair: whoever asks so is told

def test_a_hold_on_one_section_closes_it():
    assert app({"glow.worthit": True})["glow.worthit"] is False      # what the app itself reads
    assert FR.asked(app(), "echoes", "admin") is False
    assert FR.asked(app({"worthit": True}, holds={"hush.worthit": {"kind": "legal"}}), "worthit", "hush") is False
    assert FR.asked(app({"worthit": True}, modes={"hush.worthit": {"mode": "off"}}), "worthit", "hush") is False

def test_by_place_and_by_staff(client, admin, riya):
    assert client.put("/admin/config/base", headers=admin, json={"features": {"oneTap": True}}).status_code == 200
    assert client.put("/admin/config/country:IN", headers=admin, json={"features": {"hush.oneTap": False}}).status_code == 200
    f = client.get("/app-config", headers=riya).json()["features"]; assert (f["oneTap"], f["glow.oneTap"], f["hush.oneTap"]) == (True, True, False)
    row = next(x for x in client.get("/admin/features/registry", headers=admin).json() if x["key"] == "oneTap"); assert row["sides"] == ["glow.oneTap", "hush.oneTap"] and row["default"] is False
    assert client.put("/admin/features/holds/hush.oneTap", headers=admin, json={"kind": "legal", "reason": "a test of the hold"}).status_code == 200
    assert client.put("/admin/features/holds/hush.twoTap", headers=admin, json={"kind": "legal", "reason": "a test of the hold"}).status_code == 404

@pytest.mark.parametrize("odd", ["true", 1, 0, None, []])
def test_no_writer_stores_what_would_read_as_off(client, admin, odd):
    """Layers, rollouts and schedules: the only writers of switches. True and False are stored, nothing else is."""
    from app.config_resolver import validate_layer
    assert validate_layer("country:IN", {"features": {"echoes": odd}}, {}) == "features values must be true/false" and validate_layer("country:IN", {"features": {"echoes": False}}, {}) is None
    assert client.put("/admin/config/base", headers=admin, json={"features": {"echoes": odd}}).status_code == 400
    assert client.put("/admin/config/base", headers=admin, json={"features": {"echoes": True}}).status_code == 200
    from app import feature_schedule as FS
    f = FS.apply({"features": {"echoes": False}}, [{"key": "a", "feature": "echoes", "on": odd, "startAt": 1}], "IN-ALL")["features"]; assert f["echoes"] is bool(odd)
    from app import routes_money as RM
    import inspect; assert "{k: bool(s[k]) for k in FLAGS}" in inspect.getsource(RM)

@pytest.mark.parametrize("key", sorted(FR.PROTECTS))
def test_what_protects_is_not_lifted_by_what_nobody_can_read(key):
    for odd in ("x", 1, None, []):
        assert app({key: odd})[key] is True and app({key: False})[key] is False
        for what in ("holds", "modes", "rolls"): assert app({key: True}, **{what: {key: odd}})[key] is True, what
    assert app({key: True}, modes={key: {"mode": "offf"}})[key] is True
    held = app({key: True}, holds={key: {"kind": "legal"}})[key]; assert held is (key == "safeSearch")
    assert app({key: True}, modes={key: {"mode": "off"}})[key] is held and app({key: True}, rolls={key: {"state": "published", "pct": 0, "salt": "s"}})[key] is held

def test_staff_cannot_hold_safe_search(client, admin):
    why = {"reason": "a test of the hold"}
    assert client.put("/admin/features/holds/safeSearch", headers=admin, json={"kind": "legal", **why}).status_code == 400
    assert client.put("/admin/features/modes/safeSearch", headers=admin, json={"mode": "off", **why}).status_code == 400
    assert client.put("/admin/features/rollouts/safeSearch", headers=admin, json={"pct": 5, **why}).status_code == 400
    assert client.put("/admin/features/holds/live", headers=admin, json={"kind": "legal", **why}).status_code == 200

@pytest.mark.parametrize("row", [{"mode": "offf"}, {}, {"mode": None}, {"mode": True}])
def test_a_mode_nobody_knows_closes_its_key(row):
    for k in ("ads", "payouts", "money", "echoes"): assert app({"money": True, k: True}, modes={k: row})[k] is False
    for m in ("on", "read_only", "maintenance"): assert app({"money": True, "ads": True}, modes={"ads": {"mode": m}})["ads"] is True

@pytest.mark.parametrize("state", ["weird", None, 1, ""])
def test_a_rollout_state_nobody_knows_closes_its_key(state):
    assert app(rolls={"echoes": {"state": state, "pct": 100, "salt": "s"}})["echoes"] is False
    for s in ("draft", "archived"): assert app(rolls={"echoes": {"state": s, "pct": 0, "salt": "s"}})["echoes"] is True
    assert app(rolls={"echoes": {"state": "published", "pct": 100.0, "salt": "s"}})["echoes"] is True

def test_a_change_waiting_for_review_does_not_open_the_key_to_all():
    r = lambda frm: {"echoes": {"state": "review", "review": {"from": frm, "by": "x"}, "pct": 0, "salt": "s", "pending": {"pct": 50}}}
    assert app(rolls=r("published"))["echoes"] is False and app(rolls=r("paused"))["echoes"] is False and app(rolls=r("draft"))["echoes"] is True
    assert app(rolls={"echoes": {"state": "review", "pct": 0, "salt": "s"}})["echoes"] is False

@pytest.mark.parametrize("odd", ["false", "true", 0, 1, None, []])
def test_a_section_nobody_can_read_is_off(odd):
    f = app({"worthit": True, "glow.video.long": True}, modules={"social": odd, "chat": True})
    assert f["glow.worthit"] is False and f["hush.worthit"] is True and f["glow.video.long"] is False
    assert FR.only_true({"social": odd, "chat": True}, BASE["modules"]) == {"social": False, "chat": True} and FR.only_true(odd, BASE["modules"]) == {"social": False, "chat": False}

def test_an_unreadable_section_is_closed_in_the_api(client, riya):
    with SessionLocal() as db:
        from app.routes_config import bump
        for mod, path in (("chat", "/friends"), ("social", "/feed")):
            db.merge(M.KV(ns="config", key="country:IN", value={"modules": {mod: "false"}})); bump(db); db.commit()
            assert client.get(path, headers=riya).status_code == 503, mod
            db.merge(M.KV(ns="config", key="country:IN", value={"modules": {mod: True}})); bump(db); db.commit()
            assert client.get(path, headers=riya).status_code == 200, mod

@pytest.mark.parametrize("odd", ["false", "true", 0, 1, None, [], {}])
def test_a_setting_nobody_can_read_answers_with_the_safe_side(odd):
    from app import user_app as UA
    def cfg(p, v):
        d = {}; x = d; *a, z = p.split(".")
        for k in a: x[k] = {}; x = x[k]
        x[z] = v; return d
    bools = [p for p, s in UA.BY_PATH.items() if s["type"] == "bool"]; assert len(bools) > 30 and UA.PROTECT_ON | UA.KEEP_DEFAULT <= set(bools)
    for p in bools:
        assert UA.get(cfg(p, odd), p) is (UA.BY_PATH[p]["default"] if p in UA.KEEP_DEFAULT else p in UA.PROTECT_ON), p
        assert UA.get(cfg(p, True), p) is True and UA.get(cfg(p, False), p) is False and UA.get({}, p) is UA.BY_PATH[p]["default"], p
    assert UA.get(cfg("security.granularRoles", odd), "security.granularRoles") is False and UA.get(cfg("access.signupOpen", odd), "access.signupOpen") is False

def test_whoever_adds_a_protecting_setting_names_its_safe_side():
    from app import user_app as UA
    named = UA.PROTECT_ON | UA.KEEP_DEFAULT | {"security.granularRoles", "access.signupOpen"}
    assert not [p for p, s in UA.BY_PATH.items() if s["type"] == "bool" and p.split(".")[0] in ("security", "safety", "privacy", "auth", "access", "spam") and p not in named]

@pytest.mark.parametrize("ls", [{}, {"base": {}}, {"base": {"modules": {"chat": True}, "screens": {"Live": True}}}, {"base": {"modules": {}, "screens": {}}}, {"base": {"features": {"echoes": True}}, "country:IN": {"modules": {"social": True}}}])
def test_no_section_or_screen_is_missing_from_a_resolved_config(ls):
    """Signed out, a stored base layer with only some of them, an old snapshot: BASE is under every layer."""
    from app import config_resolver as R
    c = R.resolve_with(ls, "IN", "*", "all", "en", 1, {"default": "en", "available": ["en"]}, None)
    assert set(BASE["modules"]) <= set(c["modules"]) and set(BASE["screens"]) <= set(c["screens"])
    assert FR.only_true(c["modules"], BASE["modules"]) == {"social": True, "chat": True} and FR.only_true(c["screens"], BASE["screens"]) == c["screens"]

def test_a_partial_layer_closes_nothing_in_the_api(client, admin, riya):
    from app.middleware import SCREEN_AREAS
    seen = set()
    for layer in ({}, {"modules": {"chat": True}}, {"screens": {"Live": True}}):
        assert client.put("/admin/config/base", headers=admin, json=layer).status_code == 200
        for h in (riya, {}):
            for p in ("/friends", "/feed"): r = client.get(p, headers=h).status_code; assert r == 200 if h else r not in (404, 503), (p, layer, r)
            for p, (screen, key) in SCREEN_AREAS.items():      # a screen that BASE itself has OFF (a demo screen) stays as it was
                want = layer.get("screens", {}).get(screen, BASE["screens"][screen]) and BASE["features"][key]; r = client.get(p, headers=h); seen.add(want)
                if want: assert r.status_code != 503 and "turned off in your region" not in r.text, (p, layer)
                else: assert r.status_code == 403 and r.json()["detail"] == "This is turned off in your region", (p, layer)
    assert seen == {True, False}      # else half of this would be empty

@pytest.mark.parametrize("odd", ["x", 5, None, [], True])
def test_a_whole_branch_nobody_can_read_is_the_safe_side_too(odd, caplog):
    from app import user_app as UA
    FR._told.clear(); caplog.set_level(logging.ERROR, "vibeloop.features")
    assert UA.get({"safety": odd}, "safety.parentalConsent") is True and UA.get({"safety": {}}, "safety.parentalConsent") is False and UA.get({}, "safety.parentalConsent") is False
    assert UA.get({"access": odd}, "access.signupOpen") is False and UA.get({"addons": {"glow": odd}}, "addons.glow.kudos") is False
    from app.staff_security import _ip_ok
    for d in ({"security": odd}, {"security": {"adminIpAllow": odd if odd != "x" else 7}}): assert not _ip_ok("10.0.0.1", UA.get(d, "security.adminIpAllow"))
    assert _ip_ok("10.0.0.1", UA.get({"security": {"adminIpAllow": "10.0.0.0/8"}}, "security.adminIpAllow")) and _ip_ok("10.0.0.1", UA.get({}, "security.adminIpAllow"))
    assert UA.get({"safety": {"minAge": odd if odd != 5 else "5"}}, "safety.minAge") == 18 and UA.get({"safety": {"minAge": 19}}, "safety.minAge") == 19
    assert any("safety.parentalConsent" in r.getMessage() for r in caplog.records) and not any("echoes" in r.getMessage() for r in caplog.records)
    for p in ("security.staffMfaRequired", "security.stepUp", "security.signupBotCheck", "access.requirePhone"):      # would shut out whoever repairs it
        top, k = p.split("."); d = UA.BY_PATH[p]["default"]
        assert UA.get({top: {k: odd if odd is not True else "x"}}, p) is d and UA.get({top: odd}, p) is d, p

def test_nobody_is_locked_out_of_repairing_it(client, admin, monkeypatch):
    """Rows nobody can read: the owner still opens the settings page and puts them right; other staff are held to the safe side."""
    from app.routes_config import bump
    with SessionLocal() as db:
        db.merge(M.KV(ns="config", key="base", value={"security": {"staffMfaRequired": "x", "stepUp": 1, "signupBotCheck": [], "adminIpAllow": 5, "granularRoles": "x"}})); bump(db)
        db.get(M.User, "u5").role = "admin"; db.commit()
    from tests.conftest import login
    assert client.get("/admin/config/layers", headers=admin).status_code == 200
    assert client.get("/admin/config/layers", headers=login(client, "u5@demo.vibeloop.app")).status_code == 403
    assert client.put("/admin/config/base", headers=admin, json={}).status_code == 200

@pytest.mark.parametrize("odd", ["false", 0, None, ""])
def test_unreadable_ad_rules_protect(client, admin, odd):
    from app import promo_settings as PS, routes_advertisers as RA
    import inspect
    assert inspect.getsource(RA).count('["requireVerified"] is not False') == 2
    with SessionLocal() as db:
        db.merge(M.KV(ns="promotions", key="settings", value={"enabled": odd, "nonSkippable": odd})); db.commit()
        s = PS.settings(db); assert s["enabled"] is False and s["nonSkippable"] is False
        db.merge(M.KV(ns="promotions", key="settings", value={"enabled": True, "nonSkippable": True})); db.commit()
        s = PS.settings(db); assert s["enabled"] is True and s["nonSkippable"] is True

def test_a_value_outside_its_limits_is_the_default():
    from app import user_app as UA
    def cfg(p, v):
        d = {}; x = d; *a, z = p.split(".")
        for k in a: x[k] = {}; x = x[k]
        x[z] = v; return d
    n = 0
    for p, s in UA.BY_PATH.items():
        if s["type"] == "int":
            n += 1
            for bad in (s["min"] - 1, s["max"] + 1, float(s["min"]) + 0.5): assert UA.get(cfg(p, bad), p) == s["default"], p
            assert UA.get(cfg(p, s["min"]), p) == s["min"] and UA.get(cfg(p, s["max"]), p) == s["max"], p
        if s["type"] == "enum": assert UA.get(cfg(p, "no such word"), p) == s["default"] and UA.get(cfg(p, s["options"][-1]), p) == s["options"][-1], p
    assert n > 10 and UA.get({"privacy": {"deletionGraceDays": -5}}, "privacy.deletionGraceDays") == UA.BY_PATH["privacy.deletionGraceDays"]["default"]
    assert UA.get({"limits": {"noSuchLimit": 5}}, "privacy.deletionGraceDays") == UA.BY_PATH["privacy.deletionGraceDays"]["default"]

@pytest.mark.parametrize("bad", [0, 7, -1, "x", None, True, 2.5])
def test_promotion_limits_outside_are_the_default(bad):
    from types import SimpleNamespace as N
    from app import promo_settings as PS
    s = lambda v: PS.settings(N(get=lambda *a: N(value=v)))
    assert s({"maxNonSkipSec": bad, "nonSkipDailyCap": bad})["maxNonSkipSec"] == 6 and s({"nonSkipDailyCap": bad})["nonSkipDailyCap"] == 2
    assert s({"maxNonSkipSec": 3, "nonSkipDailyCap": 1})["maxNonSkipSec"] == 3 and s({"nonSkipDailyCap": 1})["nonSkipDailyCap"] == 1

def test_a_list_keeps_what_is_known_and_nothing_comes_back(caplog):
    from app import user_app as UA
    FR._told.clear(); caplog.set_level(logging.ERROR, "vibeloop.features")
    c = lambda v: UA.get({"defaults": {"hush": {"callTypes": v}}}, "defaults.hush.callTypes")
    assert c(["audio", "gone"]) == ["audio"] and c(["gone"]) == [] and c([]) == [] and c(["audio", "video"]) == ["audio", "video"] and c([["audio"], 5, None]) == []
    assert [r for r in caplog.records if "callTypes" in r.getMessage()]; FR._told.clear(); caplog.clear()
    assert all(c(v) == [] for v in ("audio", None, 5, {}))
    assert any("callTypes" in r.getMessage() for r in caplog.records)
    for p, s in UA.BY_PATH.items():
        if s["type"] != "multi": continue
        d = {}; x = d; *a, z = p.split(".")
        for k in a: x[k] = {}; x = x[k]
        one = s["options"][:1]; x[z] = [*one, "no such name"]; assert UA.get(d, p) == one, p
        x[z] = list(s["options"]); assert UA.get(d, p) == list(s["options"]), p
        x[z] = "x"; assert UA.get(d, p) == ([] if p == "defaults.hush.callTypes" else s["default"]), p
    t = lambda v: UA.get({"defaults": {"glow": {"feedTabs": v}}}, "defaults.glow.feedTabs")
    old = list(UA.LEGACY_TABS); assert t(old) == old and t([*old, "no such tab"]) == old      # rows of older admin builds read as today
    assert UA.get({"defaults": {"glow": {"lenses": [*old]}}}, "defaults.glow.lenses") == []
