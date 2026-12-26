/** The parts of the owner's 16 (16 Dec), as the admin card lists them: pure, tested in test/newParts.test.ts. Names and lines come from the server's own feature list. */
export const NEW_PARTS: [string, string[]][] = [
  ['This page in the app', ['newParts']],
  ['Hush', ['allChatFiles', 'privateChatMode', 'firstMsgKey', 'listenTogether']],
  ['Glow', ['postAlerts', 'friendPhotos', 'deletedPosts', 'handsFreeVideos', 'storyFinder']],
  ['Both', ['quizPolls', 'linksOpened']],
  ['My Day and RAJI', ['myDayRings', 'myDayGarden', 'myDayRoutines', 'myDayFriend', 'myDayJars', 'jarTogether', 'myDayTimer', 'myDayHead', 'myDayEnergy', 'myDayBrief', 'rajiParts', 'rajiOwnTasks']],
  ['Create', ['photoLight', 'videoColour', 'proCamera', 'swipeSplit', 'moodSplit', 'fileChange', 'birthdayNumber', 'sideBySide']],
  ['Read and save', ['reads', 'readsPage', 'boardParts', 'knownAboutMe']],
  ['Chat', ['chatActs', 'listPerson', 'movingWallpaper']],
  ['Creators and ads', ['commentLink', 'commentLinkAds']],
  ['Payments (test mode only)', ['savedPay', 'autoRenew']],
  ['New engines (26 Dec)', ['privateGuard', 'touchMessages', 'stickerBounce', 'kolamMaker', 'beatMaker', 'gameMaker', 'pathStats', 'fairDraw', 'streetIssues', 'townWall', 'fairQueue', 'stockForecast', 'stepDown', 'whatIf', 'ifThen',
    'liveSky', 'exploreFog', 'starMap', 'photoColours', 'doodleSnap', 'spinView', 'calmSounds', 'swaraTutor', 'mathSteps', 'deckShare', 'pictureWords', 'editedSigns', 'soundAlert', 'lowSignal', 'spaceSaver', 'handSigns', 'poseCoach', 'knowIt', 'handWrite', 'nearbyMesh', 'liveWallpaper', 'dayArc', 'loopPrint', 'loopLook', 'loopLetters', 'hangout', 'chainFilm', 'allPages', 'areaScreens', 'quietPages', 'fiveFeels', 'moodWheel', 'friendRings', 'buttonTips']],
  ['Handy answers (26 Dec): the page Handy answers has each one', ['handy']],
  ['My town (26 Dec)', ['askTown', 'nearNow', 'cartHere', 'areaCuts', 'bloodHelp']],
  ['Family, friends and voice (26 Dec)', ['elderCare', 'storyBook', 'capsulePair', 'skillPairs', 'chatPlan', 'shieldMore', 'voiceMode']],
  ['Posts and shops (26 Dec)', ['dubTracks', 'videoBuy', 'captionCheck', 'bestTime', 'shopWords', 'creditRepost', 'waTaps']],
  ['Posting to other apps (26 Dec)', ['crossPost', 'crossTelegram', 'crossInstagram', 'crossFacebook', 'crossThreads', 'crossYoutube', 'crossInbox', 'crossAccounts', 'crossNumbers', 'crossRivals', 'crossHide', 'crossMentions']],
  ['Papers, voices and languages (26 Dec)', ['papersTable', 'speechIndian', 'voiceIndian', 'voiceOwnPlace', 'translateIndian']],
  ['Sharing to other apps (26 Dec)', ['shareApps', 'shareWhatsapp', 'shareInstagram', 'shareFacebook', 'shareYoutube', 'shareTelegram', 'shareX', 'shareSms', 'shareMail', 'shareOther']]];
/** What else must be on before a switch does anything. */
export const NEEDS: Record<string, string> = { autoRenew: 'savedPay', storyFinder: 'storyViewers', listenTogether: 'sounds', quizPolls: 'polls',
  myDayRings: 'myDayHabits', myDayGarden: 'myDayVibe', myDayRoutines: 'myDay', myDayFriend: 'myDay', myDayJars: 'myDay', jarTogether: 'myDayJars', myDayTimer: 'myDay', myDayHead: 'rji', myDayEnergy: 'rji', myDayBrief: 'rji', rajiParts: 'raji01', rajiOwnTasks: 'rjiScheduling',
  videoColour: 'studioJobs', proCamera: 'makeCamera', moodSplit: 'studioJobs', fileChange: 'studioJobs', birthdayNumber: 'photoMaker', sideBySide: 'designMaker', readsPage: 'reads', boardParts: 'saveStack', commentLinkAds: 'commentLink',
  chatPlan: 'rji', shieldMore: 'rjiShield', voiceMode: 'voiceSearch', dubTracks: 'autoDub', elderCare: 'elderMode', skillPairs: 'skillSwap', capsulePair: 'vibeCapsule', captionCheck: 'captionLangs', shopWords: 'commentLink', creditRepost: 'reposts', waTaps: 'shortLinks', gameMaker: 'chatGames', pathStats: 'loopPaths', fairQueue: 'shopFlash', stockForecast: 'shop', spinView: 'shop', deckShare: 'flashcards',
  crossInbox: 'crossPost', crossTelegram: 'crossPost', crossInstagram: 'crossPost', crossFacebook: 'crossPost', crossThreads: 'crossPost', crossYoutube: 'crossPost',
  crossAccounts: 'crossPost', crossNumbers: 'crossPost', crossRivals: 'crossPost', crossHide: 'crossInbox', crossMentions: 'crossInbox', papersTable: 'rajiPaper', voiceOwnPlace: 'rjiStudio', translateIndian: 'translation',
  shareWhatsapp: 'shareApps', shareInstagram: 'shareApps', shareFacebook: 'shareApps', shareYoutube: 'shareApps', shareTelegram: 'shareApps', shareX: 'shareApps', shareSms: 'shareApps', shareMail: 'shareApps', shareOther: 'shareApps' };
export const allKeys = NEW_PARTS.flatMap(g => g[1]);
export type Row = { id: string; switchOn: boolean; name?: string; purpose?: string; rule?: Rule; controls?: string[] };
/** Waiting for a switch that is off, by name; null: nothing in the way. */
export const waitsFor = (id: string, rows: Row[]): string | null => { const n = NEEDS[id]; const r = n ? rows.find(x => x.id === n) : null; return r && !r.switchOn ? r.name ?? n : null; };
export const onNow = (rows: Row[]): string[] => allKeys.filter(k => rows.find(r => r.id === k)?.switchOn);

/** Who may use one part: the server's own rule (feature_center.Rule), as the form shows it. What the form doesn't show stays as it was. */
export type Rule = { minAge?: number; audience?: Record<string, boolean>; plans?: Record<string, boolean>; platforms?: string[]; regions?: string[]; cities?: string[]; userOff?: boolean; [k: string]: unknown };
export type Who = { minAge: string; groups: Record<string, boolean>; verifiedOnly: boolean; plans: Record<string, boolean>; phones: Record<string, boolean>; regions: string[]; cities: string };
export const GROUPS: [string, string][] = [['general', 'People'], ['creators', 'Creators'], ['businesses', 'Businesses'], ['newUsers', 'New accounts'], ['existingUsers', 'Older accounts'], ['freePlan', 'Free plan'], ['paidPlan', 'Paid plans']];
export const PHONES: [string, string][] = [['android', 'Android'], ['ios', 'iPhone'], ['web', 'Web']];
export const whoOf = (r: Rule, plans: string[]): Who => ({ minAge: r.minAge ? String(r.minAge) : '', groups: Object.fromEntries(GROUPS.map(([k]) => [k, r.audience?.[k] !== false])), verifiedOnly: r.audience?.verifiedOnly === true,
  plans: Object.fromEntries([...new Set([...plans, ...Object.keys(r.plans ?? {})])].map(p => [p, r.plans?.[p] !== false])), phones: Object.fromEntries(PHONES.map(([k]) => [k, !r.platforms || r.platforms.includes(k)])), regions: r.regions ?? [], cities: (r.cities ?? []).join(', ') });
export const whoProblem = (w: Who): string | null => w.minAge && (!/^\d+$/.test(w.minAge) || +w.minAge < 13 || +w.minAge > 99) ? 'Age: a number from 13 to 99, or empty' : !PHONES.some(([k]) => w.phones[k]) ? 'Choose at least one: Android, iPhone or web. To close it for everyone, use its switch.'
  : [['general', 'creators', 'businesses'], ['newUsers', 'existingUsers'], ['freePlan', 'paidPlan']].some(g => g.every(k => !w.groups[k])) ? 'This would shut everybody out. To close it for everyone, use its switch.' : null;
export const ruleOf = (w: Who, old: Rule): Rule => { const { minAge: _a, audience, plans: _p, platforms: _f, regions: _r, cities: _c, ...rest } = old;
  const shut = Object.fromEntries(GROUPS.filter(([k]) => !w.groups[k]).map(([k]) => [k, false])); const known = new Set(GROUPS.map(g => g[0])); const other = Object.fromEntries(Object.entries(audience ?? {}).filter(([k]) => !known.has(k) && k !== 'verifiedOnly'));
  const aud = { ...other, ...shut, ...(w.verifiedOnly ? { verifiedOnly: true } : {}) }; const closed = Object.fromEntries(Object.entries(w.plans).filter(([, on]) => !on)); const phones = PHONES.filter(([k]) => w.phones[k]).map(([k]) => k); const cities = [...new Set(w.cities.split(',').map(x => x.trim().toLowerCase()).filter(Boolean))];
  return { ...rest, ...(w.minAge ? { minAge: +w.minAge } : {}), ...(Object.keys(aud).length ? { audience: aud } : {}), ...(Object.keys(closed).length ? { plans: closed } : {}), ...(phones.length < PHONES.length ? { platforms: phones } : {}), ...(w.regions.length ? { regions: w.regions } : {}), ...(cities.length ? { cities } : {}) }; };
/** One line for the table: everyone, or what narrows it. */
export const whoLine = (r: Rule | undefined): string => { const x = r ?? {}; const l = [x.minAge ? `${x.minAge} and over` : '', ...GROUPS.filter(([k]) => x.audience?.[k] === false).map(([, n]) => `not ${n.toLowerCase()}`), x.audience?.verifiedOnly ? 'verified only' : '', Object.values(x.plans ?? {}).some(v => v === false) ? 'some plans' : '', x.platforms ? x.platforms.map(p => PHONES.find(([k]) => k === p)?.[1] ?? p).join(' and ') : '', x.regions ? `${x.regions.length} zone${x.regions.length === 1 ? '' : 's'}` : '', x.cities ? `${x.cities.length} cit${x.cities.length === 1 ? 'y' : 'ies'}` : ''].filter(Boolean); return l.length ? l.join(', ') : 'Everyone'; };
