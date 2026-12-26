// 26 Dec (U2, U30): a sheet on a tablet or a computer keeps a readable width, its dark ground covers the page, and nothing is built anew when the tablet is turned.
import test from 'node:test'; import assert from 'node:assert/strict'; import React from 'react'; import { readFileSync } from 'node:fs';
import { sheetRoom, SHEET_MAX } from '../src/lib/sheetRoom';
const flat = (s: any): any => Array.isArray(s) ? Object.assign({}, ...s.map(flat)) : s ?? {}; const h = React.createElement as any; const st = (e: any) => flat(e.props.style); const kids = (r: any) => r.kids as any[];
const dim = { flex: 1, backgroundColor: 'rgba(0,0,0,.5)', justifyContent: 'flex-end' };
test('a phone: every pop-up exactly as it was', () => {
  for (const c of [h('View', { style: dim }), [h('Pressable', { key: 'a', style: dim }), h('View', { key: 'b', style: { padding: 10 } })]]) { const r = sheetRoom(c, 430); assert.equal(r.width, undefined); assert.deepEqual(kids(r).map(st), [c].flat().map(st)); }
});
test('ground and sheet in one: room at both sides of the sheet, the ground stays as wide as the page', () => {
  const r = sheetRoom(h('View', { style: { ...dim, padding: 20 } }), 1280); assert.equal(st(kids(r)[0]).paddingHorizontal, (1280 - SHEET_MAX) / 2); assert.equal(r.ground, 'rgba(0,0,0,.5)'); assert.equal(r.width, SHEET_MAX);
});
test('ground first, sheet after it: the ground covers all, the sheet stands in the middle at the bottom; one placed by hand gets its sides; one inside a moving part too', () => {
  const two = (b: object, wrap = false) => { const s = h('View', { key: 'b', style: b }); return sheetRoom([h('Pressable', { key: 'a', style: dim }), wrap ? h('Fx', { key: 'f' }, s) : s], 1000); };
  const a = kids(two({ maxHeight: '60%' })); assert.deepEqual([st(a[0]).position, st(a[0]).bottom, st(a[1]).maxWidth, st(a[1]).alignSelf, st(a[1]).marginTop, st(a[1]).maxHeight], ['absolute', 0, SHEET_MAX, 'center', 'auto', '60%']);
  const b = kids(two({ position: 'absolute', left: 12, right: 12, bottom: 24, maxWidth: 480 })); assert.deepEqual([st(b[1]).left, st(b[1]).right, st(b[1]).bottom], [260, 260, 24]);
  const c = kids(two({ position: 'absolute', left: 0, right: 0, bottom: 0 }, true)); assert.equal(c[1].type, 'Fx'); assert.equal(st(c[1].props.children).left, 180);
});
test('a drawer stays at its side, a part without a style stays as it is, and the parts keep their names when the tablet is turned', () => {
  assert.equal(st(kids(sheetRoom(h('Pressable', { style: { ...dim, flexDirection: 'row' } }), 1280))[0]).paddingHorizontal, undefined); assert.equal(kids(sheetRoom(h('Card'), 1280)).length, 1);
  const c = h('View', { style: dim }); assert.deepEqual(kids(sheetRoom(c, 500)).map(k => k.key), kids(sheetRoom(c, 1000)).map(k => k.key));
  assert.match(readFileSync(new URL('../src/lib/motion.tsx', import.meta.url), 'utf8'), /const at = sheetRoom\(over \? p\.children : null, useWindowDimensions\(\)\.width, Platform\.OS === 'web' \? WEB_COL : undefined\);/);
});
