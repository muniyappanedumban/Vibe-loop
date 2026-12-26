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
  assert.deepEqual(doors('SaveStack').filter(f => f !== 'screens/Social.tsx'), []);   // Social.tsx: another session is changing it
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
test('old addresses keep working', () => {
  for (const r of ['HushBlocked', 'SaveStack', 'BlinkArchive', 'Capsules', 'IconKit']) { assert.ok(routes.includes(`name: '${r}'`), r); assert.match(app, new RegExp(`\\b${r}\\b`)); }
  for (const r of ['PostArchive', 'CreatorPlanner']) assert.match(src('screens/extras/index.ts') + app, new RegExp(`\\b${r}\\b`));
});
