// Owner 30 Nov item 2: every Glow/Hush section shows only when its admin switch is on. One switch system: cfg.features.
// Route name -> features.<name> (list: .coord/SECTIONS_WITHOUT_SWITCH_vibeloop2.md, confirmed by vibeloop1; meSections and
// followLists stay core). Account, safety, law and money-owed screens are never listed here. A missing key = on.
export const SECTION_SWITCH: Record<string, string> = {
  CallLinks: 'callLinks', CallLinkOpen: 'callLinks', GroupInvites: 'groupInvites', QrJoin: 'groupInvites', CollabRequests: 'collabRequests',
  CreateHub: 'createHub', CreatorTools: 'creatorTools', Duet: 'duets', FeedPrefs: 'feedPrefs', IconKit: 'iconKit', IconKitScreen: 'iconKit',
  LeadFormFill: 'leadForms', Library: 'library', LiveRoom: 'live', Live: 'live', Loops: 'loops', Nearby: 'nearby', Orbit: 'nearby',
  PostArchive: 'postArchive', Recall: 'recall', StudioFx: 'studioFx',
};
/** Sections on the list that are not stack routes of their own (tabs, inner pages): their entry points still need hiding. */
export const SWITCH_NOT_WIRED = ['addonsHub (Addons, Extras)', 'brandEnquiry', 'catalog', 'discover', 'earn (Earn, Money2)', 'insights', 'keepers', 'levelUp', 'memeMaker', 'navV2', 'posterMaker', 'socOriginals'];
export const NEVER_SWITCHED = ['SignIn', 'Onboarding', 'Account', 'Security', 'Privacy', 'MutedAndBlocked', 'Payments', 'Payouts', 'PayoutDetails', 'SupportTickets', 'MeSections', 'FollowList'];
export const sectionOn = (route: string, features: Record<string, boolean> | undefined) => { const f = SECTION_SWITCH[route]; return !f || features?.[f] !== false; };
