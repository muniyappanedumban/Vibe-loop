// UX lane 1 (vibeloop8, 26 Dec): kept place, density, Less motion, What's new, Pings tabs and gone state, search help, collections, links.
// Pure rules here; each part reads its own switch, OFF by default, so the screens look as today until the admin turns it on.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { readKept, keptState, changedView, toKeepView, KEPT_MS, KEPT_MAX, keptKey } from '../src/lib/recoveryRules.ts';
import { densityFactor, DENSITY_COMPACT } from '../src/theme/appearanceRules.ts';
import { cleanComfort, stillOn } from '../src/lib/comfortRule.ts';
import { withoutRecent, noResultHelp } from '../src/lib/recentSearchList.ts';
import { unseenCount, newestAt } from '../src/lib/moreParts.ts';
import { goneStatus } from '../src/lib/linkHold.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
const NOW = 1_800_000_000_000;

test('kept place: old, broken and odd entries are left out; newest first, at most KEPT_MAX', () => {
  assert.deepEqual(readKept(null, NOW), {}); assert.deepEqual(readKept('nope', NOW), {}); assert.deepEqual(readKept('[1]', NOW), {});
  const r = readKept(JSON.stringify({ a: { at: NOW - 1000, y: 120.6, v: { f: 'unread', n: 2, bad: { x: 1 } } }, old: { at: NOW - KEPT_MS - 1, v: { f: 'x' } }, noAt: { v: {} }, neg: { at: NOW - 5, y: -4 } }), NOW);
  assert.deepEqual(r, { a: { at: NOW - 1000, y: 121, v: { f: 'unread', n: 2 } }, neg: { at: NOW - 5 } });
  const many = Object.fromEntries(Array.from({ length: KEPT_MAX + 5 }, (_, i) => [`s${i}`, { at: NOW - i * 1000 }]));
  const kept = readKept(JSON.stringify(many), NOW); assert.equal(Object.keys(kept).length, KEPT_MAX); assert.ok('s0' in kept && !(`s${KEPT_MAX + 4}` in kept));
  assert.equal(keptKey('usr_1'), 'vl.kept.usr_1');
});
test('kept place: only the screen\'s own keys, of the same kind; Reset shows only when changed; private words are never kept', () => {
  const start = { q: '', tab: 'all' };
  assert.deepEqual(keptState(start, undefined), start);
  assert.deepEqual(keptState(start, { at: NOW, v: { q: 'dosa', tab: 7, other: 'x' } }), { q: 'dosa', tab: 'all' });
  assert.equal(changedView(start, { q: '', tab: 'all' }), false); assert.equal(changedView(start, { q: 'dosa', tab: 'all' }), true);
  assert.deepEqual(toKeepView(start, { q: 'secret', tab: 'people' }, ['q']), { q: '', tab: 'people' });
});
test('density: Comfortable is today; Compact only while the admin allowed it', () => {
  assert.equal(densityFactor(undefined, true), 1); assert.equal(densityFactor('comfortable', true), 1); assert.equal(densityFactor('compact', false), 1);
  assert.equal(densityFactor('compact', true), DENSITY_COMPACT); assert.ok(DENSITY_COMPACT < 1 && DENSITY_COMPACT >= 0.8);
});
test('Less motion: the switch and the person both; it adds to the phone setting, never replaces it', () => {
  assert.equal(stillOn({ lessMotion: true }, true), true);
  for (const [f, v] of [[{ lessMotion: true }, false], [{ lessMotion: true }, undefined], [{}, true], [null, true], [{ lessMotion: 1 }, true]] as const) assert.equal(stillOn(f as any, v as any), false);
  assert.deepEqual(cleanComfort({ plain: true, buzz: 'light', still: true }), { plain: true, buzz: 'light', still: true }); assert.deepEqual(cleanComfort({ still: 'yes' }), { plain: false, buzz: 'off' });
  assert.match(src('src/lib/motion.tsx'), /osReduce \|\| adminOff\(\) \|\| isPlain\(\) \|\| isStill\(\)/);
});
test('search: one recent search off; no results offers only words the server gave, and fewer words', () => {
  assert.deepEqual(withoutRecent(['Dosa', 'goa trip', 'jobs'], ' dosa '), ['goa trip', 'jobs']);
  const h = noResultHelp('masala dosa chennaii', [{ kind: 'history', text: 'masala' }, { kind: 'person', text: 'chennai_eats' }, { kind: 'tag', text: 'masala dosa' }, { kind: 'tag', text: 'masala dosa' }], [{ q: 'chennai_eats' }, { q: 'goa' }, { q: 'masala dosa chennaii' }]);
  assert.deepEqual(h, { fewer: 'masala dosa', close: ['chennai_eats'], popular: ['goa'] });
  assert.deepEqual(noResultHelp('x', [], []), { fewer: null, close: [], popular: [] });
});
test('What\'s new: unseen counts only what came after the newest seen', () => {
  const l = [{ at: 30 }, { at: 20 }, { at: 10 }]; assert.equal(unseenCount(l, 0), 3); assert.equal(unseenCount(l, 20), 1); assert.equal(unseenCount(l, 30), 0); assert.equal(newestAt(l), 30); assert.equal(newestAt([]), 0);
});
test('links: a removed or not-allowed post says so; a link that is not ours stays ignored', () => {
  assert.equal(goneStatus(404, 'Post not found'), 404); assert.equal(goneStatus(404, 'Not found'), 404); assert.equal(goneStatus(403, 'Private'), 403); assert.equal(goneStatus(410, ''), 410);
  assert.equal(goneStatus(404, 'Not one of our links'), null); assert.equal(goneStatus(500, 'x'), null); assert.equal(goneStatus(undefined, undefined), null);
});
test('wired: each part reads its own switch, so OFF looks as today', () => {
  assert.match(src('src/lib/recovery.ts'), /features\?\.keptPlace === true/); assert.match(src('src/screens/System.tsx'), /useSwitch\('noticeSides'\)/); assert.match(src('src/screens/System.tsx'), /useSwitch\('noticeGone'\)/);
  assert.match(src('src/screens/Extras.tsx'), /useSwitch\('lookDensity'\)/); assert.match(src('src/components/ComfortToggles.tsx'), /lessMotion === true/); assert.match(src('src/components/Tip.tsx'), /useSwitch\('newMark'\)/);
  assert.match(src('src/screens/SearchAll.tsx'), /searchNoneHelp === true/); assert.match(src('src/screens/SearchAll.tsx'), /searchRecentRemove === true/); assert.match(src('src/screens/MoreParts.tsx'), /useSwitch\('whatsNew'\)/);
  assert.match(src('src/screens/Micro.tsx'), /useSwitch\('stackTools'\)/); assert.match(src('src/lib/links.ts'), /linkGone === true/);
  assert.match(src('index.ts'), /allowDensity\(f\.lookDensity === true\)/);
  const be = src('../backend/app/post_extras.py') + src('../backend/app/search_all.py') + src('../backend/app/announce_rules.py') + src('../backend/app/routes_micro.py') + src('../backend/app/me_links.py');
  for (const k of ['keptPlace', 'lookDensity', 'lessMotion', 'noticeSides', 'noticeGone', 'newMark', 'searchNoneHelp', 'whatsNew', 'stackTools', 'linkGone']) assert.ok(be.includes(`"${k}"`), k);
});
test('private search words are never written down', () => assert.match(src('src/screens/SearchAll.tsx'), /kv\.set\(\{ q: x \}, !priv\)/));
