// Whether a row on a Me page is shown. The screen's own switch counts even when the row doesn't name it: sections saved by an admin may
// carry no `needs`, and a row must not lead to a "switched off" page. ROUTE_NEEDS must equal App.tsx's needs(...) (test/meSections.test.ts).
export const ROUTE_NEEDS = new Map<string, string>([
  ['AccountHub', 'newAuthUI'],
  ...['HushSettings', 'HushProfile', 'HushPrivacy', 'HushBlocked', 'HushNotifications', 'HushChats', 'HushArchive', 'HushCalls', 'HushSecurity', 'HushStorage', 'HushAbout'].map(r => [r, 'hushSettings'] as [string, string]),
  ['LeadFormFill', 'leadForms'], ['FaceTints', 'faceLenses'], ['BubbleMojiGallery', 'bubbleMojiGallery'], ['Call', 'calls'], ['GroupCall', 'groupCalls'], ['CallLog', 'calls'], ['LiveCamera', 'liveCamera'], ['SnapView', 'snaps'], ['HushCatchUp', 'hushCatchUp'], ['StatusView', 'statuses'], ['MoodSettings', 'statuses'], ['CreateTown', 'towns'], ['VibeControl', 'vibeControl'], ['FollowRequests', 'followRequests'], ['CreatorTeam', 'creatorTeams'],
  ['LeadFormFill', 'leadForms'], ['FaceTints', 'faceLenses'], ['BubbleMojiGallery', 'bubbleMojiGallery'], ['Call', 'calls'], ['GroupCall', 'groupCalls'], ['CallLog', 'calls'], ['LiveCamera', 'liveCamera'], ['SnapView', 'snaps'], ['HushCatchUp', 'hushCatchUp'], ['StatusView', 'statuses'], ['MoodSettings', 'statuses'], ['CreateTown', 'towns'], ['VibeControl', 'vibeControl'], ['FollowRequests', 'followRequests'], ['DropSeries', 'dropSeries'],
  ['CashFlow', 'money'], ['Features', 'trendcheck'],   // not in App.tsx's needs(): as the default rows have it
]);
const OPT_IN = new Set(['money', 'trendcheck', 'travelList', 'travelTrips', 'travelGuide']);
type Flags = Record<string, unknown>;
const one = (feats: Flags, n: string) => (OPT_IN.has(n) || n.startsWith('biz') || n === 'vibeMarket' || n === 'glowBusiness' ? feats[n] === true : feats[n] !== false);   // glowBusiness: OFF unless on   // vibeMarket: OFF unless on   // biz*: OFF unless switched on (R163)
const on = (feats: Flags, n?: string) => !n || n.split('|').some(x => one(feats, x));   // 'a|b': shown when any of them is on
/** `names`: the routes this navigator has; empty = unknown, so nothing is hidden for that reason. */
export const rowShown = (r: { route: string; needs?: string }, feats: Flags, screens: Flags, names: string[]) =>
  screens[r.route] !== false && on(feats, r.needs) && on(feats, ROUTE_NEEDS.get(r.route)) && (!names.length || names.includes(r.route));
