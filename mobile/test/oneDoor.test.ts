// S20.7: similar screens, one door. The doors open the screen that stays; the other screen keeps its address and its functions.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { untr } from './untr';
const src = (p: string) => untr(readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8'));
const files = (readdirSync(new URL('../src/', import.meta.url), { recursive: true }) as string[]).filter(f => /\.tsx?$/.test(f));
/** Files with a navigate/go call to a screen. */
const doors = (route: string) => files.filter(f => new RegExp(`(navigate|goTo|go)\\('${route}'`).test(readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8'))).sort();
const routes = src('navigation/routes.ts'), app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');

test('blocked people: every door opens the one page, on the Hush side', () => {
  assert.deepEqual(doors('HushBlocked'), []);
  const s = src('screens/MutedAndBlocked.tsx');
  assert.match(s, /route\?\.params\?\.module === 'hush' \? 'hush' : 'glow'/); assert.match(s, /They can't message, call or find you/);
  assert.match(src('screens/SettingsFinder.tsx'), /id: 'hblocked'[^\n]*route: 'MutedAndBlocked', params: \{ module: 'hush' \}, side: 'hush'/);
});
test('saved: collections open Saved, also when a post is being added', () => {
  assert.deepEqual(doors('SaveStack'), []);
  assert.match(src('screens/Reads.tsx'), /navigate\('Saved', \{ add: d\.id \}\)/);
  assert.match(src('screens/MeSections.tsx'), /<SaveStack navigation=\{navigation\} route=\{route\} topSlot=\{tabs\} \/>/);
});
test('archive: one row while Archive is on, the two rows of before while it is off, and it opens both pages', () => {
  const s = src('screens/Extras.tsx'); assert.match(s, /!archOn && keep\('BlinkArchive'\)/); assert.match(s, /!archOn && keep\('PostArchive'\)/); assert.match(s, /archOn \? <Row[^\n]*navigate\('VibeArchive'\)/);
  const a = src('screens/VibeArchive.tsx'); for (const r of ['PostArchive', 'BlinkArchive']) assert.ok(a.includes(`navigate('${r}')`), r);
  assert.ok(a.indexOf("navigate('PostArchive')") > a.indexOf('</Mo> : null}'), 'not lost when the list cannot load');
});
test('capsules: the newer page while it is on; longer times, friends and delete stay one tap away', () => {
  assert.match(src('screens/Addons.tsx'), /vibeCapsuleOn\(s\.cfg\.features\)\) \? 'VibeCapsules' : 'Capsules'/); assert.match(src('screens/VibeCapsules.tsx'), /navigate\('Capsules'\)/);
});
test('planning: the dates are a tab of Planning', () => {
  assert.deepEqual(doors('CreatorPlanner'), []); assert.match(src('screens/CreatorLearn.tsx'), /navigate\('CreatorPlan', \{ tab: 'dates' \}\)/);
  assert.match(src('screens/CreatorPlan.tsx'), /tab === 'dates' \? <PlannerDates /); assert.match(src('screens/CreatorLearn.tsx'), /<PlannerDates busy=\{busy\} act=\{act\} \/><\/Screen>/);
});
test('my numbers: Creator Studio opens Creator insights, which opens the year page', () => {
  assert.match(src('screens/CreatorHub.tsx'), /on\('CreatorInsights'\) \? 'CreatorInsights' : 'Growth'/); assert.match(src('screens/Insights.tsx'), /year \? <Row[^\n]*goTo\('Growth'\)/);
});
test('the icon sheet has no tile for people; sticker packs show only while they are on', () => {
  const s = src('screens/CreatorHub.tsx'); assert.ok(!s.includes("'IconKit'")); assert.match(s, /stickerStore === true \? \[/);
});
test('drafts: planned posts and what waits to be sent are one tap away, also while drafts are off', () => {
  const s = src('screens/Drafts.tsx'); assert.equal(s.split('<NotOutYet navigation={navigation} />').length - 1, 3);
  assert.match(s, /planned \? <Row[^\n]*navigate\('Scheduled'\)/); assert.match(s, /waiting \? <Row[^\n]*navigate\('Outbox'\)/);
});
test('sign-in safety: Hush security opens the Security page; the old rows stay while a part is hidden there', () => {
  const s = src('chat/screens/HushSettings.tsx'); assert.match(s, /x\?\.twoFactor !== false && x\?\.sessionList !== false/); assert.match(s, /oneDoor \? <CRow[^\n]*navigate\('SecurityCenter'\)/);
  for (const r of ['TwoFactor', 'Devices', 'AccountActivity']) { assert.ok(s.includes(`navigate('${r}')`), r); assert.ok(src('screens/Security.tsx').includes(`navigate('${r}')`), r); }
});
test('series, boosts, income: the page that stays leads to the other one, behind its switch', () => {
  assert.match(src('screens/CreatorPlan.tsx'), /drops \? <Card[^\n]*navigate\('DropSeries'\)/); assert.match(src('screens/Business.tsx'), /boostsOn \? <Card[^\n]*navigate\('Boosts'\)/);
  assert.match(src('screens/Earn.tsx'), /flow \? <Row[^\n]*navigate\('CashFlow'\)/);
});
test('notes and plans: search, calendar file and timers are one tap away, from the same lists on the server', () => {
  const s = src('screens/MyPlans.tsx'), old = src('screens/Personal.tsx'); for (const r of ['Notes', 'Calendar', 'Tasks']) assert.ok(s.includes(`['${r}', '`), r); assert.match(s, /navigate\('Timers'\)/);
  for (const p of ['/me/notes', '/me/planner/events', '/me/planner/tasks']) { assert.ok(s.includes(`'${p}'`), p); assert.ok(old.includes(p), p); }
});
test('my past: My year leads to On this day, Trace and Throwback; Discover shows Trace only while My year is off', () => {
  const s = src('screens/LifeReel.tsx'); for (const r of ['MemoryLane', 'VibeTrace', 'ThrowbackThursday']) assert.ok(s.includes(`navigate('${r}')`), r);
  assert.match(s, /!sharedId \? <Memories /); assert.match(src('screens/Discover.tsx'), /trace && !reel \? <Row/);
});
test('identity card: in Tools in the simple version, in Discover otherwise', () => {
  assert.match(src('screens/ProfileTools.tsx'), /\[on && simple && vibeIdOn\(f\)[^\n]*'VibeId'\]/); assert.match(src('screens/Discover.tsx'), /vid && !simple \? <Row/);
});
test('pages of one kind: the page that stays leads to the others, each behind its own switch', () => {
  const where: Record<string, string[]> = { 'chat/screens/HushSettings.tsx': ['HushNightOwl', 'FocusModes', 'Wellbeing'], 'screens/Insights.tsx': ['PrivacyCheckup', 'DataUse', 'RetentionView'], 'screens/VibeSafe.tsx': ['SafetyCentre'],
    'screens/TravelHome.tsx': ['HiddenGems', 'WanderLists', 'Nearby', 'VibeSphere'], 'screens/extras/B3.tsx': ['MentorMatch', 'TongueSwap', 'OfficeHours'], 'chat/screens/PublicGroups.tsx': ['RegionalHoods'], 'chat/screens/RegionalHoods.tsx': ['PublicGroups'],
    'screens/Money2.tsx': ['VibeMarket'], 'screens/CollabRequests.tsx': ['CreatorTeam', 'ScriptTogether'], 'screens/StudioHub.tsx': ['AskOrShare', 'CreateHub'], 'screens/SearchAll.tsx': ['Search'], 'chat/screens/PeopleSimple.tsx': ['Connections'] };
  const card = src('components/AlsoHere.tsx'), extra = src('screens/extras/index.ts');
  for (const [f, rs] of Object.entries(where)) { const m = src(f).match(/<AlsoHere(?: hush)? routes=\{\[([^\]]*)\]\} navigation=\{navigation\} \/>/); assert.ok(m, f); assert.deepEqual(m![1].split(', ').map(x => x.slice(1, -1)), rs, f);
    for (const r of rs) { assert.match(card, new RegExp(`^  ${r}: \\[`, 'm'), r); assert.match(app + extra, new RegExp(`\\b${r}\\b`), r); } }
  for (const [r, sw] of [['PublicGroups', 'publicGroups'], ['VibeMarket', 'vibeMarket'], ['CreatorTeam', 'creatorTeams'], ['Connections', 'connectionsCenter'], ['VibeSphere', 'vibeSphere']]) assert.match(card, new RegExp(`${r}: .*undefined, '${sw}'\\]`), r);
});
test('one search: the page that searches everything while it is on, the older one before that', () => {
  assert.match(src('lib/searchPage.ts'), /unifiedSearch === true \? 'SearchAll' : 'Search'/);
  for (const f of ['screens/Discover.tsx', 'screens/CreatorHub.tsx']) { assert.match(src(f), /find = useSearchRoute\(\)/); assert.match(src(f), /navigate\(find\)/); }
});
test('making: the Tools tile opens Studio, which leads to the creator tools', () => assert.match(src('screens/CreatorHub.tsx'), /on\('StudioHub'\) \? 'StudioHub' : 'CreateHub'/));
test('the older doors: my numbers, notes and dates, search, help', async () => {
  const { doorOf } = await import('../src/lib/oneDoor'); assert.equal(doorOf('Growth', { features: {}, screens: {} }), 'CreatorInsights'); assert.equal(doorOf('Trips', { features: {} }), 'Trips');
  assert.equal(doorOf('Growth', { features: { insights: false }, screens: {} }), 'Growth'); assert.equal(doorOf('Growth', { features: {}, screens: { CreatorInsights: false } }), 'Growth');
  const { recallDoor } = await import('../src/lib/oneDoor'); assert.deepEqual(recallDoor({}), ['Recall']); assert.deepEqual(recallDoor({ watchHistory: true, library: true }), ['Saved', { tab: 'watched' }]); assert.deepEqual(recallDoor({ watchHistory: true, library: false }), ['Recall']);
  for (const f of ['screens/Extras.tsx', 'components/QuickTaps.tsx']) assert.match(src(f), /navigate\(\.\.\.recallDoor\(/); assert.match(src('screens/MeSections.tsx'), /tab === 'watched' \? 'watched' : 'stacks'/);
  assert.equal(src('screens/MeSections.tsx').split('navigate(doorOf(').length - 1, 2); assert.match(src('screens/ProfileTools.tsx'), /navigate\(doorOf\(x\.route, cfg\)\)/);
  const s = src('screens/Extras.tsx'); for (const r of ['Tasks', 'Calendar', 'Timers', 'Notes']) assert.ok(s.includes(`{!plansOn && keep('${r}')`), r); assert.match(s, /<MyPlansRow /);
  assert.match(src('screens/Money.tsx'), /navigate\(searchRoute\(/); assert.match(src('screens/Hub.tsx'), /routes=\{\['SafetyCentre', 'FeatureTour', 'Learn'\]\}/);
});
test('old addresses keep working', () => {
  for (const r of ['HushBlocked', 'SaveStack', 'BlinkArchive', 'Capsules', 'IconKit']) { assert.ok(routes.includes(`name: '${r}'`), r); assert.match(app, new RegExp(`\\b${r}\\b`)); }
  for (const r of ['PostArchive', 'CreatorPlanner']) assert.match(src('screens/extras/index.ts') + app, new RegExp(`\\b${r}\\b`));
});
