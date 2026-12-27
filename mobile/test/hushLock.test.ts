// Lock Hush: notifications, links and Glow's Saved can't go round it, and "not known yet" is never "off".
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { asksByName, CALLS, lockCovers, lockState, OPEN_SCREENS, staysOpen } from '../src/lib/hushLockRules.ts';
const src = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
const s = (o: object) => lockState({ set: null, saved: null, tried: false, unlocked: false, ...o });
test('the setting decides; before it is loaded, what the phone remembers; neither known: wait, then ask', () => {
  assert.equal(s({ set: true }), 'ask'); assert.equal(s({ set: false }), 'open'); assert.equal(s({ set: false, saved: true }), 'open'); assert.equal(s({ set: true, saved: false }), 'ask');
  assert.equal(s({ saved: true }), 'ask'); assert.equal(s({ saved: false }), 'open'); assert.equal(s({ saved: undefined, tried: true }), 'wait'); assert.equal(s({}), 'wait'); assert.equal(s({ tried: true }), 'ask'); assert.equal(s({ set: true, unlocked: true }), 'open'); });
test('every screen with messages is covered, also an add-on opened for a chat; calls and Glow are not', () => {
  for (const x of ['ChatRoom', 'ChatMedia', 'Starred', 'ChatSearch', 'HushCatchUp', 'HushSecurity', 'HushArchive']) assert.equal(lockCovers(x, {}), true, x); assert.equal(lockCovers('TripPlanner', { convId: 'cv_1' }), true);
  for (const x of ['Call', 'GroupCall', 'EmergencyCard', 'SilentCheck']) assert.equal(lockCovers(x, { convId: 'cv_1' }), false, x); for (const x of ['PostDetail', 'Saved', 'Settings']) assert.equal(lockCovers(x, { id: 'p1' }), false, x); });
test('wired: the central gate, the Hush tabs and the Messages tab in Saved', () => {
  assert.match(src('src/components/Gate.tsx'), /<HushLock screen=\{key\} params=/); assert.match(src('App.tsx'), /<HushLock><ChatTabsOpen \/><\/HushLock>/); assert.match(src('src/screens/MeSections.tsx'), /<HushLock><Starred/); });
test('this phone remembers "off", then the server says it is on: it asks', () => {
  assert.equal(s({ saved: false }), 'open'); assert.equal(staysOpen(null), false); assert.equal(s({ saved: false, set: true, tried: true, unlocked: staysOpen(null) }), 'ask');
  assert.equal(staysOpen(false), true); assert.equal(staysOpen(true), false); assert.match(src('src/components/HushLock.tsx'), /if \(id && staysOpen\(set\) &&/); });
test('every registered Hush screen is decided: it asks, it is a call, or it is named as open', () => {
  const app = src('App.tsx'), reg = src('src/screens/extras/index.ts'), names = new Set<string>();
  const stack = app.slice(app.indexOf('const STACK:'), app.indexOf('function GateOverlay()'));
  const registered = new Set([...(stack + (reg.match(/Object\.assign\(ADDON_SCREENS, \{[^}]*\}/g) ?? []).join(' ')).matchAll(/\b[A-Z]\w+/g)].map(m => m[0]));
  for (const m of (app + '\n' + reg).matchAll(/import \{([^}]*)\} from '[^']*\/chat\/[^']*'/g)) for (const n of m[1].split(',')) { const x = n.trim().split(/\s+as\s+/).pop()!; if (registered.has(x)) names.add(x); }
  for (const x of registered) if (/^Hush./.test(x)) names.add(x);
  const extras = [reg, src('src/screens/extras/entries.ts'), ...[2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17].map(n => src(`src/screens/extras/B${n}.tsx`))].join('\n');
  for (const m of extras.matchAll(/route: '(\w+)'[^\n]*module: 'hush'/g)) names.add(m[1]);
  assert.ok(names.size > 80, String(names.size)); for (const x of ['ChatRoom', 'TownRoom', 'ChatBackup', 'TripPlanner', 'HushNotifications', 'CallLog']) assert.ok(names.has(x), x);
  const notScreens = new Set(['CallScreen']);   // registered as "Call"
  assert.deepEqual([...names].filter(x => !asksByName(x) && !CALLS.has(x) && !OPEN_SCREENS.has(x) && !notScreens.has(x)), []);
  assert.deepEqual([...OPEN_SCREENS].filter(asksByName), []); });
