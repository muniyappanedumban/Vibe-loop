"""After the update nobody loses what the released app has, and nothing new starts ON except the R112 list (test_r112_on_set.py).
Compared with android-prod-2026120202: .coord/SWITCH_DEFAULTS_vibeloop3.md. No database."""
from app.main import app  # noqa: F401  (every module's defaults loaded)
from app import appearance_cfg as AP, config_resolver as CR, motion_cfg as MC
from tests.test_r112_on_set import ON as R112

REAL_MONEY_DEFAULTS = True      # conftest: the values as shipped

RELEASED_ON = set("""
adminNav20 adsPerson
codeLogin smsCodeLogin emailCodeLogin passwordLogin discovery messaging
searchTabPeople searchTabPosts searchTabVideos searchTabHashtags searchTabPlaces searchTabBusinesses
    addonsHub appLinks audioPosts blinkChains blinkStickers blog broadcastChannels calls callsV2 canvasPosts catalog chatCopy chatLock chatMedia
    chatPrivacyMode collabRequests commentsV2 copyrightFlow createHub darkroom discover draftBridge drafts dswitch e2ee earn echoes emojiSuggest
    fadeChat feedDial feedPrefs focusSwitch followRequests glowComments glowLikes glowShares groupCalls groupInvites hiddenVault highlights hoodWatch
    hopBack hushSettings insights keepers levelUp lifeReel live liveCamera loops memeMaker moodCircle moodMedia moodRing news notInterested noticeGrouping
    onboardingV2 outbox paidLoops payouts personas phrasebook places polls post2chat postArchive posterMaker productReviews promos push quickPolish
    readReceipts realtime recall reviews richReplies searchV2 sendLater settingsSearch shoppingTags slashCommands smartChips snaps sounds speakUp statuses
    storyViewers studioFx swipeWorlds towns typing videoRender viewOnce voiceNotes vouches watchEvents watchParty wellbeing
""".split())
NO_SWITCH_THEN = {"editHistory", "forwardLabel", "imageAlt", "businessPages", "officialMeetings", "mysteryDrop", "togetherTimer", "placeDrop", "photoUploads", "videoUploads", "chatDownloads",
                  "scheduledPosts", "profileBadges", "vibeMoji", "brainMap", "loveTrail", "saveStack", "moodDrop", "bubbleMojiGallery", "hushCatchUp",
                  "adworks.compose", "adworks.audiences", "adworks.installs", "adworks.creativeLibrary", "adworks.team", "adworks.hushLanding", "adworks.leadsInbox", "adworks.placeRadius",
                  "landingContact", "landingLogin", "landingSignup", "landingTour", "landingFaq", "landingOtherApps",
                  "adworks.newCampaigns", "adworks.walletTopup", "skyline", "adminNav20", "accountTypes",
                  "snapFirst", "commentSheet", "slimPages",      # ON by the owner, 29 Dec, in vibeloop6's chat ("yes do" to the open decision LV-6012), and the phone fault of the same day: comments inside the feed, not on a page of their own. Each is still an admin switch a person can turn off (USER_OFF)
                  "hideOffButtons"}   # hideOffButtons: ON by the owner, 16 Dec, said many times: a button of an OFF part is not shown (it shows nothing new)
                    # adminNav20: numbered admin sidebar, ON by the owner 12 Dec (redesign preview)     # 12 Dec: two released Ads Manager actions got their own switch; Skyline ON by the owner   # vibeloop7 admin-switch audit: Ads Manager pages that had no switch of their own   # vibeloop7 screen sweep: released screens, now switchable   # the released version always has these; ours asks a switch (officialMeetings: the released app's meetings, routes_meetings.py, vl8-meetswitch)
RELEASED_MOTIONS = set("""
    admin.badge_artwork admin.empty_state_art admin.milestone_art both.new_lead both.paying both.payment_confirmed both.payment_failed both.payout_sent
    both.receipt both.refund_status both.subscription_badge both.tab_change both.theme_toggle both.ticket_sent glow.add_to_cart glow.buy_unlock
    glow.cart_badge glow.earnings glow.edit_profile_save glow.file_download glow.live_badge_discover glow.nearby glow.no_results glow.order_status
    glow.pinned_post glow.price_change glow.recent_searches glow.shop_item glow.trending_tag glow.verified_badge hush.block_confirm hush.channels
    hush.chat_lock hush.community_event hush.delivered_read hush.key_changed hush.poll_in_chat hush.post_a_mood hush.reactions hush.safe_arrival
    hush.scroll_to_bottom hush.send_message hush.star_message hush.typing
""".split())


# R184 items 2 and 3 (vibeloop1): released surfaces, ON on purpose. The switch only lets admin turn them off.
R184_RELEASED = {"chatLists", "downloadOwnOriginal", "downloadOthers", "postsDownloads", "postsSave", "playerSpeedChip", "playerAutoplay", "playerSoundOn", "chatPhotos", "chatVideos", "chatDocuments", "chatContacts"}   # downloadOwnOriginal, downloadOthers: two halves of what mediaDownloads (OFF) already allowed. reason: released surface; the switch only lets admin turn it off

from app import money_pauses as MP  # noqa: E402
# LOOK_ON: owner 27 Dec, the new look for everybody (app, web, website), the admin can switch each part off
# hushNight: owner 19 Dec, the approved Hush look everywhere ("the real app still looks old"); admin can turn it off
SIMPLE_APP = {"simpleMode"}   # the simple app is the default since the owner's phone round of 29 Dec (vl15-phone-1); admin OFF gives the full app back

def test_released_features_stay_on_and_nothing_else_starts_on():
    on = {k for k, v in CR.BASE["features"].items() if v is True}
    assert set(CR.MONEY_OFF) == {"payouts", "paidLoops", "earn"}      # released ON, but closed for everybody by the server's payment lock; since 27 Dec OFF, so taking the lock off opens nothing
    want = (RELEASED_ON - set(CR.MONEY_OFF)) | set(CR.LOOK_ON) | NO_SWITCH_THEN | R112 | R184_RELEASED | {"hushNight"} | SIMPLE_APP | (
           {f"pay_{k}" for k in MP.KINDS})      # owner 17 Dec: each kind is ON under the main switch `payments`, and that is OFF
    assert CR.BASE["features"][MP.MAIN] is False
    assert sorted(want - on) == [], "people have this in the released app (or it is on the R112 list), so it stays ON"
    assert sorted(on - want) == [], "new features start OFF"


def test_released_looks_stay_on():
    for a in (AP.DEFAULT, CR.BASE["appearance"]):
        assert a["amoled"]["enabled"] is a["wallpapers"]["enabled"] is True
        assert a["split"] is a["keyboard"]["enabled"] is a["wallpapers"]["home"] is False      # owner, 15 Dec: light, dark and glass; the rest when the admin turns it on
        assert all(a["modes"][m] == ["light", "dark", "glass"] for m in ("social", "chat"))   # owner order 11 Dec: light / dark / glass only; schedule is the admin's to add


def test_released_motions_stay_on():
    """The 44 animations that were ON in the released app, are used in its code, and had been switched OFF here."""
    assert len(RELEASED_MOTIONS) == 44 and [k for k in sorted(RELEASED_MOTIONS) if MC.DEFAULT["places"].get(k) is not True] == []
    assert CR.BASE["motion"]["master"] is True      # OFF would stop every animation


def test_decided_otherwise():
    assert CR.BASE["languages"]["available"] == ["en"]               # owner R100
    assert CR.BASE["features"]["membersPosts"] is False              # payments are closed in the first release
    # R151 (owner, 3 Dec): no demo or made-up data in the app. Released apps up to android-prod-2026120202 still read
    # demoMode (test_dead_switches OLD_APPS), so the key stays and answers OFF; it was ON in the released app.
    assert "demoMode" in CR.BASE["features"] and CR.BASE["features"]["demoMode"] is False
