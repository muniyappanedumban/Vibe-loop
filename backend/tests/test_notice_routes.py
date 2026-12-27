"""Every route the server writes into a notice, a push or a link (Notice(route="X"), {"route": "X"}) leads to a screen the app
registers (R114, port of d6db847e6). A pure source scan: no database.

APP_ROUTES is copied from the mobile navigator at R114 (mobile/App.tsx: the STACK map keys, SOCIAL_TABS and CHAT_TABS keys and the
literal <Stack.Screen name=...> screens; plus ADDON_SCREENS from mobile/src/screens/extras: every B*.ts SCREENS map and the
Object.assign additions in index.ts). When the app adds or renames a screen, refresh this list from those files.
"""
import pathlib, re

APP_ROUTES = {
    "FestivalDays",      # festival_more.py: the greeting on the day (extras/index.ts)
    "JoinFee",
    "ShopStoreSettings",      # shop_place.py: pictures or the delivery area of a store were changed by staff (extras/index.ts)
    "ShopGifts", "RajiCrew",      # shop_gift.py: a gift card that came; raji_crew2.py: a planned skill is done (extras/index.ts)
    "Handy", "VoiceMode", "TownAsk", "NearNow", "AreaCuts", "BloodHelp", "ElderCare", "StoryBook", "SkillPairs", "CrossPost", "CrossInbox", "PostTimes",      # the 21 new features of 26 Dec (App.tsx STACK); RAJI's lessons open them
    "AllBusiness",      # Growth 05 (businessList OFF)
    "LiftMine", "MeetingView", "MyDay", "SpecialAccounts",      # order_open.py: a payment opens the thing it was for (extras/index.ts)
    "ShopCase", "ShopCases", "ShopAgreement", "ShopAgreements",
    "Transactions",      # transactions.py: the bill is ready (MyReceipts.tsx)
    "LunchWeek", "RjiAds", "ShopHome", "RjiSites",
    "ShopPlans", "ShopStoreOrder",      # the store's plan; an order that rings
    "ShopHygiene",      # shop_hygiene.py: a kitchen check opened or decided (ShopHygiene.tsx, extras/index.ts)
    "ShopCart",      # shop_cart_remind.py: the waiting cart (screens/shop/Buy.tsx, extras/index.ts)
    "ShopHome", "ShopCase", "ShopOrder", "ShopProduct", "ShopStorePage", "ShopRepeats", "ShopStoreHome", "ShopStoreOrders", "ShopStoreProducts", "ShopStoreStock", "ShopStoreMoney", "ShopStoreOffers", "ShopReviews", "ShopRatings", "ShopPoints", "MyDayJars",      # version 23
    "DriverJoin", "DriverWork", "ShopDriverMoney", "ShopTrack", "ShopParcel", "HelpNow", "LiftWork", "LiftVehicles",      # shop_drivers.py: a driver's papers and work, the buyer's map (extras/index.ts)
    "PostAlerts",      # who I hear about (more_glow.py, mobile/src/screens/extras/index.ts)
    "ShopTrial",      # shop_trial.py: a store may be tested, a test order moved (StoreTrial.tsx, extras/index.ts)
    "ShopBrands", "ShopMyBanners", "MyDayJars",      # the shop's brand check and store banners, savings jars (extras/index.ts)
    "LearnRouteHome", "LearnRouteList", "LearnRouteDetail",      # R186 Learn Route (App.tsx STACK)
    "FamilyAlert", "ShopVisit", "ShopVisits", "WinBack", "WinBackOffers", "MessagePlans", "BusinessMessages", "BusinessWeek", "PetPlan",      # familyShield, bizQrVisits, bizWinBack, petRoutine (extras/index.ts)
    "HomeBooking", "HomeSetup", "HomeRequests", "HomeRequests",      # home_services.py: a visit, the helper's own page
    "TravelRequests", "TravelListings",      # mobility.py
    "ShopPrints", "ShopStorePantry", "ShopStoreWaits", "ShopStoreTables", "ShopStoreBookDays", "ShopBookings",      # shop_print.py: the customer's jobs and the store's
    "MyWork", "Institutions",      # employees.py, institutions.py (extras/index.ts)
    "OneTap", "OneTapShop",      # onetap_requests.py: the person's requests, the business's
    "BusinessComplain", "BusinessCases", "OwnApp", "OwnFamily", "FamilyPeople",      # own_apps.py, own_people.py: our own apps (extras/index.ts)
    "LiftOrder",      # lift.py: the person's order (extras/index.ts)
    "Sites",      # sites_manager.py contact-form notice; App.tsx needs('sites', Sites)
    "VouchAsk",      # trusted_contacts.py notice (vibeloop3); App.tsx VouchAsk: needs(.trustedContacts., ...)

    "CreatorTeam",      # L1557 creator_team.py invite notice; App.tsx needs('creatorTeams', CreatorTeam)
    "CompanyEnquiry", "HiringApplication", "HiringJob", "HiringNewJob", "Meeting", "Meetings", "OrgEnquiries", "ProProfile", "ProVerify",
    "AccountActivity", "AccountMode", "AccountRecovery", "AccountStanding", "Accounts", "AdPreferences", "AddPhone", "Archive", "AskBox", "AskOrShare", "Asks",
    "AudienceGrowth", "Audio", "BackstagePass", "Badges", "BirthdayBuddy", "BlinkArchive", "BlinkChain", "BlinkStickersEdit", "Blog", "BookNook",
    "BoostCreate", "BoostDetail", "Boosts", "BrandEnquiries", "BubbleMojiGallery", "BucketBoard", "BucketBoardPerson", "Business", "BusinessBilling",
    "BusinessCampaign", "BusinessCampaignNew", "BusinessLeads", "Call", "CallLinkOpen", "CallLinks", "CallLog", "Capsules", "CashFlow", "ChangeEmail",
    "ChangeHandle", "Channel", "Channels", "ChatBackup", "ChatDecisions", "ChatGameRoom", "ChatGamesList", "ChatMain", "ChatMe", "ChatMedia", "ChatRoom",
    "ChatSearch", "ChatSecurity", "Chats", "CheckInCircle", "Cheers", "ChoreRotation", "CollabCanvas", "CollabRequests", "ColorDay", "Comments",
    "ComplimentCards", "ComplimentShelf", "ConfessionBox", "Consents", "ContactSupport", "ContentHub", "Copilot", "Copyright", "CopyrightReport",
    "EmergencyInfo", "DailyDigest", "CountdownTogether", "Create", "CreateHub", "CreateTown", "CreatorGrowth", "CreatorHub", "CreatorInsights", "CreatorMilestone", "CreatorMilestones",
    "CreatorPollsBoard", "CreatorPollsOf", "Coaching", "Marketplace", "CreatorProfile", "CreatorSales", "SaleSplit", "SupporterInvite", "CreatorTools", "CuriousCorner", "CuriousQuestion", "DailyDoodlePrompt", "DailySpark",
    "DataUse", "DeactivateAccount", "DecisionDice", "DeleteAccount", "DeviceApprovals", "DeviceCode", "Devices", "Drafts", "Duet", "DuetSettings",
    "EarnTools", "Earnings", "EditPost", "EditProfile", "Editor", "EmergencyCard", "Emoji", "EventCountdowns", "ExpenseCards", "Explore", "Fame",
    "FanMissions", "FanReact", "Features", "FeedPrefs", "First100", "FitCheck", "FitCheckPost", "FollowList", "FollowRequests", "Friends",
    "GameAntakshari", "GameAshta", "GameBadminton", "GameBoat", "GameCarrom", "GameCarromTarget", "GameChess", "GameChowka", "GameColours", "GameConsole",
    "GameCricket", "GameDots", "GameDraw", "GameDuel", "GameEmoji", "GameFiveStones", "GameFootball", "GameFootballMatch", "GameRoad", "GameRail", "GameAkhada", "GameGilli", "GameGilliDanda", "GameGrid",
    "GameGuess", "GameKabaddi", "GameKancha", "GameKhoKho", "GameLagori", "GameLattu", "GameLudo", "GameMaze", "GameMemory", "GameNondi",
    "GamePallanguzhi", "GamePlane", "GamePocketCarrom", "GameQuiz", "GameReaction", "GameRiddles", "GameSnakes", "GameThisOrThat", "GameVolleyball",
    "GameWordChain", "GamesHub", "GetStarted", "GiftPool", "GlowExtras", "GoalLadder", "GratitudeJar", "GratitudeRound", "GroupAnniversary", "GroupCall",
    "GroupInfo", "GroupInvites", "Growth", "GuardianConsent", "GuideList", "HabitBuddies", "HelpArticle", "HiddenGems", "Highlights", "Home",
    "HotTakeDuel", "HotTakeDuels", "HouseRules", "HushAbout", "HushArchive", "HushBlocked", "HushCalls", "HushChatStreak", "HushChats",
    "HushDeadlinePolls", "HushExtras", "HushGroupRoles", "HushMe", "HushNightOwl", "HushNotifications", "HushPrivacy", "HushProfile", "HushSecurity",
    "HushSettings", "HushShopList", "HushStorage", "HushTab", "HushVault", "HushVoiceNoteNotes", "IconKit", "Inbox", "JoinClips", "JoinCode",
    "KindnessStreak", "Kudos", "LanguageRegion", "LeadFormFill", "Learn", "LendAHand", "LendAHandNeed", "LendLog", "Library", "LifeReel", "Live",
    "LiveCamera", "LiveRoom", "LocalDealsBoard", "LocalPulse", "ChatTasks", "QueueLine", "SafeCircle", "ChatApprovals", "LoopBattles", "LoopDetail", "LoopPost", "LoopPosts", "LoopSession", "LoopSessions", "Loops", "LostFoundBoard", "LoveTrail", "Main", "Me", "MeSection",
    "MeetingNotes", "MeetupBoard", "Memberships", "MemeMaker", "Memory", "MemoryJar", "MemoryLane", "MentorMatch", "MentorNotes", "MicroChallenge",
    "MicroChallenges", "MoodDrop", "MoodWeather", "MoodboardPins", "Motion", "MutedAndBlocked", "MyCode", "MyData", "MyReceipt", "MyReceipts", "Nearby",
    "NeighbourNod", "NewChat", "NewLoop", "NewPost", "NightQuestion", "Nominee", "Notifications", "OfficeHours", "Onboarding", "Orbit", "OrgInvites", "Outbox",
    "PackingKits", "Pacts", "PageView", "Wallet", "PaymentResult", "Payments", "Payout", "PayoutDetails", "Personas", "PetCorner", "PetCornerPet", "PetPlan", "PhoneAccounts", "PhotoPrompt",
    "OldMoods", "PlaceNoteDrop", "PlanBoard", "PlaylistPins", "PollOfPlans", "PostArchive", "PostDetail", "PosterMaker", "PrivacyCheckup", "PrivacyDashboard",
    "ProductView", "Profile", "Props", "PublicGroups", "Purchases", "QrJoin", "QuietReply", "ReachWindows", "ReadLaterShelf", "Recall", "RecipeBox",
    "RecipeDetail", "RecipeSwap", "RefundRequests", "RegionalHoods", "ReleaseGate", "RemindThem", "RemixRelayChain", "RemixRelays", "RemovalRequests",
    "ResearchNotes", "RideRota", "Rooms", "Saathi", "SafeArrival", "SafeSearch", "SaveStack", "Saved", "Scheduled", "ScreenProtection", "Search",
    "SecretSanta", "SecurityCenter", "ServiceStatus", "Settings", "SettingsHub", "ShareToChat", "SharedBudget", "SharedNotesPad", "ShoutoutSwap",
    "SignIn", "SilentCheck", "SkillSwapBoard", "SnapView", "Spaces", "Sparks", "SpeakUp", "SpotlightWall", "Starred", "Stash", "StatusCompose",
    "StatusView", "StreakGarden", "StudioFx", "StudioHub", "StudyNoteView", "StudyNotesExchange", "StudySprint", "Subscription", "SunriseNotes",
    "SupportTicket", "ThankYouStories", "ThrowbackThursday", "TimeLockPolls", "TimeZoneBoard", "Today", "TongueSwap", "TownRoom", "Towns", "TripPlanner",
    "Trust", "TwoFactor", "TwoTruthsGame", "TwoTruthsRound", "Vault", "VaultTab", "VibeMeter", "VibeSafe", "VibeSwap", "Vibes", "VideoTimeline",
    "VoteToPin", "WakeUpBuddy", "WanderList", "WanderListEdit", "WanderLists", "WatchParty", "WatchQueue", "Wellbeing", "WishShelf", "Work", "WorkWithMe",
    "WorkoutPair", "BusinessHome", "CreatorPlan", "Trip", "Trips", "Applicants", "MyApplications", "MyMeetings", "OrgEnquiries", "ProProfile", "ProVerify",      # hiring, meetings and companies (screens/Jobs.tsx, screens/pro)
    "MyAvatar", "KolamMaker", "BeatMaker", "GameMaker", "StreetIssues", "TownWall",      # engines (vibeloop9, 26 Dec)
    "HandWrite", "NearChat", "LiveWall", "KnowIt", "PoseCoach", "StarMap", "CalmSounds", "MathSteps", "SwaraTutor", "StudyDecks", "MakeSpace", "PhotoColours", "MistMap", "SoundAlert", "SpinMake", "EditedSigns", "PictureWords",
    "RjiAds",      # pushOpen.ts ROUTE_ALIAS: opens BusinessCampaign
    "CreatorRewards", "RjiAi", "RjiInbox", "RjiTasks", "RjiShield", "RjiStudio", "RjiSupport", "RjiRules", "RjiIntegrations", "RjiPlans", "RjiSettings", "RjiWrite", "RjiPhone", "RjiVision", "RjiTeam", "RjiLearn", "RjiTools", "RajiPictures",      # R192 RAJI screens (mobile/src/navigation/routes.ts; registered behind features.rji)
}

# Routes the server writes that the app has no screen for at R114. The d6db847e6 port does not touch them (outside its scope);
# they are listed so this test still guards every other route. Drop a name once the app registers it or the server stops writing it.
KNOWN_MISSING = {
    "Calls", "Town", "Internships",      # chat_notice: the app opens CallLog and Towns (pushOpen.ts ROUTE_ALIAS); internships have no screen, the notice says it all
    "Notes", "Planner",                  # opened as MyPlans
         # vibeloop10 RAJI (features.rji OFF): the app screens are built in worktree vl-rji, not yet folded; remove when App.tsx registers them
    "AdminLawful",      # lawful_requests.py: a staff-only security notice (owner, security_admin); staff work in the web admin
    "Admin",            # staff notices (payouts, pay_orders, makerchecker, routes_recon, disputes): staff work in the web admin
    "Chat",             # routes_ad_creatives.py reply (the app's screen is ChatRoom)
    "AdminLawful",   # R192: pushOpen.ts ROUTE_ALIAS opens AdminLawful as Notifications (staff/web) and RjiAds as BusinessCampaign (the advertiser's own campaign)
}

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
PAT2 = re.compile(r'\bchat_notice\(.*?, "([A-Z][A-Za-z]+)"(?:, \{|\))')      # chat_notice(db, who, kind, title, body, "Route", {...})
PAT = re.compile(r'\broute\s*=\s*"([A-Za-z0-9_]+)"|"route"\s*:\s*"([A-Za-z0-9_]+)"')


PAT3 = re.compile(r'\btell\(db, .*?"(Shop[A-Za-z]+)"')      # shop_base.tell(db, who, title, body, "Route", id)


def used_routes() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for f in sorted(APP.rglob("*.py")):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for m in PAT3.finditer(line): out.setdefault(m.group(1), []).append(f"{f.relative_to(APP)}:{i}")
            for m in PAT2.finditer(line): out.setdefault(m.group(1), []).append(f"{f.relative_to(APP)}:{i}")
            for m in PAT.finditer(line): out.setdefault(m.group(1) or m.group(2), []).append(f"{f.relative_to(APP)}:{i}")
    return out


def test_every_notice_route_is_a_screen_of_the_app():
    bad = {r: w for r, w in used_routes().items() if r not in APP_ROUTES and r not in KNOWN_MISSING}
    assert not bad, f"routes the app does not register: {bad}"


def test_known_missing_are_really_missing():
    assert not (KNOWN_MISSING & APP_ROUTES)
