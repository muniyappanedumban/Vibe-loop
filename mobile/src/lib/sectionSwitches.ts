// Owner 30 Nov item 2: every Glow/Hush section shows only when its admin switch is on. One switch system: cfg.features.
// Route name -> features.<name> (list: .coord/SECTIONS_WITHOUT_SWITCH_vibeloop2.md, confirmed by vibeloop1; meSections and
// followLists stay core). Account, safety, law and money-owed screens are never listed here. A missing key = on.
import { payRouteSeen, payRouteShown, type PayKind, type PaySee } from './payKinds';
import { routeShown } from './sides';
export const SECTION_SWITCH: Record<string, string> = {
  CallLinks: 'callLinks', CallSummary: 'callSummaryShare', CallLinkOpen: 'callLinks', GroupInvites: 'groupInvites', QrJoin: 'groupInvites', SafetyNumber: 'safetyNumbers', CollabRequests: 'collabRequests',
  CreateHub: 'createHub', CreatorTools: 'creatorTools', Duet: 'duets', FeedPrefs: 'feedPrefs', IconKit: 'iconKit', IconKitScreen: 'iconKit',
  LeadFormFill: 'leadForms', Library: 'library', JoinLoop: 'loops', LiveRoom: 'live', Live: 'live', Loops: 'loops', Nearby: 'nearby', Orbit: 'nearby',
  Assessments: 'assessments',
  HoodEvents: 'hoodPlus', PostArchive: 'postArchive', Recall: 'recall', StudioFx: 'studioFx',
  GlowExtras: 'addonsHub', HushExtras: 'addonsHub', WorkWithMe: 'brandEnquiries', BrandEnquiries: 'brandEnquiries', Features: 'catalog',
  Earnings: 'earn', Stash: 'earn', BackstagePass: 'earn', Props: 'earn', CashFlow: 'earn', CreatorInsights: 'insights', Vault: 'keepers',
  Learn: 'levelUp', MemeMaker: 'memeMaker', PosterMaker: 'posterMaker', MakerLink: 'makerFromLink', Emergency: 'travelEmergency', PrivateLink: 'privateShareLinks', DesignMaker: 'designMaker', StoryMaker: 'storyMaker', PhotoMaker: 'photoMaker', AdPictures: 'adPictures', MyStyle: 'myStyle', RajiAsk: 'raji01', RajiBusiness: 'rajiBusiness', BusinessHub: 'loopvibBusiness', BusinessCustomers: 'bizCustomers', BusinessNumbers: 'bizNumbers', BusinessReviews: 'bizReviews', BusinessComplain: 'bizCases', BusinessCases: 'bizCases', BusinessSetup: 'loopvibBusiness', ShopVehicles: 'shopVehicles', RentVehicles: 'shopVehicles', TravelListings: 'travelListings', StayFind: 'travelListings', DriveAlerts: 'travelDriveAlerts', Cheers: 'socOriginals', First100: 'socOriginals', ColorDay: 'socOriginals', Fame: 'socOriginals',
  FestivalFlow: 'festivalFlow', FoodieStreets: 'foodieStreets', MostLists: 'mostLists', LookSearch: 'lookSearch', DesiVibes: 'desiVibes', StateLeague: 'stateLeague', ShopHygiene: 'shopHygiene', CreatorMap: 'creatorMap',
  ProfilePreview: 'profilePreview', ThoughtChain: 'thoughtChains',
  // admin switch audit (vibeloop7, .coord/ADMIN_SWITCH_GAPS_vibeloop7.md): Glow screens that had only the screens.<route> switch
  BlinkChain: 'blinkChains', BlinkStickersEdit: 'blinkStickers', LoopDetail: 'loops', Copilot: 'createHub', Blog: 'blog', Scheduled: 'scheduledPosts',
  Badges: 'profileBadges', Emoji: 'vibeMoji', Memory: 'brainMap', LoveTrail: 'loveTrail', SaveStack: 'saveStack', MoodDrop: 'moodDrop',
  MediaKit: 'mediaKit', LoopRules: 'loopRules', ContactNote: 'contactNotes', SpokenSearch: 'spokenSearch',
  RateCard: 'rateCard', BrandDeals: 'brandQuotes', SimilarCreators: 'creatorPeers', AgencyDesk: 'creatorAgency',
};
/** Sections on the list that are not stack routes of their own (tabs, inner pages): their entry points still need hiding. */
// Tabs are not stack routes: Explore (discover) and the V2 tabs (navV2, already server-driven by features.navV2) are hidden by
// the tab list, not by Gate. Insights.tsx's privacy and copyright pages are safety screens and stay unswitched.
export const SWITCH_NOT_WIRED: string[] = [];  // Explore tab: navItems in lib/config.ts reads features.discover
export const NEVER_SWITCHED = ['SignIn', 'Onboarding', 'Account', 'Security', 'Privacy', 'MutedAndBlocked', 'JoinFee', 'Payments', 'Payouts', 'PayoutDetails', 'SupportTickets', 'MeSections', 'FollowList', 'PrivacyDashboard', 'Copyright', 'CopyrightReport', 'Wellbeing', 'Payments', 'PaymentResult'];
/** Off unless the admin turns them on (owner: location is admin-only), also with an old or missing config. */
export const DEFAULT_OFF = ['rateCard', 'brandQuotes', 'creatorPeers', 'creatorAgency', 'nearby', 'hoodPlus', 'assessments', 'socOriginals', 'festivalFlow', 'foodieStreets', 'mostLists', 'lookSearch', 'desiVibes', 'profilePreview', 'thoughtChains', 'mediaKit', 'loopRules', 'contactNotes', 'spokenSearch'];
/** First release (owner 30 Nov): 18+, NO ads, NO payments. Ads and money screens are opt-in: unreachable unless the
 *  server explicitly sends every listed feature as true (same rule as useMoney). Own payment history (Payments) and
 *  money owed (Payouts, PayoutDetails) stay reachable by law, read-only on the server side. So do statements and bought
 *  access (vibeloop3 M1): BusinessBilling (prepaid wallet, invoices), Earnings, CashFlow, BackstagePass, Props are never
 *  opt-in here; their entry points are hidden while money is off and the server answers them read-only. */
export const MONEY_STAYS_REACHABLE = ['Payments', 'Payouts', 'PayoutDetails', 'BusinessBilling', 'Earnings', 'CashFlow'];      // the plan somebody has stays under Subscription; BackstagePass and Props only sell (PAID_ROUTES, owner 17 Dec)
export const OPT_IN_ROUTES: Record<string, string[]> = {
  // Ads Manager in the app follows its one main switch (Admin > Main switches): off = none of its pages opens, also once money and ads are on.
  // While payments are closed it is drafts only: the server refuses spending. BusinessBilling (money owed, invoices) is never listed here.
  ...Object.fromEntries(['Business', 'BusinessCampaignNew', 'BusinessCampaign', 'BusinessLeads', 'AdsMore', 'AdsCreatives', 'AdsReports', 'AdsLibrary', 'AdsAi', 'AdsLearn', 'AdsNotifications', 'AdsSame'].map(r => [r, ['adsManagerApp']])),
  // RAJI's pages follow the RAJI main switch (RajiAsk has its own switch, which needs it)
  ...Object.fromEntries(['Ads', 'Ai', 'Create', 'Inbox', 'Integrations', 'Learn', 'Outreach', 'Phone', 'Plans', 'Rules', 'Settings', 'Shield', 'Studio', 'Support', 'Tasks', 'Team', 'Tools', 'Vision', 'Write'].map(r => ['Rji' + r, ['rji']])),
  RajiFolders: ['rji', 'rajiFolders'], SpecialAccounts: ['specialAccounts'],
  // Rows of "More in Glow" and "More in Hush" whose own flag names no add-on: the page's real switch, so no row leads to "isn't switched on yet"
  // (found on the phone, 26 Dec: Local business, Ask or share a link, Safe search).
  LocalBuzz: ['businessBuzz'], OrgUpdates: ['businessBuzz'], AskOrShare: ['questionPosts|linkPosts'], SafeSearch: ['safeSearch'],
  RegionalHoods: ['regionalCommunities'], MoveChats: ['chatMovePhone'], FileTransfer: ['fileTransfers'], ChatBackup: ['chatBackup'],
  ProfileOptions: ['hideMetrics|profileLayout|profileOrder|videosFriends'],
  RjiAds: ['rji', 'adsManagerApp'],      // RAJI's ad help goes with the Ads Manager
  BoostCreate: ['money', 'ads'], Boosts: ['money', 'ads'], BoostDetail: ['money', 'ads'],
  Stash: ['money'], CreatorPlan: ['creatorTools'], DropTools: ['creatorTools'], CreatorLearn: ['creatorTools'], CreatorPlanner: ['creatorTools'], DropLabels: ['creatorTools'], SeriesView: ['creatorTools'], AskRemoval: ['creatorTools'], CreatorBooks: ['money', 'creatorBooks'], CreatorSales: ['money', 'creatorSales'],
  TravelPlace: ['travel'], TravelGuide: ['travel', 'travelGuide'], TravelSettings: ['travel|view360'],   // R154; a|b: one is enough
  TravelHome: ['travel', 'travelHome'], TravelList: ['travel', 'travelList'], TripCost: ['travel', 'travelCost'], WaysToGo: ['travel', 'travelGo'], LocalGuide: ['travel', 'travelLocal'], Trips: ['travel', 'travelTrips'], TripTickets: ['travel', 'travelTrips', 'travelTickets'], Trip: ['travel', 'travelTrips'],   // places screens (vibeloop7's sweep): the server's own switches, OFF until the admin opens them
  Engines: ['photoBooth|autoCollage|mirrorLens|fourInRow|friendOrbit|dailyMoment|weekRecap|vibeDeck|loopCode|rackFocus|stepInside|lightMixer|cinemagraph|studioLight|hologram|portalWindow|materialMe|timeSlice|titleBehind|multiMe|longExposure|innerWorld|colourWheels|filmPoster|dollyZoom|struckMedal|holoPass|chromeName|signGlass|photoTrailer|photoTable|photoCuts|wallPaint|sceneWords|weekAura|livingTicket|crowdLights|liveDial|roomRadar|trendStorm|thirdUmpire|nextBall|dayInSixty|rajiOrb|holdYes|circleAsk|wayRace|nightCurve|washFloor|pointRoom|stickyMarks|doorEye|lampMood|hallSeat|filmChoices|scoreScene|cameraRail|foleyPads|frontRow|endlessDive|photoWall|doorClock|partyBox|shopAisle|fridgeLight|cartBeat|productDuel|unboxMoment|dishApart|craveMap|surpriseDish|warmClock|kitchenCity|flameDial|pauseShop|hourMenu|typedAlive|tripGlobe|dreamPlace|goldenSeat|balconyView|dronePreview|routeFilm|fitsRide|beatRain|brightWay|riderHud|festivalScene|ghostRun|shadowPose|voiceFlyer|secretDoor|lightHockey|towerOfUs|laserLine|fitFilm|clothTouch|jewelLight|livingWindow|dropCurtain|lanternSky|colourStorm|candleBlow|petStar|familyFrame|walkHome|fanRiver|skillReel|avatarMove|crowdChoir|danceTrail|beatRelay|scratchDeck|bassRoom|duetLine'],   // the social engines' pages; each also checks its own switch
  FestivalDays: ['festivalLooks'],   // festival_looks.py
  MyAlgorithm: ['myAlgorithm'],   // my_algorithm.py
  CompanyPanel: ['enterprise'],   // enterprise.py
  OneTap: ['oneTap'], OneTapShop: ['oneTap'], WorthItCompare: ['worthit'], WorthItEdit: ['worthit'],
  MeetingNew: ['meetingPages'], MeetingView: ['meetingPages'],
  Downloads: ['downloadManager'], MediaLibrary: ['mediaLibrary'],   // R179, OFF until the admin opens them
  PostAlerts: ['postAlerts'], DeletedPosts: ['deletedPosts'], NewParts: ['newParts'], WhatsNew: ['whatsNew'], LinkGone: ['linkGone'], LinksOpened: ['linksOpened'], AllFiles: ['allChatFiles'],   // more_glow.py, more_chat.py
  CreatorRewards: ['creatorLevels|creatorMilestones|creatorSeasons'],
  OldMoods: ['moodArchive', 'vibeArchive', 'statuses'],   // mood_archive.py
  Institutions: ['campusBuzz', 'institutions'], Institution: ['campusBuzz', 'institutions'],      // MyWork stays open: a yes can be taken back at any time
  ShopCook: ['shop', 'shopCookFor'], ShopCorner: ['shop', 'shopCreators'], HomeServices: ['shop', 'shopHome'], CateringHome: ['shop', 'catering'], CateringFind: ['shop', 'catering'], CateringProvider: ['shop', 'catering'], CateringBook: ['shop', 'catering'], CateringBooking: ['shop', 'catering'], CateringCompare: ['shop', 'catering'], CateringSetup: ['shop', 'catering'], CateringDesk: ['shop', 'catering'], HomeHelper: ['shop', 'shopHome'], ShopGuides: ['shop', 'shopGuides'], LiftParcel: ['lift', 'liftParcels'], SharedBoard: ['sharedBoard'], EventPlan: ['ownApps', 'ownEventPlan'], ShopStoreManyPictures: ['shop', 'shopManyPictures', 'adPictures'], ShopBook: ['shop', 'shopBookings'], ShopBookingSetup: ['shop', 'shopBookings'], ShopStoreBookDays: ['shop', 'shopBookings', 'bookDays'], ShopPrint: ['shop', 'shopPrint'], ShopPrintPrices: ['shop', 'shopPrint'],      // ShopPrints stays open: a job already sent is finished
  PostChoices: ['loopPaths'], ShopFlash: ['shop', 'shopFlash'], ShopBids: ['shop', 'shopBids'], ShopBidSetup: ['shop', 'shopBids'], ShopVisits: ['bizQrVisits'], ShopVisit: ['bizQrVisits'], WinBack: ['bizWinBack'], WinBackOffers: ['bizWinBack'], MessagePlans: ['bizMessagePlan', 'bizBroadcast'], BusinessWeek: ['bizWeek'], BusinessSuppliers: ['bizSuppliers', 'loopvibBusiness'], BusinessPlaces: ['bizPlaces', 'loopvibBusiness'], FamilyAlert: ['familyShield'],
  FamilyPeople: ['familyPeople'], MyBills: ['ownBills'], MyBookings: ['myBookings'], ShopGifts: ['shop', 'shopGifts'], Transaction: ['transactions'], BillSend: ['billSend'], MyMoney: ['moneyBook'], MoneyBook: ['moneyBook'], MoneySetup: ['moneyBook'], MoneyPeople: ['moneyBook', 'moneyTogether'], MoneyBills: ['bizBills'], MoneyBill: ['bizBills'], MoneyBillEdit: ['bizBills'], MoneyBillLook: ['bizBills'], AllBusiness: ['businessList'], ShopHome: ['shop'], ShopKinds: ['shop'], ShopSearch: ['shop'], ShopNear: ['shop', 'shopNear'], ShopProduct: ['shop'], ShopReviews: ['shop', 'shopReviews'], ShopRatings: ['shop', 'shopReviews', 'storeReviews'], ShopCompare: ['shop', 'shopCompare'], ShopCart: ['shop'], ShopCheckout: ['shop'], ShopMine: ['shop'], ShopWishes: ['shop', 'shopWishes'], ShopOffers: ['shop', 'shopOffers'], ShopPoints: ['shop', 'shopRewards'], ShopSettings: ['shop'], LiftGo: ['lift'], LiftFind: ['lift'], LiftChoice: ['lift'], LiftTip: ['lift', 'liftTips'], OwnApp: ['ownApps'], OwnTogether: ['ownApps|shopGroupCart', 'ownTogether|shopGroupCart'], OwnFamily: ['ownApps', 'ownFamily'], OwnNotes: ['ownApps', 'ownNotes'], OwnLost: ['ownApps', 'ownLost'], ShopBrandList: ['shop', 'shopBrands'], ShopBrand: ['shop', 'shopBrands'], ShopBrandChoice: ['shop', 'shopBrands'],   // the shop, buyer's side; my orders, an order, a problem and the bill stay open for orders already placed
  ShopStoreLinks: ['shop', 'shopLinks'], ShopBrands: ['shop'], ShopMyBanners: ['shop'], ShopBannerChoice: ['shop'],   // the shop's banners and links
  PartyJoin: ['watchParty'], PlayerSettings: ['inAppPlayer', 'playerEverywhere'], PhoneVideos: ['inAppPlayer', 'playerEverywhere', 'playerOpenWith'],   // media_player.py
};
/** Pages that are only about paying (Z2): open when the admin opened that kind of payment for this person. Receipts, refunds, my plan and what was bought are not here. */
export const PAID_ROUTES: Record<string, PayKind[]> = { Stash: ['product'], BackstagePass: ['subscription'], Props: ['tip'], BoostCreate: ['ad_topup'] };
/** Pages the admin may hide one by one (Z4); visible unless the server leaves them out of pay.see. */
export const SEEN_ROUTES: Record<string, PaySee> = { MyReceipts: 'receipts', MyReceipt: 'receipts', RefundRequests: 'refunds', Payments: 'paid', Purchases: 'paid', Payouts: 'owed', Earnings: 'owed' };
export const sectionOn = (route: string, features: Record<string, boolean> | undefined) => { if (!routeShown(route)) return false; if (SEEN_ROUTES[route] && !payRouteSeen(SEEN_ROUTES[route])) return false; if (PAID_ROUTES[route] && !payRouteShown(PAID_ROUTES[route])) return false; const need = OPT_IN_ROUTES[route]; if (need && !need.every(k => k.split('|').some(x => features?.[x] === true))) return false; const f = SECTION_SWITCH[route]; if (!f) return true; return DEFAULT_OFF.includes(f) ? features?.[f] === true : features?.[f] !== false; };
/** Glow/Hush Extras: whether an entry is listed. Its own add-on switch, if it has one, and its section's switch, so a row never leads to a "switched off" page. */
export const extraShown = (e: { route: string; flag?: string }, addons: any, features: Record<string, boolean> | undefined) => { const [m, k] = (e.flag ?? '').split('.'); return addons?.[m]?.[k] !== false && sectionOn(e.route, features); };
/** Tab filter: a nav item shows when enabled; Explore (Drift) is the discover section and follows features.discover. */
export const navShown = (n: { key: string; enabled: boolean }, features: Record<string, boolean> | undefined) => n.enabled && !(n.key === 'Explore' && features?.discover === false);
