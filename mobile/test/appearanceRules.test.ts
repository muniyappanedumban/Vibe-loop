import { test } from 'node:test';
import assert from 'node:assert/strict';
import { inWindow, startMode, darkNow, stillAllowed, applyChoice, startPair, type Mode } from '../src/theme/appearanceRules.ts';
const MODES: Mode[] = ['light', 'dark', 'system', 'schedule'];
test('every mode × system dark × dark hours (row 534: all combinations)', () => {
  for (const m of MODES) for (const sys of [false, true]) for (const hrs of [false, true]) {
    const want = m === 'dark' || (m === 'system' && sys) || (m === 'schedule' && hrs);
    assert.equal(darkNow(m, sys, hrs), want, `${m} sys=${sys} hours=${hrs}`);
  }
});
test('Glow and Hush keep separate modes when split; one shared mode when the admin turns split off', () => {
  const cur = { social: 'light' as Mode, chat: 'dark' as Mode };
  for (const a of MODES) for (const b of MODES) assert.deepEqual(applyChoice({ social: a, chat: b }, { chat: 'system' }, true), { social: a, chat: 'system' });
  assert.deepEqual(applyChoice(cur, { chat: 'system' }, false), { social: 'system', chat: 'system' });
  assert.deepEqual(applyChoice(cur, { social: 'dark' }, false), { social: 'dark', chat: 'dark' });
});
test('start: own choice, then old single choice, then admin default, then built-in (Glow light, Hush system)', () => {
  assert.equal(startMode('social', 'dark', 'light', 'system'), 'dark');
  assert.equal(startMode('social', null, 'schedule', 'dark'), 'schedule');
  assert.equal(startMode('chat', 'junk', null, 'dark'), 'dark');
  assert.equal(startMode('chat', null, null, 'nope'), 'system'); assert.equal(startMode('social', undefined, undefined, undefined), 'light');
});
test('admin allowed-modes list: missing = all, otherwise only those', () => {
  assert.equal(stillAllowed('schedule'), true); assert.equal(stillAllowed('schedule', ['light', 'dark']), false); assert.equal(stillAllowed('dark', ['dark']), true);
});
test('dark hours window, also across midnight; equal ends never', () => {
  const m = (h: number, mm = 0) => h * 60 + mm;
  assert.equal(inWindow(m(20), '19:00', '07:00'), true); assert.equal(inWindow(m(6, 59), '19:00', '07:00'), true); assert.equal(inWindow(m(7), '19:00', '07:00'), false);
  assert.equal(inWindow(m(13), '12:00', '14:00'), true); assert.equal(inWindow(m(14), '12:00', '14:00'), false); assert.equal(inWindow(m(3), '00:00', '00:00'), false);      // CHANGED: equal ends used to mean always dark (cross-midnight branch); now never
});
test('split off with both modules given: Glow decides', () => {
  assert.deepEqual(applyChoice({ social: 'light', chat: 'light' }, { social: 'dark', chat: 'system' }, false), { social: 'dark', chat: 'dark' });
});
test('split off: both modules start with Glow\'s mode, even when the admin defaults differ', () => {
  assert.deepEqual(startPair({ social: 'light', chat: 'system' }, false), { social: 'light', chat: 'light' });
  assert.deepEqual(startPair({ social: 'light', chat: 'system' }, true), { social: 'light', chat: 'system' });
});
test('a saved choice the admin switched off is only set aside, and the released app\'s pure black is kept', async () => {
  const { inForce } = await import('../src/theme/appearanceRules.ts'); const { readFileSync } = await import('node:fs');
  assert.equal(inForce('schedule', ['light', 'dark']), null); assert.equal(inForce('schedule', ['light', 'schedule']), 'schedule'); assert.equal(inForce('schedule'), 'schedule');
  assert.equal(inForce('black', ['light']), 'black'); assert.equal(inForce('pink'), null);
  const s = readFileSync(new URL('../src/theme/appearance.ts', import.meta.url), 'utf8'); const sync = s.slice(s.indexOf('function syncAppearanceDefaults'), s.indexOf('export function applyAppearance'));
  assert.doesNotMatch(sync, /removeItem|KEYS\./); assert.match(s, /'vl\.amoled'/);
});

test('R190: a stored glass choice is kept while the server allows it, dropped when it does not, and glass counts as dark', async () => {
  const { inForce, darkNow } = await import('../src/theme/appearanceRules.ts');
  assert.equal(inForce('glass', ['light', 'dark', 'glass']), 'glass');
  assert.equal(inForce('glass', ['light', 'dark']), null);
  assert.equal(darkNow('glass', false, false), true);
});
