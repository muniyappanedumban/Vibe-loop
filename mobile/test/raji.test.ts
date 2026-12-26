// RAJI 1.0: the app shows what the server answers and adds nothing of its own.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { askable, noteUnder, leftToday, storeLinks, kmText, RAJI_MAX, placeLine, mapReach, planWords } from '../src/lib/raji';

const A = (o: any) => ({ label: 'RAJI 1.0', kind: 'answer', say: 'x', ...o });
test('only a model answer carries the "can be wrong" line; help answers name Help; fixed lines carry the label only', () => {
  assert.equal(noteUnder(A({})), 'RAJI 1.0 · can be wrong, check important things');
  assert.equal(noteUnder(A({ kind: 'app' })), 'RAJI 1.0 · from LoopVib Help');
  for (const kind of ['refused', 'fixed', 'products', 'unknown', 'limit']) assert.equal(noteUnder(A({ kind })), 'RAJI 1.0');
});
test('questions left, and what may be asked', () => {
  assert.equal(leftToday(null), ''); assert.equal(leftToday(undefined), ''); assert.equal(leftToday(1), '1 question left today'); assert.equal(leftToday(7), '7 questions left today');
  assert.equal(leftToday(0), "Today's questions are used. More tomorrow.");
  assert.equal(askable(' a '), false); assert.equal(askable('hi'), true); assert.equal(askable('x'.repeat(RAJI_MAX + 1)), false);
});
test('a card that is not out yet has no store button; a card shows only the links it has', () => {
  assert.deepEqual(storeLinks({ id: 'a', name: 'A', line: '', googlePlay: 'https://play.example/a', comingSoon: true }), []);
  assert.deepEqual(storeLinks({ id: 'a', name: 'A', line: '', googlePlay: 'https://play.example/a' }), [{ label: 'Google Play', url: 'https://play.example/a' }]);
  assert.deepEqual(storeLinks({ id: 'a', name: 'A', line: '' }), []);
});
test('the screen sits behind its switch, has no floating button and writes no answer itself', () => {
  const scr = __RFS(new URL('../src/screens/RajiAsk.tsx', import.meta.url), 'utf8');
  assert.match(scr, /'\/raji\/ask'/); assert.match(scr, /'\/raji\/status'/); assert.match(scr, /'\/raji\/me'/);
  assert.doesNotMatch(scr, /founder|position: 'absolute'|scrollToEnd/);   // no fixed fact is written in the app; no floating button; never scrolls by itself
  assert.match(__RFS(new URL('../src/lib/sectionSwitches.ts', import.meta.url), 'utf8'), /RajiAsk: 'raji01'/);
});

test('place answers: the place is asked for only on a tap, sent with that one question, and named as map data', () => {
  assert.equal(noteUnder(A({ kind: 'places', source: 'LoopVib map data' })), 'RAJI 1.0 · LoopVib map data'); assert.equal(noteUnder(A({ kind: 'trip' })), 'RAJI 1.0 · your own amounts, not prices');
  assert.equal(kmText(0.3), '300 m'); assert.equal(kmText(1.24), '1.2 km'); assert.equal(kmText(undefined), '');
  const scr = __RFS(new URL('../src/screens/RajiAsk.tsx', import.meta.url), 'utf8');
  assert.equal(scr.split('expo-location').length - 1, 1); assert.ok(scr.indexOf('expo-location') > scr.indexOf('const withPlace'));
  assert.doesNotMatch(scr, /useEffect\([^)]*withPlace|Background|watchPosition|AsyncStorage/); assert.match(scr, /onPress=\{\(\) => withPlace\(t\.q\)\}/);
});

// APK 217: one door in the RAJI chat, and three Tools rows behind "More" in the simple app.
import { ruleLine } from '../src/lib/raji.ts';
import { shownInTools } from '../src/lib/simplePlaces.ts';
import { readFileSync as rf217 } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('the main chat asks the fixed rules first; pass goes on to the chat', () => {
  assert.equal(ruleLine({ kind: 'pass' }, 'hi'), null); assert.equal(ruleLine(null, 'hi'), null);
  assert.deepEqual(ruleLine({ kind: 'refused', say: 'No.', label: 'RAJI 0.1' }, 'x'), { text: 'No.', label: 'RAJI 0.1', actions: [] });
  assert.deepEqual(ruleLine({ kind: 'places', say: 'Found 3.' }, 'food near me')!.actions, [{ label: 'Show', route: 'RajiAsk', params: { text: 'food near me', full: true } }]);
  assert.deepEqual(ruleLine({ kind: 'make', say: 'Open the maker.', open: 'PosterMaker', params: { a: 1 } }, 'q')!.actions, [{ label: 'Open', route: 'PosterMaker', params: { a: 1 } }]);
  const s = rf217(new URL('../src/screens/RjiAi.tsx', import.meta.url), 'utf8');
  assert.match(s, /'\/raji\/ask', \{ text: t, rulesOnly: true, /); assert.doesNotMatch(s, /raji01 && !simple \? <Card/, 'no second RAJI page on the home (owner, 15 Dec)');
});
test('simple Tools: My numbers, Personas and Trips wait behind More; nothing is removed', () => {
  for (const r of ['CreatorInsights', 'Personas', 'Trips']) { assert.equal(shownInTools(r, true, false), false); assert.equal(shownInTools(r, true, true), true); assert.equal(shownInTools(r, false, false), true); }
  assert.equal(shownInTools('MyCode', true, false), true);
});

test('start directions goes to the place only, in the phone map app', async () => {
  const { startLink, ruleLine } = await import('../src/lib/raji');
  const p = { lat: 9.969, lng: 76.242, name: 'Tea & House' };
  assert.equal(startLink('ios', p), 'http://maps.apple.com/?daddr=9.969,76.242&dirflg=d');
  assert.equal(startLink('android', p), 'geo:0,0?q=9.969,76.242(Tea%20%26%20House)');
  assert.ok(startLink('web', p).startsWith('geo:9.969,76.242'));
  assert.ok(!/origin|saddr/.test(startLink('ios', p) + startLink('android', p) + startLink('web', p)));
  assert.equal(ruleLine({ kind: 'directions', say: 'Directions to X.' }, 'directions to x')?.actions[0].route, 'RajiAsk');
});

test('a place from the search says only what is known', () => {
  const p = { id: 'l1', name: 'Test Library', kind: 'library', lat: 1, lng: 1, km: 2, what: 'Library', where: 'RS Puram, Coimbatore', open: null };
  assert.ok(!/open|closed/i.test(placeLine(p))); assert.ok(placeLine({ ...p, open: true }).includes('Open now')); assert.ok(placeLine(p).startsWith('Library · RS Puram, Coimbatore · '));
  assert.equal(mapReach([p]), 2.3); assert.equal(mapReach([{ ...p, km: 0 }]), 0.3);
});

test('people never read about AI models: plans and prices only (owner, 15 Dec)', async () => {
  const { readFileSync, readdirSync } = await import('node:fs'); const dir = new URL('../src/screens/', import.meta.url);
  for (const f of readdirSync(dir).filter(f => /^(Rji|Raji).*\.tsx$/.test(f))) for (const line of __RFS(new URL(f, dir), 'utf8').split('\n'))
    assert.ok(!/(basic|advanced|AI|language|server|own|the|a|no) model\b/i.test(line.replace(/\/\/.*|\/\*.*?\*\//g, '')), `${f}: ${line.trim().slice(0, 120)}`);
});

test('a RAJI plan is told in plain words, with Indian number groups', () => {
  assert.deepEqual(planWords({ chat: 10000, memory: 500000, automations: 1, voice: 'basic' }), ['10,000 messages a day', 'Remembers up to 5,00,000 things you tell it', 'Up to 1 job it does for you, like reminders and replies', 'Talk to RAJI']);
  assert.equal(planWords({ chat: 'off', memory: 50, automations: 3, voice: 'off' }).length, 2);
});
