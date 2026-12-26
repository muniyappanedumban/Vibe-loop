// Owner, 14 Dec: RAJI isn't shown by default. With its switch off no door is drawn: menu, search, Profile tools and the RAJI page.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { homeFrom, toolsFrom } from '../src/lib/simplePlaces';
import { sectionOn } from '../src/lib/sectionSwitches';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
const off = [{}, { rji: false }, { rji: false, rjiEverywhere: true }];
test('menu: Ask RAJI only with both switches on, read from the menu itself', () => {
  const s = src('components/MenuHost.tsx'); const rule = /const askOn = useConfig\((s => .+?)\);/.exec(s)![1].replace(/ as any/g, '');
  const on = new Function(`return (${rule})`)() as (s: any) => boolean; const at = (features: any) => on({ cfg: { features } });
  for (const f of off) assert.equal(at(f), false); assert.equal(at({ rji: true }), false); assert.equal(at({ rji: true, rjiEverywhere: true }), true);
  assert.equal(s.split('ask_rji').length, 2, 'one Ask RAJI row'); assert.match(s, /\{askOn \? <Pressable onPress=\{ask\}/);
});
test('search and Profile tools: nothing while RAJI is off, even when the admin placed it', () => {
  assert.match(src('screens/SearchAll.tsx'), /feats\.rji === true && feats\.rjiEverywhere === true \? <Chip label=\{\$t\(K \+ 'ask_rji'/);
  for (const features of [{ rji: false }]) { assert.deepEqual(toolsFrom({ features, simple: { tools: ['rji'] } }), []); assert.equal(homeFrom({ features, simple: { home: 'rji' } }), null); assert.equal(sectionOn('RjiAi', features), false); }
});

test('RAJI chat off and RAJI 1.0 on: the RAJI page opens RAJI 1.0, before the "chat is off" page', () => {
  const s = readFileSync(new URL('../src/screens/RjiAi.tsx', import.meta.url), 'utf8');
  const open = s.indexOf('if (rjiOn && !on && raji01) return <RajiAsk'), shut = s.indexOf('if (!on) return <Screen>');
  assert.ok(open > 0 && open < shut);
  assert.match(readFileSync(new URL('../src/screens/RajiAsk.tsx', import.meta.url), 'utf8'), /!full \? <Btn/);
});
test('one RAJI page: with chat on, every Ask RAJI door is the RAJI home; only "Show" opens the full answer', () => {
  const s = src('screens/RjiAi.tsx'); assert.match(s, /return chat && p\.route\?\.params\?\.full !== true \? <RjiAi \{\.\.\.p\} \/> : <RajiAsk/);
  assert.match(src('screens/extras/index.ts'), /RajiAsk: RajiDoor/); assert.doesNotMatch(s, /navigate\('RajiAsk'\)\}><Row/);
  const home = s.slice(s.indexOf('export function RjiAi('), s.indexOf('export const alwaysText')); assert.ok(home.indexOf("'Ask RAJI')} value={txt}") < home.indexOf('<BriefCard'), 'the ask box comes before the cards');
  const set = s.slice(s.indexOf('export function RjiSettings('), s.indexOf('export function RjiPlans(')); assert.ok(set.indexOf('Stop all RAJI activity') > set.indexOf('RjiPanel'), 'Stop is last');
});
test('plans say what you get in plain words; the last words of Hold to talk are kept', async () => {
  const { planWords } = await import('../src/lib/raji');
  assert.deepEqual(planWords({ chat: 100, memory: 50000, automations: 3, voice: 'basic' }), ['100 messages a day', 'Remembers up to 50,000 things you tell it', 'Up to 3 jobs it does for you, like reminders and replies', 'Talk to RAJI']);
  assert.deepEqual(planWords({ chat: 0, voice: 'off' }), []);
  const h = src('lib/holdToTalk.ts'); assert.match(h, /const up = [^\n]*\.stop\(\)/); assert.doesNotMatch(h.slice(h.indexOf('const up'), h.indexOf('useEffect(() => () =>')), /abort|clear\(\)/);
});
test('RAJI on the web needs the admin and the person; a phone does not ask', () => {
  const s = src('lib/rajiHere.ts'); const rule = /export const rajiHere = \(.+?\): boolean => (.+);/.exec(s)![1]; const here = new Function('os', 'web', `return (${rule})`) as (os: string, web?: any) => boolean;
  assert.equal(here('android'), true); assert.equal(here('web'), false); assert.equal(here('web', { admin: true, mine: false }), false); assert.equal(here('web', { admin: false, mine: true }), false); assert.equal(here('web', { admin: true, mine: true }), true);
});
