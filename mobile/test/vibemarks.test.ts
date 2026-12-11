import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { indexMarks, resolveMark } from '../src/lib/vibemarks';
const MARKS = indexMarks(JSON.parse(fs.readFileSync('src/lib/vibemarks.json', 'utf8')));

test('every mark id is unique, named, and its built-in icon exists in our own icon set', () => {
  const icons = fs.readFileSync('src/components/Icon.tsx', 'utf8');
  const rows = Object.values(MARKS); assert.ok(rows.length > 300);
  for (const r of rows) { assert.match(r.id, /^VL_[A-Z]+_[A-Z0-9_]+$/); assert.ok(r.name); if (r.icon) assert.ok(icons.includes(`'${r.icon}'`), r.id); }
});

test('OFF draws today\'s icon; ON draws published art; missing art or icon falls back, never blank', () => {
  const art = { VL_NAV_HOME: { light: '/media/a.png', dark: '/media/b.png', alt: 'Home' } };
  assert.deepEqual(resolveMark(MARKS, 'VL_NAV_HOME', art, { on: false }), { kind: 'icon', icon: 'home', alt: 'Home', motion: undefined });
  assert.equal((resolveMark(MARKS, 'VL_NAV_HOME', art, { on: true }) as any).uri, '/media/a.png');
  assert.equal((resolveMark(MARKS, 'VL_NAV_HOME', art, { on: true, dark: true }) as any).uri, '/media/b.png');
  assert.equal(resolveMark(MARKS, 'VL_MODE_AVAILABILITY', {}, { on: true }).kind, 'text');
  assert.equal(resolveMark(MARKS, 'VL_UNKNOWN_THING', null, { on: true }).alt, 'thing');
});

test('moji rows draw the VibeMoji unless staff hid it, then the icon or text', () => {
  const marks = { VL_X_A: { id: 'VL_X_A', category: 'x', name: 'A', icon: 'heart', moji: 7, motion: 'glow.like' } };
  assert.equal(resolveMark(marks, 'VL_X_A', null, { on: false }).kind, 'icon');      // OFF: today's icon
  assert.deepEqual(resolveMark(marks, 'VL_X_A', null, { on: true }), { kind: 'moji', moji: 7, alt: 'A', motion: 'glow.like' });
  assert.equal(resolveMark(marks, 'VL_X_A', null, { on: true, hiddenMoji: [7] }).kind, 'icon');
});

import { NAV_MARK } from '../src/lib/vibemarks';
test('every bottom-tab mark id is in the library, and the bars keep their own Icon inside MarkOr', () => {
  for (const id of Object.values(NAV_MARK)) assert.ok(MARKS[id], id);
  for (const f of ['src/navigation/TabBar.tsx', 'src/navigation/DesignTabBar.tsx', 'src/navigation/ElevenBar.tsx']) {
    const src = fs.readFileSync(f, 'utf8'); assert.ok(/<MarkOr [^>]*><Icon /.test(src), f);
  }
});
