| Screen | Container | Reads | Inputs | Loaders found | State | Reason |
|---|---|---|---|---|---|---|
| chat/GifPicker.tsx#GifPicker | ScrollView | 1 | 1 | load | EXEMPT | pop-up search: reads on every change of the text |
| chat/screens/CallLinks.tsx#CallLinkOpen | CScreen | 2 | 0 |  | HAS |  |
| chat/screens/CallLinks.tsx#CallLinks | CScreen | 1 | 0 | fetchData, load | HAS |  |
| chat/screens/Channels.tsx#Channel | CScreen | 5 | 1 | load | HAS |  |
| chat/screens/Channels.tsx#Channels | CScreen | 4 | 3 | load | HAS |  |
| chat/screens/Channels.tsx#Off | CScreen | 0 | 0 |  | EXEMPT | shows no data, only that channels are switched off |
| chat/screens/ChatBackup.tsx#ChatBackup | CScreen | 0 | 3 |  | NEEDS (has text input) |  |
| chat/screens/ChatMedia.tsx#ChatMedia | CScreen | 0 | 0 | load | NEEDS |  |
| chat/screens/Chats.tsx#ChatList | CScreen | 3 | 0 | chat.loadAll, chat.refreshConvs | HAS |  |
| chat/screens/Chats.tsx#ChatRoom | CScreen | 8 | 3 | chat.ensure, chat.openConv, loadOlder, chat.loadOlder, chat.refreshConvs, chat.refreshMsg, chat.openSnap | HAS |  |
| chat/screens/Chats.tsx#ChatSearch | CScreen | 0 | 1 |  | NEEDS (has text input) |  |
| chat/screens/Chats.tsx#LockGate | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/Chats.tsx#NewChat | CScreen | 2 | 2 | chat.ensure, chat.loadAll | NEEDS (has text input) |  |
| chat/screens/Chats.tsx#ShareToChat | CScreen | 1 | 1 | chat.loadAll | NEEDS (has text input) |  |
| chat/screens/Chats.tsx#SignInNeeded | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/Chats.tsx#Starred | CScreen | 2 | 0 | chat.ensure, chat.openConv | NEEDS |  |
| chat/screens/GroupCall.tsx#GroupCall | ScrollView | 2 | 1 | loadRoom | NEEDS (has text input) |  |
| chat/screens/GroupInfo.tsx#GroupInfo | CScreen | 4 | 2 | load, chat.loadAll | HAS |  |
| chat/screens/GroupInfo.tsx#JoinCode | CScreen | 1 | 2 | chat.loadAll | NEEDS (has text input) |  |
| chat/screens/GroupInvites.tsx#GroupInvites | CScreen | 1 | 0 | fetchData, load | HAS |  |
| chat/screens/HushSettings.tsx#HushAbout | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/HushSettings.tsx#HushArchive | CScreen | 1 | 0 | fetchData, load | HAS |  |
| chat/screens/HushSettings.tsx#HushBlocked | CScreen | 1 | 0 | fetchData, load | HAS |  |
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
| chat/screens/Me.tsx#BubbleMojiGallery | FlatList | 0 | 0 |  | EXEMPT | pictures that are part of the app |
| chat/screens/Me.tsx#ChangeHandle | CScreen | 1 | 1 |  | NEEDS (has text input) |  |
| chat/screens/Me.tsx#ChatMe | CScreen | 1 | 2 | chat.loadAll | NEEDS (has text input) |  |
| chat/screens/Me.tsx#ChatSecurity | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/Me.tsx#LanguageRegion | CScreen | 0 | 1 |  | NEEDS (has text input) |  |
| chat/screens/Parity.tsx#CallLog | CScreen | 1 | 0 | fetchData | HAS |  |
| chat/screens/Parity.tsx#FollowRequests | CScreen | 1 | 0 | fetchData, load | HAS |  |
| chat/screens/Parity.tsx#LiveCamera | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/People.tsx#CreateTown | CScreen | 0 | 2 |  | NEEDS (has text input) |  |
| chat/screens/People.tsx#Friends | CScreen | 1 | 1 | chat.loadFriends | HAS |  |
| chat/screens/People.tsx#MyCode | CScreen | 0 | 0 |  | NEEDS |  |
| chat/screens/People.tsx#StatusCompose | CScreen | 1 | 2 | chat.loadFriends | NEEDS (has text input) |  |
| chat/screens/People.tsx#StatusView | CScreen | 2 | 1 | chat.ensure | NEEDS (has text input) |  |
| chat/screens/People.tsx#TownRoom | CScreen | 1 | 3 | chat.ensure | NEEDS (has text input) |  |
| chat/screens/People.tsx#Towns | CScreen | 1 | 1 | chat.loadTowns | HAS |  |
| chat/screens/People.tsx#Vibes | CScreen | 1 | 0 | chat.loadStatuses | HAS |  |
| chat/screens/PrivacyCheckup.tsx#PrivacyCheckup | CScreen | 10 | 0 | load | HAS |  |
| chat/screens/QrJoin.tsx#QrJoin | CScreen | 2 | 2 | chat.loadAll | EXEMPT | each read of a scanned code counts against the scan limit; it has its own "Scan another" |
| chat/screens/RegionalHoods.tsx#RegionalHoods | CScreen | 4 | 1 | load | HAS |  |
| chat/ui.tsx#CScreen | ScrollView | 0 | 0 |  | HAS |  |
| chat/vault.tsx#HushVault | CScreen | 0 | 0 |  | NEEDS |  |
| components/AnnouncementHost.tsx#AnnouncementHost | ScrollView | 0 | 0 |  | EXEMPT | pop-up with one announcement the app already loaded |
| components/BlinkStickers.tsx#BlinkStickersEditScreen | Screen | 3 | 5 | load | HAS |  |
| components/Blueprint.tsx#BlueprintScreen | Screen | 0 | 0 |  | NEEDS |  |
| components/ConsentGate.tsx#ConsentGate | ScrollView | 0 | 0 |  | EXEMPT | blocking agreement, loaded by the app; nothing to read again |
| components/LocationPicker.tsx#LocationPicker | ScrollView | 2 | 1 |  | EXEMPT | pop-up search: reads on every change of the text |
| components/ReactionSheet.tsx#ReactionSheet | FlatList | 0 | 1 |  | NEEDS (has text input) |  |
| components/RouteGuard.tsx#MissingParam | Screen | 0 | 0 |  | EXEMPT | shows no data, only that the link is incomplete |
| components/UI.tsx#Screen | ScrollView | 0 | 0 |  | HAS |  |
| screens/Account.tsx#AccountRecovery | Screen | 0 | 3 |  | EXEMPT | form: nothing from the server is shown |
| screens/Account.tsx#ChangeEmail | Screen | 0 | 4 |  | EXEMPT | form: nothing from the server is shown |
| screens/AccountMode.tsx#AccountMode | Screen | 2 | 1 | load | HAS |  |
| screens/Addons.tsx#Capsules | Screen | 1 | 2 | useLoad | HAS |  |
| screens/Addons.tsx#DailySpark | Screen | 1 | 1 | useLoad | HAS |  |
| screens/Addons.tsx#GlowExtras | Screen | 0 | 0 |  | NEEDS |  |
| screens/Addons.tsx#HushExtras | Screen | 0 | 0 |  | NEEDS |  |
| screens/Addons.tsx#HushTab | Screen | 1 | 2 | useLoad | HAS |  |
| screens/Addons.tsx#Kudos | Screen | 1 | 2 | useLoad | HAS |  |
| screens/Addons.tsx#Pacts | Screen | 1 | 3 | useLoad | HAS |  |
| screens/Addons.tsx#SafeArrival | Screen | 2 | 1 | useLoad | HAS |  |
| screens/AddPhone.tsx#AddPhone | Screen | 2 | 1 |  | HAS |  |
| screens/AdPreferences.tsx#AdPreferences | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/AskOrShare.tsx#AskOrShare | Screen | 0 | 2 |  | EXEMPT | form: nothing from the server is shown |
| screens/AudioStudio.tsx#AudioStudio | Screen | 0 | 0 |  | NEEDS |  |
| screens/Boost.tsx#BoostCreate | Screen | 1 | 1 |  | EXEMPT | form: the price is read again at every change of the budget |
| screens/Boost.tsx#BoostDetail | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/Boost.tsx#Boosts | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/BrandEnquiry.tsx#BrandEnquiries | Screen | 3 | 1 | fetchRows, load | HAS |  |
| screens/BrandEnquiry.tsx#WorkWithMe | Screen | 2 | 3 | load | HAS |  |
| screens/Business.tsx#Business | Screen | 2 | 6 | useLoad | HAS |  |
| screens/Business.tsx#BusinessBilling | Screen | 3 | 5 | useLoad | HAS |  |
| screens/Business.tsx#BusinessCampaign | Screen | 1 | 0 | useLoad | HAS |  |
| screens/Business.tsx#BusinessCampaignNew | Screen | 4 | 7 | useLoad | HAS |  |
| screens/Business.tsx#BusinessLeads | Screen | 1 | 0 | useLoad | HAS |  |
| screens/Catalog.tsx#Features | Screen | 0 | 1 |  | EXEMPT | a list that is part of the app |
| screens/Chains.tsx#BlinkChainScreen | Screen | 1 | 0 |  | EXEMPT | full-screen player: a pull would be a swipe in the middle of a frame, and it is read on opening |
| screens/Chains.tsx#Personas | Screen | 1 | 2 |  | NEEDS (has text input) |  |
| screens/Chains.tsx#WatchPartyScreen | Screen | 1 | 0 |  | NEEDS |  |
| screens/CollabRequests.tsx#CollabRequests | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/Connect.tsx#Search | Screen | 6 | 1 | loadHist | EXEMPT | search: reads at every change of the text; a read of results is also saved in the search history |
| screens/Consents.tsx#Consents | Screen | 1 | 0 |  | HAS |  |
| screens/Create.tsx#Copilot | Screen | 0 | 1 |  | EXEMPT | editor: works on this device only |
| screens/Create.tsx#CreateHub | Screen | 0 | 0 |  | NEEDS |  |
| screens/Create.tsx#Editor | Screen | 0 | 0 |  | EXEMPT | editor: works on this device only |
| screens/CreatorHub.tsx#CreatorHub | Screen | 0 | 0 |  | NEEDS |  |
| screens/CreatorTools.tsx#CreatorTools | Screen | 8 | 1 | load | HAS |  |
| screens/CreatorTools.tsx#RemovalRequests | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/CreatorTools.tsx#ResearchNotes | Screen | 1 | 3 | fetchData, load | HAS |  |
| screens/DeviceSignIn.tsx#DeviceApprovals | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/DeviceSignIn.tsx#DeviceCode | Screen | 0 | 0 | load | EXEMPT | a pull would make a new one-time code and end the one being typed on the other device |
| screens/Discover.tsx#Explore | Screen | 1 | 0 | loadTrends | HAS |  |
| screens/Dpdp.tsx#GuardianConsent | Screen | 2 | 3 | load | HAS |  |
| screens/Dpdp.tsx#Nominee | Screen | 2 | 3 | load | HAS |  |
| screens/Drafts.tsx#Drafts | Screen | 0 | 0 | load | HAS |  |
| screens/Duet.tsx#Duet | Screen | 2 | 1 |  | HAS |  |
| screens/Duet.tsx#DuetSettings | Screen | 0 | 0 |  | NEEDS |  |
| screens/Earn.tsx#EarnDashboard | Screen | 2 | 0 | load | NEEDS |  |
| screens/EditProfile.tsx#EditProfile | Screen | 1 | 6 | chat.loadAll | NEEDS (has text input) |  |
| screens/Extras.tsx#Emoji | FlatList | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Extras.tsx#Growth | Screen | 0 | 0 |  | NEEDS |  |
| screens/Extras.tsx#SettingsHub | Screen | 0 | 0 |  | NEEDS |  |
| screens/Extras.tsx#Trust | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/extras/B10.tsx#ComplimentCards | Screen | 2 | 1 | useLoad | HAS |  |
| screens/extras/B10.tsx#ComplimentShelf | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B10.tsx#CreatorPollsBoard | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B10.tsx#CreatorPollsOf | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B10.tsx#EventCountdowns | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B10.tsx#NeighbourNod | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B10.tsx#RemixRelayChain | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B10.tsx#RemixRelays | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B10.tsx#SunriseNotes | Screen | 2 | 2 | useLoad | HAS |  |
| screens/extras/B11.tsx#BucketBoard | Screen | 2 | 1 | useLoad | HAS |  |
| screens/extras/B11.tsx#BucketBoardPerson | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B11.tsx#PlaylistPins | Screen | 1 | 4 | useLoad | HAS |  |
| screens/extras/B11.tsx#ShoutoutSwap | Screen | 2 | 1 | useLoad | HAS |  |
| screens/extras/B11.tsx#ThrowbackThursday | Screen | 2 | 1 | useLoad | HAS |  |
| screens/extras/B11.tsx#TwoTruthsGame | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B11.tsx#TwoTruthsRound | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B11.tsx#VibeSwap | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B12.tsx#CreatorMilestone | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B12.tsx#CreatorMilestones | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B12.tsx#DailyDoodlePrompt | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B12.tsx#FitCheck | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B12.tsx#FitCheckPost | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B12.tsx#LocalDealsBoard | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B12.tsx#PetCorner | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B12.tsx#PetCornerPet | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B12.tsx#StudyNotesExchange | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B12.tsx#StudyNoteView | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B13.tsx#CuriousCorner | Screen | 2 | 4 | useLoad | HAS |  |
| screens/extras/B13.tsx#CuriousQuestion | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B13.tsx#LendAHand | Screen | 1 | 5 | useLoad | HAS |  |
| screens/extras/B13.tsx#LendAHandNeed | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B13.tsx#TongueSwap | Screen | 2 | 2 | useLoad | HAS |  |
| screens/extras/B13.tsx#WanderList | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B13.tsx#WanderListEdit | Screen | 2 | 7 | loadGuide | EXEMPT | form: a read would replace what is being written |
| screens/extras/B13.tsx#WanderLists | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B14.tsx#HushChatStreak | Screen | 2 | 0 | useLoad | HAS |  |
| screens/extras/B14.tsx#HushDeadlinePolls | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B14.tsx#HushGroupRoles | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B14.tsx#HushNightOwl | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B14.tsx#HushShopList | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B14.tsx#HushVoiceNoteNotes | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B15.tsx#CountdownTogether | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B15.tsx#ExpenseCards | Screen | 2 | 3 | useLoad, reload | HAS |  |
| screens/extras/B15.tsx#GratitudeRound | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B15.tsx#HouseRules | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B15.tsx#PlaceNoteDrop | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B15.tsx#WakeUpBuddy | Screen | 2 | 2 | useLoad | HAS |  |
| screens/extras/B16.tsx#LostFoundBoard | Screen | 1 | 4 | useLoad | HAS |  |
| screens/extras/B16.tsx#MoodWeather | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B16.tsx#NightQuestion | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B16.tsx#PackingKits | Screen | 2 | 4 | useLoad | HAS |  |
| screens/extras/B16.tsx#RecipeSwap | Screen | 4 | 7 | useLoad, loadBox, loadShelf | HAS |  |
| screens/extras/B16.tsx#WorkoutPair | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B17.tsx#GroupAnniversary | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B17.tsx#PollOfPlans | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B17.tsx#SharedNotesPad | Screen | 1 | 1 | load | NEEDS (has text input) |  |
| screens/extras/B17.tsx#SilentCheck | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B2.tsx#GratitudeJar | Screen | 2 | 1 | useLoad | HAS |  |
| screens/extras/B2.tsx#HotTakeDuel | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B2.tsx#HotTakeDuels | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B2.tsx#MicroChallenge | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B2.tsx#MicroChallenges | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B2.tsx#SpotlightWall | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B2.tsx#StreakGarden | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B2.tsx#VibeMeter | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B3.tsx#AskBoxOf | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B3.tsx#AskInbox | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B3.tsx#GoalLadder | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B3.tsx#LocalPulse | Screen | 2 | 2 | useLoad, refresh | HAS |  |
| screens/extras/B3.tsx#MemoryLane | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B3.tsx#SkillSwapBoard | Screen | 3 | 3 | useLoad, refresh | HAS |  |
| screens/extras/B3.tsx#WishShelf | Screen | 2 | 3 | useLoad | HAS |  |
| screens/extras/B4.tsx#BookNook | Screen | 2 | 3 | useLoad | HAS |  |
| screens/extras/B4.tsx#HiddenGems | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B4.tsx#MeetupBoard | Screen | 1 | 4 | useLoad | HAS |  |
| screens/extras/B4.tsx#MentorMatch | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B4.tsx#MentorNotes | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B4.tsx#PhotoPrompt | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B4.tsx#RecipeBox | Screen | 1 | 6 | useLoad | HAS |  |
| screens/extras/B4.tsx#RecipeDetail | Screen | 1 | 0 | useLoad | HAS |  |
| screens/extras/B5.tsx#CollabCanvas | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B5.tsx#FanMissions | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B5.tsx#MoodboardPins | Screen | 2 | 2 | useLoad | HAS |  |
| screens/extras/B5.tsx#OfficeHours | Screen | 2 | 1 | useLoad, loadHost | HAS |  |
| screens/extras/B5.tsx#ThankYouStories | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B5.tsx#TimeLockPolls | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B6.tsx#BirthdayBuddy | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B6.tsx#CheckInCircle | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B6.tsx#DecisionDice | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B6.tsx#GiftPool | Screen | 1 | 4 | useLoad | HAS |  |
| screens/extras/B6.tsx#PlanBoard | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B6.tsx#RideRota | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B7.tsx#ChoreRotation | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B7.tsx#HabitBuddies | Screen | 2 | 1 | useLoad | HAS |  |
| screens/extras/B7.tsx#LendLog | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B7.tsx#Off | Screen | 0 | 0 |  | EXEMPT | shows no data, only that it is switched off |
| screens/extras/B7.tsx#SecretSanta | Screen | 1 | 2 | useLoad | HAS |  |
| screens/extras/B7.tsx#TripPlanner | Screen | 1 | 5 | useLoad | HAS |  |
| screens/extras/B7.tsx#WatchQueue | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B8.tsx#EmergencyCard | Screen | 2 | 6 | useLoad | HAS |  |
| screens/extras/B8.tsx#KindnessStreak | Screen | 2 | 1 | useLoad | HAS |  |
| screens/extras/B8.tsx#MeetingNotes | Screen | 2 | 3 | useLoad | HAS |  |
| screens/extras/B8.tsx#MemoryJar | Screen | 2 | 0 | useLoad | HAS |  |
| screens/extras/B8.tsx#QuietReply | Screen | 1 | 3 | reload | NEEDS (has text input) |  |
| screens/extras/B8.tsx#RemindThem | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B9.tsx#ConfessionBox | Screen | 2 | 2 | useLoad, loadBox | HAS |  |
| screens/extras/B9.tsx#Off | Screen | 0 | 0 |  | EXEMPT | shows no data, only that it is switched off |
| screens/extras/B9.tsx#ReadLaterShelf | Screen | 1 | 3 | useLoad | HAS |  |
| screens/extras/B9.tsx#SharedBudget | Screen | 1 | 4 | useLoad | HAS |  |
| screens/extras/B9.tsx#StudySprint | Screen | 1 | 1 | useLoad | HAS |  |
| screens/extras/B9.tsx#TimeZoneBoard | Screen | 1 | 4 | useLoad | HAS |  |
| screens/extras/B9.tsx#VoteToPin | Screen | 1 | 1 | useLoad | HAS |  |
| screens/FeedPrefs.tsx#FeedPrefs | Screen | 9 | 1 | load | HAS |  |
| screens/FollowList.tsx#FollowList | Screen | 2 | 1 | load | HAS |  |
| screens/GetStarted.tsx#GetStarted | Screen | 3 | 0 | load, loadSug | EXEMPT | first steps: a read would replace what is being chosen |
| screens/Hub.tsx#Blog | Screen | 2 | 0 |  | HAS |  |
| screens/Hub.tsx#ContentHub | Screen | 2 | 0 | fetchData | HAS |  |
| screens/Hub.tsx#CreatorProfile | Screen | 9 | 1 | load | HAS |  |
| screens/Hub.tsx#HelpArticle | Screen | 1 | 0 | load | EXEMPT | a read counts as a view of the article |
| screens/Hub.tsx#PageView | Screen | 1 | 0 | fetchData | HAS |  |
| screens/Hub.tsx#ProductView | Screen | 4 | 1 | load, loadProduct, loadAll | HAS |  |
| screens/Hub.tsx#SpeakUp | Screen | 2 | 1 | loadMine | HAS |  |
| screens/IconKitScreen.tsx#IconKitScreen | FlatList | 0 | 1 |  | EXEMPT | icons that are part of the app |
| screens/Insights.tsx#BlinkArchive | Screen | 2 | 1 | load | HAS |  |
| screens/Insights.tsx#Copyright | Screen | 1 | 2 | useLoad | HAS |  |
| screens/Insights.tsx#CopyrightReport | Screen | 0 | 5 |  | EXEMPT | form: nothing from the server is shown |
| screens/Insights.tsx#CreatorInsights | Screen | 1 | 0 | useLoad | HAS |  |
| screens/Insights.tsx#Highlights | Screen | 1 | 0 | useLoad | HAS |  |
| screens/Insights.tsx#PrivacyDashboard | Screen | 1 | 0 | useLoad | HAS |  |
| screens/Insights.tsx#Wellbeing | Screen | 2 | 0 | useLoad | HAS |  |
| screens/JoinClips.tsx#JoinClips | Screen | 2 | 3 | loadSounds | EXEMPT | editor: the job is asked by itself until it is done |
| screens/Keepers.tsx#Vault | Screen | 0 | 0 |  | NEEDS |  |
| screens/LeadFormFill.tsx#LeadFormFill | Screen | 1 | 2 | load | EXEMPT | form: a read counts as a view of the form, a pull must not add one |
| screens/LevelUp.tsx#Learn | Screen | 0 | 0 |  | NEEDS |  |
| screens/Library.tsx#Library | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Library.tsx#Memory | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/LifeReel.tsx#LifeReel | Screen | 2 | 0 | chat.ensure | NEEDS |  |
| screens/LiveLane.tsx#Live | Screen | 0 | 0 |  | NEEDS |  |
| screens/LiveRoom.tsx#LiveRoom | Screen | 1 | 1 |  | EXEMPT | live: asks for new comments by itself |
| screens/Loops.tsx#Archive | Screen | 0 | 0 |  | NEEDS |  |
| screens/Loops.tsx#FanReact | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Loops.tsx#LoopDetail | Screen | 0 | 1 |  | NEEDS (has text input) |  |
| screens/Loops.tsx#LoopsScreen | Screen | 0 | 0 |  | NEEDS |  |
| screens/Loops.tsx#NewLoop | Screen | 0 | 2 |  | EXEMPT | form: nothing from the server is shown |
| screens/MemeMaker.tsx#MemeMaker | Screen | 0 | 2 |  | EXEMPT | editor: works on this device only |
| screens/MeSections.tsx#MeSection | Screen | 0 | 0 |  | NEEDS |  |
| screens/Micro.tsx#Comments | Screen | 1 | 1 | load, reload | HAS |  |
| screens/Micro.tsx#LoveTrail | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/Micro.tsx#MoodDrop | Screen | 0 | 1 |  | EXEMPT | form: nothing from the server is shown |
| screens/Micro.tsx#SaveStack | Screen | 2 | 1 | fetchData, load | HAS |  |
| screens/Money.tsx#Profile | Screen | 4 | 0 | loadPosts, loadHl | HAS |  |
| screens/Money2.tsx#BackstagePass | Screen | 4 | 0 | load | HAS |  |
| screens/Money2.tsx#CashFlow | Screen | 1 | 0 | fetchData | HAS |  |
| screens/Money2.tsx#Off | Screen | 0 | 0 |  | EXEMPT | shows no data, only that money is switched off |
| screens/Money2.tsx#Props | Screen | 0 | 1 |  | EXEMPT | form: nothing from the server is shown |
| screens/Money2.tsx#Purchases | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/Money2.tsx#RefundRequests | Screen | 1 | 1 | fetchData, load | HAS |  |
| screens/Money2.tsx#Stash | Screen | 2 | 3 | load | HAS |  |
| screens/MutedAndBlocked.tsx#MutedAndBlocked | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/NavV2Hubs.tsx#SpacesHub | Screen | 0 | 0 |  | EXEMPT | menu: its entries come with the app's configuration |
| screens/NavV2Hubs.tsx#WorkHub | CScreen | 0 | 0 |  | EXEMPT | menu: its entries come with the app's configuration |
| screens/Nearby.tsx#Nearby | Screen | 2 | 0 | load | HAS |  |
| screens/Onboarding.tsx#Onboarding | ScrollView | 0 | 0 |  | NEEDS |  |
| screens/Orbit.tsx#Orbit | Screen | 2 | 0 | load | NEEDS |  |
| screens/OutboxScreen.tsx#OutboxScreen | Screen | 0 | 0 |  | EXEMPT | the queue on this phone: always current, its own retry button sends |
| screens/Payments.tsx#PaymentResult | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/Payments.tsx#Payments | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/PayoutDetails.tsx#PayoutDetails | Screen | 2 | 6 | load | HAS |  |
| screens/Payouts.tsx#Earnings | Screen | 0 | 0 |  | NEEDS |  |
| screens/Payouts.tsx#Payout | Screen | 1 | 1 |  | NEEDS (has text input) |  |
| screens/Payouts.tsx#ReleaseGate | Screen | 0 | 0 |  | NEEDS |  |
| screens/PostArchive.tsx#PostArchive | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/PosterMaker.tsx#PosterMaker | Screen | 0 | 3 |  | EXEMPT | editor: works on this device only |
| screens/PostMedia.tsx#EditPost | Screen | 1 | 1 |  | NEEDS (has text input) |  |
| screens/PostMedia.tsx#PostDetailScreen | Screen | 1 | 0 | load | NEEDS |  |
| screens/PostMedia.tsx#Scheduled | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/Privacy.tsx#AccountStanding | Screen | 1 | 1 | useLoad | HAS |  |
| screens/Privacy.tsx#DeactivateAccount | Screen | 0 | 2 |  | EXEMPT | form: nothing from the server is shown |
| screens/Privacy.tsx#DeleteAccount | Screen | 1 | 1 | useLoad | HAS |  |
| screens/Privacy.tsx#MyData | Screen | 1 | 0 |  | EXEMPT | reads only on the button: an export is limited to 3 per hour, a pull must not use one up |
| screens/Recall.tsx#Recall | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/SafeSearch.tsx#SafeSearch | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/Security.tsx#AccountActivity | Screen | 1 | 0 | useLoad | HAS |  |
| screens/Security.tsx#Devices | Screen | 1 | 0 | useLoad | HAS |  |
| screens/Security.tsx#SecurityCenter | Screen | 1 | 0 | useLoad | HAS |  |
| screens/Security.tsx#TwoFactor | Screen | 1 | 2 | useLoad | HAS |  |
| screens/ServiceStatus.tsx#ServiceStatus | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/SignIn.tsx#SignIn | Screen | 4 | 11 |  | EXEMPT | sign-in form: nothing from the server is shown |
| screens/Social.tsx#Home | Screen | 5 | 0 | loadMore, fetchTab | HAS |  |
| screens/Social.tsx#Motion | FlatList | 2 | 0 | load | HAS |  |
| screens/SocOriginals.tsx#Cheers | Screen | 1 | 1 | fetchData, load | HAS |  |
| screens/SocOriginals.tsx#ColorDay | Screen | 1 | 0 | fetchData | HAS |  |
| screens/SocOriginals.tsx#Fame | Screen | 1 | 0 | fetchData, load | HAS |  |
| screens/SocOriginals.tsx#First100 | Screen | 2 | 0 | fetchData | HAS |  |
| screens/Studio.tsx#NewPost | Screen | 1 | 6 | loadDraft | NEEDS (has text input) |  |
| screens/StudioFx.tsx#StudioFx | Screen | 2 | 10 |  | EXEMPT | editor: the job is asked by itself until it is done |
| screens/StudioHub.tsx#StudioHub | Screen | 0 | 0 |  | EXEMPT | menu: its entries come with the app's configuration |
| screens/SupportTickets.tsx#ContactSupport | Screen | 0 | 2 |  | EXEMPT | form: nothing from the server is shown |
| screens/SupportTickets.tsx#SupportTicket | Screen | 1 | 1 | fetchData, load | HAS |  |
| screens/System.tsx#Notifications | Screen | 1 | 0 | loadOlder | NEEDS |  |
| screens/System.tsx#Settings | Screen | 0 | 0 |  | NEEDS |  |
