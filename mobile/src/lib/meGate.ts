// Whether a row on a Me page is shown. The screen's own switch counts even when the row doesn't name it: sections saved by an admin may
// carry no `needs`, and a row must not lead to a "switched off" page. ROUTE_NEEDS must equal App.tsx's needs(...) (test/meSections.test.ts).
export const ROUTE_NEEDS = new Map<string, string>([
  ['YourActivity', 'yourActivity'], ['ElderMode', 'elderMode'],
  ['PublishPreview', 'publishRules'], ['ProfessionDocs', 'professionPlans'],
  ['AccountHub', 'newAuthUI'],
  ['PastAnnouncements', 'pastAnnouncements'], ['SendFeedback', 'feedbackAnytime'],
  ['MyAvatar', 'myAvatar'], ['KolamMaker', 'kolamMaker'], ['BeatMaker', 'beatMaker'], ['FairDraw', 'fairDraw'], ['GameMaker', 'gameMaker'], ['StreetIssues', 'streetIssues'], ['TownWall', 'townWall'], ['KnowIt', 'knowIt'], ['HandWrite', 'handWrite'], ['NearChat', 'nearbyMesh'], ['LiveWall', 'liveWallpaper'], ['PoseCoach', 'poseCoach'], ['CalmSounds', 'calmSounds'], ['MathSteps', 'mathSteps'], ['SwaraTutor', 'swaraTutor'], ['SoundAlert', 'soundAlert'], ['StudyDecks', 'deckShare'], ['StarMap', 'starMap'], ['MakeSpace', 'spaceSaver'], ['PhotoColours', 'photoColours'], ['SpinMake', 'spinView'], ['MistMap', 'exploreFog'], ['AllPages', 'allPages'], ['EditedSigns', 'editedSigns'], ['PictureWords', 'pictureWords'], ['Handy', 'handy'], ['HandyAnswer', 'handy'], ['TownAsk', 'askTown'], ['NearNow', 'nearNow'], ['CartHere', 'cartHere'], ['AreaCuts', 'areaCuts'], ['BloodHelp', 'bloodHelp'], ['GroupPlan', 'chatPlan'], ['ElderCare', 'elderCare'], ['StoryBook', 'storyBook'], ['SkillPairs', 'skillPairs'], ['CapsulePair', 'capsulePair'], ['CrossPost', 'crossPost'], ['CrossNumbers', 'crossNumbers'], ['CrossRivals', 'crossRivals'], ['CrossInbox', 'crossInbox'], ['CreditAsks', 'creditRepost'], ['ShopWords', 'shopWords'], ['WaButton', 'waTaps'], ['PostTimes', 'bestTime'], ['VoiceMode', 'voiceMode'],
  ['CityMap', 'travelMap'], ['GlowMessages', 'glowMessages'],
  ...['HushSettings', 'HushProfile', 'HushPrivacy', 'HushBlocked', 'HushNotifications', 'HushChats', 'HushArchive', 'HushCalls', 'HushSecurity', 'HushStorage', 'HushAbout'].map(r => [r, 'hushSettings'] as [string, string]),
  ['LeadFormFill', 'leadForms'], ['TripStory', 'routeStory'], ['TrustedContacts', 'trustedContacts'], ['GlowNearby', 'glowNearby'], ['StudioExtras', 'studioExtras'], ['VouchAsk', 'trustedContacts'], ['PostQr', 'postQr'], ['InviteLink', 'inviteAttribution'], ['ScriptTogether', 'scriptTogether'], ['SendToDevices', 'deviceHandoff'], ['QrPairApprove', 'qrPair'], ['FaceTints', 'faceLenses'], ['BubbleMojiGallery', 'bubbleMojiGallery'], ['Call', 'calls'], ['GroupCall', 'groupCalls'], ['CallLog', 'calls'], ['LiveCamera', 'liveCamera'], ['SnapView', 'snaps'], ['HushCatchUp', 'hushCatchUp'], ['StatusView', 'statuses'], ['MoodSettings', 'statuses'], ['CreateTown', 'towns'], ['VibeControl', 'vibeControl'], ['FollowRequests', 'followRequests'], ['CreatorTeam', 'creatorTeams'], ['DropSeries', 'dropSeries'], ['StickerStore', 'stickerStore'], ['Sites', 'sites'], ['MyLinks', 'readLater|shortLinks|linkCardStyle|deadLinks|rjiLinkCheck'], ['PublishPreview', 'publishRules'],
  ['CashFlow', 'money'], ['Features', 'trendcheck'],   // not in App.tsx's needs(): as the default rows have it
]);
const OPT_IN = new Set(['money', 'trendcheck', 'travelList', 'travelTrips', 'travelGuide']);
type Flags = Record<string, unknown>;
const one = (feats: Flags, n: string) => (n.startsWith('oneTap') ? feats[n] === true && feats[`glow.${n}`] !== false : OPT_IN.has(n) || n.startsWith('biz') || n === 'vibeMarket' || n === 'glowBusiness' ? feats[n] === true : feats[n] !== false);   // glowBusiness: OFF unless on   // vibeMarket: OFF unless on   // biz*: OFF unless switched on (R163)
const on = (feats: Flags, n?: string) => !n || n.split('|').some(x => one(feats, x));   // 'a|b': shown when any of them is on
/** `names`: the routes this navigator has; empty = unknown, so nothing is hidden for that reason. */
export const rowShown = (r: { route: string; needs?: string }, feats: Flags, screens: Flags, names: string[]) =>
  screens[r.route] !== false && on(feats, r.needs) && on(feats, ROUTE_NEEDS.get(r.route)) && (!names.length || names.includes(r.route));

/** Every route name this screen can reach: its own navigator's and each navigator above it. The Me page is a tab (its parent is the root stack) but a section's own page
 *  is a root-stack screen; asking only "the parent, else myself" gave the section page a list without most screens, so its rows vanished (vibeloop9 device check, 13 Dec). */
export function reachableRoutes(navigation: any): string[] {
  const out = new Set<string>();
  try { for (let n = navigation, i = 0; n && i < 8; n = n.getParent?.(), i++) for (const r of n.getState?.()?.routeNames ?? []) out.add(r); } catch {}
  return [...out];
}
