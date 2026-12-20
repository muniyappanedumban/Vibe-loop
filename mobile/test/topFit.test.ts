// Owner fault 14 Dec: Glow and Hush top bars looked crooked on a 360-wide Android. The bar is measured now.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { topFit, keepInRow, SWITCH_MIN, BTN_MIN, BTN_MAX } from '../src/lib/topFit.ts';

const used = (w: number, side: number, n: number, cap?: number) => { const f = topFit(w, side, n, cap); const inner = Math.min(w, cap ?? 720) - side * 2 - f.pad * 2 - 2; return { f, left: inner - 38 - f.shown * f.size - f.gap * (f.shown + 1) }; };

test('the switch keeps its width at 320, 360 and 412, in Glow and in Hush, for every button count', () => {
  for (const w of [320, 360, 393, 412, 800]) for (const side of [18, 20]) for (let n = 0; n <= 6; n++) {
    const { f, left } = used(w, side, n, side === 20 ? 640 : 720);
    assert.ok(left >= SWITCH_MIN, `w${w} side${side} n${n}: switch gets ${left}`);
    assert.ok(f.size >= BTN_MIN && f.size <= BTN_MAX);
    assert.ok(f.shown <= n);
  }
});
test('three buttons fit at 320 and at 360; a fourth goes under "more"', () => {
  assert.equal(topFit(320, 20, 3, 640).shown, 3); assert.equal(topFit(360, 20, 3, 640).shown, 3);
  assert.equal(topFit(320, 18, 3).shown, 3);
  assert.equal(topFit(360, 20, 4, 640).shown, 3); assert.equal(topFit(320, 20, 5, 640).shown, 3);
  assert.equal(topFit(412, 20, 2, 640).size, BTN_MAX);
});
test('when the row is short the bell stays, in the admin\'s order', () => {
  const items = [{ key: 'a', route: 'Search' }, { key: 'b', route: 'Saved' }, { key: 'c', route: 'Notifications' }];
  assert.deepEqual(keepInRow(items, 3).rest, []);
  const k = keepInRow(items, 2); assert.deepEqual(k.row.map(i => i.key), ['a', 'c']); assert.deepEqual(k.rest.map(i => i.key), ['b']);
  assert.deepEqual(keepInRow(items, 0).row, []);
});
test('both bars and the switch use the measure; the switch words stay on one line at large font', () => {
  const sw = readFileSync(new URL('../src/components/ModuleSwitch.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(sw, />\{label\}<\/Text>/);   /* owner 19 Dec: icons only, the word is the accessibility name */ assert.match(sw, /minWidth: 96/);
  for (const f of ['../src/screens/Social.tsx', '../src/chat/ui.tsx']) { const s = readFileSync(new URL(f, import.meta.url), 'utf8'); assert.match(s, /topFit\(winW/); assert.match(s, /TopBtnCap\.Provider value=\{fit\.size\}/); }
  assert.match(readFileSync(new URL('../src/components/MenuHost.tsx', import.meta.url), 'utf8'), /keepInRow\(all/);
});
