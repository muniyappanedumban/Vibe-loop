"""User App Settings: one schema for every user-facing default and limit (Glow, Hush, global).
The schema seeds config_resolver.BASE, validates config layers, drives the admin form (GET /admin/user-app/schema),
and `setting(db, path, user)` is how routers enforce a value server-side."""
import copy
from .config import IS_PROD as _IS_PROD  # ENT-02: staff MFA is required by default in production
from fastapi import HTTPException
from .v2common import LENS_KEYS
from .social_engines import SETTINGS as _SOCIAL
from .engines27 import SETTINGS as _LIVE
from .me3d_keys import SETTINGS as _ME3D

FEED_TABS = ["forYou", "circle", "trending", "fresh", "mood", "interests"]
LEGACY_TABS = {"following": "circle", "nearby": "trending"}  # names saved by older admin builds
FEELS = ["f_obsessed", "f_iconic", "f_crying", "f_calm", "f_unreal"]   # a like with a feeling (features.fiveFeels, OFF); the same row of the same table, so the number of likes stays one number
REACTIONS = ["heart", "fire", "laugh", "touch", "clap", "boom"]   # the app's own six (mobile lib/vibemoji.ts)
OLD_REACTIONS = {"wow", "sad", "hundred", "sparkle"}      # a list saved with one of these is from when the setting did nothing: it counts as all on
LENSES = sorted(LENS_KEYS)
# Owner 2 Dec (R52): new looks start OFF; the admin allows each one in "Allowed lenses". Saved admin lists keep what they had.
NEW_LENSES = {"movie", "zoomin", "softblur", "portraitblur"}
LENSES_ON = [k for k in LENSES if k not in NEW_LENSES]
AUD3 = ["everyone", "friends", "nobody"]

AVATAR_PEOPLE = ["longHair", "cropHair", "highBun", "plumEnds", "bigCurls", "blackGlasses", "headphones", "partedFringe", "roundGlasses", "turban", "headscarf", "moustache", "sideBraid", "bangs", "backCap", "ponytail", "buzzCut", "pixie", "topKnot", "halfUp", "twoBuns", "hearingAid", "stole", "shortCoils", "longSleek", "curlsGlasses", "sharpBob", "longCream", "bounceCurls", "lowKnot", "pinkFringe", "longCentre", "brownWaves", "squareGlasses", "pinkDrape", "blueBun", "violetScarf", "amberShirt", "greenCurls", "sideSweep", "tallQuiff", "rustShirt", "shortFringe", "brownCurls", "forestShirt", "blueTips", "whiteShirt", "blueTurban"]      # the order of the phone; the pictures are in assets/people (avatar_maker.py)
AVATAR_MOVES = ["Stand", "Sit", "Think", "Smile", "Laugh", "Nod", "Listen", "Wave", "Joined hands", "Hand on heart", "Thumbs up", "High five", "Talk", "Talk lively", "Count on fingers", "Point here", "Type", "Work at a table", "Present", "Teach", "Walk", "Run", "Turn around", "Cheer", "Clap", "Easy dance", "Bounce dance", "Circle dance", "Stick dance", "Shoulder dance"]      # what a 3D person can do: the names of assets/eye/body_fit.mjs, in its order
AVATAR_DUO = ["Greet each other", "Talk to each other", "Laugh together", "High five each other", "Clap together", "Cheer together", "Walk together", "Dance side by side", "Bounce side by side", "Stick dance for two"]      # two people in one picture (the same names as DUO in assets/eye/body_fit.mjs)

def _s(path, module, label, type, default, enforced=False, help="", **kw):
    return {"path": path, "module": module, "label": label, "type": type, "default": default, "enforced": enforced, "help": help, **kw}

SETTINGS = [
    # ---------------- Glow ----------------
    _s("defaults.glow.privateProfile", "glow", "New profiles are private", "bool", False, help="Default for new accounts; users can change it."),
    _s("defaults.travel.routeModes", "glow", "Trip story maker: ways of travelling", "multi", ["car", "bike", "train", "bus", "flight", "walk", "boat", "metro", "cycle", "auto"], True, "features.routeStory: each way can be switched off here.", options=["car", "bike", "train", "bus", "flight", "walk", "boat", "metro", "cycle", "auto"]),
    _s("defaults.travel.routeCards", "glow", "Trip story maker: story cards", "multi", ["board", "days", "photos", "ticket", "stamps", "totals", "crew", "notes", "rain", "hideHome", "pace", "night", "summit", "tolls", "tunnels", "weather", "abroad", "tides", "states", "checkpost", "steps", "bends", "clips", "stopBell"], True, "features.routeStory: station board, day strip, photo strip, ticket cover, stamps, totals, who came, own notes, rain and roads, hide home, pace, night look; with tripFacts also height, tolls, tunnels, weather, time abroad, tides, states, checkposts, steps, bends, clips, stop bell. Each can be switched off.", options=["board", "days", "photos", "ticket", "stamps", "totals", "crew", "notes", "rain", "hideHome", "pace", "night", "summit", "tolls", "tunnels", "weather", "abroad", "tides", "states", "checkpost", "steps", "bends", "clips", "stopBell"]),
    _s("defaults.map.markKinds", "glow", "People's map marks: kinds", "multi", ["ramp", "litStreet", "shade", "toiletClean", "water"], True, "features.peopleMarks: ramps, lit streets, shade walks, clean toilets, drinking water.", options=["ramp", "litStreet", "shade", "toiletClean", "water"]),
    _s("limits.teenQuietFrom", "hush", "Teen quiet hours: from (hour, India time)", "int", 22, True, "features.teenQuiet: no 1:1 messages to under-18s from non-mutual followers at night.", min=0, max=23),
    _s("limits.teenQuietTo", "hush", "Teen quiet hours: until (hour, India time)", "int", 6, True, "features.teenQuiet", min=0, max=23),
    _s("limits.routeStoryStops", "glow", "Trip story maker: most stops", "int", 20, True, "features.routeStory (owner 21 Dec).", min=2, max=30),
    _s("defaults.travel.routeKinds", "glow", "Trip story maker: kinds of story people get", "multi", ["loop"], True, "features.routeStory (owner 27 Dec): the loop map, the running map of a whole year, month by month, the photo line, the summary card. Tap one to offer it or take it away; an empty list leaves the loop map.", options=["loop", "run", "months", "photos", "year"]),
    _s("limits.routeLineStops", "glow", "Travel timeline: most stops", "int", 60, True, "features.routeStory (owner 27 Dec): the four timeline kinds may cover up to a year; more posts than this are thinned evenly, the first and the last kept.", min=2, max=120),
    _s("limits.routeStoryVideos", "glow", "Trip story video: most a day", "int", 3, True, "features.routeStoryVideo (owner 21 Dec).", min=0, max=20),
    _s("defaults.glow.whoCanComment", "glow", "Default: who can comment", "enum", "everyone", options=["everyone", "followers", "nobody"]),
    _s("limits.blinkHours", "glow", "Blink (story) max duration (hours)", "enum", 24, True, "Longest timer a Blink may use.", options=[1, 6, 12, 24]),
    _s("limits.contactLooksDay", "global", "Find people by number: searches a day per person", "int", 5, True, "features.contactMatch. Low on purpose: it stops somebody trying out numbers.", min=1, max=50),
    _s("limits.contactNumbersLook", "global", "Find people by number: most numbers in one search", "int", 500, True, "Raise it when people may look for their whole contact list at once (features.contactsPickAll).", min=10, max=5000),
    _s("limits.trialHours", "glow", "Trial videos: how long a trial runs (hours)", "enum", 72, True, "features.trialVideo. After it, the author decides; nothing is shared by itself.", options=[24, 48, 72, 168]),
    _s("limits.msgKeyTries", "hush", "Key for first messages: wrong keys before a day's wait", "int", 3, True, "features.firstMsgKey", min=1, max=10),
    _s("limits.postAlertsMost", "glow", "Tell me when a person posts: most people at one time", "int", 50, True, "features.postAlerts", min=1, max=200),
    _s("limits.friendPhotosMost", "glow", "Photos from friends: most on one post", "int", 20, True, "features.friendPhotos", min=1, max=50),
    _s("limits.deletedPostDays", "glow", "Recently deleted posts: days they can be put back", "int", 30, True, "features.deletedPosts. After it the post is removed for good.", min=7, max=90),
    _s("limits.handsFreeMin", "glow", "Hands-free videos: longest time (minutes)", "int", 60, True, "features.handsFreeVideos. Each person picks their own time up to this.", min=10, max=240),
    _s("limits.trialMost", "glow", "Trial videos: most at one time for a person", "int", 5, True, "features.trialVideo", min=1, max=50),
    _s("limits.roundVideoMaxSec", "hush", "Round video message: longest (seconds)", "int", 60, True, "features.roundVideo. The chat video limit applies too.", min=5, max=120),
    _s("limits.liveLocationMaxMin", "hush", "Live location: longest time (minutes)", "enum", 480, True, "features.liveLocation. It always ends by itself. Adults only; this can't be lowered.", options=[15, 60, 480]),
    _s("limits.liveLocationGroups", "hush", "Live location: also in groups", "bool", False, True, "features.liveLocation. Off: only in a chat with one person."),
    _s("limits.sharedBoardHours", "hush", "Shared board: goes after this many hours without a new line", "int", 24, True, "features.sharedBoard", min=1, max=168),
    _s("limits.sharedBoardMarks", "hush", "Shared board: most lines and texts on one board", "int", 600, True, "features.sharedBoard", min=50, max=2000),
    _s("limits.chatUpiMaxRupees", "hush", "UPI in chat: most one request may ask (₹)", "int", 2000, True, "features.chatUpi. The payer's own UPI app also applies its bank limits.", min=1, max=100000),
    _s("limits.orgDefaultSeats", "global", "Seats a new organisation workspace starts with", "int", 5, True, "Also counts for an organisation that has never saved anything in its workspace.", min=1, max=10000),
    _s("limits.postVideoMaxSec", "glow", "Full video max length (s)", "int", 60, True, "vlq #378: longest 'Full video' Drop after trimming (also the cap for videos in carousels).", min=5, max=3600),
    _s("limits.spotlightDays", "glow", "Stage: days counted", "int", 7, True, "R164: how far back Stage looks for the most-watched short videos.", min=1, max=30),
    _s("limits.spotlightSize", "glow", "Stage: videos shown", "int", 20, True, "R164: how many videos Stage shows.", min=5, max=50),
    _s("limits.shortVideoMaxSec", "glow", "Short (Flick) max length (s)", "int", 60, True, "vlq #378: longest Short after trimming; the app's trim slider stops here.", min=5, max=180),
    _s("limits.videoMinSec", "glow", "Video min length (s)", "int", 1, True, "vlq #378: shortest video Drop after trimming.", min=1, max=30),
    _s("limits.blinkVideoMaxSec", "glow", "Blink video max length (s)", "int", 60, True, min=5, max=600),
    # Video types (owner, 30 Nov): which a video Drop may be, and each one's longest length. No type: limits.postVideoMaxSec, as before.
    _s("defaults.glow.videoTypes", "glow", "Video types people can post", "multi", ["shorts", "story", "vlog", "other"], True,
       "Untick a type to switch it off. A video without a type uses \"Post video max length\"; a type may be longer than that. Promotion and Job are off until the owner decides (no paid-partnership disclosure or job checks yet).", options=["shorts", "story", "vlog", "promotion", "job", "other"]),
    _s("limits.shortsVideoMaxSec", "glow", "Flicks: max length (s)", "int", 60, True, min=5, max=600),
    _s("limits.storyVideoMaxSec", "glow", "Story video: max length (s)", "int", 60, True, min=5, max=600),
    _s("limits.vlogVideoMaxSec", "glow", "Vlog: max length (s)", "int", 600, True, min=5, max=600),
    _s("limits.promotionVideoMaxSec", "glow", "Promotion video: max length (s)", "int", 60, True, min=5, max=600),
    _s("limits.jobVideoMaxSec", "glow", "Job video: max length (s)", "int", 120, True, min=5, max=600),
    _s("limits.otherVideoMaxSec", "glow", "Other video: max length (s)", "int", 60, True, min=5, max=600),
    _s("limits.maxPhotosPerPost", "glow", "Max photos per post", "int", 10, True, min=1, max=20),
    _s("limits.lowBatteryPct", "glow", "Low-battery mode starts at (%)", "int", 20, True, "Decision 14: features.lowBatteryMode", min=5, max=50),
    _s("limits.nammaVoiceMaxSec", "glow", "Namma Voice: longest voice post (s)", "int", 60, True, "L992: features.nammaVoice (/namma-voice)", min=5, max=300),
    _s("limits.postTextMax", "glow", "Post caption length (at most 2200)", "int", 2200, True, "R96: admins may lower it under the 2200 ceiling", min=100, max=2200),
    _s("limits.postTagsMax", "glow", "Hashtags per post (at most 20)", "int", 20, True, "R96", min=0, max=20),
    _s("defaults.onboarding.steps", "global", "Onboarding v2 steps (new accounts)", "multi", ["welcome", "profile", "vibeQuiz", "interests", "privacy", "feedPrefs", "follow", "hushIntro", "notifications", "done"], True,
       "Untick a step to skip it for new sign-ups. Master switch: feature onboardingV2.", options=["welcome", "profile", "vibeQuiz", "interests", "privacy", "feedPrefs", "follow", "hushIntro", "notifications", "done"]),
    _s("limits.allowedPhotoFormats", "glow", "Photo formats people may upload", "multi", ["jpg", "png", "webp", "gif"], True,
       "UX (7 Dec): the server refuses a photo whose format is not switched on here. Default: every format the upload takes today. An empty list refuses every photo upload (the admin's choice).", options=["jpg", "png", "webp", "gif"]),
    _s("limits.allowedVideoFormats", "glow", "Video formats people may upload", "multi", ["mp4", "mov", "webm"], True,
       "UX (7 Dec): the server refuses a video whose format is not switched on here. Default: every format the upload takes today. An empty list refuses every video upload (the admin's choice).", options=["mp4", "mov", "webm"]),
    _s("limits.maxDrafts", "glow", "Drafts kept per account (Draftbox)", "int", 50, True, min=1, max=500),
    _s("defaults.glow.schedulePosts", "glow", "Scheduled posts (pick a future publish time)", "bool", True, True, "Off: new posts can't be scheduled; already-scheduled posts still go out."),
    _s("limits.scheduleMaxDays", "glow", "Furthest a post can be scheduled (days)", "int", 30, True, min=1, max=30),
    _s("limits.uploadMaxMB", "glow", "Upload size cap, general accounts (MB, 1 GB = 1000)", "int", 1000, True, "Resumable uploads and transfers; direct photo/video uploads use limits.photoUploadMaxMB / limits.videoUploadMaxMB.", min=1, max=4000),
    _s("limits.photoUploadMaxMB", "glow", "Direct photo upload max (MiB)", "int", 5, True, "R96: POST /media photos. Read into memory, so bounded at 50; bigger files go through resumable uploads.", min=1, max=50),
    _s("limits.videoUploadMaxMB", "glow", "Direct video upload max (MiB)", "int", 50, True, "R96: POST /media videos. Read into memory, so bounded at 200; bigger files go through resumable uploads.", min=1, max=200),
    _s("limits.assessmentsMinAge", "global", "Assessment Centre: youngest age", "int", 18, True, "R78: follows the platform's minimum age; at 18 or more it needs a confirmed adult.", min=13, max=99),
    _s("limits.assessmentQuestions", "global", "Assessment: questions per test", "int", 10, True, "R78.", min=3, max=50),
    _s("limits.assessmentRetakeHours", "global", "Assessment: hours before the same test again", "int", 24, True, "R78.", min=0, max=720),
    _s("limits.jobsOpenPerPerson", "global", "Jobs: open posts one person may have", "int", 20, True, "R96 (vibeloop8).", min=1, max=500),
    _s("limits.jobsInterviewDaysAhead", "global", "Jobs: how far ahead an interview may be set (days)", "int", 90, True, "R96.", min=1, max=365),
    _s("limits.jobsInterviewCallBeforeMin", "global", "Jobs: the applicant may call this many minutes before the interview", "int", 15, True, "R96.", min=0, max=240),
    _s("limits.jobsInterviewCallAfterMin", "global", "Jobs: ... and this many minutes after it", "int", 120, True, "R96.", min=15, max=1440),
    _s("limits.loopPathsMax", "global", "Posts: choices under one post", "int", 3, True, "Choose what happens next.", min=1, max=10),
    _s("limits.hoodSponsorDays", "global", "Hoods: longest sponsorship, in days", "int", 90, True, "A Hood with a sponsor.", min=1, max=3650),
    _s("limits.hoodSponsorWaitDays", "global", "Hoods: days before a business asks the same Hood again", "int", 30, True, "After a no, an early end or an ask taken back. 0 = at once.", min=0, max=365),
    _s("limits.hoodEventsUpcoming", "global", "Hoods: upcoming events per Hood", "int", 50, True, "R96.", min=1, max=1000),
    _s("limits.hoodEventsKeepDays", "global", "Hoods: days an ended event is kept", "int", 30, True, "R96: reputation counts kept events.", min=1, max=365),
    _s("limits.hoodRegularMessages", "global", "Hoods: messages for the Regular badge", "int", 50, True, "R96.", min=1, max=100000),
    _s("limits.hoodOldTimerDays", "global", "Hoods: days a member for the Old-timer badge", "int", 365, True, "R96.", min=1, max=3650),
    _s("limits.hoodEventGoerEvents", "global", "Hoods: events said yes to for the Event-goer badge", "int", 3, True, "R96.", min=1, max=1000),
    _s("limits.compareStaleHours", "global", "Price compare: hours a partner's price is shown", "int", 24, True, "R143: an older price isn't shown any more.", min=1, max=168),
    _s("limits.businessPlanSeats", "global", "Business plans: people in the business's workspace with the plan", "int", 0, True, "R153 (features.businessPlans, OFF): 0 = the plan adds nothing above the free limit.", min=0, max=1000),
    _s("limits.businessPlanUpdates", "global", "Business plans: updates the business may post a day with the plan", "int", 0, True, "R153 (features.businessPlans, OFF): 0 = the plan adds nothing above the free limit.", min=0, max=1000),
    _s("limits.printKeepDays", "global", "Printing: days a customer's file is kept", "int", 7, True, "Files go when a job is collected, refused or called off. This is the most for a job nobody finishes.", min=1, max=30),
    _s("limits.siteMost", "global", "Check my website: websites of one person", "int", 3, True, "site_check.py (siteCheck, OFF).", min=1, max=60),
    _s("limits.siteChecksADay", "global", "Check my website: checks of one person a day", "int", 3, True, "site_check.py (siteCheck, OFF).", min=1, max=60),
    _s("limits.siteLinks", "global", "Check my website: links looked at in one check", "int", 8, True, "site_check.py (siteCheck, OFF).", min=1, max=60),
    _s("limits.siteSeconds", "global", "Check my website: seconds for the links of one check", "int", 15, True, "site_check.py (siteCheck, OFF).", min=1, max=60),
    _s("limits.bizListKm", "global", "Business list: kilometres around, when nobody chooses", "int", 5, True, "all_business.py (businessList, OFF).", min=1, max=25),
    _s("limits.bizListAsks", "global", "Business list: questions of one person that may wait", "int", 5, True, "all_business.py (businessList, OFF).", min=1, max=500),
    _s("limits.bizLists", "global", "Business list: saved lists of one person", "int", 10, True, "all_business.py (businessList, OFF).", min=1, max=500),
    _s("limits.bizListItems", "global", "Business list: businesses in one saved list", "int", 100, True, "all_business.py (businessList, OFF).", min=1, max=500),
    _s("limits.leadTags", "global", "Leads: tags on one answer", "int", 10, True, "Lead forms (lead_more.py, OFF).", min=1, max=100),
    _s("limits.leadTasks", "global", "Leads: tasks on one answer", "int", 20, True, "Lead forms (lead_more.py, OFF).", min=1, max=100),
    _s("limits.familyPeople", "global", "Family: people in one family, the main person included", "int", 6, True, "features.familyPeople (OFF).", min=2, max=20),
    _s("limits.groupMakers", "hush", "Who may make a new group", "enum", "everyone", False, "adults: known to be 18 or over. checked: with an accepted check of who they are. Groups that are there stay as they are.", options=["everyone", "adults", "checked"]),
    _s("limits.ownFamilyPeople", "global", "For my family: people one person may have", "int", 6, True, "Our own apps (own_people.py, OFF).", min=1, max=500),
    _s("limits.ownFamilyTellsADay", "global", "For my family: messages to one person a day", "int", 5, True, "Our own apps (own_people.py, OFF).", min=1, max=500),
    _s("limits.ownTogetherHours", "global", "Order together: hours until a list goes by itself", "int", 24, True, "Our own apps (own_people.py, OFF).", min=1, max=500),
    _s("limits.ownTogetherPeople", "global", "Order together: most people in one list", "int", 60, True, "Our own apps (own_people.py, OFF).", min=1, max=500),
    _s("limits.onetapKeepDays", "global", "OneTap: days a finished order's text is kept", "int", 90, True, "R114 (vibeloop8): then the text and the person go from the row; the owner to confirm the number.", min=1, max=3650),
    _s("limits.assessmentMinutes", "global", "Assessment: minutes per test", "int", 30, True, "R96.", min=5, max=180),
    _s("limits.reactRatePerUser10m", "global", "Reactions + comment likes per person per 10 min", "int", 300, True, "Scale suite (vibeloop8): over this a person gets 429.", min=10, max=100_000),
    _s("limits.reactRatePerIp10m", "global", "Reactions + comment likes per IP per 10 min", "int", 30000, True, "Many people share one IP (college, office, mobile CGNAT): keep high.", min=100, max=10_000_000),
    _s("limits.edgeRatePerUser10m", "global", "Follows / likes / saves per person per 10 min", "int", 300, True, "Block and restrict are never counted.", min=10, max=100_000),
    _s("limits.edgeRatePerIp10m", "global", "Follows / likes / saves per IP per 10 min", "int", 30000, True, "Many people share one IP: keep high.", min=100, max=10_000_000),
    _s("limits.creditsMaxBalance", "global", "Credits: most one person can hold (points, never money)", "int", 100000, True, "R90 credits (vibeloop5).", min=1, max=10_000_000),
    _s("limits.voiceCaptionMaxSec", "glow", "Voice caption on a photo Drop: longest (s)", "int", 60, True, "L1166: features.voiceCaption (voice_bits.py).", min=5, max=120),
    _s("limits.uploadOpenSessions", "glow", "Unfinished resumable uploads per person", "int", 20, True, "R96: each reserves disk until finished or the 24 h cleanup.", min=1, max=100),
    _s("limits.creatorLinksMax", "glow", "Links on a creator profile", "int", 5, True, "L1179: features.multiIdentity (/me/identity/creator)", min=1, max=10),
    _s("limits.townBoardPosts", "hush", "Posts on a Hood's Tribe Board", "int", 20, True, "L1025: features.townBoard (/towns/{tid}/board/posts)", min=1, max=100),
    _s("limits.townFileMaxMb", "hush", "Largest file in a Hood's file library (MB)", "int", 25, True, "L1246: features.townFiles (/towns/{tid}/files); never above limits.fileMaxMB", min=1, max=200),
    _s("limits.transferMaxFiles", "glow", "Files per folder transfer", "int", 500, True, "R96.", min=1, max=5000),
    _s("limits.profileVideoMaxSec", "glow", "Profile video max length (s)", "int", 30, True, "R96: the clip on a Glow profile.", min=5, max=120),
    _s("limits.cutroomMaxSec", "glow", "Joined video (Cut Room) max length (s)", "int", 180, True, "R96: total length after joining clips. At most 10 min: the render worker's FFmpeg timeout is fixed, so longer joins could fail.", min=10, max=600),
    _s("limits.uploadMaxBytes", "glow", "Upload size maximum in bytes, above 4 GB (0 = off: the MB caps below apply)", "int", 0, True, "R96 owner: admin-set maximum for resumable uploads (per plan/role/section through config layers). When above 0 it replaces the MB caps and the 4 GB ceiling; checked at start and again at completion.", min=0, max=1_000_000_000_000),
    _s("limits.uploadMaxProMB", "glow", "Upload size cap, verified professionals (MB)", "int", 4000, True, "Verified professional profile or a seat in a verified organisation. Owner decision 6: 4 GB at launch.", min=1, max=4000),
    _s("limits.storageQuotaGB", "glow", "Storage per account, general (GB)", "int", 20, True, "Stored files plus uploads in progress.", min=1, max=10000),
    _s("limits.storageQuotaProGB", "glow", "Storage per account, verified professionals (GB)", "int", 100, True, min=1, max=10000),
    _s("defaults.glow.lenses", "glow", "Allowed lenses", "multi", LENSES_ON, True, options=LENSES),
    _s("defaults.glow.feedTabs", "glow", "Feed tabs shown", "multi", FEED_TABS, options=FEED_TABS),
    _s("defaults.glow.reactions", "glow", "Reaction set", "multi", REACTIONS, True, "Quick reactions on Drops and Flicks. The heart is the Like and always stays; likes have their own switch. VibeMoji reactions are not limited.", options=REACTIONS),
    _s("defaults.glow.hashtags", "glow", "Hashtags", "bool", True, True, "Off: tags are dropped from new posts."),
    _s("defaults.glow.mentions", "glow", "@mentions", "bool", True),
    _s("addons.glow.dailySpark", "glow", "Add-on: Daily Spark (one question a day, everyone answers)", "bool", True, True),
    _s("addons.glow.capsules", "glow", "Add-on: Time Capsules (sealed posts that open on a date)", "bool", True, True),
    _s("addons.glow.capsuleMaxDays", "glow", "Time Capsules: furthest unlock date (days)", "int", 3650, True, min=1, max=36500),
    _s("addons.glow.kudos", "glow", "Add-on: Kudos (thank-you badges + weekly board)", "bool", True, True),
    _s("addons.glow.kudosPerDay", "glow", "Kudos each person can give per day", "int", 5, True, min=1, max=100),
    _s("defaults.avatar.people", "global", "3D people: which ones are offered", "multi", AVATAR_PEOPLE, True, "features.avatarPeople: tap one to take it away or bring it back.", options=AVATAR_PEOPLE),
    _s("defaults.avatar.peopleFirst", "global", "3D people: which one stands first", "enum", "longHair", True, "One that is not offered is left out.", options=AVATAR_PEOPLE),
    _s("defaults.avatar.moves", "global", "3D people: which movements are offered", "multi", AVATAR_MOVES, True, "features.avatarMove: tap one to take it away or bring it back.", options=AVATAR_MOVES),
    _s("defaults.avatar.moveTwo", "global", "3D people: what two people can do together", "multi", AVATAR_DUO, True, "features.avatarMove: side by side or turned to each other. None chosen: only one person at a time.", options=AVATAR_DUO),
    _s("defaults.avatar.moveOwn", "global", "3D people: a person may put the head of their own avatar on a body", "bool", True, True, "Also needs features.myAvatar. Only for the person alone, 18 and over, after a yes on the page each time; it is drawn on the phone and nothing is kept."),
    _s("defaults.avatar.moveSound", "global", "3D people: the recorded voice goes into a saved film", "bool", True, True, "Only on phones that can write picture and sound together; the page says so where it cannot."),
    # ---------------- Hush ----------------
    _s("defaults.hush.whoCanMessage", "hush", "Default: who can message", "enum", "everyone", options=AUD3),
    _s("defaults.hush.tones", "hush", "Tones people can preview in Hush notifications (features.tonePreview)", "multi", ["point", "win"], options=["move", "hit", "dice", "point", "win", "out"]),
    _s("defaults.hush.readReceipts", "hush", "Default: read receipts on", "bool", True),
    _s("defaults.hush.lastSeen", "hush", "Default: who sees last seen", "enum", "everyone", options=AUD3),
    _s("defaults.hush.typing", "hush", "Default: typing indicators on", "bool", True),
    _s("defaults.hush.fadeTimer", "hush", "Default fade timer", "enum", "off", options=["off", "1h", "24h", "7d"]),
    _s("limits.autoEditMinutes", "glow", "Automatic edits: minutes of video a month (free)", "int", 0, True, "R49. 0 = none without a plan.", min=0, max=6000),
    _s("limits.autoEditMinutesPlus", "glow", "Automatic edits: minutes of video a month (plans that include them)", "int", 120, True, min=0, max=60000),
    _s("limits.fadeMinSec", "hush", "Chat privacy mode: shortest removal time (s)", "int", 3600, True, "Options are 1 h / 24 h / 7 d; only those inside min…max are offered (R44).", min=3600, max=604800),
    _s("limits.fadeMaxSec", "hush", "Chat privacy mode: longest removal time (s)", "int", 604800, True, min=3600, max=604800),
    _s("defaults.hush.screenshotProtection", "hush", "Screenshot protection offered in Hush chats", "bool", False, True,
       "Layer 1 (admin): off = not offered. On = each person may turn it on for themselves (layer 2). In force = admin on AND person on. Android blocks; iPhone only tells the sender (R44)."),
    _s("defaults.glow.screenshotProtection", "glow", "Screenshot protection offered on Glow", "bool", False, True,
       "Layer 1 (admin): off = not offered. On = each person may turn it on for themselves (layer 2). In force = admin on AND person on. Android blocks; iPhone only tells the author (R44)."),
    _s("addons.hush.pacts", "hush", "Add-on: Pacts (shared checklists in chats)", "bool", True, True),
    _s("addons.hush.tab", "hush", "Add-on: Hush Tab (split expenses in chats)", "bool", True, True),
    _s("addons.hush.safeArrival", "hush", "Add-on: Safe Arrival (check-in timer that alerts friends)", "bool", True, True),
    _s("addons.hush.safeArrivalMaxHours", "hush", "Safe Arrival: longest timer (hours)", "int", 12, True, min=1, max=72),
    _s("limits.copyrightRepeatStrikes", "glow", "Copyright takedowns before the author is flagged as a repeat infringer (0 = off)", "int", 0, True, min=0, max=100),
    _s("limits.maxGroupSize", "hush", "Max group size", "int", 50, True, min=2, max=1024),
    _s("limits.boostLevel1", "hush", "Group boosts needed for level 1 (with features.groupBoost)", "int", 2, True, min=1, max=10000),
    _s("limits.boostLevel2", "hush", "Group boosts needed for level 2", "int", 7, True, min=1, max=10000),
    _s("limits.boostLevel3", "hush", "Group boosts needed for level 3", "int", 14, True, min=1, max=10000),
    _s("limits.boostTopicsPerLevel", "hush", "Extra group topics each boost level gives", "int", 25, True, min=0, max=1000),
    _s("limits.boostRolesPerLevel", "hush", "Extra group roles each boost level gives", "int", 5, True, min=0, max=1000),
    _s("limits.botPerMinute", "hush", "Group bots: messages a minute per bot (with features.groupBots)", "int", 20, True, min=1, max=600),
    _s("limits.fileMaxMB", "hush", "Max chat file size (MB)", "int", 100, True, min=1, max=1024),
    _s("limits.voiceNoteMaxSec", "hush", "Voice note max length (s)", "int", 300, True, min=5, max=300),
    _s("elder.offerOver60", "global", "Elder Mode: offer it to people over 60", "bool", False, True, "Once, and only to a person whose own birth date says so. They decide."),
    _s("elder.emergency", "global", "Elder Mode: emergency number", "str", "112", True, "Three to five digits. Anything else shows 112."),
    _s("limits.paperScanPages", "hush", "Scan a paper: most pages", "int", 20, True, min=1, max=50),
    _s("limits.movingPhotoSec", "glow", "Moving photos: longest film (s)", "int", 3, True, min=1, max=5),
    _s("limits.chatVideoMaxSec", "hush", "Chat video / video note max length (s)", "int", 60, True, min=5, max=600),
    _s("defaults.hush.callTypes", "hush", "Call types allowed", "multi", ["audio", "video"], True, options=["audio", "video"]),
    _s("limits.statusHours", "hush", "Mood (status) duration (hours)", "int", 24, help="Mood media on/off is the moodMedia feature flag.", min=1, max=72),
    _s("limits.moodVideoSec", "hush", "Mood video: max length (s)", "int", 60, True, min=5, max=600),
    _s("limits.moodFileMB", "hush", "Mood photo, video or voice: largest file (MB)", "int", 1000, True, "Never above what the upload itself allows.", min=1, max=4000),
    _s("limits.moodKeepMax", "hush", "Old Moods one person can keep", "int", 1000, True, "When full, new ones are not kept until they delete some.", min=10, max=10000),
    *[_s(f"defaults.hush.moods.{k}", "hush", l, "bool", True, True) for k, l in (("post", "Moods: people can post new ones"), ("photo", "Moods: photos"), ("video", "Moods: videos"),
      ("voice", "Moods: voice"), ("viewers", "Moods: owners see who viewed"), ("reactions", "Moods: reactions"), ("replies", "Moods: private replies"))],
    _s("limits.editWindowMin", "hush", "Message edit window (min)", "int", 15, True, min=0, max=1440),
    _s("limits.undoWindowMin", "hush", "Unsend window (min)", "int", 60, True, min=0, max=10080),
    # ---------------- Global ----------------
    _s("access.signupOpen", "global", "Sign-up open", "bool", True, True),
    _s("access.emailRequiredAtSignup", "global", "Sign-up asks for an e-mail address and its code (OFF: the mobile number alone opens a new account; the e-mail is asked for later)", "bool", True, True,
       "ON is the behaviour before 12 Dec. OFF: an account made with only a number has no way back if the number is lost until it adds an address."),
    _s("limits.phoneOnlyIdleDays", "global", "A number-only account unused for this many days is not opened from a phone it has never been on; the number starts a new account instead (0 = never)", "int", 180, True,
       "Mobile numbers are given to new people after a long time unused. Applies only to accounts with no e-mail and no two-step sign-in. The old account is kept; staff can recover it.", min=0, max=3650),
    _s("limits.handleChangeCooldownDays", "global", "Days between two @ID changes (0 = any time)", "int", 0, True, "The old @ID stays reserved for 30 days either way.", min=0, max=365),
    _s("access.requirePhone", "global", "Require a verified phone number (members with only an email are asked to add one at sign-in)", "bool", False, True),
    _s("limits.smsPerDayTotal", "global", "Sign-in SMS for the whole service per day (0 = no total)", "int", 3000, True, "R162: an SMS costs money; a total stops a flood of new numbers. Reaching it is logged as an error.", min=0, max=1_000_000),
    _s("auth.reviewPhone", "global", "Store reviewer sign-in: Indian mobile number that gets no SMS (empty = off)", "str", "", True, "28 Dec: Apple and Google reviewers sign in with this number and auth.reviewCode. Nobody else is touched. Clear it after the review."),
    _s("auth.reviewCode", "global", "Store reviewer sign-in: the 6-digit code for that number", "str", "", True, "Six digits. Works only together with auth.reviewPhone."),
    _s("limits.perAddressPerMinute", "global", "Requests per network address per minute, every route (0 = off)", "int", 0, True, "R162: a coarse cap in front of the per-route limits. Mobile networks put many people behind one address: keep it high (e.g. 3000).", min=0, max=100_000),
    _s("limits.aiPerDay", "global", "AI tools: uses per person per day, all tools together (0 = no cap; the hourly rate limit still applies)", "int", 0, True, "AI-area gap L1560: a cost cap on our own AI servers (captions, voice typing, Saathi, Studio Write).", min=0, max=10000),
    _s("limits.aiPerDayEach", "global", "AI tools: uses per person per day for each tool (0 = no cap)", "int", 0, True, "L1560: one tool can't use up the whole day.", min=0, max=10000),
    _s("limits.otpResendSec", "global", "OTP resend cooldown (s). 0 = default: no wait at sign-up, 30 s at sign-in. Sign-in never waits less than 15 s; the rate limiter still applies", "int", 0, True, min=0, max=600),
    _s("limits.walletMaxBalance", "global", "Wallet: most credits one person can hold", "int", 100000, True, "R136 wallet credits (separate from Points).", min=1, max=10_000_000),
    _s("limits.walletAdminSingleMax", "global", "Wallet: credits one finance person may add or take at once", "int", 500, True, "R136: above this a second person approves (makerchecker).", min=1, max=1_000_000),
    _s("limits.adLocationDays", "global", "Days the place kept for ads targeting is used before it is deleted", "int", 30, True, "R144: one coarse point per person, overwritten, never a history.", min=1, max=90),
    _s("privacy.pushPreview", "global", "Push previews on Glow (names and words in the notification)", "bool", False, True, "R125: OFF = Glow pushes say only what happened ('New comment'); Hush never shows words. Expo's servers are outside India: turning this on is the owner's decision."),
    _s("fees.companyReviewFee", "global", "Charge for the company verification review", "bool", False, True, "On: a paid review order is needed before an organisation asks to be verified. The fee is asked back when no review happens. Payment never buys approval."),
    _s("fees.companyReviewRefundText", "global", "Company review fee: words shown before paying", "str", "Pay the company review fee first. If we close your request without reviewing it, the fee is refunded to where you paid from.", True, "Owner decision 1: shown on the verify screen when the fee is asked. The amount is the price in Admin > Prices (Verification).", maxLen=300),
    _s("fees.jobPostingFee", "global", "Charge for posting a job", "bool", False, True, "R149: on, a paid job-posting order (Admin > Prices, Jobs) is needed to post a job; one order, one posting. Payment never buys approval; candidates never pay."),
    _s("fees.meetingFee", "global", "Charge for hosting an official meeting", "bool", False, True, "R149: on, a paid meeting order (Admin > Prices, Meetings) is needed to host one; one order, one meeting. Invited people and candidates never pay."),
    _s("security.twoFactor", "global", "Two-factor sign-in (authenticator app)", "bool", True, True, "Off: users can't turn it on and sign-in skips the 2FA step (existing setups are kept)."),
    _s("security.signupBotCheck", "global", "Bot check at sign-up (proof-of-work + honeypot + throwaway email block)", "bool", False, True, "Turn on once the app version that solves /auth/challenge is live; older apps then can't sign up."),
    _s("security.signupPowBits", "global", "Bot check difficulty (bits)", "int", 18, True, "Higher = slower for bots and phones. 18 ≈ under a second on a mid-range phone.", min=12, max=24),
    _s("safety.pushSandbox", "global", "Notification sandbox: record pushes but never send them", "bool", False, True, "On (staging/testing): every push is logged as 'sandboxed' with its category and reason, and nothing reaches a phone. Env NOTIFY_SANDBOX=1 forces it on."),
    _s("hiring.enabled", "global", "Hiring (job posts, applications, employer pipeline)", "bool", True, True, "Off: no new jobs or applications; existing data is kept."),
    _s("notify.parts", "global", "Notification parts people may turn on", "multi", [], True, "Source label, Reply + Mark read, grouped per chat, icon badge, own lock-screen privacy. Needs features.notifyLook.", options=["source", "actions", "group", "badge", "privacy"]),
    _s("notify.kindsOn", "global", "Notification kinds that are sent", "multi", ["messages", "calls", "social", "money", "location", "account", "default"], True, "A kind left out sends no push (safety alarms and security always go). Needs features.notifyLook.", options=["messages", "calls", "social", "money", "location", "account", "default"]),
    _s("notify.lockPrivacy", "global", "Lock-screen privacy for notifications", "enum", "full", True, "full: as today. name: who/where only. hidden: 'LoopVib - New notification'. A person may choose stricter, never looser.", options=["full", "name", "hidden"]),
    _s("notify.logoTile", "global", "Logo tile colour on notifications", "str", "#2541B2", True, "Colour behind the LoopVib logo in the in-app banner."),
    _s("limits.groupRoomsMax", "hush", "Rooms per group", "int", 50, True, "How many rooms one group can hold (each room is its own chat).", min=1, max=200),
    _s("limits.roomMembersMax", "hush", "People per room (0 = same as the group)", "int", 0, True, "A room's own cap; the group size limit always applies too.", min=0, max=100000),
    _s("limits.pushDailyCapSocial", "global", "Daily cap on social/marketing pushes per person (0 = no cap)", "int", 0, True, "Messages, calls, money and account/security pushes are never capped.", min=0, max=50),
    _s("security.stepUp", "global", "Confirm it's you before sensitive actions (export, payment, owner transfer, staff changes)", "bool", False, True, "Sign-ins in the last 5 minutes pass. Turn on once the app and admin show the step-up prompt."),
    _s("security.atoDetection", "global", "Account-takeover detection on password sign-in", "bool", True, True, "Pauses password sign-in for an account under distributed guessing, and for a network trying many accounts; alerts the account owner."),
    _s("security.staffSessionHours", "global", "Admin session lifetime (hours)", "int", 12, True, "Staff must sign in again after this long (owner included).", min=1, max=72),
    _s("security.adminIpAllow", "global", "Admin console IP allow-list", "str", "", True, "Comma-separated IPs or CIDRs; empty = any network. The owner is never blocked."),
    _s("privacy.shieldHiddenChecks", "global", "Vibe Shield: checks to hide", "multi", [], True, "Hide checks that don't apply in a region or app version.",
       options=["two_step", "recent_alerts", "devices", "who_can_message", "glow_visibility", "last_seen", "location", "recovery_email", "blocked"]),
    _s("security.newDeviceAlerts", "global", "New-device sign-in alerts", "bool", True, True, "Push + Account activity entry when an account signs in on a new device."),
    _s("security.staffMfaRequired", "global", "Staff must use two-factor sign-in to open the admin console", "bool", _IS_PROD, True, "On: staff accounts without an authenticator get 403 on every admin API until they turn on 2FA in the app (Settings → Login & security). Turn on before production."),
    _s("security.granularRoles", "global", "Granular staff roles (moderator, support, finance… per Role Matrix)", "bool", True, True, "Off: every admin page and API is owner-only again."),
    _s("security.sessionList", "global", "Users can see and sign out their devices", "bool", True, True),
    _s("privacy.selfDelete", "global", "Users can delete their own account", "bool", True, True),
    _s("privacy.deletionGraceDays", "global", "Days before a deleted account is erased (can cancel meanwhile)", "int", 30, True, min=0, max=90),
    _s("privacy.selfExport", "global", "Users can download their data", "bool", True, True),
    _s("privacy.nominee", "global", "Users can nominate someone to exercise their data rights (DPDP Act s14)", "bool", True, True),
    _s("privacy.guardNewDays", "global", "How many days an account counts as new for \"hold comments from new accounts\" (B8)", "int", 7, True, min=1, max=90),
    _s("safety.ageGate", "global", "Ask birth date at sign-up", "bool", True, True, "Always on: sign-up asks for a date and 18+ whatever is set here. Keep it on, older apps hide the field when it is off."),
    _s("safety.minAge", "global", "Minimum age to sign up", "int", 18, True, min=18, max=21),
    _s("safety.signupIdKinds", "global", "ID proofs that open a new account", "multi", ["aadhaar", "pan", "voter_id", "driving_licence", "passport"], True,
       "Used only while the switch signupId is on (R193). Aadhaar is the masked one only. At least one stays ticked.", options=["aadhaar", "pan", "voter_id", "driving_licence", "passport"]),
    _s("safety.ageContentAllowed", "global", "Age-marked content that may be shown at all", "multi", ["adult", "alcohol", "gambling", "violence", "dating"], True,
       "Used while the switch adultBlock is on (R193). An unticked kind is hidden from everyone; a ticked one only from people under the age below.", options=["adult", "alcohol", "gambling", "violence", "dating"]),
    _s("safety.ageContentMinAge", "global", "Age to see age-marked content", "int", 18, True, min=18, max=21),
    _s("safety.minAgeGlow", "glow", "Age to use Glow", "int", 18, True, min=16, max=21, help="Used while the switch sectionAge is on. Never below the app's own minimum."),
    _s("safety.minAgeHush", "hush", "Age to use Hush", "int", 18, True, min=16, max=21, help="Used while the switch sectionAge is on. Never below the app's own minimum."),
    _s("safety.minAgeBlink", "glow", "Age to use Blink", "int", 18, True, min=16, max=21, help="Used while the switch sectionAge is on. Never below the app's own minimum."),
    _s("safety.minAgeDrift", "glow", "Age to use Drift (discovery and search)", "int", 18, True, min=16, max=21, help="Used while the switch sectionAge is on. Never below the app's own minimum."),
    _s("safety.teenSignupAge", "global", "Youngest age to sign up with a guardian's consent", "int", 16, True, min=16, max=18, help="Used only while the switch teenSignup AND guardian consent are both on (R193). Under 18 can't post or message until a parent approves."),
    _s("safety.teenDefaults", "global", "Under-18s start private (profile private, only friends can message)", "bool", True, True),
    _s("safety.parentalConsent", "global", "Under-18s need parent/guardian consent before posting or messaging (DPDP Act s9)", "bool", False, True, "On: teens can read but every write waits until a guardian confirms the emailed code or staff record offline verification (Admin → Guardian consent API)."),
    _s("safety.moderatorsSpeakUp", "global", "Moderators may decide Speak Up reports", "bool", False, True, "Off: only support staff and the owner decide them. On: moderators can also warn, remove and suspend there, but not answer payment or account tickets."),
    _s("safety.appeals", "global", "Users can appeal bans, removed posts and blocked media", "bool", True, True),
    _s("safety.appealAnswerDays", "global", "Days to answer an appeal", "int", 15, True, "Later than this, the Appeals page marks it overdue.", min=1, max=90),
    _s("safety.appealWindowDays", "global", "Days to appeal after an action", "int", 30, True, min=1, max=365),
    _s("safety.scanUploads", "global", "Hold new uploads until scanned or reviewed", "bool", False, True, "Uses the Scanner plug when connected; otherwise uploads wait in the admin Scan Queue."),
    _s("safety.hashBlocklist", "global", "Refuse files on the hash blocklist", "bool", True, True),
    _s("spam.newAccountHours", "global", "Accounts younger than this are 'new' (hours, 0 = off)", "int", 24, True, min=0, max=720),
    _s("spam.newAccountDmPerHour", "global", "New accounts: max new chats started per hour", "int", 10, True, min=1, max=500),
    _s("spam.bulkSameText", "global", "Flag same message sent to this many chats in 10 min (0 = off)", "int", 8, True, min=0, max=500),
    _s("safety.minorContacts", "global", "Tell staff when an adult writes first to this many under-18s in 7 days (0 = off)", "int", 5, True, "Only counts people who are not friends. Needs the Safety signals switch.", min=0, max=20),
    _s("spam.autoRestrict", "global", "Auto-restrict flagged spammers for 24 h", "bool", True, True),
    _s("limits.maxAccounts", "global", "Max accounts per email", "int", 5, True, min=1, max=10),
    _s("limits.configRefreshMin", "global", "Open apps re-read settings every (min)", "int", 60, True, "How soon an open app takes up a switch you change. Lower = more server load. 0 = only when the app is opened or comes back.", min=0, max=240),
    _s("limits.maxDevices", "hush", "Linked devices per account", "int", 5, True, "R96: was MAX_DEVICES in code", min=1, max=20),
    _s("limits.echoMaxSec", "glow", "Echo voice reply length (s)", "int", 10, True, "R96: was ECHO_MAX_SEC in code", min=3, max=60),
    _s("limits.highlightsMax", "glow", "Glints per profile", "int", 30, True, "R96: was MAX_HIGHLIGHTS", min=1, max=200),
    _s("limits.pinnedPostsMax", "glow", "Pinned posts per profile", "int", 3, True, "R96: was MAX_PINS", min=0, max=12),
    _s("limits.blinkStickersMax", "glow", "Stickers per Blink", "int", 3, True, "R96: was MAX_PER_BLINK", min=0, max=10),
    _s("limits.mentionsNotifyMax", "glow", "@mentions in one post/comment that notify", "int", 10, True, "R96: was MAX_MENTIONS (extra mentions stay as text, unnotified)", min=0, max=50),
    _s("limits.postColoursPerMin", "glow", "Photos given a search colour per minute", "int", 20, True, "G16 colour search; raise it if new photos take long to appear", min=1, max=600),
    _s("limits.groupNotifyWindowMin", "hush", "Minutes between two pushes of one unopened group", "int", 10, True, "Group message push (features.groupMessagePush)", min=1, max=1440),
    _s("limits.chatMultiSendMax", "hush", "Files sent at once in a chat", "int", 10, True, "L1203: features.chatMultiSend (POST /conv/{cid}/messages/batch)", min=2, max=50),
    _s("limits.requestMessages", "hush", "Messages a person may send before their message request is accepted (0 = no limit)", "int", 0, True, "Owner 13 Dec: message anyone without waiting; a Vibe reply does not count", min=0, max=20),
    _s("limits.requestMessagesPerHour", "hush", "Messages an hour to someone who has not replied yet (flood limit)", "int", 20, True, "Owner 13 Dec: protects the receiver; a Vibe reply does not count", min=1, max=200),
    _s("limits.messageTextMax", "hush", "Chat message length (characters; at most 4000)", "int", 4000, True, "R96: admins may lower it; 4000 stays the hard ceiling", min=100, max=4000),
    _s("limits.nameMax", "global", "Display name length (at most 60)", "int", 60, True, "R96: admins may lower it under the 60 ceiling", min=10, max=60),
    _s("limits.bioMax", "glow", "Glow bio length (at most 300)", "int", 300, True, "R96", min=20, max=300),
    _s("limits.chatBioMax", "hush", "Hush bio length (at most 140)", "int", 140, True, "R96", min=20, max=140),
    _s("limits.chatExportMaxMsgs", "hush", "Chat export: newest messages included (at most 20000)", "int", 5000, True, "R96: was MAX_MSGS (the export keeps the newest ones)", min=100, max=20000),
    _s("limits.liveGuestsMax", "glow", "Guests on a live (at most 6)", "int", 3, True, "R96: was MAX_GUESTS", min=0, max=6),
    _s("limits.liveScheduledMax", "glow", "Upcoming scheduled lives per person", "int", 5, True, "R96: was MAX_PENDING", min=0, max=20),
    _s("limits.translatePerDay", "global", "Chat and text translations per person per day", "int", 200, True, "Our own model; counts every translation", min=1, max=5000),
    _s("limits.speakupPerDay", "global", "Speak Up reports per person per day (urgent ones always go through)", "int", 20, True, "R96: was DAILY_CAP in code", min=1, max=200),
    _s("access.maintenance", "global", "Maintenance mode", "bool", False, True, "On: non-staff API calls get 503; the app shows the message."),
    _s("access.maintenanceMessage", "global", "Maintenance message", "str", "We're tuning things up — back soon.", maxLen=200),
    _s("access.readOnly", "global", "Read-only mode", "bool", False, True, "On: everyone can browse and sign in; posting, messaging and payments wait (503). Staff exempt. Gentler than maintenance."),
    _s("access.readOnlyMessage", "global", "Read-only message", "str", "LoopVib is read-only for a short while — you can browse, posting will be back soon.", maxLen=200),
    _s("access.minAppVersion", "global", "Minimum app version", "version", "0.0.0", True, "Clients sending X-App-Version below this get 426 when force update is on."),
    _s("access.forceUpdate", "global", "Force update", "bool", False, True),
    _s("access.latestAppVersion", "global", "Latest app version (optional update)", "version", "0.0.0", False, "Apps older than this see a dismissible 'update available' note (EM-17-146). Use Minimum + Force update for required updates."),
    _s("access.updateMessage", "global", "Optional update message", "str", "A new version of LoopVib is available.", maxLen=160),
    _s("limits.askTownDay", "hush", "Ask my town: questions one person can ask in a day", "int", 3, True, min=1, max=50),
    _s("limits.askTownTell", "hush", "Ask my town: most people told about one question", "int", 20, True, min=1, max=200),
    _s("limits.askTownTellDay", "hush", "Ask my town: most questions one person is told about in a day", "int", 3, True, min=1, max=50),
    _s("limits.askTownHours", "hush", "Ask my town: hours a question stays open", "int", 24, True, min=1, max=168),
    _s("limits.nearNowHours", "glow", "Right now nearby: posts of the last hours", "int", 3, True, min=1, max=24),
    _s("limits.cartMinutes", "global", "My cart is here: longest time it stays on (minutes)", "int", 480, True, min=15, max=720),
    _s("limits.cutHours", "hush", "Is it only my house: hours a report counts", "int", 8, True, min=1, max=48),
    _s("limits.cutsShowFrom", "hush", "Is it only my house: show the number from how many homes on", "int", 3, True, min=2, max=50),
    _s("limits.cutsBackFrom", "hush", "Is it only my house: how many must say it is back", "int", 3, True, min=1, max=50),
    _s("limits.bloodGapDays", "hush", "Blood help: days since the last time before a person is asked again", "int", 120, True, min=56, max=365),
    _s("limits.elderLateMinutes", "hush", "Medicine check: minutes before the family is told", "int", 45, True, min=10, max=240),
    _s("limits.bestTimeLeast", "glow", "Best time to post: fewest people in an hour before it is shown", "int", 30, True, min=10, max=1000),
    _s("limits.crossPostsDay", "glow", "Post once everywhere: posts a day for each app", "int", 2, True, min=1, max=20),
    _s("limits.crossAccounts", "glow", "Accounts of one outside app a person can link", "int", 5, True, min=1, max=20),
    _s("limits.wordLinksPerDay", "global", "Links by message one creator can send in a day (comment a word)", "int", 200, True, min=0, max=10000),
    _s("limits.commentVideoMaxSec", "global", "Longest video reply in comments (seconds)", "int", 30, False, min=5, max=120),
    _s("limits.autoHideReports", "global", "Auto-hide a post after N reports (0 = off)", "int", 5, True, min=0, max=1000),
]
SETTINGS += [_s(p, m if m in ("glow", "hush") else "global", label, kind, d, True, h, **more) for p, m, label, kind, d, h, more in _SOCIAL + _LIVE + _ME3D]      # the social engines (owner 26 Dec): each engine's own values
# R96 (owner: everything admin-controlled) — vibeloop5's lane; defaults equal the old constants, bounds keep them sane
SETTINGS += [
    _s("limits.supportReopenDays", "global", "Days a closed support ticket can be reopened", "int", 7, True, "R96: was REOPEN_DAYS", min=1, max=60),
    _s("limits.inviteFriends", "global", "Invite rewards: friends needed for the gift", "int", 3, True, "features.inviteRewards. A ring around the profile photo, never money.", min=1, max=50),
    _s("limits.invitePointsPer", "global", "Invite points: points per friend who really joined", "int", 10, True, "features.invitePoints (idea 9). Points only, never cash.", min=1, max=1000),
    _s("limits.invitePointsAdCredit", "global", "Invite points: points for one ad credit", "int", 50, True, "features.invitePoints. The admin gives the credit by hand.", min=1, max=100000),
    _s("limits.invitePointsPartyExtra", "global", "Invite points: points for one Party extra", "int", 30, True, "features.invitePoints. The admin gives the extra by hand.", min=1, max=100000),
    _s("limits.inviteActiveDays", "global", "Invite rewards: days a friend must use LoopVib before they count", "int", 7, True, "Their account must be at least this many days old too.", min=3, max=60),
    _s("limits.friendRequestsDay", "hush", "Friend requests a day per person", "int", 20, True, "features.findRequest: one request with a few words. It stops one person asking everybody.", min=1, max=200),
    _s("limits.profileLinks", "global", "Links on a profile, most", "int", 3, True, "Links a person already has stay until they save them again.", min=0, max=3),
    _s("limits.inviteMonth", "global", "Invite rewards: most friends that count per person a month", "int", 10, True, "Against fake accounts.", min=1, max=100),
    _s("limits.rajiBonusPerFriend", "global", "RAJI: extra uses a day for each real friend invited", "int", 2, True, "Switch rajiInviteBonus. Never money.", min=1, max=50),
    _s("limits.rajiBonusMost", "global", "RAJI: most extra uses a day from invites", "int", 10, True, "Cap for rajiInviteBonus.", min=1, max=500),
    _s("limits.waImportMb", "hush", "Old chat import: largest file (MB)", "int", 1024, True, "features.waImport. The file is read on the person's phone and never sent here.", min=5, max=1024),
    _s("limits.waImportMedia", "hush", "Old chat import: allow photos, videos and voice messages", "bool", True, True, "OFF = only the words."),
    _s("limits.bizBroadcastsPerDay", "global", "Broadcasts a business may send a day", "int", 2, True, "R163: against spam", min=1, max=10),
    _s("limits.shopTagsMax", "glow", "Product tags per post", "int", 5, True, "R96: was MAX_TAGS", min=1, max=20),
    _s("limits.bookingHoldMin", "global", "Minutes an unpaid booking holds its slot", "int", 30, True, "R96: was HOLD_MS", min=5, max=240),
    _s("limits.chosenPeopleMax", "global", "People a Drop can be shared with", "int", 200, True, "Drops and Flicks for chosen people", min=1, max=500),
    _s("limits.adsMaxBrands", "global", "Active brands per business", "int", 20, True, "R96: was MAX_BRANDS", min=1, max=200),
    _s("limits.campaignMaxAudience", "global", "Most people one notification campaign may reach", "int", 200000, True, "R96: was MAX_AUDIENCE (marketing consent still required)", min=100, max=5000000),
    _s("limits.adLeadRetentionDays", "global", "Days ad leads are kept before deletion", "int", 90, True, "R96: was LEAD_DAYS; 90 is the most (DPDP). Lowering it deletes older leads at the next purge, which cannot be undone", min=7, max=90),
]
# R78 (owner 2 Dec): games competition / rewards / passports / internships, per mode; each also needs its master features.<key> (r78_rewards).
for _m in ("hush", "glow"):
    for _k, _l in (("competitions", "Competitions"), ("gameRewards", "Game rewards"), ("rewardBadge", "Badge rewards"), ("rewardSkin", "Skin rewards"),
                   ("rewardCoupon", "Coupon rewards"), ("rewardGift", "Gift rewards"), ("rewardCash", "Wallet cash rewards (legal check first)"),
                   ("gamingPassport", "Gaming passport"), ("proPassport", "Professional passport"), ("internships", "Internship programme"),
                   ("assessments", "Assessment centre"), ("winnerDetails", "Winner details collection")):
        SETTINGS.append(_s(f"defaults.{_m}.r78.{_k}", _m, f"{_l} ({_m.capitalize()})", "bool", False))   # all OFF, cosmetic rewards too until a lawyer has checked Game Rewards
import importlib as _il
for _n in range(2, 19):  # add-on batches contribute their own switches
    try: SETTINGS += _il.import_module(f".addons.addon_settings_b{_n}", __package__).SETTINGS
    except ModuleNotFoundError: pass
from .addons.addon_settings_sessions import SETTINGS as _SES  # noqa: E402  R155
SETTINGS += _SES
from .avatar_keys import SETTINGS as _MA  # noqa: E402
SETTINGS += [_s(p, m if m in ("glow", "hush") else "global", w, t, d, True, h, **more) for p, m, w, t, d, h, more in _MA]      # my own avatar (owner 26 Dec)
from .avatar_use_keys import SETTINGS as _MU  # noqa: E402
SETTINGS += [_s(p, m, w, t, d, True, h, **more) for p, m, w, t, d, h, more in _MU]      # and what is made with it
from .engines26 import CHOICES as _E26C, LIMITS as _E26L
SETTINGS += [_s(p, m, w, "int", d, True, min=lo, max=hi) for p, m, w, d, lo, hi in _E26L] + [_s(p, m, w, t, d, True, **({"options": o} if o else {})) for p, m, w, t, d, o in _E26C]      # the engines of 26 Dec
# R50 Smart Filters, per mode (vibeloop5): a collection shows in Hush / Glow only where that mode has it on (all OFF by default).
def _rate_settings():
    """R96 write-rate table (vibeloop2): every write bucket's per-person and per-IP limit is an admin key, kept inside a security floor/ceiling."""
    from .ratelimit import WRITE_LIMITS, ADMIN_KEYS, NEW_PER_IP, new_key, new_range, rate_keys, rate_range
    out = [_s(new_key(b), "global", f"Rate: {b} per IP per 1 h, all accounts younger than a day together", "int", d, True, "Fresh accounts behind one address share this number; older ones have their own.", min=new_range(b)[0], max=new_range(b)[1]) for b, d in NEW_PER_IP.items()]
    for b, (pu, pi, win) in WRITE_LIMITS.items():
        if b in ADMIN_KEYS: continue          # edge/react: listed above under their own names
        ku, ki = rate_keys(b); (ul, uh), (il, ih) = rate_range(b); per = f"{win // 60} min" if win < 3600 else f"{win // 3600} h"
        out += [_s(ku, "global", f"Rate: {b} per person per {per}", "int", pu, True, "R96 write-rate table: over this a person gets 429. Floor/ceiling keep it from being switched off. Left at the default, it follows the code's value in later releases.", min=ul, max=uh),
                _s(ki, "global", f"Rate: {b} per IP per {per}", "int", pi, True, "Many people share one IP (college, office, mobile CGNAT): keep high.", min=il, max=ih)]
    return out
SETTINGS += _rate_settings()
SETTINGS += [_s(f"defaults.{m}.smartFilters.{t}", m, f"Smart filters in {m.title()}: {t}", "bool", False, True,
                "Shown in this mode only while the master and this collection are on too (Admin → Smart Filters).")
             for m in ("hush", "glow") for t in ("smartText", "time", "location", "mood", "weather", "date", "festival")]
# R62 sections of the Creator Growth hub, per mode (vibeloop5): shown only while the master features.<key> is on too. All OFF.
SETTINGS += [_s(f"defaults.{m}.sections.{k}", m, f"{m.title()}: {k} section", "bool", False, True, "Shown in this mode only while its master switch is on (Admin → Sections).")
             for m in ("hush", "glow") for k in ("creatorGrowth", "learningCentre", "videoGuide", "captionGuide", "algorithmGuide", "creatorAnalytics", "audienceGrowth", "adsGuide")]
BY_PATH = {s["path"]: s for s in SETTINGS}
OWNED_TOP = ("defaults", "access", "security", "privacy", "safety", "spam", "addons")  # top-level keys this module owns entirely; "limits" is shared (fees etc. stay elsewhere)
LEGACY_LIMITS = {"maxAccounts", "maxGroupSize", "statusHours", "editWindowMin", "undoWindowMin"}

def base_values() -> dict:
    out: dict = {}
    for s in SETTINGS:
        d = out; *head, last = s["path"].split(".")
        for h in head: d = d.setdefault(h, {})
        d[last] = copy.deepcopy(s["default"])
    return out

def _ver(v): return tuple(int(x) for x in v.split("."))
def check_value(s: dict, v) -> str | None:
    t, p = s["type"], s["path"]
    if t == "bool": return None if isinstance(v, bool) else f"{p} must be true/false"
    if t == "int":
        if not isinstance(v, int) or isinstance(v, bool) or not s["min"] <= v <= s["max"]: return f"{p} must be a whole number {s['min']}–{s['max']}"
        return None
    if t == "enum": return None if v in s["options"] and type(v) is type(s["options"][0]) else f"{p} must be one of {', '.join(map(str, s['options']))}"
    if t == "multi":
        if p == "defaults.glow.reactions" and isinstance(v, list): v = [x for x in v if x not in OLD_REACTIONS]      # an old list must not block saving the rest of its layer
        if not isinstance(v, list) or any(x not in s["options"] for x in v) or len(set(v)) != len(v): return f"{p} must be a list from: {', '.join(s['options'])}"
        return None
    if t == "str": return None if isinstance(v, str) and len(v) <= s.get("maxLen", 200) else f"{p} must be text ≤{s.get('maxLen', 200)} chars"
    if t == "version":
        try: _ver(v); ok = isinstance(v, str) and len(v.split(".")) == 3 and len(v) <= 20
        except (ValueError, AttributeError): ok = False
        return None if ok else f"{p} must look like 1.2.3"
    return f"{p}: unknown type"

def _walk(prefix, d):
    for k, v in d.items():
        p = f"{prefix}.{k}"
        if isinstance(v, dict) and p not in BY_PATH: yield from _walk(p, v)
        else: yield p, v

def validate(override: dict) -> str | None:
    """Validate the limits/defaults/access part of a config layer."""
    for top in ("limits",) + OWNED_TOP:
        if top not in override: continue
        if not isinstance(override[top], dict): return f"{top} must be an object"
        for p, v in _walk(top, override[top]):
            if p not in BY_PATH:
                if top == "limits" and isinstance(v, (int, float)) and not isinstance(v, bool): continue  # other agents' numeric limits
                return f"Unknown setting: {p}"
            if err := check_value(BY_PATH[p], v): return err
    sf = override.get("safety") if isinstance(override.get("safety"), dict) else {}
    young = [k for k in ("teenSignupAge", "minAgeGlow", "minAgeHush", "minAgeBlink", "minAgeDrift")
             if isinstance(sf.get(k), int) and not isinstance(sf.get(k), bool) and sf[k] < 18]
    if young and sf.get("parentalConsent") is not True:   # owner 12 Dec: under 18 only with verifiable parental consent switched on
        return f"Ages under 18 ({', '.join('safety.' + k for k in young)}) need safety.parentalConsent switched on"
    return None

def get(cfg: dict, path: str):
    d = cfg
    for k in path.split("."):
        if not isinstance(d, dict): return unreadable(path)
        if k not in d: return copy.deepcopy(BY_PATH[path]["default"])
        d = d[k]
    t, want = BY_PATH[path]["type"], {"bool": bool, "int": int, "str": str}
    if t in want and (not isinstance(d, want[t]) or (t == "int" and isinstance(d, bool))): return unreadable(path)   # only a hand-written row can be like this
    if t == "multi":   # what staff left out stays out: names nobody knows are dropped, the rest counts. Old tab names are translated by their readers
        if not isinstance(d, list): return unreadable(path)
        if path == "defaults.glow.reactions" and any(x in d for x in OLD_REACTIONS): return list(REACTIONS)
        ok = [x for x in d if x in BY_PATH[path]["options"] or (path == "defaults.glow.feedTabs" and isinstance(x, str) and x in LEGACY_TABS)]
        if len(ok) != len(d): unreadable(path)
        return ok
    if t in ("int", "enum", "version", "str") and check_value(BY_PATH[path], d): return unreadable(path)   # outside its limits or its list
    return d

# A yes/no setting nobody can read: which answer protects people? Named one by one. Those that could shut out the very staff who repair the row
# (or everybody: apps and senders that aren't there) keep their default, and it is logged. Everything else: off.
PROTECT_ON = {"defaults.glow.privateProfile", "security.twoFactor", "security.newDeviceAlerts", "security.sessionList", "privacy.selfDelete", "privacy.selfExport", "privacy.nominee", "safety.ageGate", "safety.teenDefaults",
              "safety.parentalConsent", "safety.appeals", "safety.scanUploads", "safety.hashBlocklist", "spam.autoRestrict", "addons.hush.safeArrival", "security.atoDetection",
              "access.emailRequiredAtSignup"}      # unreadable: the e-mail step stays (an account by its number alone has no way back without it)
KEEP_DEFAULT = {"safety.moderatorsSpeakUp", "safety.pushSandbox", "privacy.pushPreview", "security.staffMfaRequired", "security.stepUp", "security.signupBotCheck", "access.requirePhone", "access.maintenance", "access.readOnly", "access.forceUpdate"}
def unreadable(path: str):
    from .feature_registry import _tell
    _tell("setting can't be read", path)
    if path == "defaults.hush.callTypes": return []   # its default allows everything
    if path == "security.adminIpAllow": return "unreadable"   # no network matches it; the owner is never held to the list (staff_security)
    return safe_side(path) if BY_PATH[path]["type"] == "bool" else copy.deepcopy(BY_PATH[path]["default"])
def safe_side(path: str) -> bool: return BY_PATH[path]["default"] if path in KEEP_DEFAULT else path in PROTECT_ON

def limit(db, path: str, default: int, lo: int, hi: int, user=None) -> int:
    """An admin number key, clamped to its range; the code default when unset or unreadable (R96: no hard-coded user-facing limit)."""
    v = setting(db, path, user)
    try: return max(lo, min(int(v if v is not None else default), hi))
    except (TypeError, ValueError): return default


def setting(db, path: str, user=None, mode: str | None = None):
    """Resolved value for this user (layers: see config_resolver.scope_keys). mode: "hush" | "glow" when the asking surface is known (R96 mode layer)."""
    from .config_resolver import resolve
    v = get(resolve(db, user, client={"mode": mode} if mode in ("hush", "glow") else None), path)
    if path.startswith("addons.") and isinstance(v, bool):
        from .v2common import ASKED
        ASKED.set(path)
    return v

def deny(code: int, msg: str): raise HTTPException(code, msg)


VIDEO_TYPES = ("shorts", "story", "vlog", "promotion", "job", "other")

def video_limit(cfg: dict, video_type: str | None) -> int:
    """The longest video allowed for this type (seconds). None: an ordinary video Drop (limits.postVideoMaxSec). A type that is off or unknown is refused."""
    if video_type is None: return get(cfg, "limits.postVideoMaxSec")
    if video_type not in VIDEO_TYPES or video_type not in (get(cfg, "defaults.glow.videoTypes") or []): deny(403, "This video type is turned off")
    return get(cfg, f"limits.{video_type}VideoMaxSec")
