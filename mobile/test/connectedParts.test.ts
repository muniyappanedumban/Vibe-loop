// Parts that had a switch and a server and no screen (27 Dec): the rules behind their new screens.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { billDay } from '../src/lib/billRead';
import { addGuests, GUEST_TIMES } from '../src/chat/guestTimes';
import { hubsFor } from '../src/shop/storeRules';
import { cleanLine, fillTokens, lineLook, withLine } from '../src/lib/smartFilters';

const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');

test('a day on a bill is written the way the form takes it, and a day that does not exist stays empty', () => {
  assert.equal(billDay('5/1/27'), '05-01-2027'); assert.equal(billDay('05-Jan-2027'), '05-01-2027'); assert.equal(billDay('5 January 2027'), '05-01-2027');
  for (const x of ['31/02/2027', '1/13/2027', 'soon', '', null, undefined]) assert.equal(billDay(x), '');
});
test('one guest who cannot come does not stop the others, and every time fits the server', async () => {
  const asked: string[] = []; const r = await addGuests(['a', 'b', 'c'], 60, async id => { asked.push(id); if (id === 'b') throw new Error('Not now'); });
  assert.deepEqual(asked, ['a', 'b', 'c']); assert.deepEqual(r, { left: ['b'], why: 'Not now' });
  for (const [m] of GUEST_TIMES) assert.ok(m === null || (m >= 15 && m <= 7 * 24 * 60));
});
test('stock goes only between a main store and its own hubs', () => {
  const s = (id: string, parentId: string | null, hub = false) => ({ id, parentId, settings: { hub } }) as any; const main = s('m', null), hub = s('h', 'm', true), branch = s('b', 'm'), other = s('o', null, true), all = [main, hub, branch, other];
  const ids = (x: any) => hubsFor(x, all).map(y => y.id); assert.deepEqual(ids(main), ['h']); assert.deepEqual(ids(hub), ['m', 'b']); assert.deepEqual(ids(branch), ['h']); assert.deepEqual(ids(other), []);
});
test('own lines: ten at most, each once, newest first, filled when used', () => {
  assert.equal(cleanLine('  hello   there '), 'hello there'); assert.deepEqual(withLine(['a', 'b'], 'b'), ['b', 'a']); assert.deepEqual(withLine(['a'], '  '), ['a']);
  assert.equal(withLine(Array.from({ length: 10 }, (_, i) => `l${i}`), 'new').length, 10); assert.equal(fillTokens(lineLook('Chai in {city}').text.en, { now: 0, city: 'Salem' }), 'Chai in Salem');
});
test('every part asks its own switch, and off means not shown', () => {
  for (const [f, k] of [['components/BillFromPhoto.tsx', 'billReader'], ['components/CaptionFiles.tsx', 'captionExport'], ['chat/GuestTime.tsx', 'guestWindow'], ['shop/HubCard.tsx', 'shopHubs']]) { const t = src(f); assert.ok(t.includes(`useSwitch('${k}')`), k); assert.ok(/return null;/.test(t), k); }
  assert.ok(src('screens/WorthIt.tsx').includes("features['glow.worthitBest'] === true")); assert.ok(src('components/MagicPick.tsx').includes('f.sfCustomTemplates === true'));
  assert.ok(src('shop/DriverScreens.tsx').includes('j.proof &&'), 'the server says whether a parcel needs proof');
});
