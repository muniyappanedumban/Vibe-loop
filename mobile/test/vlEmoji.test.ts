// R165 VLEmoji over R166 VibeMarks: state, fallback (art, then moji or icon, then text), motion, the 44 pt target, and no system emoji.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { markState, selectedLook, touchPad, vlEmojiPlan } from '../src/lib/vlEmoji';
import { indexMarks } from '../src/lib/vibemarks';

const marks = indexMarks([
  { id: 'VL_REACT_HEART', category: 'react', name: 'Love', icon: 'heart', moji: 7, motion: 'both.bottom_tabs' },
  { id: 'VL_REACT_CLAP', category: 'react', name: 'Applause', icon: null },
]);
const art = { VL_REACT_HEART: { light: '/media/l.png', dark: '/media/d.png', active: '/media/a.png', alt: 'Love' } };

test('OFF: no uploaded art; the moji, icon or text as today', () => {
  assert.equal(vlEmojiPlan(marks, 'VL_REACT_HEART', art, { on: false, dark: false }).kind, 'moji');
  assert.equal(vlEmojiPlan(marks, 'VL_REACT_HEART', art, { on: 'true', dark: false }).kind, 'moji');
  const t = vlEmojiPlan(marks, 'VL_REACT_CLAP', null, { on: false, dark: false, label: 'Clap' }); assert.equal(t.kind, 'text'); assert.equal(t.label, 'Clap'); assert.equal(t.motion, undefined);
  assert.equal(vlEmojiPlan(marks, 'VL_NOPE_X', null, { on: true, dark: false }).kind, 'text');
});
test('ON: active, inactive (light), dark', () => {
  const u = (o: any) => (vlEmojiPlan(marks, 'VL_REACT_HEART', art, { on: true, ...o }) as any).uri;
  assert.equal(u({ dark: false, state: 'active' }), '/media/a.png');
  assert.equal(u({ dark: false, state: 'inactive' }), '/media/l.png');
  assert.equal(u({ dark: true, state: 'inactive' }), '/media/d.png');
  assert.equal(markState('inactive'), undefined); assert.equal(markState('disabled'), 'disabled');
});
test('a hidden VibeMoji falls back to the icon; motion comes from the row', () => {
  const p = vlEmojiPlan(marks, 'VL_REACT_HEART', null, { on: true, dark: false, hiddenMoji: [7] }); assert.equal(p.kind, 'icon'); assert.equal(p.motion, 'both.bottom_tabs');
});
test('44 pt touch target', () => { assert.equal(touchPad(22), 11); assert.equal(touchPad(44), 0); });
test('no system emoji in the VLEmoji sources', () => {
  for (const f of ['../src/lib/vlEmoji.ts', '../src/components/VLEmoji.tsx']) assert.equal(/\p{Extended_Pictographic}/u.test(readFileSync(new URL(f, import.meta.url), 'utf8')), false, f);
});
test('active and inactive look different without any art (FIX 1)', () => {
  const t = { tint: '#E6E9F5', edge: '#1B2A7A' };
  const on = selectedLook('active', t), off = selectedLook('inactive', t);
  assert.notDeepEqual(on, off); assert.equal(on.backgroundColor, t.tint); assert.equal(on.borderColor, t.edge);
  assert.equal(off.backgroundColor, 'transparent'); assert.equal(off.borderWidth, on.borderWidth);   // no layout jump
  assert.equal(selectedLook('disabled', t).opacity, 0.5);
  // the drawn thing itself does not change when there is no art: the look above is what shows the state
  assert.deepEqual(vlEmojiPlan(marks, 'VL_REACT_CLAP', null, { on: true, dark: false, state: 'active' }), vlEmojiPlan(marks, 'VL_REACT_CLAP', null, { on: true, dark: false, state: 'inactive' }));
});
