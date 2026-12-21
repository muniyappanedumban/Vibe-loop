// Owner's main switches for Glow and Hush (Admin > Main switches; cfg.modules): off = gone, and the other side keeps working.
// Pure rules; components/SideGate.tsx, ModuleSwitch.tsx and Gate.tsx use them. A missing value = on (an old or not yet loaded config).
export type Side = 'social' | 'chat';
type Modules = Partial<Record<Side, boolean>> | undefined;
export const sideOpen = (m: Modules, side: Side): boolean => m?.[side] !== false;
export const otherSide = (s: Side): Side => (s === 'chat' ? 'social' : 'chat');
/** Where a person lands who wants `want`: that side, else the other one, else nowhere (both off). */
export const landOn = (m: Modules, want: Side): Side | null => (sideOpen(m, want) ? want : sideOpen(m, otherSide(want)) ? otherSide(want) : null);
/** Pages that belong to one side only. Account, safety, privacy, money owed, downloads of one's own data and settings are never here:
 *  they stay reachable whatever is off. */
const GLOW = `Highlights Sparks NewPost PostDetail Scheduled EditPost Drafts BlinkChain WatchParty PublishPreview PostQr GlowExtras GlowMessages DailySpark Spotlight Comments SaveStack
  Loops NewLoop LoopDetail JoinLoop LoopBattles LoopRules CreateHub Copilot StudioHub MemeMaker PosterMaker MakerLink LiveRoom Live CreatorHub CreatorInsights TrialVideos CreatorTools EchoChain
  BlinkStickersEdit DropSeries MakeCamera GreenScreen SlowMagic PlaceBlinks FeedPrefs MyAlgorithm GlowBusiness CreatorProfile WhatOthersSee Saved MoodDrop LoveTrail YourActivity Vault Editor Audio OneTap OneTapShop WorthIt WorthItCompare WorthItEdit FanReact ReleaseGate PostArchive BlinkArchive Highlights Duet
  ThoughtChain JoinClips StudioEditor StudioTemplates StudioFx StudioTools VideoTimeline DiscoveryReset TopicPage FestivalFlow FoodieStreets MostLists LookSearch DesiVibes StateLeague CreatorMap Premieres PremiereView Recall CollabRequests BoostCreate
  Asks Trails TrailView TrailNew Cheers First100 ColorDay Fame SeriesView VibeSphere DropTools DropLabels DuetSettings HeldComments DuoFeed LockPost PostAlerts DeletedPosts CreatorPlanner CreatorGrowth AudienceGrowth ReachWindows
  LoopPulse OpenLoops CreatorLearn CreatorMemory Competitions CompetitionView BrandPage DualCamera
  LoopTools CreatorTeam Constellation VibeTrace VibeCapsules VibeFlow VibeStage VibeMarket ForgeTeam RetentionView AskOrShare FollowRequests ScriptTogether`.split(/\s+/);
const HUSH = `ElderMode ChatRoom ChatMedia AllFiles NewChat ShareToChat ChatSearch Starred ChatDecisions StatusCompose StatusView MoodSettings CreateTown TownRoom Channels Channel BubbleMojiGallery
  HushCatchUp HushFriendsPage HushVibesPage HushExtras HushTab GroupInvites GroupInfo GroupThread SharedBoard JoinCode QrJoin Call GroupCall CallLog CallSummary CallLinks CallLinkOpen SnapView HushBusiness BizInbox BizInboxChat BizChatTools BizBroadcasts BizShop BizCatalogue BizOrders OrderProof BizBook CallPlanNew HoodEvents RegionalHoods PublicGroups ChatTasks ChatApprovals ChatGamesList ChatGameRoom
  HushProfile HushPerson HushNotifications HushChats HushOldImport HushOldChat HushArchive HushCalls HushVault PrivateUnlock PrivateChatSettings Pacts VibeCircle VibeBridge SendToDevices`.split(/\s+/);
const SIDE: Record<string, Side> = { ...Object.fromEntries(GLOW.map(r => [r, 'social'])), ...Object.fromEntries(HUSH.map(r => [r, 'chat'])) };
export const sideOfRoute = (route: string): Side | null => SIDE[route] ?? null;
export const routeSideOpen = (m: Modules, route: string): boolean => { const s = sideOfRoute(route); return !s || sideOpen(m, s); };
export const SIDE_ROUTES = Object.keys(SIDE);
// Lists of rows and tiles ask sectionOn(route, features): the config store tells it here which side is closed, so a row never leads to a page that is off.
let now: Modules;
export const setSides = (m: Modules) => { now = m; };
export const routeShown = (route: string): boolean => routeSideOpen(now, route);
/** A help page about one side ("glow", "hush") goes with that side; "both" and anything else stays. */
export const pageSideOpen = (module?: string): boolean => (module === 'glow' ? sideOpen(now, 'social') : module === 'hush' ? sideOpen(now, 'chat') : true);
export const hushShown = (): boolean => sideOpen(now, 'chat');
export const glowShown = (): boolean => sideOpen(now, 'social');
/** Notices of a closed side are not listed; safety, account and money notices always are. */
export const noticeShown = (n: { module?: string | null; kind?: string; route?: string | null }): boolean =>
  ['security', 'safety', 'account', 'copyright', 'approval', 'payment', 'earning'].includes(n.kind ?? '') || ((n.module !== 'chat' || hushShown()) && (n.module !== 'social' || glowShown()) && routeShown(String(n.route ?? '')));
