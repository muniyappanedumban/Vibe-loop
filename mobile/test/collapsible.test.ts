import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isOpen, setOpen, forgetAccount, openKey, visibleGroups } from '../src/lib/sectionsOpen';
test('first section open by default, the rest closed; remembered per account', () => {
  let m = {};
  assert.equal(isOpen(m, 'a', 'Settings', 'x', 0), true);
  assert.equal(isOpen(m, 'a', 'Settings', 'y', 1), false);
  m = setOpen(m, 'a', 'Settings', 'y', true); m = setOpen(m, 'a', 'Settings', 'x', false);
  assert.equal(isOpen(m, 'a', 'Settings', 'y', 1), true);
  assert.equal(isOpen(m, 'a', 'Settings', 'x', 0), false);
  assert.equal(isOpen(m, 'b', 'Settings', 'y', 1), false, 'another account has its own state');
  assert.deepEqual(Object.keys(forgetAccount(m, 'a')), []);
});
test('bounded map keeps the newest', () => {
  let m = {}; for (let i = 0; i < 30; i++) m = setOpen(m, 'a', 's', 'k' + i, true, 10);
  assert.equal(Object.keys(m).length, 10); assert.ok(openKey('a', 's', 'k29') in m); assert.ok(!(openKey('a', 's', 'k0') in m));
});
test('switched-off items leave their group; an empty group disappears', () => {
  const g = visibleGroups([{ id: 'a', items: [{ on: false }, { on: true }] }, { id: 'b', items: [{ on: false }] }, { id: 'c', items: [{}] }]);
  assert.deepEqual(g.map(x => [x.id, x.items.length]), [['a', 1], ['c', 1]]);
});
test('component: hooks before the empty return, role button with expanded state, 44pt, reduce motion', () => {
  const src = readFileSync('src/components/Collapsible.tsx', 'utf8');
  const ret = src.indexOf('if (!kids.length) return null');
  assert.ok(ret > 0 && !/use[A-Z]\w*\(/.test(src.slice(ret)), 'no hook after the early return');
  assert.match(src, /accessibilityRole="button"/); assert.match(src, /expanded: open/); assert.match(src, /minHeight: 44/); assert.match(src, /if \(!rm\) LayoutAnimation/);
});
test('Settings keeps every row and groups them; Me rows follow section switches', () => {
  const s = readFileSync('src/screens/System.tsx', 'utf8');
  assert.ok(!/<Section title=/.test(s.slice(s.indexOf('export function Settings'))), 'all groups go through Grp');
  assert.equal((s.match(/<Grp deep=/g) ?? []).length, 6);
  assert.match(readFileSync('src/screens/MeSections.tsx', 'utf8'), /sectionOn\(r\.route, feats\)/);
});
test('long screens use the shared CollapsibleSection, never their own copy', () => {
  const files = ['src/chat/screens/HushSettings.tsx', 'src/screens/Extras.tsx', 'src/screens/Insights.tsx', 'src/screens/Addons.tsx', 'src/screens/Hub.tsx',
    ...[2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13].map(n => `src/screens/extras/B${n}.tsx`)];
  for (const f of files) { const s = readFileSync(f, 'utf8'); assert.match(s, /import \{ CollapsibleSection \} from '\.\.\/(\.\.\/)?components\/Collapsible'/, f); assert.match(s, /<CollapsibleSection /, f); }
});
