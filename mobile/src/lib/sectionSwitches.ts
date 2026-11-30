// Owner 30 Nov item 2: every Glow/Hush section shows only when its admin switch is on. One switch system: cfg.features.
// Route name -> features.<name> (list: .coord/SECTIONS_WITHOUT_SWITCH_vibeloop2.md, confirmed by vibeloop1; meSections and
// followLists stay core). Account, safety, law and money-owed screens are never listed here. A missing key = on.
export const SECTION_SWITCH: Record<string, string> = {
  CallLinks: 'callLinks', CallLinkOpen: 'callLinks', GroupInvites: 'groupInvites', QrJoin: 'groupInvites', CollabRequests: 'collabRequests',
  CreateHub: 'createHub', CreatorTools: 'creatorTools', Duet: 'duets', FeedPrefs: 'feedPrefs', IconKit: 'iconKit', IconKitScreen: 'iconKit',
  LeadFormFill: 'leadForms', Library: 'library', LiveRoom: 'live', Live: 'live', Loops: 'loops', Nearby: 'nearby', Orbit: 'nearby',
  PostArchive: 'postArchive', Recall: 'recall', StudioFx: 'studioFx',
  GlowExtras: 'addonsHub', HushExtras: 'addonsHub', WorkWithMe: 'brandEnquiry', BrandEnquiries: 'brandEnquiry', Features: 'catalog',
  Earnings: 'earn', Stash: 'earn', BackstagePass: 'earn', Props: 'earn', CashFlow: 'earn', CreatorInsights: 'insights', Vault: 'keepers',
  Learn: 'levelUp', MemeMaker: 'memeMaker', PosterMaker: 'posterMaker', Cheers: 'socOriginals', First100: 'socOriginals', ColorDay: 'socOriginals', Fame: 'socOriginals',
};
/** Sections on the list that are not stack routes of their own (tabs, inner pages): their entry points still need hiding. */
// Tabs are not stack routes: Explore (discover) and the V2 tabs (navV2, already server-driven by features.navV2) are hidden by
// the tab list, not by Gate. Insights.tsx's privacy and copyright pages are safety screens and stay unswitched.
export const SWITCH_NOT_WIRED: string[] = [];  // Explore tab: navItems in lib/config.ts reads features.discover
export const NEVER_SWITCHED = ['SignIn', 'Onboarding', 'Account', 'Security', 'Privacy', 'MutedAndBlocked', 'Payments', 'Payouts', 'PayoutDetails', 'SupportTickets', 'MeSections', 'FollowList', 'PrivacyDashboard', 'Copyright', 'CopyrightReport', 'Wellbeing', 'Payments', 'PaymentResult'];
/** Off unless the admin turns them on (owner: location is admin-only), also with an old or missing config. */
export const DEFAULT_OFF = ['nearby'];
export const sectionOn = (route: string, features: Record<string, boolean> | undefined) => { const f = SECTION_SWITCH[route]; if (!f) return true; return DEFAULT_OFF.includes(f) ? features?.[f] === true : features?.[f] !== false; };
/** Tab filter: a nav item shows when enabled; Explore (Drift) is the discover section and follows features.discover. */
export const navShown = (n: { key: string; enabled: boolean }, features: Record<string, boolean> | undefined) => n.enabled && !(n.key === 'Explore' && features?.discover === false);
