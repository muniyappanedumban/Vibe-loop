import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { SECTION_SWITCH, OPT_IN_ROUTES } from '../src/lib/sectionSwitches';
// The small parts of Glow, Videos, Explore, games and the look (27 Dec): off, or not told by the server = not drawn, and nothing is asked of the server. The code is read here; no phone is used.
const src = (f: string) => readFileSync(`src/${f}`, 'utf8');
const E = 'components/ExploreParts.tsx', F = 'components/FlickParts.tsx', X = 'screens/Extras.tsx';
const DOORS: [string, string, string, string[]][] = [
  ['adArea', 'screens/Business.tsx', 'placed', ['where = placed ? area(', '{placed ? <View']],
  ['adEnquiries', 'screens/Business.tsx', 'asks', ["const leads = asks && objective === 'leads'", 'asks ? [...OBJECTIVES,']],
  ['blinkArchiveMonths', 'screens/Insights.tsx', 'monthsOn', ['{monthsOn && (bi === 0']],
  ['highlightsViewer', 'screens/Insights.tsx', 'viewOn', ['{viewOn && watch ? <HighlightPlayer']],
  ['blogReadProgress', 'screens/Hub.tsx', 'readOn', ['useReadProgress(readOn && !!p']],
  ['callBackground', 'chat/screens/GroupCall.tsx', 'bgOn', ["if (bgOn) require('../sfuCall')", '{bgOn && bgWorks && onSfu']],
  ['earnDonut', 'screens/Earn.tsx', 'donutOn', ['{donutOn && kinds']],
  ['earnPayoutCountdown', 'screens/Earn.tsx', 'countOn', ['if (!countOn || !bal.pending) return;', '{countOn && nextAt ?']],
  ['exploreAltText', E, 'altOn', ['{altOn && alt ?']], ['exploreReactions', E, 'reactOn', ['{reactOn && canLike(p) ?']],
  ['exploreSaveToCollection', E, 'saveOn', ["if (saveOn) call<any[]>('GET', '/collections')", '{saveOn && cols ?']], ['exploreTranslate', E, 'trOn', ['{trOn && p.text ?']],
  ['exploreOwnStats', E, 'statsOn', ['if (statsOn && p?.mine) call<any>(', '{statsOn && p.mine && reach']], ['exploreCaptions', E, 'capOn', ['if (!collab && !(capOn && text)) return null;', '{capOn && text ?']],
  ['exploreCollabAvatars', E, 'collabOn', ['collab = collabOn && !!p.collab']], ['exploreSuggestions', E, 'on', ['if (!on) return null;']],
  ['explorePeek', 'screens/Discover.tsx', 'peekOn', ['onLongPress={peekOn ?', '{peekOn && peek ? <ExplorePeek']],
  ['flicksSeekTap', F, 'seekOn', ['{seekOn ? <>']], ['flicksSpeedChip', F, 'speedOn', ['if (!speedOn && !sheetOn) return;', '{speedOn && !clean']],
  ['flicksBuffering', F, 'bufOn', ['if (!bufOn) return;', '{bufOn && loading ?']], ['flicksWatchAgain', F, 'againOn', ['if (!againOn) return;', '{againOn && ended ?']], ['flicksSwipeHint', F, 'on', ['if (on) AsyncStorage.getItem(HINT())', 'return on && show;']],
  ['flopLessonFlip', 'screens/Loops.tsx', 'flipOn', ['onPress={flipOn ? () => flip(l.id) : undefined}']],
  ['gameComputer', 'components/GameOpponent.tsx', 'on', ['if (!on) return null;']],
  ['growthStreak', X, 'streakOn', ['streak = streakOn ? postingStreak(', '{streakOn ?']],
  ['lookIcons', X, 'ic', ['{ic ? <View>']], ['lookCorners', X, 'co', ['{co ? <View>']], ['lookColourSafe', X, 'cs', ['{cs ? <Row']], ['lookReading', X, 'rd', ['{rd ? <Row']], ['lookShare', X, 'sh', ['{sh ? <View', 'if (!ic && !co && !cs && !rd && !sh && !dn) return null;']],
  ['homeWidget', 'components/HomeWidget.tsx', 'on', ['if (!N || !on) return null;']],
  ['liveSignalBars', 'screens/LiveRoom.tsx', 'sigOn', ["{sigOn && (sig === 'poor'"]], ['liveNewFollowers', 'screens/LiveRoom.tsx', 'folOn', ['{folOn && mine && newFol > 0 ?']],
  ['noticeDayHeaders', 'screens/System.tsx', 'daysOn', ['!daysOn || (gi > 0']],
  ['productWishlist', 'components/HubParts.tsx', 'on', ['if (on) AsyncStorage.getItem(WISH())']], ['productZoom', 'components/HubParts.tsx', 'zoomOn', ['on = (zoomOn || (pano && wide > 0)) && !!uri', 'if (!on) return <>{children}</>;']],
  ['profileCoverParallax', 'screens/Money.tsx', 'coverOn', ['parallax={coverOn ? coverY : undefined}']],
  ['sectionsBuild', 'components/OwnSections.tsx', 'on', ['if (!on || !all) return <>{children}</>;']],
  ['seenSkip', 'screens/Social.tsx', 'seenSkipOn', ['skipSeen = seenSkipOn && seenSkipMine', 'skipSeen ? list0.filter(']],
  ['cartSaveLater', 'screens/shop/Buy.tsx', 'later', ['laterOn = later && wishes', 'onLater={laterOn && !l.group ?']],
  ['dswitch', 'screens/CreatorHub.tsx', 'showSwitch', ['showSwitch']], ['partyVoice', 'screens/Chains.tsx', 'pv', ['voiceOn = pv && callsOk']], ['videosLayout', 'screens/Social.tsx', 'newLook', ['railBottom = (newLook ? 204 : 188)']],
];
for (const [key, file, name, places] of DOORS) test(`${key}: only a clear yes opens it, and every place waits for it`, () => {
  const s = src(file), sw = `use(?:Switch|Feature)\\('${key}'\\)`, cfg = `useConfig\\(\\w+ => \\(\\w+\\.cfg\\.features as any\\)\\??\\.${key} === true\\)`;
  assert.match(s, new RegExp(`\\b${name} = (?:${sw}|${cfg})`), name); for (const p of places) assert.ok(s.includes(p), p);
});
test('useFeature is as strict as useSwitch', () => assert.match(src('lib/config.ts'), /flagOn = \(s: [^)]*\) => s\.cfg\.features\[key\] === true/));
test('game sounds need the switch and the person', async () => {
  const s = src('components/GameSound.tsx'); assert.match(s, /gameSoundsOn = \(features: unknown\) => \(features as Record<string, unknown>\)\.gameSounds === true/); assert.match(s, /on = useConfig\(s => gameSoundsOn\(s\.cfg\.features\)\); const \[my\] = useMySounds\(\)/);
});
test('pages with a switch of their own are on the one list that Gate reads', () => {
  for (const [route, key] of [['Badges', 'profileBadges'], ['Memory', 'brainMap'], ['LoveTrail', 'loveTrail'], ['SaveStack', 'saveStack']]) assert.equal(SECTION_SWITCH[route], key);
  assert.ok(OPT_IN_ROUTES.PhoneVideos.includes('playerOpenWith')); assert.ok(src('lib/meGate.ts').includes("['Features', 'trendcheck']")); assert.match(src('lib/meGate.ts'), /OPT_IN = new Set\(\[[^\]]*'trendcheck'/);
});
test('swipeWorlds: off = the Glow and Hush switch changes sides with a tap only', () => {
  const s = src('components/ModuleSwitch.tsx'); assert.match(s, /swipeOn = useConfig\(x => \(x\.cfg\.features as any\)\?\.swipeWorlds === true\)/); assert.ok(s.includes('=> swipe.current && Math.abs(g.dx) > 8'));
});
