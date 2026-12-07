import { test } from 'node:test';
import assert from 'node:assert/strict';
import { build, normalize, oneEdit, openEntry, searchKeys, search, searchShown, type SettingEntry } from '../src/lib/settingsSearch.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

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
test('the work grows with the list, not with its square: counted, not timed, so a busy machine cannot fail it', () => {
  // CHANGED_EXPECTATIONS (vibeloop4, 3 Dec): was milliseconds (500 entries < 25 ms; 2000 < 8x + 2 ms), which failed on a busy Mac. Now: how often the search reads the list, an entry or a found setting.
  let reads = 0; const watch = <T extends object>(o: T): T => new Proxy(o, { get: (t, k, r) => { reads++; return Reflect.get(t, k, r); } });
  const work = (n: number, q: string) => {
    const idx = build(Array.from({ length: n }, (_, i) => E('e' + i, `Setting number ${i} about privacy notifications`, i % 2 ? 'hush' : 'glow', { words: 'alpha beta gamma delta', syn: 'one two three' })));
    const seen = watch(idx.map(x => watch({ ...x, e: watch(x.e) }))); reads = 0; assert.equal(search(seen, q, { side: 'glow' }).length, 20); return reads; };
  for (const q of ['privcy notif', 'privacy', 'notifcations']) { const a = work(500, q), b = work(2000, q);
    assert.ok(a >= 500 && a < 500 * 60, `"${q}": ${a} reads for 500 entries`);
    assert.ok(b < a * 6, `"${q}": ${b} reads for 2000 entries, ${a} for 500: more than linear`); }   // 4x the list: about 4-5x (sorting); a search that compares every entry with every other: about 16x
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
test('opening a hit reveals its section first, then navigates (tab alias applied)', () => {
  const calls: string[] = [];
  openEntry({ id: 'x', t: 'Two Faces', d: '', route: 'ChatMain', tab: 'ChatMe', side: 'hush', reveal: ['ChatMe', 'bios'] },
    { navigate: (r, p) => calls.push(`nav ${r} ${p?.screen}`) }, (s, id) => calls.push(`reveal ${s} ${id}`), k => k === 'ChatMe' ? 'HushMe' : k);
  assert.deepEqual(calls, ['reveal ChatMe bios', 'nav ChatMain HushMe']);
  const c2: string[] = []; openEntry({ id: 'y', t: 'Devices', d: '', route: 'Devices', side: 'glow' }, { navigate: r => c2.push(r) }, () => c2.push('reveal'));
  assert.deepEqual(c2, ['Devices']);
});
test('every reveal names a real collapsible section (screen and id), so a renamed section fails here', async () => {
  const fs = await import('node:fs'); const path = await import('node:path');
  const src = __RFS(new URL('../src/screens/SettingsFinder.tsx', import.meta.url), 'utf8');
  const pairs = [...src.matchAll(/reveal: \['([A-Za-z]+)', '([a-z-]+)'\]/g)].map(m => [m[1], m[2]]);
  assert.ok(pairs.length >= 12);
  const all: string[] = []; const walk = (d: string) => { for (const f of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, f.name); if (f.isDirectory()) walk(p); else if (p.endsWith('.tsx')) all.push(__RFS(p, 'utf8')); } };
  walk(new URL('../src', import.meta.url).pathname); const text = all.join('\n');
  for (const [s, id] of pairs) assert.ok(text.includes(`screen="${s}" id="${id}"`), `${s}/${id} has no CollapsibleSection`);
});
test('favourites and recents are kept per account and dropped at sign-out', async () => {
  const a = searchKeys('acc1'), b = searchKeys('acc2');
  assert.notEqual(a.favs, b.favs); assert.notEqual(a.recent, b.recent); assert.equal(searchKeys(null).favs, 'vl.settings.favs.-');
  const fs = await import('node:fs'); const api = __RFS(new URL('../src/lib/api.ts', import.meta.url), 'utf8');
  const forget = api.slice(api.indexOf('export async function forgetAccount'), api.indexOf('export async function forgetAccount') + 600);
  assert.match(forget, /searchKeys\(id\)[^\n]*multiRemove\(\[k\.favs, k\.recent\]\)/);      // the one place every way out passes
  const finder = __RFS(new URL('../src/screens/SettingsFinder.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(finder, /'vl\.settings\.(favs|recent)'/);
});
test('remembered sections are forgotten with the account (forgetAccount runs every registered clean-up)', async () => {
  const fs = await import('node:fs'); const api = __RFS(new URL('../src/lib/api.ts', import.meta.url), 'utf8');
  const forget = api.slice(api.indexOf('export async function forgetAccount'), api.indexOf('export async function forgetAccount') + 800);
  assert.match(forget, /for \(const f of forgetHooks\)/);
  const store = __RFS(new URL('../src/lib/sectionsOpenStore.ts', import.meta.url), 'utf8');
  assert.match(store, /onForgetAccount\(id => useSectionsOpen\.getState\(\)\.forget\(id\)\)/);
  assert.match(__RFS(new URL('../src/lib/sync.ts', import.meta.url), 'utf8'), /^import '\.\/sectionsOpenStore';/m);      // registered at start-up, not on first screen
  const { forgetAccount, setOpen } = await import('../src/lib/sectionsOpen.ts');
  let m = setOpen({}, 'a1', 'EditProfile', 'bios', true); m = setOpen(m, 'a2', 'EditProfile', 'bios', true);
  assert.deepEqual(Object.keys(forgetAccount(m, 'a1')), ['a2|EditProfile|bios']);
});
test('Quiet hours and Who can call me open their own group (phone check row 15)', async () => {
  const fs = await import('node:fs'); const src = __RFS(new URL('../src/screens/SettingsFinder.tsx', import.meta.url), 'utf8');
  assert.match(src, /t: 'Quiet hours'[^\n]*reveal: \['HushNotifications', 'quiet-hours'\]/);
  assert.match(src, /t: 'Who can call me'[^\n]*reveal: \['HushCalls', 'who-can-call'\]/);
  const idx = build([E('hn-quiet', 'Quiet hours', 'hush', { route: 'HushNotifications', d: 'Hush notifications · silence alerts at night' }), E('hcalls', 'Hush calls', 'hush', { route: 'HushCalls', d: 'Who can ring you, data saver' }),
    E('hc-who', 'Who can call me', 'hush', { route: 'HushCalls', d: 'Hush calls · everyone, friends or nobody' })]);
  assert.equal(search(idx, 'quiet hours', { side: 'hush' })[0].e.id, 'hn-quiet');
  assert.equal(search(idx, 'who can call', { side: 'hush' })[0].e.id, 'hc-who');
});
test('a hit whose group the admin hid is left out; a safety group can never be hidden', () => {
  const idx = build([E('st', 'Your state', 'glow', { route: 'EditProfile', reveal: ['EditProfile', 'state'] }), E('who', 'Who can call me', 'hush', { route: 'HushCalls', reveal: ['HushCalls', 'who-can-call'] })]);
  assert.deepEqual(search(idx, 'state', { side: 'glow', sections: { EditProfile: { state: { shown: false } } } }), []);
  assert.equal(search(idx, 'state', { side: 'glow', sections: { EditProfile: { state: { open: false } } } }).length, 1);
  assert.equal(search(idx, 'who can call', { side: 'hush', sections: { HushCalls: { 'who-can-call': { shown: false } } } }).length, 1);
});
