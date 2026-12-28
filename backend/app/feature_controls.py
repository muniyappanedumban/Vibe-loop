"""R152: which add-on has which control. Only what is listed here can be set, so no control is shown that does nothing (tests/test_feature_controls.py reads the code and compares)."""
from .loop_modules import FUNCTIONS      # R155: their screens are shared, so the push itself names its module ("feature")
# Hush add-ons that work in one-to-one chats and in groups: each can be closed
CHATS = {f"addons.hush.{k}" for k in (
    "birthdayBuddy choreRotation countdownTogether deadlinePolls decisionDice expenseCards giftPool lendLog meetingNotes memoryJar packingKits pacts "
    "placeNoteDrop planBoard pollOfPlans readLaterShelf recipeSwap rideRota sharedBudget sharedNotesPad shopList studySprint tab timeZoneBoard tripPlanner "
    "voiceNoteNotes voteToPin watchQueue workoutPair ").split()}
# what people can make public
PUBLIC = {"addons.glow.moodboards"}
# the screen a push opens: its add-on. Safe Arrival, Silent Check and the Emergency Card aren't here: their pushes can't be switched off
SCREENS = {k: f"addons.{v}" for k, v in (x.split("=") for x in (
    "AskBox=glow.askBox BirthdayBuddy=hush.birthdayBuddy BucketBoard=glow.bucketBoard CheckInCircle=hush.checkInCircle ChoreRotation=hush.choreRotation "
    "CollabCanvas=glow.collabCanvas ComplimentCards=glow.complimentCards ComplimentShelf=glow.complimentCards ConfessionBox=hush.confessionBox "
    "CountdownTogether=hush.countdownTogether CreatorMilestones=glow.creatorMilestones CreatorPollsOf=glow.creatorPollsBoard "
    "CuriousQuestion=glow.curiousCorner DailyDoodlePrompt=glow.dailyDoodle DailySpark=glow.dailySpark DecisionDice=hush.decisionDice "
    "EventCountdowns=glow.eventCountdowns ExpenseCards=hush.expenseCards FanMissions=glow.fanMissions FitCheckPost=glow.fitCheck GiftPool=hush.giftPool "
    "GoalLadder=glow.goalLadder GratitudeRound=hush.gratitudeRound GroupAnniversary=hush.groupAnniversary HabitBuddies=hush.habitBuddies "
    "HiddenGems=glow.hiddenGems HotTakeDuels=glow.hotTakeDuels HouseRules=hush.houseRules HushDeadlinePolls=hush.deadlinePolls "
    "HushGroupRoles=hush.groupRoles HushNightOwl=hush.nightOwl HushTab=hush.tab KindnessStreak=hush.kindnessStreak Kudos=glow.kudos "
    "LendAHand=glow.lendAHand LendAHandNeed=glow.lendAHand LendLog=hush.lendLog LocalDealsBoard=glow.localDeals LostFoundBoard=hush.lostFound "
    "MeetingNotes=hush.meetingNotes MeetupBoard=glow.meetupBoard MentorMatch=glow.mentorMatch MentorNotes=glow.mentorMatch "
    "MicroChallenges=glow.microChallenges MoodWeather=hush.moodWeather NeighbourNod=glow.neighbourNod NightQuestion=hush.nightQuestion "
    "OfficeHours=glow.officeHours PackingKits=hush.packingKits Pacts=hush.pacts PetCornerPet=glow.petCorner PhotoPrompt=glow.photoPrompt "
    "PlaceNoteDrop=hush.placeNoteDrop PlanBoard=hush.planBoard PlaylistPins=glow.playlistPins PollOfPlans=hush.pollOfPlans "
    "ReadLaterShelf=hush.readLaterShelf RecipeBox=glow.recipeBox RecipeSwap=hush.recipeSwap RemindThem=hush.remindThem RemixRelayChain=glow.remixRelay "
    "RideRota=hush.rideRota SecretSanta=hush.secretSanta SharedBudget=hush.sharedBudget ShoutoutSwap=glow.shoutoutSwap SkillSwapBoard=glow.skillSwap "
    "SpotlightWall=glow.spotlightWall StudyNoteView=glow.studyNotes StudySprint=hush.studySprint ThankYouStories=glow.thankYouStories "
    "TongueSwap=glow.tongueSwap TripPlanner=hush.tripPlanner TwoTruthsRound=glow.twoTruths VibeSwap=glow.vibeSwap VoteToPin=hush.voteToPin "
    "WakeUpBuddy=hush.wakeUpBuddy WanderList=glow.wanderLists WatchQueue=hush.watchQueue WorkoutPair=hush.workoutPair ").split())}
# switches the server also asks for itself, without a person (a clock, a bill, a public page): a rule about people would switch them off for everybody
NOBODY = {"me3d", "catering", "photorealStyle", "rajiTopicLines", "rajiTextVersions", "rajiFairTests", "trainTwoPeople", "affiliatePayout", "payoutTax", "taxHanded", "taxCare", "platformGst", "gstPriceSteps", "shopPlanLimits", "playBilling", "reportFiles", "refundSend", "payDailyChecks", "payStrictApprovals", "auditFields", "payStatuses", "planLengths", "planSeatSteps", "planAgreed", "planGrace", "ruleChanges", "payMatch", "payConfigGuard", "utrStatementMatch", "utrStatementOnly", "fakeSignals", "contentKeywords", "keywordSignal", "mkEvents", "mkLanding", "mkSeo", "accountLife", "taxSchedule", "payPauseDays", "leadPriceRules", "studioCharts", "versionPairs", "webAds", "opsDesk", "adminGovernance", "placeLaunch", "rajiAhead", "taglines", "smsTrack", "zoneHeat", "liftPriority", "abuseRadar", "healthBoard", "adsOutside", "adsPictureArea", "speechIndian", "voiceIndian", "voiceOwnPlace", "translateIndian", "adsMoreDays", "adsTaglineIdeas", "rajiHelpers",   # adsOutside: staff check of the outside services' keys; adsTaglineIdeas: one list for everybody (vibeloop4). abuseRadar: staff report map, no person (vibeloop3). smsTrack: staff desk and MSG91 reports, no person (vibeloop6)
              # contentKeywords, keywordSignal: the "keywords" job and ranking ask them with no person (vibeloop10, 21 Dec)
              # versionPairs: the post card asks once for the whole site before looking up a pair; the person's own switch is asked on every pair route (vibeloop2)
              # leadPriceRules: finance sets lead prices for the platform; one server-wide price list, no person (vibeloop5)
              # taglines: the public website lines (vibeloop7)
         
          "shopStaffRoles",      # staff: three narrower ready roles for the Shop page (shop_roles.py)
          "bookingDesk",      # staff: every booking in one list (bookings_all.py)
          "problemDesk",      # staff: every problem in one list (shop_problems.py)
          "salesSplit",      # staff: the sales report by time, place and plan (sales_split.py)
          "bookingReports",      # staff: more reports of bookings, stores and drivers (shop_reports_more.py)
          "dispatchPlus",      # staff: the dispatch desk is on or off as a whole; each driver's own switch is asked by name (shop_dispatch.py)      # staff: what RAJI sees coming, from totals (raji_ahead.py)
          "joinEditions",      # the fee of a creator or brand level (special_accounts.py): asked for the whole, the person through pay_edition_fee
          "cancelRules", "feeMore",      # prices are counted for guests and in clocks too: one rule book for everybody (cancel_rules.py, fee_more.py)
          "rentalRecord",      # a rental's papers and return record: one rule for both sides of a booking (mobility.py)
          "brandDesk",     # staff: one section for every brand (brand_desk.py)
          "avatarWorkshop",   # staff: the 3D workshop has no person's screen (people3d.py)
          "quietAccount",  # staff: an account reads but does not post for some days; asked when a report is decided (suspend_days.py)
          "integrationHealth",      # staff: how calls to outside services went; asked by the clock, no person in it (integration_health.py)
          "jobsDesk",      # staff: holding back or waking an automatic job (job_control.py)
          "rajiSources",      # the hourly round reads the admin's pages for everybody (raji_trust.read_pages); whether an answer shows its source is asked per person
          "adsOrder",      # which ad comes first when several fit: one order for everybody (ads_order.py)
          "adStoryPages",      # how many pages a story ad may have: the same for every business (routes_ad_creatives.format_limits)
          "travelBookLinks",      # is a station's own site shown: asked while a place is written out, no person in it (travel._site)
          "financeRepeating",      # staff: one line on the money page (statements.py)
          "adminFindById",      # staff: the admin search bar opens an account or order by its ID (admin_exact.py)
          "festivalSite",      # the festival line of the website's home page: asked with no person (festival_more.public)
          "glowWeb",      # the public website asks with no person (public_site.videos)
          "rjiLinkCheck",      # asked with no person (public website / landing)
          "linkShopPrice",      # asked with no person (public website / landing)
          "speedAlert",      # asked with no person (public website / landing)
          "photo360",      # asked with no person (public website / landing)
          "mapFlyThrough",      # asked with no person (public website / landing)
          "mapOfflineSize",      # asked with no person (public website / landing)
          "mapHours",      # asked with no person (public website / landing)
          "mapCrowds",      # asked with no person (public website / landing)
          "landingStories",      # asked with no person (public website / landing)
          "landingLanguages",      # asked with no person (public website / landing)
          "statusPage",      # asked with no person (public website / landing)
          "openInApp",      # asked with no person (public website / landing): the shared-link pages
          "webLanguages",      # asked with no person: the Ads Manager website words in /web-properties
          "landingRing",      # asked with no person (public website / landing)
          "landingStudio",      # asked with no person (public website / landing)
          "landingCounter",      # asked with no person (public website / landing)
          "deadLinks",      # asked with no person (public website / landing)
          "linkStats",      # asked with no person (public website / landing)
          "shortLinks",      # asked with no person (public website / landing)
          "readLater",      # asked with no person (public website / landing)
          "linkCardStyle",      # asked with no person (public website / landing)
          "landingDownloadQr",      # asked with no person (public website / landing)
          "webSplitView",      # asked with no person (public website / landing)
          "webPopOut",      # asked with no person (public website / landing)
          "webDragDrop",      # asked with no person (public website / landing)
          "webLargeText",      # asked with no person (public website / landing)
          "webDesktopNotices",      # asked with no person (public website / landing)
          "webShortcuts",      # asked with no person (public website / landing)
          "landingPartners",      # asked with no person (public website / landing)
          "landingA11y",      # asked with no person (public website / landing)
          "landingStatus",      # asked with no person (public website / landing)
          "landingPress",      # asked with no person (public website / landing)
          "landingSearch",      # asked with no person (public website / landing)
          "landingCompare",      # asked with no person (public website / landing)
          "sitesForms",      # asked with no person (public website / landing)
          "sitesAnalytics",      # asked with no person (public website / landing)
          "sitesSeo",      # asked with no person (public website / landing)
          "sitesDomains",      # asked with no person (public website / landing)
          "sitesVersions",      # asked with no person (public website / landing)
          "sitesRaji",      # asked with no person (public website / landing)
          "sitesPrint",      # asked with no person (public website / landing)
          "sitesDownloads",      # asked with no person (public website / landing)
          "sitesIdCards",      # asked with no person (public website / landing)
          "sitesCards",      # asked with no person (public website / landing)
          "sitesBio",      # asked with no person (public website / landing)
          "sitesBusiness",      # asked with no person (public website / landing)
          "sitesResume",      # asked with no person (public website / landing)
          "sites",      # asked with no person (public website / landing)
          "siteReport",      # asked with no person (public website / landing)
          "siteCalm",      # asked with no person (public website / landing)
          "siteTheatre",      # asked with no person (public website / landing)
          "siteFestivals",      # asked with no person (public website / landing)
          "siteClipShare",      # asked with no person (public website / landing)
          "siteTranscript",      # asked with no person (public website / landing)
          "sitePlaylists",      # asked with no person (public website / landing)
          "siteStateShelf",      # asked with no person (public website / landing)
          "siteLangFilter",      # asked with no person (public website / landing)
          "siteLive",      # asked with no person (public website / landing)
          "siteChapters",      # asked with no person (public website / landing)
          "madeInDharmapuri",      # idea 12: the public website asks for the monthly story with no person (promotions.mirror)
          "keyNotices",      # staff: a notice before the last day of a key (key_notice.py, a clock)
          "rootedWarning",      # staff: the pinning page says if the warning is on (app_packages.py); no person in it
          "shopCartRemind",      # the shop's clock reminds once about a waiting cart; the person's own yes is shop_me.wants (OPT_IN)
          "shopReviewAsk",      # the shop's clock asks once for a review; the person's own "don't ask me" is shop_me.wants
          "makeSend",      # staff's own form and the clock that sends (make_send.py)
          "adsSetAside",      # a money rule of the business account, asked when a campaign is sent (campaign_budget.aside_on)
          "adsVersions", "commentVideoAnswer", "financeStatements", "mediaCostModel",      # release 23: asked while an ad or a post is put together, or by staff pages
          "entSso", "staffGoogleSignIn", "siteVisits", "callStats", "entSlabs", "membersTable", "campaignMirror", "entRequestForm", "forgotPassword", "supportAgeRules", "supportKinds", "adsMoreBids", "learnRoute", "learnRouteLanding", "bootstrapBundle", "phoneFirstSignup", "landingSkyline", "legalRules", "placeLanguages", "placePayouts", "skyline",   # vibeloop8 fold: asked by the server with no person (landing, legal pages, place rules, Skyline boot)
          "adworks.qrConnect", "experimentLog", "sectionAge", "signupId", "teenSignup", "adworks.ctaByGoal", "adsPrepayFull", "invoicePdf", "proformaInvoice", "payNotDone", "payMail", "planPause", "debitNotes", "creditsLow", "invoiceRegister", "invoiceNotice", "taxRules",   # vibeloop8 at the fold: R193 middlewares ask before a person is known
               # tab vibeloop4: QR scans and the staff experiment log ask with no person
          
    "commentLinkAds",      # which ad goals are offered at all: asked while the price list is read, no person in it
    "flameExpiryPush", "codeLogin", "smsCodeLogin", "emailCodeLogin", "passwordLogin", "publishRules", "addons.hush.birthdayBuddy", "addons.hush.countdownTogether", "addons.hush.groupAnniversary", "adsDelivery", "adsManager", "adsOutcomeBilling",
    "installTrack", "adworks.testEvents", "brandDrops", "colourSearch", "gifLibrary", "groupMediaLinks", "liveSupport", "realmark", "sealsGlow",
    "sealsHush", "short_id", "trust", "adCallButton", "businessBuzz", "feedStats", "jobApplicationsExpire", "mediaSizes", "meetingPages", "phoneAccounts",
    "publicSite.business", "featureRulesBusiness", "searchTop", "storeRevoke", "supportProblems", "suspendDays",
    "joinAlerts", "nearCopies", "sameVideo", "qualifiedViews", "translation", "certPinning", "e2eeDeviceCheck", "dropAlerts", "pageFollow", "landingHelpAsk", "riskCases", "devDocs", "approvalFlows", "rulePrecedence", "configPropagation",
    # bg vibeloop9, 6 Dec (checked one by one): platform-wide, asked before or without a person: the public ad library page and API, the link
    # recheck and business webhook jobs, the ad group / pool / zone / coupon routes' own on-check, new partner roles, the upload health gate (server state)
    "adCoupons", "adminFindById", "keyNotices", "adGroups", "adPools", "adZones", "adworks.adLibrary", "adworks.adLibraryPublic", "adworks.linkRecheck", "bizWebhooks",
    "partnerHubRoles", "uploadHealthGate",
    # vl3 (bg vibeloop3), 7 Dec: Ads Manager page gates the server reads with no person (feature(db, None, ...)): the business audiences, creative library,
    # leads inbox and place radius pages, switched for every business at once, the same class as adsManager above
    "adworks.audiences", "adworks.creativeLibrary", "adworks.leadsInbox", "adworks.placeRadius",
    # R177: the running-campaign budget switch is checked with no person (campaign_budget.on)
    "adsBudgetChange",
    # the hold is also read by the job that ends it and on every campaign answer (shop_ads): one answer for every business
    "adsHold",
    # the ad worker also keeps each part's counts with no person in hand (ad_parts.counting)
    "adsDayReports",
    # also platform- or group-wide, never one person's: the tamper-evident audit chain, the watermark burned into everyone's copy, staff finance close,
    # Glow business, a group's boost level, group bots, a group call being a standing voice room
    "auditChain", "burnedWatermark", "financeClose", "glowBusiness", "groupBoost", "groupBots", "voiceRooms",
    # R192 vibeloop10: RAJI desk/studio and the lawful-request desk are admin- or platform-scoped; the matched-audience serve hook is asked with no person
    "lawfulRequestDesk", "rajiAhead", "rjiAdmin", "rjiMatchedAudience", "rjiStudio", "rjiVision"}      # certPinning, e2eeDeviceCheck: the server's own answer; drop and page alerts: the sending job; landingHelpAsk: the public website      # c2: a background job (join_alerts, near_copies) and the admin's translation status ask without a person

def controls(key: str) -> list[str]:
    return [*(["use.private", "use.group"] if key in CHATS else []), *(["use.public"] if key in PUBLIC else []), *(["notifications"] if key in SCREENS.values() or key in FUNCTIONS else [])]
