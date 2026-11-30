import { test } from 'node:test';
import assert from 'node:assert/strict';
import { build, normalize, oneEdit, search, searchShown, type SettingEntry } from '../src/lib/settingsSearch.ts';

const E = (id: string, t: string, side: 'glow' | 'hush' = 'glow', more: Partial<SettingEntry> = {}): SettingEntry => ({ id, t, d: '', route: 'X' + id, side, ...more });
const idx = build([E('notif', 'Notifications', 'glow', { words: 'push alerts', syn: 'bell' }), E('hnotif', 'Hush notifications', 'hush'), E('priv', 'Privacy & data', 'glow', { words: 'delete account' }),
  E('well', 'Wellbeing', 'glow', { words: 'screen time' }), E('live', 'Live rooms', 'glow', { route: 'Live' }), E('blk', 'Blocked people', 'hush')]);
const ids = (q: string, o: any = {}) => search(idx, q, { side: 'glow', ...o }).map(h => h.e.id);

test('normalises case, accents and Hindi/Tamil digits', () => { assert.equal(normalize('Ã Café २३ ௫'), 'a cafe 23 5'); assert.equal(normalize('  a--b  '), 'a b'); });
test('exact title beats prefix beats word start beats keyword', () => {
  assert.deepEqual(ids('notifications').slice(0, 2), ['notif', 'hnotif']);
  assert.equal(ids('noti')[0], 'notif'); assert.equal(ids('bell')[0], 'notif'); assert.equal(ids('screen')[0], 'well');
});
test('own side first; the other side is marked', () => {
  const h = search(idx, 'notifications', { side: 'hush' }); assert.equal(h[0].e.id, 'hnotif'); assert.equal(h.find(x => x.e.id === 'notif')!.other, true);
});
test('one typo in a word of 5+ letters; none in a short word', () => { assert.ok(ids('wellbeng').includes('well')); assert.ok(ids('privcy').includes('priv')); assert.deepEqual(ids('lve'), []); });
test('oneEdit', () => { assert.ok(oneEdit('abcde', 'abxde') && oneEdit('abcde', 'abcd') && oneEdit('abcd', 'abcde')); assert.ok(!oneEdit('abcde', 'axcdy')); });
test('every word must be found', () => { assert.deepEqual(ids('delete zebra'), []); assert.equal(ids('delete account')[0], 'priv'); });
test('a switched-off section or entry never shows', () => { assert.deepEqual(ids('live', { features: { live: false } }), []); assert.deepEqual(ids('wellbeing', { features: { well: false } }), []); });
test('favourites and recent uses are boosted within a side', () => { const two = build([E('a', 'Alpha sounds'), E('b', 'Alpha screens')]); assert.equal(search(two, 'alpha', { side: 'glow' })[0].e.id, 'b'); assert.equal(search(two, 'alpha', { side: 'glow', favs: ['a'] })[0].e.id, 'a'); assert.equal(search(two, 'alpha', { side: 'glow', recent: ['a'] })[0].e.id, 'a'); });
test('empty, blank and very long queries', () => { assert.deepEqual(ids(''), []); assert.deepEqual(ids('   '), []); assert.doesNotThrow(() => ids('x'.repeat(5000))); });
test('both switches', () => { assert.equal(searchShown(undefined, undefined), true); assert.equal(searchShown({ settingsSearch: false }, {}), false); assert.equal(searchShown({}, { showSettingsSearch: false }), false); });
test('under 5 ms for 500 entries', () => {
  const big = build(Array.from({ length: 500 }, (_, i) => E('e' + i, `Setting number ${i} about privacy notifications`, i % 2 ? 'hush' : 'glow', { words: 'alpha beta gamma delta', syn: 'one two three' })));
  for (const q of ['set', 'privacy notif', 'notifcations']) search(big, q, { side: 'glow' });      // warm up
  const t = performance.now(); for (let k = 0; k < 20; k++) search(big, 'privcy notif', { side: 'glow' }); const each = (performance.now() - t) / 20;
  assert.ok(each < 5, `${each.toFixed(2)} ms`);
});
test('the limit applies: 25 hits give 20, or the asked limit', () => {
  const many = build(Array.from({ length: 25 }, (_, i) => E('m' + i, `Alpha ${i}`)));
  assert.equal(search(many, 'alpha', { side: 'glow' }).length, 20); assert.equal(search(many, 'alpha', { side: 'glow', limit: 5 }).length, 5);
});
test('Hush settings pages hide when features.hushSettings is off; the vault does not', () => {
  const h = build([E('hp', 'Hush privacy', 'hush', { route: 'HushPrivacy' }), E('hv', 'Hush vault', 'hush', { route: 'HushVault' })]);
  assert.deepEqual(search(h, 'hush', { side: 'hush', features: { hushSettings: false } }).map(x => x.e.id), ['hv']);
  assert.equal(search(h, 'hush', { side: 'hush' }).length, 2);
});
