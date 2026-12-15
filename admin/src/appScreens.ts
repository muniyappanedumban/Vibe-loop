// R160: every stack screen of the phone app (mobile/src/navigation/routes.ts), so staff can switch any of them per layer.
// test/appScreens.test.ts keeps this list equal to the app's. ESSENTIAL: account, safety, law and money-owed screens; the server
// refuses to switch them off (backend/app/screen_rules.py) and the app keeps them reachable.
export const APP_SCREENS: string[] = [
  'AccountActivity', 'AccountStanding', 'Accounts', 'AdPreferences', 'AffiliateLinks', 'AppPin', 'Archive', 'AskBox', 'Assessments', 'AudienceGrowth', 'Audio',
  'BackstagePass', 'BirthdayBuddy', 'BizApiPeople', 'BlinkArchive', 'Blog', 'BookNook', 'Boosts', 'BubbleMojiGallery', 'BucketBoard', 'Business', 'BusinessCustomers', 'BusinessHub', 'BusinessNumbers', 'BusinessReviews', 'BusinessSetup', 'BusinessBilling', 'RentVehicles', 'ShopVehicles',
  'BusinessCampaignNew', 'BusinessLeads', 'Call', 'CallLog', 'Capsules', 'CashFlow', 'ChangeHandle', 'ChangePassword', 'ChatGamesList', 'ChatMe',
  'ChatMedia', 'ChatRoom', 'ChatSearch', 'ChatSecurity', 'ChatThread', 'Chats', 'CheckInCircle', 'ChoreRotation', 'CollabCanvas', 'Comments',
  'Compare', 'CompareProduct', 'ComplimentCards', 'ConfessionBox', 'ContentHub', 'Copilot', 'Copyright', 'CopyrightReport', 'CountdownTogether',
  'Create', 'CreateHub', 'CreateTown', 'CreatorGrowth', 'CreatorHub', 'CreatorInsights', 'CreatorMilestones', 'CreatorPollsBoard', 'CreatorProfile',
  'CuriousCorner', 'DailyDoodlePrompt', 'DailySpark', 'DecisionDice', 'DeleteAccount', 'Devices', 'Drafts', 'DualCamera', 'DuoFeed', 'TrialVideos', 'HushOldImport', 'HushOldChat', 'Earnings', 'EditPost',
  'EditProfile', 'Editor', 'EmergencyCard', 'EmergencyInfo', 'Emoji', 'EventCountdowns', 'ExpenseCards', 'Explore', 'FanMissions', 'FanReact',
  'Features', 'FindByNumber', 'FitCheck', 'FollowRequests', 'Friends', 'GameAntakshari', 'GameAshta', 'GameBadminton', 'GameBoat', 'GameCarrom',
  'GameCarromTarget', 'GameChess', 'GameChowka', 'GameColours', 'GameConsole', 'GameCricket', 'GameDots', 'GameDraw', 'GameDuel', 'GameEmoji',
  'GameFiveStones', 'GameFootball', 'GameFootballMatch', 'GameGilli', 'GameGrid', 'GameGuess', 'GameKabaddi', 'GameKancha', 'GameKhoKho',
  'GameLagori', 'GameLattu', 'GameLudo', 'GameMaze', 'GameMemory', 'GameNondi', 'GamePallanguzhi', 'GamePlane', 'GamePocketCarrom', 'GameQuiz',
  'GameReaction', 'GameRiddles', 'GameSnakes', 'GameThisOrThat', 'GameVolleyball', 'GameWordChain', 'GamesHub', 'GiftPool', 'GlowExtras', 'GlowMessages',
  'GoalLadder', 'GratitudeJar', 'GratitudeRound', 'GroupAnniversary', 'GroupCall', 'Growth', 'GuardianConsent', 'GuideList', 'HabitBuddies',
  'HeldComments', 'HiddenGems', 'Highlights', 'Home', 'HoodEvents', 'HotTakeDuels', 'HouseRules', 'HushAbout', 'HushArchive', 'HushBlocked',
  'HushCalls', 'HushCatchUp', 'HushChatStreak', 'HushChats', 'HushDeadlinePolls', 'HushExtras', 'HushGroupRoles', 'HushNightOwl',
  'HushNotifications', 'HushPerson', 'WhoFindsMe', 'WhatOthersSee', 'HushPrivacy', 'HushProfile', 'HushSecurity', 'HushSettings', 'HushShopList', 'HushStorage', 'HushTab', 'HushVault',
  'HushVoiceNoteNotes', 'IconKit', 'KindnessStreak', 'Kudos', 'LanguageRegion', 'Learn', 'LendAHand', 'LendLog', 'Library', 'LifeReel', 'Live',
  'LiveCamera', 'LocalDealsBoard', 'LocalPulse', 'LockPost', 'LoopDetail', 'Loops', 'LostFoundBoard', 'LoveTrail', 'MeetingNotes', 'MeetupBoard', 'Memory',
  'MemoryJar', 'MemoryLane', 'MentorMatch', 'MicroChallenges', 'MoodDrop', 'MoodSettings', 'MoodWeather', 'MoodboardPins', 'Motion', 'MyAccess',
  'MyCode', 'MyData', 'MyPlans', 'MyReceipts', 'MyTrust', 'MyTrustAsk', 'MyTrustDoc', 'Nearby', 'NeighbourNod', 'NewChat', 'NewLoop', 'NewPost',
  'NightQuestion', 'Nominee', 'Notifications', 'OfficeHours', 'Onboarding', 'Orbit', 'OrgInvites', 'Outbox', 'PackingKits', 'Pacts', 'PageView',
  'Passkeys', 'Payout', 'PayoutDetails', 'Personas', 'PetCorner', 'PhotoPrompt', 'PlaceBlinks', 'PlaceNoteDrop', 'PlanBoard', 'PlaylistPins',
  'PollOfPlans', 'PrivacyDashboard', 'ProductView', 'Profile', 'ProfileTools', 'Props', 'PublicGroups', 'QuietReply', 'ReachWindows', 'ReadLaterShelf', 'RecipeBox',
  'RecipeSwap', 'ReleaseGate', 'RemindThem', 'RemixRelays', 'RideRota', 'RjiAds', 'RjiAi', 'RjiCreate', 'RjiInbox', 'RjiIntegrations', 'RjiOutreach', 'RjiPanel', 'RajiBusiness', 'RajiTalk', 'RjiPlans', 'RjiRules', 'RjiSettings', 'RjiShield', 'RjiStudio', 'RjiSupport', 'RjiTasks', 'RjiWrite', 'Saathi', 'SafeArrival', 'SaveStack', 'ScreenProtection', 'Search',
  'SecretSanta', 'SecurityCenter', 'Settings', 'SettingsHub', 'ShareToChat', 'SharedBudget', 'SharedNotesPad', 'ShoutoutSwap', 'SignIn',
  'SilentCheck', 'SkillSwapBoard', 'SnapView', 'Sparks', 'SpeakUp', 'Spotlight', 'Constellation', 'VibeArchive', 'VibeCapsules', 'VibeFlow', 'VibeSphere', 'VibeCircle', 'VibeBridge', 'VibeStage', 'VibeId', 'VibeTrace', 'SpotlightWall', 'Starred', 'Stash', 'StatusCompose', 'StatusView',
  'StreakGarden', 'StudioTools', 'StudyNotesExchange', 'StudySprint', 'SunriseNotes', 'ThankYouStories', 'ThrowbackThursday', 'TimeLockPolls',
  'TimeZoneBoard', 'TongueSwap', 'TownRoom', 'Towns', 'TravelGuide', 'TravelList', 'TravelSettings', 'TripPlanner', 'Trips', 'Trust', 'TwoFactor', 'YourActivity', 'ElderMode',
  'TwoTruthsGame', 'Vault', 'VibeMeter', 'VibePulse', 'VibeSwap', 'Vibes', 'VideoTimeline', 'VoteToPin', 'WakeUpBuddy', 'Wallet', 'WanderLists',
  'WatchQueue', 'Wellbeing', 'WishShelf', 'WorkoutPair',
  'HushPerson', 'WhatOthersSee', 'WhoFindsMe', 'InviteLink', 'MyDay', 'MyDayActivities', 'MyDayActivity', 'MyDayCalendar', 'MyDayFood', 'MyDayHabits', 'MyDayMove', 'MyDayPlanner', 'MyDayQuick', 'MyDayRecipes', 'MyDayReminders', 'MyDaySleep', 'MyDayVibe', 'MyDayWorkouts', 'MyDayYoga', 'SoundSettings', 'PlayerSettings', 'PhoneVideos'
];
export const ESSENTIAL_SCREENS: string[] = [
  'Account', 'AccountActivity', 'AccountStanding', 'Accounts', 'AdPreferences', 'AppPin', 'BackstagePass', 'BusinessBilling', 'CashFlow', 'ChangePassword',
  'ChatSecurity', 'Copyright', 'CopyrightReport', 'DeleteAccount', 'Devices', 'Earnings', 'EmergencyInfo', 'FollowList', 'GuardianConsent', 'HeldComments',
  'HushBlocked', 'HushPrivacy', 'MeSections', 'MutedAndBlocked', 'MyData', 'MyReceipts', 'Nominee', 'Onboarding', 'Passkeys', 'PaymentResult',
  'Payments', 'PayoutDetails', 'Payouts', 'Privacy', 'PrivacyDashboard', 'Props', 'Security', 'Settings', 'SettingsHub', 'SignIn',
  'SpeakUp', 'SupportTickets', 'TwoFactor', 'Wallet', 'Wellbeing',
];
