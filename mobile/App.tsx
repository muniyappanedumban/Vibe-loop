import { DialogHost } from './src/components/Dialog';
import { pageMove } from './src/theme/festivalLook';
import { wornFestival } from './src/theme/festivalWear';
import { noteOpened, loadOpened } from './src/lib/recentOpened';
import { LeaveDialog } from './src/components/LeaveDialog';
import { onePageBack } from './src/lib/onePageBack';
import { tabAlias, canonicalTab, isTab } from './src/lib/tabs';
import { useSkyline } from './src/theme/skylineHooks';
import { StartCover } from './src/components/LaunchSplash';
import { START } from './src/components/StartGround';
import { GroupInvites } from './src/chat/screens/GroupInvites';
import { rootKey, useThemeVersion } from './src/theme/themeVersion';
import React, { useEffect, useRef, useState } from 'react';
import { useBackNav } from './src/lib/backNav';
import { reduceMotion, Fx, useMotion } from './src/lib/motion';
import { PrivacyCover } from './src/chat/PrivacyCover';
import { useRealtime } from './src/lib/realtime';
import { Platform, View, AppState, useWindowDimensions, Text, Pressable, Image, Linking } from 'react-native';
import { openIncoming } from './src/lib/links';
import { HomeWidgetHost } from './src/components/HomeWidget';
import { RajiDot, RajiSide } from './src/components/RajiSide';
import { allowedWebTarget, allowedWebTab, webParams, startScreen } from './src/lib/webTarget';
import { StatusBar } from 'expo-status-bar';
import { isDark } from './src/theme/appearance';
import { SafeAreaProvider, initialWindowMetrics, useSafeAreaInsets } from 'react-native-safe-area-context';
import { NavigationContainer, createNavigationContainerRef, DefaultTheme } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { C, vsp } from './src/theme/tokens';
import { CC } from './src/chat/theme';
import { TabBar } from './src/navigation/TabBar';
import { ChatTabBar } from './src/chat/ChatTabBar';
import { HushTabBar, OwnHushBar } from './src/chat/HushTabBar';
import { useOwn } from './src/lib/own';
import { GlowBar, OwnGlowBar, SimpleGlowBar } from './src/navigation/GlowBar';
import { GLOW_TABS } from './src/navigation/glowTabs';
import { SIMPLE_GLOW, SIMPLE_HUSH } from './src/lib/simpleMode';
import { useDesk, DeskPage, DESK_HOME } from './src/chat/WebDesk';
import { webCol, WEB_COL } from './src/lib/webDesk';
import { useSimple } from './src/lib/simple';
import { useStore } from './src/store/useStore';
import { useSession, loadToken, online, useGate, APP_VERSION } from './src/lib/api';
import { ShareInbox } from './src/components/ShareInbox';
import { ShareSheetHost } from './src/components/ShareSheet';   // only the admin's apps when sharing (shareApps, OFF)
import { useConfig as useCfgGate, versionLt, useSwitch } from './src/lib/config';
import { refresh } from './src/lib/sync';
import { registerEngine } from './src/lib/rjiEngine';
import { startUsageReporter } from './src/lib/usage';
import { startWellbeingNudges } from './src/lib/wellbeingNudge';
import { startComfortSync } from './src/lib/comfortSync';
import { WellbeingNudge } from './src/components/WellbeingNudge';
import { KindNudge } from './src/components/KindNudge';
import { LowBatteryHost } from './src/components/LowBattery';
import { ButtonTipHost } from './src/components/ButtonTips';
import { LightSignalHost } from './src/components/LightSignal';
import { PictureWordsHost, PictureWords } from './src/engines/PictureWords';
import { BlockedPost } from './src/components/BlockedPost';
import { useConfig, loadConfig, navItems, limit, feature, t as $t } from './src/lib/config';
import { pickTab, restoredTab, rememberTab, startRecovery, bootOk, READY_MS } from './src/lib/recovery';
import { REFRESH_MIN, startConfigRefresh } from './src/lib/configRefresh';
import { chat } from './src/chat/useChat';
import { gate } from './src/components/Gate';
import { guardTabs } from './src/components/PageGuard';
import { HushLock } from './src/components/HushLock';
import { startFocusRing } from './src/lib/focusRing';
import { ConsentGate } from './src/components/ConsentGate';
import { AdsAboutHost } from './src/components/AdsAbout';   // small-shop ads, OFF
import { SnapShotHost } from './src/components/SnapShotHost';   // one camera in every place (features.snapFirst, OFF)
import { LocationConsentHost } from './src/components/LocationConsentHost';   // R144, strict OFF
import { AnnouncementHost, PastAnnouncements } from './src/components/AnnouncementHost';
import { SendFeedback } from './src/components/FeedbackPrompt';
import { InAppHost } from './src/components/InAppHost';
import { LinkSheetHost } from './src/components/LinkSheet';
import { LiveShareHost } from './src/chat/LiveLocation';   // live location in a chat (liveLocation OFF): the bar while one shares
import { DriverPlaceHost } from './src/shop/DriverScreens';
import { HelpHost } from './src/screens/HelpNow';
import { WalkHost } from './src/components/engines/live27/cityWalk';
import { RingHost } from './src/shop/Ring';
import { KeyHost } from './src/chat/MoreChat';
import { PromoSlot } from './src/components/PromoSlot';
import { PromoInterstitial } from './src/components/PromoInterstitial';
import { useVideoBars } from './src/lib/videoBars';
import { useRoute, setNavigator } from './src/lib/guard';
import { RouteTour } from './src/components/Tour';
const TourNow = () => <RouteTour route={useRoute(s => s.name)} />;      // tours on the first visit to each module (appTour, OFF)
import { ChatBubble } from './src/components/ModuleSwitch';
import Onboarding from './src/screens/Onboarding';
import SignIn from './src/screens/SignIn';
import { ChangeEmail, AccountRecovery } from './src/screens/Account';
import { Profile } from './src/screens/Money';
import CreatorHub from './src/screens/CreatorHub';
import { LoopsScreen, NewLoop, LoopDetail, FanReact, Archive } from './src/screens/Loops';
import { CreateHub, Copilot, Editor, Audio } from './src/screens/Create';
import { OneTap } from './src/screens/OneTap';
import { Passport } from './src/screens/Passport';
import { WorthIt, WorthItCompare, WorthItEdit } from './src/screens/WorthIt';
import { Library, Memory } from './src/screens/Library';
import { ReleaseGate, Payout } from './src/screens/Payouts';
import { EarnDashboard as Earnings } from './src/screens/Earn';
import { Features } from './src/screens/Catalog';
import { Learn } from './src/screens/LevelUp';
import { IconKitScreen } from './src/screens/IconKitScreen';
import { Live } from './src/screens/LiveLane';
import { Vault } from './src/screens/Keepers';
import { SpacesHub, WorkHub } from './src/screens/NavV2Hubs';
import { Explore } from './src/screens/Discover';
import { Notifications, Settings } from './src/screens/System';
import { SecurityCenter, TwoFactor, Devices, AccountActivity } from './src/screens/Security';
import AccountHub from './src/screens/AccountHub';
import { PublishPreview } from './src/screens/PublishPreview';
import { ProfessionDocs } from './src/screens/ProfessionDocs';
import { DeleteAccount, MyData, AccountStanding } from './src/screens/Privacy';
import { IdCheck } from './src/screens/IdCheck';
import { JoinFee } from './src/screens/JoinFee';
import { joinWaits } from './src/lib/joinMine';
import { FocusModes, Tasks, Notes, Calendar, Timers } from './src/screens/Personal';
import { PrivateUnlock, PrivateChatSettings } from './src/screens/PrivateChats';
import { GlowExtras, HushExtras, DailySpark, Capsules, Kudos, Pacts, HushTab, SafeArrival } from './src/screens/Addons';
import { sideGate } from './src/components/SideGate';
import { ElderMode, withElder } from './src/chat/ElderMode';
import { landOn } from './src/lib/sides';
import { pageFor } from './src/lib/pushOpen';
import { ADDON_SCREENS } from './src/screens/extras/index';
import { MenuHost } from './src/components/MenuHost';
import { AppErrorBoundary, openStore, SlowNetworkPill, UpdateNote, MaintenanceSoon } from './src/components/SystemStates';
import { StepUpHost } from './src/components/StepUpHost';
import { AskQuality } from './src/components/AskQuality';
import { Downloads } from './src/screens/Downloads';
import { MediaLibrary } from './src/screens/MediaLibrary';   // R179 (OFF)
import { PartyWindow } from './src/components/PartyWindow';   // the party over other pages (partyWindow, OFF)
import { PlayerHost } from './src/components/PlayerHost';   // the media player everywhere (playerEverywhere, OFF)
import { MakeTab } from './src/screens/MakeStart';
import { Home, Motion, Sparks } from './src/screens/Social';
import { NewPost } from './src/screens/Studio';
import { FlashHost } from './src/components/FlashHost'; import { flash } from './src/lib/flash';
import { Search } from './src/screens/Connect';
import { PostDetail, Scheduled, EditPost } from './src/screens/PostMedia';
import { LifeReel } from './src/screens/LifeReel';
import { Badges } from './src/screens/Badges';
import { PayoutDetails } from './src/screens/PayoutDetails';
import { AdPreferences } from './src/screens/AdPreferences';
import { Business, BusinessCampaignNew, BusinessCampaign, BusinessBilling, BusinessLeads } from './src/screens/Business';
import { BoostCreate, Boosts, BoostDetail } from './src/screens/Boost';
import { GuardianConsent, Nominee } from './src/screens/Dpdp';
import { Emoji, Growth, Trust, SettingsHub } from './src/screens/Extras';
import { adsScreens } from './src/ads/adsScreens';
import { LearnRouteHome, LearnRouteList, LearnRouteDetail } from './src/learn/LearnRoute';
import { HushCatchUp } from './src/chat/screens/HushCatchUp';
import { startImportantDigest } from './src/chat/importantDigest';
import { startMyDayReminders } from './src/lib/myDayReminders';
import { startMomentBell } from './src/lib/momentBell';
import { startStyleWeekly } from './src/lib/styleWeekly';
import { PostQr } from './src/screens/PostQr';
import { InviteLink } from './src/screens/InviteLink';
import { SendToDevices } from './src/screens/SendToDevices';
import { QrPairApprove } from './src/screens/QrPairApprove';
import { GlowMessages } from './src/chat/screens/ChatListSimple';
import { ChatList, ChatRoomPage as ChatRoom, NewChat, ShareToChat, ChatSearch, Starred, ChatDecisions } from './src/chat/screens/Chats';
import { ChatMedia } from './src/chat/screens/ChatMedia';
import { useHushPrefs } from './src/chat/hushPrefs';
import { CallHost } from './src/chat/CallHost';
import { bySide } from './src/theme/openSide';
import { CallScreen, CallLog, LiveCamera, SnapView, FollowRequests } from './src/chat/screens/Parity';
import { needs } from './src/chat/needs';
import { startGroupCalls, startParity } from './src/chat/callStart';
import { GroupCall } from './src/chat/screens/GroupCall';
import { Friends, MyCode, Vibes, StatusCompose, Towns, CreateTown, TownRoom } from './src/chat/screens/People';
import { StatusView, MoodSettings } from './src/chat/screens/Mood';
import { Channels, Channel } from './src/chat/screens/Channels';
import { Stash, BackstagePass, Props, CashFlow } from './src/screens/Money2';
import { Payments, PaymentResult } from './src/screens/Payments';
import { OutboxScreen } from './src/screens/OutboxScreen';
import { VibeSafe } from './src/screens/VibeSafe';
import { AppLockOverlay } from './src/lib/appLock';
import { QuickHide, QuickHideCover } from './src/lib/quickHide';
import { DataUse } from './src/screens/DataUse';
import { EditProfile } from './src/screens/EditProfile';
import { YourActivity } from './src/components/StoryMore';
import { Comments, LoveTrail, SaveStack, MoodDrop } from './src/screens/Micro';
import { TravelPlace, TravelList, TravelSettings } from './src/screens/Travel';
import { Trips, Trip } from './src/screens/Trips';
import { TravelGuide } from './src/screens/TravelGuide';
import { CityMap } from './src/screens/CityMap';
import { TripStory } from './src/screens/TripStory';
import { TrustedContacts } from './src/screens/TrustedContacts';
import { GlowNearby } from './src/screens/GlowNearby';
import { StudioExtras } from './src/screens/StudioExtras';
import { Spotlight } from './src/screens/Spotlight';
import { VibeId } from './src/screens/VibeId';
import { Constellation } from './src/screens/Constellation';
import { VibeTrace } from './src/screens/VibeTrace';
import { VibeCapsules } from './src/screens/VibeCapsules';
import { EchoChain } from './src/screens/EchoChain';
import { VibeArchive } from './src/screens/VibeArchive';
import { VibeFlow } from './src/screens/VibeFlow';
import { VibeStage } from './src/screens/VibeStage';
import { Connections } from './src/screens/Connections';
import { MakeCamera } from './src/screens/MakeCamera';
import { ForgeTeam } from './src/screens/ForgeTeam';
import { CreatorTeam } from './src/screens/CreatorTeam';
import { ScriptTogether } from './src/screens/ScriptTogether';   // L1257 (scriptTogether, OFF)   // L1557 (creatorTeams, OFF)
import { StickerStore } from './src/screens/StickerStore';
import { Sites } from './src/screens/Sites';
import { MyLinks } from './src/screens/MyLinks';   // links: card look, read later, short links, stats, dead links (each OFF)
import { WebExtras } from './src/components/WebExtras';   // web: keys, desktop notices, text size (each OFF)   // LoopVib Sites (sites, OFF)   // L199 (stickerStore, OFF)
import { HandyRoot } from './src/handy/live/Root'; import { pageOpened } from './src/handy/live/speed';
import { MyAvatar } from './src/screens/MyAvatar';   // a person's own avatar (owner 26 Dec, OFF)
import { HandyHome, HandyAnswer } from './src/handy/Hub';   // Handy answers (owner 26 Dec; every one OFF, backend/app/handy.py)
import { TownAsk, NearNow, CartHere, AreaCuts, BloodHelp } from './src/ideas/Town';   // 21 new features (owner 26 Dec; each OFF, backend/app/ideas26.py)
import { ElderCare, StoryBook, SkillPairs, CapsulePair } from './src/ideas/Family';
import { KolamMaker } from './src/engines/Kolam';   // new engines (owner 26 Dec; each OFF, backend/app/engines26.py)
import { BeatMaker } from './src/engines/Beat';
import { FairDraw } from './src/engines/Draw';
import { GameMaker } from './src/engines/Games';
import { StreetIssues } from './src/engines/Street';
import { TownWall } from './src/engines/Wall';
import { CalmSounds } from './src/engines/Calm';
import { MathSteps } from './src/engines/Maths';
import { SwaraTutor } from './src/engines/Swara';
import { SoundAlert } from './src/engines/SoundAlert';
import { StudyDecks } from './src/engines/Decks';
import { StarMap } from './src/engines/Stars';
import { PoseCoach } from './src/engines/Pose';
import { KnowIt } from './src/engines/Know';
import { HandWrite } from './src/engines/Write';
import { NearChat } from './src/engines/Near';
import { LiveWall } from './src/engines/LiveWall';
import { MakeSpace } from './src/engines/Space';
import { PhotoColours } from './src/engines/Colours';
import { SpinMake } from './src/engines/Spin';
import { MistMap } from './src/engines/Mist';
import { AllPages } from './src/engines/AllPages';
import { EditedSigns } from './src/engines/EditedSigns';
import { CrossPost, CrossInbox, CreditAsks, ShopWords, WaButton, PostTimes } from './src/ideas/Post';
import { CrossNumbers, CrossRivals } from './src/ideas/CrossMore';
import { GroupPlan } from './src/ideas/GroupPlan';
import { VoiceMode } from './src/ideas/VoiceMode';
import { DropSeries } from './src/screens/DropSeries';   // L850 (dropSeries, OFF)
import { GreenScreen } from './src/screens/GreenScreen';
import { SlowMagic } from './src/screens/SlowMagic';
import { FaceTints } from './src/screens/FaceTints';
import { Engines } from './src/screens/Engines';
import { PlaceBlinks } from './src/screens/PlaceBlinks';
import { VibeControl } from './src/screens/VibeControl';
import { VibePulse } from './src/screens/VibePulse';
import { ContentHub, PageView, Blog, SpeakUp, CreatorProfile, ProductView } from './src/screens/Hub';
import './src/lib/outbox'; import { startSentPosts } from './src/lib/postSent';
import { leftAt, reopenLast } from './src/lib/resumeScreen';
import { ChatMe, ChangeHandle, ChatSecurity, LanguageRegion, BubbleMojiGallery, Accounts } from './src/chat/screens/Me';
import * as Hush from './src/chat/screens/HushSettings';
import { HushVault } from './src/chat/vault';
import { BlinkChain, WatchParty, Personas } from './src/screens/Chains';
import { Drafts } from './src/screens/Drafts';
import { Wellbeing, BlinkArchive, Highlights, CreatorInsights, PrivacyDashboard, Copyright, CopyrightReport } from './src/screens/Insights';
import { TrialVideos } from './src/screens/TrialVideos';
import { Nearby } from './src/screens/Nearby';
import { Orbit } from './src/screens/Orbit';
import { LeadFormFill } from './src/screens/LeadFormFill';
import { BlinkStickersEdit } from './src/components/BlinkStickers';

const Stack = createNativeStackNavigator();
const SocialTab = createBottomTabNavigator();
const ChatTab = createBottomTabNavigator();
export const navRef = createNavigationContainerRef<any>();
// Promotion Centre hosts need the current screen (never interrupt calls/sign-in/payments) and the Glow/Hush module.
// Web (owner 21 Dec: "back broken" on the web pages): the browser's Back steps back inside the app instead of leaving it.
// Every screen change adds one history entry (same address); Back pops it and the app goes back one screen.
let webBack = false, webKey = '';
if (Platform.OS === 'web' && typeof window !== 'undefined') window.addEventListener('popstate', () => { if (navRef.isReady() && navRef.canGoBack()) { webBack = true; navRef.goBack(); } });
const webStep = () => { if (Platform.OS !== 'web' || typeof window === 'undefined') return; const k = JSON.stringify(navRef.getCurrentRoute()?.key ?? '');
  if (k === webKey) return; const first = !webKey; webKey = k; if (webBack) { webBack = false; return; } if (!first) window.history.pushState(window.history.state, ''); };
const trackRoute = () => { webStep(); const r = navRef.getCurrentRoute(); pageOpened(r?.name); if ((useConfig.getState().cfg.features as any).recentOpened === true && useSession.getState().activeId && r?.name && !isTab(SOCIAL_TABS, tabAlias(r.name)) && !isTab(CHAT_TABS, tabAlias(r.name))) noteOpened(r.name, r.params as any); leftAt(r?.name ?? null); useRoute.setState({ name: canonicalTab(r?.name ?? null), module: useSession.getState().module === 'chat' ? 'chat' : 'social' }); };
// Friends and Vibes: asked by their own name, before the new bar's names (navV2: Friends -> Inbox), or a friend request opens the chat list again
const pageOf = (route: string) => pageFor(route, navItems(useConfig.getState().cfg, 'chat').map(i => i.key));
setNavigator((route, params) => { try { const own = pageOf(route), r = tabAlias(route); if (own) (navRef as any).navigate(own, params); else if (isTab(SOCIAL_TABS, r)) (navRef as any).navigate('Main', { screen: r, params }); else if (isTab(CHAT_TABS, r)) (navRef as any).navigate('ChatMain', { screen: r, params }); else (navRef as any).navigate(route, params); } catch {} });
useSession.subscribe(s => useRoute.setState({ module: s.module === 'chat' ? 'chat' : 'social' }));
{ let was: string | null | undefined = useSession.getState().activeId; loadOpened(was ?? ''); useSession.subscribe(s => { if (s.activeId !== was) { was = s.activeId; loadOpened(s.activeId ?? ''); } }); }   // 26 Dec: Recently opened, per account

// V2 §0.2 tab keys (Today/Spaces/Me, Inbox/Rooms/Work/VaultTab/HushMe) appear only when the server sends them (features.navV2).
/** vl9 13 Dec: under Skyline the bar follows the Skyline mode (dark and glass draw a dark ground), else the appearance. */
function AppStatusBar({ mod }: { mod: 'social' | 'chat' }) {
  const sky = useSkyline(mod === 'chat' ? 'hush' : 'glow');
  const light = sky ? sky.mode !== 'light' : isDark(mod);
  return <StatusBar style={light ? 'light' : 'dark'} />;
}
const SOCIAL_TABS: Record<string, React.ComponentType<any>> = { Home, Explore, Create: MakeTab, Motion, Profile, Today: Home, Spaces: SpacesHub, Me: Profile };
const CHAT_TABS: Record<string, React.ComponentType<any>> = { Chats: ChatList, Friends, Vibes, Towns, ChatMe, Inbox: ChatList, Rooms: Towns, Work: WorkHub, VaultTab: gate('HushVault', HushVault), HushMe: ChatMe, CallLog: needs('calls', CallLog) };   // CallLog: the Calls tab of Simple LoopVib (the stack keeps its own CallLog too)  // VaultTab: the stack already has 'Vault' (Glow saved) and 'HushVault'
const GLOW_PAGES = guardTabs(SOCIAL_TABS), HUSH_PAGES = guardTabs(CHAT_TABS);   // a fault on one tab stays on that tab
/** Old tab deep links (?s=Home, vibeloop://open/Chats) land on the V2 tab that replaced them. */
// (tabAlias lives in src/lib/tabs.ts so screens can use it too)
// Stack screens: every one is wrapped by gate(key) so the server config can switch it off per country/zone/slab.
const STACK: Record<string, React.ComponentType<any>> = {
  GlowMessages: needs('glowMessages', GlowMessages),   // owner 13 Dec: Glow's own inbox on the one chat engine (glowMessages, OFF)
  HushFriendsPage: gate('Friends', Friends), HushVibesPage: gate('Vibes', Vibes),      // a Friends/Vibes link when they aren't bottom tabs (appLayoutV2): open the page, not Chats
  LearnRouteHome, LearnRouteList, LearnRouteDetail,      // R186 Learn Route (learnRoute + learnRouteMobile, OFF; the server decides)
  AdsMore: adsScreens.AdsMore, AdsCreatives: adsScreens.AdsCreatives, AdsReports: adsScreens.AdsReports, AdsLibrary: adsScreens.AdsLibrary, AdsAi: adsScreens.AdsAi, AdsLearn: adsScreens.AdsLearn, AdsNotifications: adsScreens.AdsNotifications,
  HushSettings: needs('hushSettings', Hush.HushSettings), HushProfile: needs('hushSettings', Hush.HushProfile), HushPrivacy: needs('hushSettings', Hush.HushPrivacy), HushBlocked: needs('hushSettings', Hush.HushBlocked), HushNotifications: needs('hushSettings', Hush.HushNotifications), HushChats: needs('hushSettings', Hush.HushChats), HushArchive: needs('hushSettings', Hush.HushArchive), HushCalls: needs('hushSettings', Hush.HushCalls), HushSecurity: needs('hushSettings', Hush.HushSecurity), HushStorage: needs('hushSettings', Hush.HushStorage), HushAbout: needs('hushSettings', Hush.HushAbout), HushVault, BlinkChain, WatchParty, Personas, Drafts,
  MyAvatar: needs('myAvatar', MyAvatar), KolamMaker: needs('kolamMaker', KolamMaker), BeatMaker: needs('beatMaker', BeatMaker), FairDraw: needs('fairDraw', FairDraw), GameMaker: needs('gameMaker', GameMaker), StreetIssues: needs('streetIssues', StreetIssues), TownWall: needs('townWall', TownWall), KnowIt: needs('knowIt', KnowIt), HandWrite: needs('handWrite', HandWrite), NearChat: needs('nearbyMesh', NearChat), LiveWall: needs('liveWallpaper', LiveWall), PoseCoach: needs('poseCoach', PoseCoach), CalmSounds: needs('calmSounds', CalmSounds), MathSteps: needs('mathSteps', MathSteps), SwaraTutor: needs('swaraTutor', SwaraTutor), SoundAlert: needs('soundAlert', SoundAlert), StudyDecks: needs('deckShare', StudyDecks), StarMap: needs('starMap', StarMap), MakeSpace: needs('spaceSaver', MakeSpace), PhotoColours: needs('photoColours', PhotoColours), SpinMake: needs('spinView', SpinMake), AllPages: needs('allPages', AllPages), MistMap: needs('exploreFog', MistMap), EditedSigns: needs('editedSigns', EditedSigns), PictureWords: needs('pictureWords', PictureWords), Handy: needs('handy', HandyHome), HandyAnswer: needs('handy', HandyAnswer),   // Handy answers: all of them, and one
  TownAsk: needs('askTown', TownAsk), NearNow: needs('nearNow', NearNow), CartHere: needs('cartHere', CartHere), AreaCuts: needs('areaCuts', AreaCuts), BloodHelp: needs('bloodHelp', BloodHelp), GroupPlan: needs('chatPlan', GroupPlan), ElderCare: needs('elderCare', ElderCare), StoryBook: needs('storyBook', StoryBook), SkillPairs: needs('skillPairs', SkillPairs), CapsulePair: needs('capsulePair', CapsulePair), CrossPost: needs('crossPost', CrossPost), CrossNumbers: needs('crossNumbers', CrossNumbers), CrossRivals: needs('crossRivals', CrossRivals), CrossInbox: needs('crossInbox', CrossInbox), CreditAsks: needs('creditRepost', CreditAsks), ShopWords: needs('shopWords', ShopWords), WaButton: needs('waTaps', WaButton), PostTimes: needs('bestTime', PostTimes), VoiceMode: needs('voiceMode', VoiceMode),   // owner 26 Dec: 21 new features (each OFF)
  ProfessionDocs: needs('professionPlans', ProfessionDocs),   // audit #37 (professionPlans + trust, OFF)
  PublishPreview: needs('publishRules', PublishPreview),   // R187 s18: per-destination preview (publishRules, OFF)
  PastAnnouncements: needs('pastAnnouncements', PastAnnouncements), SendFeedback: needs('feedbackAnytime', SendFeedback),   // 26 Dec UX gaps 10 and 12 (both OFF)
  InviteLink: needs('inviteAttribution', InviteLink), PostQr: needs('postQr', PostQr), SendToDevices: needs('deviceHandoff', SendToDevices), QrPairApprove: needs('qrPair', QrPairApprove),   // owner 12 Dec (d): a post's QR and link (postQr, OFF)
  AccountHub: needs('newAuthUI', AccountHub), SecurityCenter, TwoFactor, Devices, AccountActivity, DeleteAccount, MyData, AccountStanding, IdCheck, JoinFee, GlowExtras, HushExtras, DailySpark, Capsules, Kudos, Pacts, HushTab, SafeArrival, ...ADDON_SCREENS,
  Notifications, Settings, Sparks, NewPost, Search, PostDetail, Scheduled, EditPost, LifeReel, Badges, PayoutDetails, AdPreferences, Business, BusinessCampaignNew, BusinessCampaign, BusinessBilling, BusinessLeads, BoostCreate, Boosts, BoostDetail, GuardianConsent, Nominee, Emoji, Growth, Trust, SettingsHub,
  TripStory: needs('routeStory', TripStory), TrustedContacts: needs('trustedContacts', TrustedContacts), GlowNearby: needs('glowNearby', GlowNearby), StudioExtras: needs('studioExtras', StudioExtras), VouchAsk: needs('trustedContacts', TrustedContacts), CreatorTeam: needs('creatorTeams', CreatorTeam), ScriptTogether: needs('scriptTogether', ScriptTogether), DropSeries: needs('dropSeries', DropSeries), StickerStore: needs('stickerStore', StickerStore), Sites: needs('sites', Sites), MyLinks: needs('readLater|shortLinks|linkCardStyle|deadLinks|rjiLinkCheck', MyLinks), Downloads, MediaLibrary, LeadFormFill: needs('leadForms', LeadFormFill), GroupInvites, TravelPlace, TravelList, TravelSettings, CityMap: needs('travelMap', CityMap), Trips, Trip, TravelGuide, FaceTints: needs('faceLenses', FaceTints), Engines, Spotlight, Connections, VibeId, Constellation, VibeTrace, VibeCapsules, EchoChain, VibeArchive, VibeFlow, VibeStage, ForgeTeam, MakeCamera, GreenScreen, SlowMagic, PlaceBlinks, VibeControl: needs('vibeControl', VibeControl), VibePulse,
  FocusModes, Tasks, Notes, Calendar, Timers, PrivateUnlock, PrivateChatSettings,  // CAT10K M025/M036/M037/M028
  TrialVideos, Wellbeing, BlinkArchive, Highlights, CreatorInsights, PrivacyDashboard, Copyright, CopyrightReport, Nearby, Orbit, BlinkStickersEdit,
  // Creator Studio & classic screens — restored; each can be switched off in Admin → Screen Switches.
  CreatorHub, OneTap, Passport, WorthIt, WorthItCompare, WorthItEdit, Loops: LoopsScreen, NewLoop, LoopDetail, FanReact, Archive, CreateHub, Copilot, Editor, Audio, Library, Memory, ReleaseGate, Earnings, Payout, Features, Learn, IconKit: IconKitScreen, Live, Vault,
  Call: needs('calls', CallScreen), GroupCall: needs('groupCalls', GroupCall), CallLog: needs('calls', CallLog), LiveCamera: needs('liveCamera', LiveCamera), SnapView: needs('snaps', SnapView), FollowRequests: needs('followRequests', bySide(FollowRequests)),
  HushCatchUp: needs('hushCatchUp', HushCatchUp), ChatRoom, ChatMedia, NewChat, ShareToChat, ChatSearch, Starred, ChatDecisions, DataUse, MyCode, StatusCompose, StatusView: needs('statuses', StatusView), MoodSettings: needs('statuses', MoodSettings), CreateTown: needs('towns', CreateTown), TownRoom, Channels, Channel, ChangeHandle, ChatSecurity, LanguageRegion: bySide(LanguageRegion), BubbleMojiGallery: needs('bubbleMojiGallery', BubbleMojiGallery), Accounts: bySide(Accounts), Stash, BackstagePass, Props, CashFlow, Payments, PaymentResult, Outbox: OutboxScreen, EditProfile, Comments, LoveTrail, YourActivity: needs('yourActivity', YourActivity), ElderMode: needs('elderMode', ElderMode), SaveStack, MoodDrop, ContentHub, PageView, Blog, SpeakUp, CreatorProfile, ChangeEmail, ProductView, VibeSafe,
};
function GateOverlay() {
  const gs = useSkyline('glow');   // conform check 13 Dec: this page kept the old lime look under Skyline
  const net = useGate(); const acc = useCfgGate(s => s.cfg.access);
  const moMaint = useMotion('both.maintenance_screen'); const moUpd = useMotion('both.update_required');
  // Suspended: send them to Account standing (appeal + sign out) instead of a dead end
  useEffect(() => { if (net.kind === 'suspended' && navRef.isReady() && navRef.getCurrentRoute()?.name !== 'AccountStanding') navRef.reset({ index: 0, routes: [{ name: 'AccountStanding' }] }); }, [net.kind]);
  useEffect(() => { if (net.kind === 'id_pending' && navRef.isReady() && !['IdCheck', 'MyTrustDoc'].includes(navRef.getCurrentRoute()?.name ?? '')) navRef.reset({ index: 0, routes: [{ name: 'IdCheck' }] }); }, [net.kind]);   // R193
  // Joining fee (OFF): the step opens over everything, but a page opened FROM the step (help, my data, delete) stays; the server says what is free
  const toJoin = () => { if (navRef.isReady() && !navRef.getRootState()?.routes?.some((r: any) => r.name === 'JoinFee')) navRef.reset({ index: 0, routes: [{ name: 'JoinFee' }] }); };
  useEffect(() => { if (net.kind === 'join_fee') toJoin(); }, [net.kind]);  // eslint-disable-line react-hooks/exhaustive-deps
  const account = useSession(s => s.activeId); useEffect(() => { if (!account) return; const t = setTimeout(() => { joinWaits().then(y => { if (y && useSession.getState().activeId === account) toJoin(); }).catch(() => {}); }, 1500); return () => clearTimeout(t); }, [account]);  // eslint-disable-line react-hooks/exhaustive-deps   // paid while the app was closed
  if (net.kind === 'suspended' || net.kind === 'id_pending' || net.kind === 'join_fee') return null;
  const g = net.kind ? net : acc?.maintenance ? { kind: 'maintenance' as const, message: acc.maintenanceMessage || 'Down for maintenance' }
    : acc?.forceUpdate && acc.minAppVersion && versionLt(APP_VERSION, acc.minAppVersion) ? { kind: 'update' as const, message: `Update required — version ${acc.minAppVersion} or newer.` } : net;
  if (!g.kind) return null;
  return (
    <View style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: gs ? gs.c.bg : '#120F24', alignItems: 'center', justifyContent: 'center', padding: 30 }}>
      {g.kind === 'maintenance' || g.kind === 'update' ? <Fx on={g.kind === 'update' ? moUpd : moMaint} kind={g.kind === 'update' ? 'nudge' : 'sway'} style={{ marginBottom: 16 }}><Text style={{ fontSize: 44 }} accessibilityElementsHidden importantForAccessibility="no">{g.kind === 'update' ? '⬆️' : '🛠️'}</Text></Fx> : null}
      <Text style={{ color: gs ? gs.c.ink : '#fff', fontSize: 28, fontWeight: gs ? '800' : '900', textAlign: 'center' }}>{g.kind === 'update' ? 'Update required' : g.kind === 'session' ? 'Signed out' : g.kind === 'region' ? 'Not available here' : 'Back soon'}</Text>
      <Text style={{ color: gs ? gs.c.inkSoft : 'rgba(255,255,255,.75)', fontSize: 15, textAlign: 'center', marginTop: 12, lineHeight: 22 }}>{g.message}</Text>
      {g.kind === 'update' && Platform.OS !== 'web' ? <Pressable onPress={() => { openStore(); }} style={{ marginTop: 24, backgroundColor: gs ? gs.c.accent : '#C8F45A', paddingHorizontal: 28, paddingVertical: 14, borderRadius: 999 }} accessibilityRole="button"><Text style={{ fontWeight: gs ? '700' : '900', color: gs ? gs.c.onAccent : '#0B0B12' }}>{$t("app.components.SystemStates.update", "Update")}</Text></Pressable> : null}
      <Pressable onPress={() => { const k = g.kind; useGate.setState({ kind: null, message: '' }); if (k === 'session') { try { navRef.navigate('SignIn' as never); } catch {} } else loadConfig().catch(() => {}); }} style={{ marginTop: 24, backgroundColor: gs ? gs.c.accent : '#C8F45A', paddingHorizontal: 28, paddingVertical: 14, borderRadius: 999 }} accessibilityRole="button"><Text style={{ fontWeight: gs ? '700' : '900', color: gs ? gs.c.onAccent : '#0B0B12' }}>{g.kind === 'session' ? 'Sign in' : 'Try again'}</Text></Pressable>
    </View>
  );
}
export const STACK_SCREENS = Object.keys(STACK);
startParity(navRef as any); startSentPosts(navRef as any);
import('./src/lib/telemetry').then(m => m.startTelemetry()).catch(() => {});   // #381 aggregate telemetry: version, crash-free, module switches
startGroupCalls(navRef as any);
import { bootMark } from './src/lib/bootMarks';
import('./src/lib/push').then(m => m.startPushAuto(navRef as any)).catch(() => {});   // push: auto re-register + tap-to-open
// RAJI all day (rjiVoice247 + the person's voice247, both OFF): start or stop the "Hello RAJI" listener once signed in; quiet on failure.
setTimeout(() => { const f = useConfig.getState().cfg.features as any; if (f?.rji !== true || f?.rjiVoice247 !== true) return;      // off: no question to the server at every start
  Promise.all([import('./src/lib/rjiAlways'), import('./src/screens/RjiAi')]).then(([a, r]) => a.syncAlways(r.alwaysText(navRef as any))).catch(() => {}); }, 15_000);
const OVER_PAGE = { presentation: 'transparentModal' as const, animation: 'slide_from_bottom' as const, contentStyle: { backgroundColor: 'transparent' } };
const GATED = Object.fromEntries(Object.entries(STACK).map(([k, Comp]) => [k, gate(k, Comp)]));

/** Web /app/?s=<Tab>: the tab navigators remount when config arrives (key = tab list), which dropped a deep-linked tab back to the first one. */
const deepTab = (items: { key: string }[], side: string) => { const q0 = allowedWebTarget(qs()?.get('s')); const w = q0 ? (allowedWebTab(tabAlias(q0)) ?? q0) : q0; return pickTab(w || undefined, restoredTab(side), items.map(i => i.key), true); };   // L1776: else the last tab (recovery OFF: none)
/** Own promotion just above the tab bar (place "bottombar", OFF): Home and Explore only, so it never covers a video, the maker or a profile. */
function BottomPromo() {
  const ins = useSafeAreaInsets(); const at = useRoute(s => s.name); const simple = useSimple(); const own = useOwn(); const bubble = useConfig(s => s.cfg.modules.chat !== false && s.cfg.features.chatBubble !== false) && !simple && !own;      // leaves room for the floating chat button
  if (at !== 'Home' && at !== 'Explore') return null;
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: 14, right: bubble ? 84 : 14, bottom: Math.max(ins.bottom, 14) + 78 }}><PromoSlot placement="bottombar" /></View>;
}
const SocialTabs = withElder(SocialTabsOpen);   // Elder Mode (OFF): four big buttons instead, the person's own choice
function SocialTabsOpen() {
  const moTab = useMotion('both.tab_change');
  const cfg = useConfig(s => s.cfg);
  const own = useOwn();   // LoopVib names and places (OFF): Home, Watch, Me and Make
  const simple = useSimple() || own;   // Simple LoopVib (OFF): Home, Search, +, Videos, Profile; no floating chat button
  const desk = useDesk();   // owner 15 Dec: wide browser, Glow in a centred column with a rail on the left (webDesk, OFF)
  const appLayoutOnGlow = useConfig(s => (s.cfg.features as any)?.appLayoutV2 === true);   // appLayoutV2 (OFF): Glow's five-tab bar
  // appLayoutV2: the tabs are the bar's own routes (Home/Motion/Create/Profile), whatever navV2 or the Nav Builder lists, so every tab in the bar opens
  const listed = navItems(cfg, 'social').filter(i => SOCIAL_TABS[i.key]).map(i => ({ key: i.key }));      // the bar's routes first; the listed ones (e.g. Explore) stay reachable
  const items = simple ? [...SIMPLE_GLOW.filter(t => SOCIAL_TABS[t.route]).map(t => ({ key: t.route })), ...listed].filter((x, i, a) => a.findIndex(y => y.key === x.key) === i)
    : appLayoutOnGlow ? [...GLOW_TABS.filter(t => t.space === 'social' && SOCIAL_TABS[t.route]).map(t => ({ key: t.route })), ...listed].filter((x, i, a) => a.findIndex(y => y.key === x.key) === i) : listed;
  const onlyVideo = useVideoBars(x => x.hidden) && !desk;   // Videos without its buttons (videosClean, OFF)
  return (
    <View style={{ flex: 1 }}>
      <SocialTab.Navigator initialRouteName={deepTab(items, 'social')} screenListeners={({ route }) => ({ focus: () => rememberTab('social', route.name) })} tabBar={p => (onlyVideo ? null : desk ? <SimpleGlowBar {...p} rail /> : own ? <OwnGlowBar {...p} /> : simple ? <SimpleGlowBar {...p} /> : appLayoutOnGlow ? <GlowBar {...p} /> : <TabBar {...p} />)} screenOptions={{ ...(desk ? { tabBarPosition: 'left' } : null), freezeOnBlur: true, headerShown: false, animation: !moTab ? 'none' : 'shift', sceneStyle: desk ? { backgroundColor: C.bg, width: '100%', maxWidth: 760, alignSelf: 'center' } : { backgroundColor: C.bg } } as any}>
        {items.map(i => <SocialTab.Screen key={i.key} name={i.key} component={GLOW_PAGES[i.key]} />)}
      </SocialTab.Navigator>
      <BottomPromo />
      {!onlyVideo && cfg.modules.chat !== false && cfg.features.chatBubble !== false && !simple ? <ChatBubble start={deepTab(items, 'social')} /> : null}
    </View>
  );
}
const ChatTabs = withElder(() => <HushLock><ChatTabsOpen /></HushLock>);   // the person's Lock Hush setting
function ChatTabsOpen() {
  const moTab = useMotion('both.tab_change');
  const cfg = useConfig(s => s.cfg); const listedChat = navItems(cfg, 'chat').filter(i => CHAT_TABS[i.key]);
  const appLayoutOn = useConfig(s => (s.cfg.features as any)?.appLayoutV2 === true);   // appLayoutV2 (OFF): five Hush tabs
  const own = useOwn();   // LoopVib names and places (OFF): Talks, Moods, Calls and New
  const simple = useSimple() || own;   // Simple LoopVib (OFF): Chats, Updates, Calls, Me
  const desk = useDesk();   // owner 15 Dec: wide browser, sections in a rail on the left (webDesk, OFF)
  // Simple: its four tabs are real tabs (vibeloop9: Calls opened as a pushed page and the bar vanished); every listed tab stays behind them
  const items = simple ? [...SIMPLE_HUSH.filter(t => CHAT_TABS[t.route]).map(t => ({ key: t.route })), ...listedChat.map(i => ({ key: i.key }))].filter((x, i, a) => a.findIndex(y => y.key === x.key) === i) : listedChat;
  useEffect(() => { chat.loadAll().catch(() => {}); let n = 0; hushPulses = true; const t = setInterval(() => { if (AppState.currentState === 'background' || (n++ % 12 && useRealtime.getState().status === 'live')) return; chat.refreshConvs().catch(() => {}); chat.pulse().catch(() => {}); }, 5000); return () => { clearInterval(t); hushPulses = false; }; }, []);
  useEffect(() => { useHushPrefs.getState().load(); }, []);
  return (
    <ChatTab.Navigator initialRouteName={deepTab(items as any, 'chat')} screenListeners={({ route }) => ({ focus: () => rememberTab('chat', route.name) })} tabBar={p => (desk ? <HushTabBar {...p} simple={simple} rail /> : own ? <OwnHushBar {...p} /> : simple ? <HushTabBar {...p} simple /> : appLayoutOn ? <HushTabBar {...p} /> : <ChatTabBar {...p} />)} screenOptions={{ ...(desk ? { tabBarPosition: 'left' } : null), freezeOnBlur: true, headerShown: false, animation: !moTab ? 'none' : 'fade', sceneStyle: { backgroundColor: CC.bg } } as any}>
      {items.map(i => <ChatTab.Screen key={i.key} name={i.key} component={HUSH_PAGES[i.key]} />)}
    </ChatTab.Navigator>
  );
}

let hushPulses = false;      // true while the Hush tabs run their own /pulse timer (ChatTabsOpen)
const GlowSide = sideGate('social', SocialTabs), HushSide = sideGate('chat', ChatTabs);   // the owner's Glow and Hush main switches
const qs = () => (Platform.OS === 'web' && typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null);

export default function App() {
  bootMark('appRender');
  const overPage = useSwitch('commentSheet');      // comments lie over the post or video they belong to (OFF)
  const desk = useDesk();   // owner 15 Dec: on a wide browser pages opened on top keep the left rail (webDesk, OFF)
  const col = webCol(Platform.OS, useWindowDimensions().width, desk);   // owner 20 Dec: wide browser without the rail, one centred column for header, page and tab bar
  const [ready, setReady] = useState(false); const [drawn, setDrawn] = useState(false);      // drawn: the first page stands, the start picture may go
  // later (vibeloop13, 28 Dec): the helpers that are not part of the first picture mount a moment after it stands, so the first screen asks the server only for what it shows
  const [later, setLater] = useState(false);
  useEffect(() => { const t = setTimeout(() => setLater(true), drawn ? 900 : 6000); return () => clearTimeout(t); }, [drawn]);
  useBackNav(navRef);  // EM-05-016 admin-configured back on the home screens
  const linkSub = useRef<{ remove(): void } | null>(null);  // §18 incoming-link listener (set in onReady)
  useEffect(() => () => linkSub.current?.remove(), []);
  useEffect(() => startImportantDigest(), []);   // 034 (features.importantDigest, OFF)
  useEffect(() => startStyleWeekly(), []);   // My Style once a week (features.myStyle, OFF)
  useEffect(() => startMyDayReminders(), []);   // My Day (features.myDayReminders, OFF)
  useEffect(() => startMomentBell(), []);   // the daily moment (features.dailyMoment, OFF)
  useEffect(() => startFocusRing(), []);   // 045 (features.focusRing, OFF)
  useEffect(() => startComfortSync(), []);   // P19 (features.comfortSync, OFF)
  useEffect(() => {
    const wait = (p: any) => (p.hasHydrated() ? Promise.resolve() : new Promise<void>(r => p.onFinishHydration(() => r())));
    Promise.all([wait(useStore.persist), wait(useSession.persist), wait(useConfig.persist), loadToken(), startRecovery(() => feature('recovery'))]).then(() => {   // journey 1: recovery reads alongside the stores, not after them
      setTimeout(bootOk, READY_MS);   // L1776: a start that lives READY_MS was good
      const space = qs()?.get('space');   // HGV2-30: /app/?space=hush|glow opens the web app in that side (website "Log in to Hush/Glow")
      if (space === 'hush' || space === 'glow') useSession.getState().setModule(space === 'hush' ? 'chat' : 'social');
      setReady(true); refresh(); loadConfig().then(() => { if (feature('rootedWarning') === true) return require('./src/lib/rootCheck').warnOnce(); }).catch(() => {}); if (Platform.OS !== 'web') import('./src/lib/pinning').then(m => m.startPinning(useSession.getState().apiUrl)).catch(() => {});      // certificate pinning: only with a signed answer (app_packages.py)
    });
    startWellbeingNudges();   // R4 reminders the person set themselves
    registerEngine();      // RAJI on the phone: only says the engine is there, nothing is opened or downloaded
    startUsageReporter();  // wellbeing minutes (admin switch: features.wellbeing)
    import('./src/lib/safeWord').then(m => m.sendAlarm()).catch(() => {});      // an alarm that still waits for a connection
    const sub = AppState.addEventListener('change', s => { if (s === 'active') { loadConfig(); if (Date.now() - (useSession.getState().lastSync ?? 0) > 15_000) refresh(); } });      // the whole /bootstrap only when the last one is older than 15 s (useLiveSync's rule): a quick switch to another app and back asked for 100 posts again
    // After sign-in, token restore or an account switch, fetch the signed-in config at once (the profile's language,
    // per-person switches): otherwise the pre-login config stays until the next refresh or a reload.
    const stopAuth = useSession.subscribe((n, p) => { if (n.token && (n.token !== p.token || n.activeId !== p.activeId)) loadConfig(); });
    const stopConfig = startConfigRefresh({ minutes: () => limit('configRefreshMin', REFRESH_MIN), open: () => AppState.currentState === 'active', ageMs: () => Date.now() - (useConfig.getState().loadedAt ?? 0), load: loadConfig });
    const pulse = setInterval(() => { if (online() && AppState.currentState !== 'background' && !hushPulses) chat.pulse().catch(() => {}); }, 15000);      // the Hush tabs ask /pulse themselves while they are open: one asker, not two
    return () => { sub.remove(); stopAuth(); stopConfig(); clearInterval(pulse); };
  }, []);
  const mode = useSession(s => s.mode); const module = useSession(s => s.module); const modules = useConfig(s => s.cfg.modules);
  const lookV = useThemeVersion(x => x.v); const lookSeen = useRef(lookV); const lookState = useRef<any>(undefined);      // live look change (theme/liveSheet)
  const uiLang = useConfig(s => s.cfg.resolvedFor?.lang ?? 'en');      // translated screens redraw when the language changes (extract-strings)
  // One start picture (owner 27 Dec): the same view stays from here until the first page is drawn; the app is built underneath it.
  const framed = (app: React.ReactNode) => <View style={{ flex: 1, backgroundColor: START.blue }}>{app}<StartCover module={module} ready={ready} leave={drawn} /></View>;
  if (!ready) return framed(null);
  const q = qs(); const rawTarget = allowedWebTarget(q?.get('s'));   // anyone can send a web link: only listed screens, with checked params
  const target = rawTarget ? (allowedWebTab(tabAlias(rawTarget)) ?? rawTarget) : rawTarget;   // a config alias may only lead to another tab
  const chatRoot = landOn(modules, module === 'chat' ? 'chat' : 'social') === 'chat' && mode === 'online';
  const root = chatRoot ? 'ChatMain' : 'Main';
  const keyGone = Platform.OS === 'web' && mode === 'online' && !useSession.getState().token;      // a browser tab opened again
  const initial = startScreen(target, mode, root, keyGone);
  const onReady = () => {
    // §18 deep links: a link that opened the app, and links tapped while it runs, go through the server's resolver.
    // vl9 13 Dec: vibeloop://open/Chats from the Glow side opened Home; a tab name goes through its tab stack (Main / ChatMain).
    const go = (route: string, params?: any) => { try { const own = pageOf(route), r = tabAlias(route); if (own) (navRef as any).navigate(own, params); else if (isTab(SOCIAL_TABS, r)) (navRef as any).navigate('Main', { screen: r, params }); else if (isTab(CHAT_TABS, r)) (navRef as any).navigate('ChatMain', { screen: r, params }); else (navRef as any).navigate(route, params); } catch {} };
    Linking.getInitialURL().catch(() => null).then(u => { void reopenLast(() => !u && !target && initial === root && navRef.getRootState()?.routes.length === 1, go); openIncoming(u, go); }).catch(() => {});
    linkSub.current?.remove(); linkSub.current = Linking.addEventListener('url', e => { openIncoming(e.url, go); });
    if (keyGone) flash($t('app.web.tab_closed', 'Please sign in again. This browser forgets you when its tab is closed.'), 'err', () => {}, $t('app.web.ok', 'OK'));
    if (!target || initial === 'Onboarding' || initial === 'SignIn') return;
    const own = rawTarget && pageOf(rawTarget);
    if (own) navRef.navigate(own as never);
    else if (Object.keys(SOCIAL_TABS).includes(target)) navRef.navigate('Main', { screen: target });
    else if (Object.keys(CHAT_TABS).includes(target)) navRef.navigate('ChatMain', { screen: target });
    else { const params = webParams(target, k => q?.get(k) ?? null); if (params && Object.keys(STACK).includes(target)) navRef.navigate(target, params); }
  };
  // Live look: a light / dark / glass change redraws the tree with the new tokens and opens it on the screen the person was on.
  if (lookSeen.current !== lookV) { lookSeen.current = lookV; try { lookState.current = navRef.isReady() ? navRef.getRootState() : undefined; } catch { lookState.current = undefined; } }
  return framed(
    <SafeAreaProvider initialMetrics={initialWindowMetrics /* without it the first draw was an empty page */} style={{ backgroundColor: C.bg }}>
      <QuickHide goHome={() => { try { if (navRef.isReady()) (navRef as any).navigate(chatRoot ? 'ChatMain' : 'Main'); } catch {} }}>
      <AppStatusBar mod={chatRoot ? "chat" : "social"} />
      <AppErrorBoundary>
      <NavigationContainer key={rootKey(uiLang, lookV)} initialState={lookState.current} ref={navRef} onReady={() => { onReady(); trackRoute(); requestAnimationFrame(() => setDrawn(true)); }} onStateChange={trackRoute} documentTitle={{ enabled: false }} theme={{ ...DefaultTheme, colors: { ...DefaultTheme.colors, background: C.bg } }}>
        <ShareInbox go={(r, p) => { if (navRef.isReady()) navRef.navigate(r, p); }} />
        <ShareSheetHost go={(r, p) => { if (navRef.isReady()) (navRef as any).navigate(r, p); }} />
        {/* a row (RAJI may stand beside the page): the column is centred by the row. alignSelf 'center' centres up and down here and took the page's whole height away on a computer */}<HandyRoot go={p => { if (navRef.isReady()) (navRef as any).navigate(p); }}><View style={{ flex: 1, flexDirection: 'row', justifyContent: 'center' }}><View style={[{ flex: 1, minWidth: 0 }, col && { width: '100%', maxWidth: WEB_COL, paddingTop: vsp(12), overflow: 'hidden' }]}>
        <Stack.Navigator UNSTABLE_router={onePageBack as any} initialRouteName={initial} screenLayout={desk ? ({ children, route, navigation }: any) => (DESK_HOME.has(route.name) ? children : <DeskPage navigation={navigation} wide={route.name === 'ChatRoom' || /^Shop(Home|Search|Product|Compare)$/.test(route.name)}>{children}</DeskPage>) : undefined} screenOptions={{ headerShown: false, freezeOnBlur: true, contentStyle: { backgroundColor: C.bg }, animation: pageMove(wornFestival(), reduceMotion()) }}>
          <Stack.Screen name="Onboarding" component={Onboarding} />
          <Stack.Screen name="SignIn" component={SignIn} />
          <Stack.Screen name="AccountRecovery" component={AccountRecovery} />
          {/* no fade between Glow and Hush: the old side went half see-through over a dark window, which looked like the app blinking (owner's phone, 14 Dec) */}
          <Stack.Screen name="Main" component={GlowSide} options={{ animation: 'none' }} />
          <Stack.Screen name="ChatMain" component={HushSide} options={{ animation: 'none', contentStyle: { backgroundColor: CC.bg } }} />
          {Object.entries(GATED).map(([k, Comp]) => <Stack.Screen key={k} name={k} component={Comp} {...(k === 'Comments' && overPage ? { options: OVER_PAGE } : {})} />)}
        </Stack.Navigator>
        </View><RajiSide navRef={navRef} /></View></HandyRoot>
        <RajiDot navRef={navRef} />
      </NavigationContainer>
      <WebExtras />
      {later ? <TourNow /> : null}
      </AppErrorBoundary>
      <ConsentGate />
      {later ? <LocationConsentHost /> : null}
      {later ? <SnapShotHost /> : null}
      {later ? <AdsAboutHost /> : null}
      {later ? <WellbeingNudge /> : null}
      <PlayerHost />
      {later ? <><KindNudge /><LowBatteryHost /><LightSignalHost /><PictureWordsHost /><HomeWidgetHost /><ButtonTipHost /></> : null}
      <BlockedPost navigate={(r, p) => { try { (navRef as any).navigate(r, p); } catch {} }} />
      {later ? <AnnouncementHost /> : null}
      <KeyHost />
      {later ? <><LiveShareHost /><DriverPlaceHost /><HelpHost navRef={navRef} /><WalkHost navRef={navRef} /><RingHost navRef={navRef} /></> : null}
      {later ? <InAppHost /> : null}
      <LinkSheetHost />
      <FlashHost />
      <LeaveDialog />
      <DialogHost hush={chatRoot} />
      {later ? <PromoInterstitial /> : null}
      <StepUpHost />
      {later ? <AskQuality /> : null}
      <MenuHost navigate={r0 => { try { const r = tabAlias(r0); (navRef as any).navigate(...(isTab(SOCIAL_TABS, r) ? ['Main', { screen: r }] : isTab(CHAT_TABS, r) ? ['ChatMain', { screen: r }] : [r])); } catch {} }} />
      {later ? <SlowNetworkPill /> : null}
      {later ? <UpdateNote /> : null}
      {later ? <MaintenanceSoon navigate={r => { try { (navRef as any).navigate(r); } catch {} }} /> : null}
      {later ? <PartyWindow /> : null}
      <CallHost nav={navRef} />
      <GateOverlay />
      <PrivacyCover />
      <QuickHideCover /><AppLockOverlay />
      </QuickHide>
    </SafeAreaProvider>
  );
}
