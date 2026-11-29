# Pull-to-refresh register (generated: node mobile/scripts/check-refresh.mjs --table)

NEEDS (has text input): must be wired so a refresh reloads data without touching typed text. 'Reads' counts GETs in the component only; store-fed screens show 0. EXEMPT needs a written reason in scripts/refresh-exempt.json.

| Screen | Container | Reads | Inputs | Loaders found | State | Reason |
|---|---|---|---|---|---|---|
| chat/GifPicker.tsx#GifPicker | ScrollView | 1 | 1 | load | NEEDS (has text input) |  |
| chat/screens/CallLinks.tsx#CallLinkOpen | CScreen | 1 | 0 |  | NEEDS |  |
| chat/screens/CallLinks.tsx#CallLinks | CScreen | 1 | 0 | load | NEEDS |  |
| chat/screens/Channels.tsx#Channel | CScreen | 3 | 1 | load | NEEDS (has text input) |  |
| chat/screens/Channels.tsx#Channels | CScreen | 2 | 3 | load | NEEDS (has text input) |  |
| chat/screens/Channels.tsx#Off | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/ChatBackup.tsx#ChatBackup | CScreen | 0 | 3 |  | NEEDS (has text input) |  |
| chat/screens/ChatMedia.tsx#ChatMedia | CScreen | 0 | 0 | load | NEEDS |  |
| chat/screens/Chats.tsx#ChatList | CScreen | 3 | 0 | chat.loadAll, chat.refreshConvs | HAS |  |
| chat/screens/Chats.tsx#ChatRoom | CScreen | 6 | 3 | chat.ensure, chat.openConv, chat.refreshConvs, chat.openSnap | NEEDS (has text input) |  |
| chat/screens/Chats.tsx#ChatSearch | CScreen | 0 | 1 |  | NEEDS (has text input) |  |
| chat/screens/Chats.tsx#LockGate | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/Chats.tsx#NewChat | CScreen | 2 | 2 | chat.ensure, chat.loadAll | NEEDS (has text input) |  |
| chat/screens/Chats.tsx#ShareToChat | CScreen | 1 | 1 | chat.loadAll | NEEDS (has text input) |  |
| chat/screens/Chats.tsx#SignInNeeded | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/Chats.tsx#Starred | CScreen | 2 | 0 | chat.ensure, chat.openConv | NEEDS |  |
| chat/screens/GroupCall.tsx#GroupCall | ScrollView | 1 | 1 |  | NEEDS (has text input) |  |
| chat/screens/GroupInfo.tsx#GroupInfo | CScreen | 3 | 2 | load, chat.loadAll | NEEDS (has text input) |  |
| chat/screens/GroupInfo.tsx#JoinCode | CScreen | 1 | 2 | chat.loadAll | NEEDS (has text input) |  |
| chat/screens/GroupInvites.tsx#GroupInvites | CScreen | 1 | 0 | load | NEEDS |  |
| chat/screens/HushSettings.tsx#HushAbout | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/HushSettings.tsx#HushArchive | CScreen | 1 | 0 | load | NEEDS |  |
| chat/screens/HushSettings.tsx#HushBlocked | CScreen | 1 | 0 | load | NEEDS |  |
| chat/screens/HushSettings.tsx#HushCalls | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/HushSettings.tsx#HushChats | CScreen | 2 | 0 | chat.loadAll | NEEDS |  |
| chat/screens/HushSettings.tsx#HushNotifications | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/HushSettings.tsx#HushPrivacy | CScreen | 1 | 0 |  | NEEDS |  |
| chat/screens/HushSettings.tsx#HushProfile | CScreen | 0 | 2 |  | NEEDS (has text input) |  |
| chat/screens/HushSettings.tsx#HushSecurity | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/HushSettings.tsx#HushSettings | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/HushSettings.tsx#HushStorage | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/HushSettings.tsx#Loading | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/HushSettings.tsx#Off | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/Me.tsx#Accounts | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/Me.tsx#BubbleMojiGallery | FlatList | 0 | 0 |  | NEEDS |  |
| chat/screens/Me.tsx#ChangeHandle | CScreen | 1 | 1 |  | NEEDS (has text input) |  |
| chat/screens/Me.tsx#ChatMe | CScreen | 1 | 2 | chat.loadAll | NEEDS (has text input) |  |
| chat/screens/Me.tsx#ChatSecurity | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/Me.tsx#LanguageRegion | CScreen | 0 | 1 |  | NEEDS (has text input) |  |
| chat/screens/Parity.tsx#CallLog | CScreen | 1 | 0 |  | NEEDS |  |
| chat/screens/Parity.tsx#FollowRequests | CScreen | 1 | 0 | load | NEEDS |  |
| chat/screens/Parity.tsx#LiveCamera | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/People.tsx#CreateTown | CScreen | 0 | 2 |  | NEEDS (has text input) |  |
| chat/screens/People.tsx#Friends | CScreen | 1 | 1 | chat.loadFriends | HAS |  |
| chat/screens/People.tsx#MyCode | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/People.tsx#StatusCompose | CScreen | 1 | 2 | chat.loadFriends | NEEDS (has text input) |  |
| chat/screens/People.tsx#StatusView | CScreen | 2 | 1 | chat.ensure | NEEDS (has text input) |  |
| chat/screens/People.tsx#TownRoom | CScreen | 1 | 3 | chat.ensure | NEEDS (has text input) |  |
| chat/screens/People.tsx#Towns | CScreen | 1 | 1 | chat.loadTowns | HAS |  |
| chat/screens/People.tsx#Vibes | CScreen | 1 | 0 | chat.loadStatuses | HAS |  |
| chat/screens/PrivacyCheckup.tsx#PrivacyCheckup | CScreen | 5 | 0 | load | NEEDS |  |
| chat/screens/QrJoin.tsx#QrJoin | CScreen | 2 | 2 | chat.loadAll | NEEDS (has text input) |  |
| chat/screens/RegionalHoods.tsx#RegionalHoods | CScreen | 2 | 1 | load | NEEDS (has text input) |  |
| chat/ui.tsx#CScreen | ScrollView | 0 | 0 |  | HAS |  |
| chat/vault.tsx#HushVault | CScreen | 0 | 0 |  | NEEDS |  |
| components/AnnouncementHost.tsx#AnnouncementHost | ScrollView | 0 | 0 |  | NEEDS |  |
| components/BlinkStickers.tsx#BlinkStickersEditScreen | Screen | 2 | 5 | load | NEEDS (has text input) |  |
| components/Blueprint.tsx#BlueprintScreen | Screen | 0 | 0 |  | NEEDS |  |
| components/ConsentGate.tsx#ConsentGate | ScrollView | 0 | 0 |  | NEEDS |  |
| components/LocationPicker.tsx#LocationPicker | ScrollView | 2 | 1 |  | NEEDS (has text input) |  |
| components/ReactionSheet.tsx#ReactionSheet | FlatList | 0 | 1 |  | NEEDS (has text input) |  |
| components/RouteGuard.tsx#MissingParam | Screen | 0 | 0 |  | NEEDS |  |
| components/UI.tsx#Screen | ScrollView | 0 | 0 |  | HAS |  |
| screens/Account.tsx#AccountRecovery | Screen | 0 | 3 |  | NEEDS (has text input) |  |
| screens/Account.tsx#ChangeEmail | Screen | 0 | 4 |  | NEEDS (has text input) |  |
| screens/AccountMode.tsx#AccountMode | Screen | 1 | 1 | load | NEEDS (has text input) |  |
| screens/Addons.tsx#Capsules | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/Addons.tsx#DailySpark | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/Addons.tsx#GlowExtras | Screen | 0 | 0 |  | NEEDS |  |
| screens/Addons.tsx#HushExtras | Screen | 0 | 0 |  | NEEDS |  |
| screens/Addons.tsx#HushTab | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/Addons.tsx#Kudos | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/Addons.tsx#Pacts | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/Addons.tsx#SafeArrival | Screen | 2 | 1 | useLoad | NEEDS (has text input) |  |
| screens/AddPhone.tsx#AddPhone | Screen | 1 | 1 |  | NEEDS (has text input) |  |
| screens/AdPreferences.tsx#AdPreferences | Screen | 1 | 0 | load | NEEDS |  |
| screens/AskOrShare.tsx#AskOrShare | Screen | 0 | 2 |  | NEEDS (has text input) |  |
| screens/AudioStudio.tsx#AudioStudio | Screen | 0 | 0 |  | NEEDS |  |
| screens/Boost.tsx#BoostCreate | Screen | 1 | 1 |  | NEEDS (has text input) |  |
| screens/Boost.tsx#BoostDetail | Screen | 1 | 0 | load | NEEDS |  |
| screens/Boost.tsx#Boosts | Screen | 1 | 0 | load | NEEDS |  |
| screens/BrandEnquiry.tsx#BrandEnquiries | Screen | 3 | 1 | load | NEEDS (has text input) |  |
| screens/BrandEnquiry.tsx#WorkWithMe | Screen | 1 | 3 | load | NEEDS (has text input) |  |
| screens/Business.tsx#Business | Screen | 2 | 6 | useLoad | NEEDS (has text input) |  |
| screens/Business.tsx#BusinessBilling | Screen | 3 | 5 | useLoad | NEEDS (has text input) |  |
| screens/Business.tsx#BusinessCampaign | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/Business.tsx#BusinessCampaignNew | Screen | 4 | 7 | useLoad | NEEDS (has text input) |  |
| screens/Business.tsx#BusinessLeads | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/Catalog.tsx#Features | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Chains.tsx#BlinkChainScreen | Screen | 1 | 0 |  | NEEDS |  |
| screens/Chains.tsx#Personas | Screen | 1 | 2 |  | NEEDS (has text input) |  |
| screens/Chains.tsx#WatchPartyScreen | Screen | 1 | 0 |  | NEEDS |  |
| screens/CollabRequests.tsx#CollabRequests | Screen | 1 | 0 | load | NEEDS |  |
| screens/Connect.tsx#Search | Screen | 6 | 1 | loadHist | NEEDS (has text input) |  |
| screens/Consents.tsx#Consents | Screen | 0 | 0 |  | NEEDS |  |
| screens/Create.tsx#Copilot | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Create.tsx#CreateHub | Screen | 0 | 0 |  | NEEDS |  |
| screens/Create.tsx#Editor | Screen | 0 | 0 |  | NEEDS |  |
| screens/CreatorHub.tsx#CreatorHub | Screen | 0 | 0 |  | NEEDS |  |
| screens/CreatorTools.tsx#CreatorTools | Screen | 8 | 1 |  | NEEDS (has text input) |  |
| screens/CreatorTools.tsx#RemovalRequests | Screen | 1 | 0 | load | NEEDS |  |
| screens/CreatorTools.tsx#ResearchNotes | Screen | 1 | 3 | load | NEEDS (has text input) |  |
| screens/DeviceSignIn.tsx#DeviceApprovals | Screen | 1 | 0 | load | NEEDS |  |
| screens/DeviceSignIn.tsx#DeviceCode | Screen | 0 | 0 | load | NEEDS |  |
| screens/Discover.tsx#Explore | Screen | 1 | 0 | loadTrends | HAS |  |
| screens/Dpdp.tsx#GuardianConsent | Screen | 1 | 3 | load | NEEDS (has text input) |  |
| screens/Dpdp.tsx#Nominee | Screen | 1 | 3 | load | NEEDS (has text input) |  |
| screens/Drafts.tsx#Drafts | Screen | 0 | 0 | load | NEEDS |  |
| screens/Duet.tsx#Duet | Screen | 1 | 1 |  | NEEDS (has text input) |  |
| screens/Duet.tsx#DuetSettings | Screen | 0 | 0 |  | NEEDS |  |
| screens/Earn.tsx#EarnDashboard | Screen | 2 | 0 | load | NEEDS |  |
| screens/EditProfile.tsx#EditProfile | Screen | 1 | 5 | chat.loadAll | NEEDS (has text input) |  |
| screens/Extras.tsx#Emoji | FlatList | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Extras.tsx#Growth | Screen | 0 | 0 |  | NEEDS |  |
| screens/Extras.tsx#SettingsHub | Screen | 0 | 0 |  | NEEDS |  |
| screens/Extras.tsx#Trust | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/extras/B10.tsx#ComplimentCards | Screen | 2 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B10.tsx#ComplimentShelf | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B10.tsx#CreatorPollsBoard | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B10.tsx#CreatorPollsOf | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B10.tsx#EventCountdowns | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B10.tsx#NeighbourNod | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B10.tsx#RemixRelayChain | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B10.tsx#RemixRelays | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B10.tsx#SunriseNotes | Screen | 2 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B11.tsx#BucketBoard | Screen | 2 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B11.tsx#BucketBoardPerson | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B11.tsx#PlaylistPins | Screen | 1 | 4 | useLoad | NEEDS (has text input) |  |
| screens/extras/B11.tsx#ShoutoutSwap | Screen | 2 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B11.tsx#ThrowbackThursday | Screen | 2 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B11.tsx#TwoTruthsGame | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B11.tsx#TwoTruthsRound | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B11.tsx#VibeSwap | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B12.tsx#CreatorMilestone | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B12.tsx#CreatorMilestones | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B12.tsx#DailyDoodlePrompt | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B12.tsx#FitCheck | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B12.tsx#FitCheckPost | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B12.tsx#LocalDealsBoard | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B12.tsx#PetCorner | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B12.tsx#PetCornerPet | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B12.tsx#StudyNotesExchange | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B12.tsx#StudyNoteView | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B13.tsx#CuriousCorner | Screen | 2 | 4 | useLoad | NEEDS (has text input) |  |
| screens/extras/B13.tsx#CuriousQuestion | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B13.tsx#LendAHand | Screen | 1 | 5 | useLoad | NEEDS (has text input) |  |
| screens/extras/B13.tsx#LendAHandNeed | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B13.tsx#TongueSwap | Screen | 2 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B13.tsx#WanderList | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B13.tsx#WanderListEdit | Screen | 2 | 7 | loadGuide | NEEDS (has text input) |  |
| screens/extras/B13.tsx#WanderLists | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B14.tsx#HushChatStreak | Screen | 2 | 0 | useLoad | NEEDS |  |
| screens/extras/B14.tsx#HushDeadlinePolls | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B14.tsx#HushGroupRoles | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B14.tsx#HushNightOwl | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B14.tsx#HushShopList | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B14.tsx#HushVoiceNoteNotes | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B15.tsx#CountdownTogether | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B15.tsx#ExpenseCards | Screen | 2 | 3 | useLoad, reload | NEEDS (has text input) |  |
| screens/extras/B15.tsx#GratitudeRound | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B15.tsx#HouseRules | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B15.tsx#PlaceNoteDrop | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B15.tsx#WakeUpBuddy | Screen | 2 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B16.tsx#LostFoundBoard | Screen | 1 | 4 | useLoad | NEEDS (has text input) |  |
| screens/extras/B16.tsx#MoodWeather | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B16.tsx#NightQuestion | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B16.tsx#PackingKits | Screen | 2 | 4 | useLoad | NEEDS (has text input) |  |
| screens/extras/B16.tsx#RecipeSwap | Screen | 4 | 7 | useLoad, loadBox, loadShelf | NEEDS (has text input) |  |
| screens/extras/B16.tsx#WorkoutPair | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B17.tsx#GroupAnniversary | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B17.tsx#PollOfPlans | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B17.tsx#SharedNotesPad | Screen | 1 | 1 | load | NEEDS (has text input) |  |
| screens/extras/B17.tsx#SilentCheck | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B2.tsx#GratitudeJar | Screen | 2 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B2.tsx#HotTakeDuel | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B2.tsx#HotTakeDuels | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B2.tsx#MicroChallenge | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B2.tsx#MicroChallenges | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B2.tsx#SpotlightWall | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B2.tsx#StreakGarden | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B2.tsx#VibeMeter | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B3.tsx#AskBoxOf | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B3.tsx#AskInbox | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B3.tsx#GoalLadder | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B3.tsx#LocalPulse | Screen | 2 | 2 | useLoad, refresh | NEEDS (has text input) |  |
| screens/extras/B3.tsx#MemoryLane | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B3.tsx#SkillSwapBoard | Screen | 3 | 3 | useLoad, refresh | NEEDS (has text input) |  |
| screens/extras/B3.tsx#WishShelf | Screen | 2 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B4.tsx#BookNook | Screen | 2 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B4.tsx#HiddenGems | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B4.tsx#MeetupBoard | Screen | 1 | 4 | useLoad | NEEDS (has text input) |  |
| screens/extras/B4.tsx#MentorMatch | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B4.tsx#MentorNotes | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B4.tsx#PhotoPrompt | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B4.tsx#RecipeBox | Screen | 1 | 6 | useLoad | NEEDS (has text input) |  |
| screens/extras/B4.tsx#RecipeDetail | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/extras/B5.tsx#CollabCanvas | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B5.tsx#FanMissions | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B5.tsx#MoodboardPins | Screen | 2 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B5.tsx#OfficeHours | Screen | 2 | 1 | useLoad, loadHost | NEEDS (has text input) |  |
| screens/extras/B5.tsx#ThankYouStories | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B5.tsx#TimeLockPolls | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B6.tsx#BirthdayBuddy | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B6.tsx#CheckInCircle | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B6.tsx#DecisionDice | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B6.tsx#GiftPool | Screen | 1 | 4 | useLoad | NEEDS (has text input) |  |
| screens/extras/B6.tsx#PlanBoard | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B6.tsx#RideRota | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B7.tsx#ChoreRotation | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B7.tsx#HabitBuddies | Screen | 2 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B7.tsx#LendLog | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B7.tsx#Off | Screen | 0 | 0 |  | NEEDS |  |
| screens/extras/B7.tsx#SecretSanta | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/extras/B7.tsx#TripPlanner | Screen | 1 | 5 | useLoad | NEEDS (has text input) |  |
| screens/extras/B7.tsx#WatchQueue | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B8.tsx#EmergencyCard | Screen | 2 | 6 | useLoad | NEEDS (has text input) |  |
| screens/extras/B8.tsx#KindnessStreak | Screen | 2 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B8.tsx#MeetingNotes | Screen | 2 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B8.tsx#MemoryJar | Screen | 2 | 0 | useLoad | NEEDS |  |
| screens/extras/B8.tsx#QuietReply | Screen | 1 | 3 | reload | NEEDS (has text input) |  |
| screens/extras/B8.tsx#RemindThem | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B9.tsx#ConfessionBox | Screen | 2 | 2 | useLoad, loadBox | NEEDS (has text input) |  |
| screens/extras/B9.tsx#Off | Screen | 0 | 0 |  | NEEDS |  |
| screens/extras/B9.tsx#ReadLaterShelf | Screen | 1 | 3 | useLoad | NEEDS (has text input) |  |
| screens/extras/B9.tsx#SharedBudget | Screen | 1 | 4 | useLoad | NEEDS (has text input) |  |
| screens/extras/B9.tsx#StudySprint | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/extras/B9.tsx#TimeZoneBoard | Screen | 1 | 4 | useLoad | NEEDS (has text input) |  |
| screens/extras/B9.tsx#VoteToPin | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/FeedPrefs.tsx#FeedPrefs | Screen | 5 | 1 | load | NEEDS (has text input) |  |
| screens/FollowList.tsx#FollowList | Screen | 1 | 1 | load | NEEDS (has text input) |  |
| screens/GetStarted.tsx#GetStarted | Screen | 3 | 0 | load, loadSug | NEEDS |  |
| screens/Hub.tsx#Blog | Screen | 1 | 0 |  | NEEDS |  |
| screens/Hub.tsx#ContentHub | Screen | 2 | 0 |  | NEEDS |  |
| screens/Hub.tsx#CreatorProfile | Screen | 5 | 1 | load | NEEDS (has text input) |  |
| screens/Hub.tsx#HelpArticle | Screen | 1 | 0 | load | NEEDS |  |
| screens/Hub.tsx#PageView | Screen | 1 | 0 |  | NEEDS |  |
| screens/Hub.tsx#ProductView | Screen | 2 | 1 | load, loadProduct, loadAll | NEEDS (has text input) |  |
| screens/Hub.tsx#SpeakUp | Screen | 1 | 1 | loadMine | NEEDS (has text input) |  |
| screens/IconKitScreen.tsx#IconKitScreen | FlatList | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Insights.tsx#BlinkArchive | Screen | 1 | 1 | load | NEEDS (has text input) |  |
| screens/Insights.tsx#Copyright | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/Insights.tsx#CopyrightReport | Screen | 0 | 5 |  | NEEDS (has text input) |  |
| screens/Insights.tsx#CreatorInsights | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/Insights.tsx#Highlights | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/Insights.tsx#PrivacyDashboard | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/Insights.tsx#Wellbeing | Screen | 2 | 0 | useLoad | NEEDS |  |
| screens/JoinClips.tsx#JoinClips | Screen | 2 | 3 | loadSounds | NEEDS (has text input) |  |
| screens/Keepers.tsx#Vault | Screen | 0 | 0 |  | NEEDS |  |
| screens/LeadFormFill.tsx#LeadFormFill | Screen | 1 | 2 | load | NEEDS (has text input) |  |
| screens/LevelUp.tsx#Learn | Screen | 0 | 0 |  | NEEDS |  |
| screens/Library.tsx#Library | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Library.tsx#Memory | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/LifeReel.tsx#LifeReel | Screen | 2 | 0 | chat.ensure | NEEDS |  |
| screens/LiveLane.tsx#Live | Screen | 0 | 0 |  | NEEDS |  |
| screens/LiveRoom.tsx#LiveRoom | Screen | 1 | 1 |  | NEEDS (has text input) |  |
| screens/Loops.tsx#Archive | Screen | 0 | 0 |  | NEEDS |  |
| screens/Loops.tsx#FanReact | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Loops.tsx#LoopDetail | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Loops.tsx#LoopsScreen | Screen | 0 | 0 |  | NEEDS |  |
| screens/Loops.tsx#NewLoop | Screen | 0 | 2 |  | NEEDS (has text input) |  |
| screens/MemeMaker.tsx#MemeMaker | Screen | 0 | 2 |  | NEEDS (has text input) |  |
| screens/Micro.tsx#Comments | Screen | 1 | 1 | load, reload | NEEDS (has text input) |  |
| screens/Micro.tsx#LoveTrail | Screen | 1 | 0 | load | NEEDS |  |
| screens/Micro.tsx#MoodDrop | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Micro.tsx#SaveStack | Screen | 2 | 1 | load | NEEDS (has text input) |  |
| screens/Money.tsx#Profile | Screen | 4 | 0 | loadPosts, loadHl | HAS |  |
| screens/Money2.tsx#BackstagePass | Screen | 2 | 0 | load | NEEDS |  |
| screens/Money2.tsx#CashFlow | Screen | 1 | 0 |  | NEEDS |  |
| screens/Money2.tsx#Off | Screen | 0 | 0 |  | NEEDS |  |
| screens/Money2.tsx#Props | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Money2.tsx#Purchases | Screen | 1 | 0 | load | NEEDS |  |
| screens/Money2.tsx#RefundRequests | Screen | 1 | 1 | load | NEEDS (has text input) |  |
| screens/Money2.tsx#Stash | Screen | 1 | 3 | load | NEEDS (has text input) |  |
| screens/MutedAndBlocked.tsx#MutedAndBlocked | Screen | 1 | 0 | load | NEEDS |  |
| screens/Nearby.tsx#Nearby | Screen | 1 | 0 | load | NEEDS |  |
| screens/Onboarding.tsx#Onboarding | ScrollView | 0 | 0 |  | NEEDS |  |
| screens/Orbit.tsx#Orbit | Screen | 2 | 0 | load | NEEDS |  |
| screens/OutboxScreen.tsx#OutboxScreen | Screen | 0 | 0 |  | NEEDS |  |
| screens/Payments.tsx#PaymentResult | Screen | 1 | 0 | load | NEEDS |  |
| screens/Payments.tsx#Payments | Screen | 1 | 0 | load | NEEDS |  |
| screens/PayoutDetails.tsx#PayoutDetails | Screen | 1 | 6 | load | NEEDS (has text input) |  |
| screens/Payouts.tsx#Earnings | Screen | 0 | 0 |  | NEEDS |  |
| screens/Payouts.tsx#Payout | Screen | 1 | 1 |  | NEEDS (has text input) |  |
| screens/Payouts.tsx#ReleaseGate | Screen | 0 | 0 |  | NEEDS |  |
| screens/PostArchive.tsx#PostArchive | Screen | 1 | 0 | load | NEEDS |  |
| screens/PosterMaker.tsx#PosterMaker | Screen | 0 | 3 |  | NEEDS (has text input) |  |
| screens/PostMedia.tsx#EditPost | Screen | 1 | 1 |  | NEEDS (has text input) |  |
| screens/PostMedia.tsx#PostDetailScreen | Screen | 1 | 0 | load | NEEDS |  |
| screens/PostMedia.tsx#Scheduled | Screen | 1 | 0 | load | NEEDS |  |
| screens/Privacy.tsx#AccountStanding | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/Privacy.tsx#DeactivateAccount | Screen | 0 | 2 |  | NEEDS (has text input) |  |
| screens/Privacy.tsx#DeleteAccount | Screen | 1 | 1 | useLoad | NEEDS (has text input) |  |
| screens/Privacy.tsx#MyData | Screen | 1 | 0 |  | NEEDS |  |
| screens/Recall.tsx#Recall | Screen | 1 | 0 | load | NEEDS |  |
| screens/SafeSearch.tsx#SafeSearch | Screen | 1 | 0 | load | NEEDS |  |
| screens/Security.tsx#AccountActivity | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/Security.tsx#Devices | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/Security.tsx#SecurityCenter | Screen | 1 | 0 | useLoad | NEEDS |  |
| screens/Security.tsx#TwoFactor | Screen | 1 | 2 | useLoad | NEEDS (has text input) |  |
| screens/ServiceStatus.tsx#ServiceStatus | Screen | 1 | 0 | load | NEEDS |  |
| screens/SignIn.tsx#SignIn | Screen | 4 | 11 |  | NEEDS (has text input) |  |
| screens/Social.tsx#Home | Screen | 5 | 0 | loadMore, fetchTab | HAS |  |
| screens/Social.tsx#Motion | FlatList | 1 | 0 | load | HAS |  |
| screens/SocOriginals.tsx#Cheers | Screen | 1 | 1 | load | NEEDS (has text input) |  |
| screens/SocOriginals.tsx#ColorDay | Screen | 1 | 0 |  | NEEDS |  |
| screens/SocOriginals.tsx#Fame | Screen | 1 | 0 | load | NEEDS |  |
| screens/SocOriginals.tsx#First100 | Screen | 2 | 0 |  | NEEDS |  |
| screens/Studio.tsx#NewPost | Screen | 1 | 6 | loadDraft | NEEDS (has text input) |  |
| screens/StudioFx.tsx#StudioFx | Screen | 2 | 10 |  | NEEDS (has text input) |  |
| screens/StudioHub.tsx#StudioHub | Screen | 0 | 0 |  | NEEDS |  |
| screens/SupportTickets.tsx#ContactSupport | Screen | 0 | 2 |  | NEEDS (has text input) |  |
| screens/SupportTickets.tsx#SupportTicket | Screen | 1 | 1 | load | NEEDS (has text input) |  |
| screens/System.tsx#Notifications | Screen | 1 | 0 | loadOlder | HAS |  |
| screens/System.tsx#Settings | Screen | 0 | 0 |  | HAS |  |
